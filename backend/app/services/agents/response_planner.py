"""
AURA Response Planner Agent Service

Synthesizes investigation evidence (BEA), provenance traces (CPA), and coordinator
outcomes (MRC) into structured response plan options, evaluated against GovernanceGate
policies.

CRITICAL ARCHITECTURAL BOUNDARIES:
- NEVER executes actions, invokes BankingSimulationEngine, or mutates system state.
- Evaluates options against deterministic GovernanceGate authorization rules.
- High-consequence actions (FULL_REMEDIATION) always set executable=False and requires_human_approval=True.
- Read-only agent service.
"""
from typing import List, Optional
from sqlalchemy.orm import Session

from app.schemas.agent import (
    ActionType,
    AgentName,
    AgentProposal,
    ReasonCode,
    RiskAssessment,
    RiskLevel,
)
from app.schemas.evidence import AnomalyType, EvidenceStatus
from app.schemas.provenance import ProvenanceStatus
from app.schemas.mission import MissionRequest, MissionStatus
from app.schemas.planner import (
    PlannerRequest,
    PlannerResult,
    PlannerStatus,
    ResponseOption,
)
from app.services.agents.behavioral_evidence_agent import BehavioralEvidenceAgent
from app.services.agents.change_provenance_agent import ChangeProvenanceAgent
from app.services.agents.mission_recovery_coordinator import MissionRecoveryCoordinator
from app.services.governance_gate import GovernanceGate


class ResponsePlanner:
    """AURA Response Planner Agent.

    Converts multi-agent evidence and governance decisions into structured,
    deterministic response options for human or governance consideration.
    """

    def __init__(
        self,
        bea: Optional[BehavioralEvidenceAgent] = None,
        cpa: Optional[ChangeProvenanceAgent] = None,
        mrc: Optional[MissionRecoveryCoordinator] = None,
        governance_gate: Optional[GovernanceGate] = None,
    ):
        self.bea = bea or BehavioralEvidenceAgent()
        self.cpa = cpa or ChangeProvenanceAgent()
        self.mrc = mrc or MissionRecoveryCoordinator(bea=self.bea, cpa=self.cpa)
        self.governance_gate = governance_gate or GovernanceGate()

    def generate_plan(
        self,
        request: PlannerRequest,
        db: Optional[Session] = None,
        current_user_id: Optional[str] = None,
    ) -> PlannerResult:
        """Generates a structured ResponsePlan for the requested instance.

        Executes MRC coordination first, then evaluates options based on BEA, CPA,
        and GovernanceGate decisions.

        Strictly read-only; never mutates simulation or governance state.
        """
        # Step 1: Coordinate mission evidence via MRC
        mission_request = MissionRequest(
            mission_id=f"mrc-plan-{request.plan_id}",
            instance_id=request.instance_id,
            window_size=request.window_size,
            min_required_observations=request.min_required_observations,
        )
        mission_result = self.mrc.coordinate_mission(
            mission_request, db=db, user_id=current_user_id
        )

        # Step 2: Handle early termination conditions based on mission status
        if mission_result.status == MissionStatus.INSUFFICIENT_EVIDENCE:
            return PlannerResult(
                plan_id=request.plan_id,
                instance_id=request.instance_id,
                status=PlannerStatus.INSUFFICIENT_EVIDENCE,
                options=[],
                mission_result=mission_result,
                summary="Planning halted: insufficient observations collected for baseline evaluation.",
                limitations="Minimum observation threshold not met.",
            )

        if (
            mission_result.status == MissionStatus.NO_ANOMALY
            or not mission_result.behavioral_package
            or mission_result.behavioral_package.status != EvidenceStatus.EVIDENCE_FOUND
        ):
            return PlannerResult(
                plan_id=request.plan_id,
                instance_id=request.instance_id,
                status=PlannerStatus.NO_ANOMALY,
                options=[],
                mission_result=mission_result,
                summary="No anomalous telemetry detected across recent observations. No response options required.",
                limitations="Evaluation constrained to the requested observation window.",
            )

        # Step 3: Verify CPA change provenance
        has_financial_anomaly = any(
            f.anomaly_type in (AnomalyType.UNAUTHORIZED_TRANSACTION, AnomalyType.AUTHENTICATION_ANOMALY)
            for f in mission_result.behavioral_package.measured_findings
        )
        unresolved_statuses = {
            ProvenanceStatus.INSUFFICIENT_EVIDENCE,
        }
        if not has_financial_anomaly:
            unresolved_statuses.add(ProvenanceStatus.UNAUTHORIZED_CHANGES_DETECTED)

        if (
            not mission_result.provenance_package
            or mission_result.provenance_package.status in unresolved_statuses
        ):
            return PlannerResult(
                plan_id=request.plan_id,
                instance_id=request.instance_id,
                status=PlannerStatus.PROVENANCE_UNRESOLVED,
                options=[],
                mission_result=mission_result,
                summary="Planning constrained: telemetry anomaly detected but change provenance remains unresolved.",
                limitations="Response options omitted because observed change lacks verified attacker or configuration origin.",
            )

        # Step 4: Synthesize response plan options
        options: List[ResponseOption] = []

        # Option A: CANARY_PROBE (Low-consequence probe option)
        if (
            mission_result.proposal
            and mission_result.proposal.proposed_action == ActionType.CANARY_PROBE
        ):
            gov_res = (
                mission_result.governance_result
                or self.governance_gate._evaluate_policy(mission_result.proposal)
            )
            options.append(
                ResponseOption(
                    option_id=f"opt-canary-{request.plan_id}",
                    action_type=ActionType.CANARY_PROBE,
                    title="Execute Targeted Canary Probe",
                    target_resource=mission_result.proposal.target_resource,
                    action_parameters=mission_result.proposal.action_parameters,
                    evidence_references=mission_result.proposal.evidence_references,
                    rationale=mission_result.proposal.rationale,
                    risk_assessment=mission_result.proposal.risk_assessment,
                    executable=gov_res.executable,
                    requires_human_approval=gov_res.requires_approval,
                    governance_reason_code=gov_res.reason_code,
                    governance_explanation=gov_res.explanation,
                )
            )

        # Option B: FULL_REMEDIATION (High-consequence human-approval-required option)
        high_severity_types = {
            AnomalyType.LATENCY_ELEVATION,
            AnomalyType.SUCCESS_RATE_DECLINE,
            AnomalyType.UNAUTHORIZED_TRANSACTION,
            AnomalyType.AUTHENTICATION_ANOMALY,
        }
        has_high_severity = any(
            f.anomaly_type in high_severity_types
            for f in mission_result.behavioral_package.measured_findings
        )

        if has_high_severity:
            refs = set()
            for f in mission_result.behavioral_package.measured_findings:
                refs.update(f.supporting_evidence_references)
            if mission_result.provenance_package:
                for pf in mission_result.provenance_package.findings:
                    if pf.change.observation_id:
                        refs.add(pf.change.observation_id)
                    if pf.provenance.traceable_audit_event_id:
                        refs.add(pf.provenance.traceable_audit_event_id)
            for h in mission_result.hypotheses:
                refs.update(h.supporting_evidence_references)
            ref_list = sorted(list(r for r in refs if r))

            if ref_list:
                has_unauthorized_txn = any(
                    f.anomaly_type == AnomalyType.UNAUTHORIZED_TRANSACTION
                    for f in mission_result.behavioral_package.measured_findings
                )
                has_auth_anomaly = any(
                    f.anomaly_type == AnomalyType.AUTHENTICATION_ANOMALY
                    for f in mission_result.behavioral_package.measured_findings
                )

                if has_unauthorized_txn and has_auth_anomaly:
                    target_resource = "BANKING_LEDGER:ACC-10428"
                    rationale = (
                        "High-severity unauthorized transaction and credential compromise verified with audit provenance. "
                        "Full remediation contains rogue session, freezes unauthorized pathways, and reconciles ledger balance."
                    )
                    impact_analysis = "Full remediation terminates rogue user session and executes controlled ₹50,000 ledger balance reconciliation."
                    expected_outcome = "Rogue session terminated, unauthorized transactions blocked, and ledger balance restored to ₹125,000 baseline."
                    side_effects = [
                        "Active customer session revocation",
                        "Temporary transaction pathway freeze during reconciliation",
                    ]
                    option_title = "Execute Governed Containment & Ledger Reconciliation"
                    action_params = {"account_id": "ACC-10428", "remediation_type": "CONTAINMENT_AND_RECONCILIATION", "reversal_amount": 50000.0}
                elif has_auth_anomaly and not has_unauthorized_txn:
                    target_resource = "AUTH_GATEWAY:ACC-10428"
                    rationale = (
                        "Rogue authentication session detected from untrusted source with verified provenance. "
                        "Full remediation terminates the unverified session and prompts credential reset. "
                        "No unauthorized debit observed, so ledger balance adjustment is omitted."
                    )
                    impact_analysis = "Terminates active session and forces password reset; zero impact on account ledger balance."
                    expected_outcome = "Rogue session terminated and unauthorized access pathways eliminated without ledger alterations."
                    side_effects = [
                        "Active user session terminated",
                        "Customer forced re-authentication required",
                    ]
                    option_title = "Execute Governed Session Revocation & Credential Reset"
                    action_params = {"account_id": "ACC-10428", "remediation_type": "SESSION_REVOCATION"}
                elif has_unauthorized_txn and not has_auth_anomaly:
                    target_resource = "BANKING_LEDGER:ACC-10428"
                    rationale = (
                        "Unauthorized debit detected on account with audit provenance. "
                        "Full remediation freezes outbound transactions and reconciles the unauthorized debit. "
                        "Authentication compromise is unconfirmed."
                    )
                    impact_analysis = "Freezes outbound transfers and reconciles ₹50,000 ledger balance without session termination."
                    expected_outcome = "Outbound transactions blocked pending investigation and account balance restored to baseline."
                    side_effects = [
                        "Temporary account freeze for outbound transfers",
                        "Manual transaction review required",
                    ]
                    option_title = "Execute Governed Account Freeze & Ledger Reconciliation"
                    action_params = {"account_id": "ACC-10428", "remediation_type": "ACCOUNT_FREEZE_AND_RECONCILIATION", "reversal_amount": 50000.0}
                else:
                    target_resource = request.instance_id
                    rationale = (
                        "High-severity telemetry anomaly verified with change provenance. "
                        "Full remediation resets routing table state to resolve degraded performance."
                    )
                    impact_analysis = "Full remediation will reset routing configuration and disrupt active test traffic during state synchronization."
                    expected_outcome = "Routing configuration reset to baseline state with latency and success rate restored."
                    side_effects = [
                        "Transient routing reset latency",
                        "Temporary traffic re-balancing delay",
                    ]
                    option_title = "Execute Full System Remediation"
                    action_params = {}

                full_remediation_proposal = AgentProposal(
                    proposal_id=f"prop-remed-{request.plan_id}",
                    mission_id=mission_result.mission_id,
                    proposing_agent=AgentName.RESPONSE_PLANNER.value,
                    proposed_action=ActionType.FULL_REMEDIATION,
                    target_resource=target_resource,
                    action_parameters=action_params,
                    evidence_references=ref_list,
                    rationale=rationale,
                    risk_assessment=RiskAssessment(
                        risk_level=RiskLevel.HIGH,
                        impact_analysis=impact_analysis,
                        reversibility=True,
                        potential_side_effects=side_effects,
                    ),
                    expected_outcome=expected_outcome,
                )

                gov_res_remed = self.governance_gate._evaluate_policy(
                    full_remediation_proposal
                )

                if gov_res_remed.allowed:
                    options.append(
                        ResponseOption(
                            option_id=f"opt-remediation-{request.plan_id}",
                            action_type=ActionType.FULL_REMEDIATION,
                            title=option_title,
                            target_resource=target_resource,
                            action_parameters=action_params,
                            evidence_references=ref_list,
                            rationale=full_remediation_proposal.rationale,
                            risk_assessment=full_remediation_proposal.risk_assessment,
                            executable=False,
                            requires_human_approval=True,
                            governance_reason_code=gov_res_remed.reason_code,
                            governance_explanation=gov_res_remed.explanation,
                        )
                    )


        # Step 5: Final status determination
        if options:
            status = PlannerStatus.OPTIONS_GENERATED
            summary = f"Generated {len(options)} response option(s) based on verified behavioral anomalies and change provenance."
        else:
            status = PlannerStatus.GOVERNANCE_RESTRICTED
            summary = "Planning restricted: options evaluated but restricted by governance policy or risk constraints."

        return PlannerResult(
            plan_id=request.plan_id,
            instance_id=request.instance_id,
            status=status,
            options=options,
            mission_result=mission_result,
            summary=summary,
            limitations=(
                "Response options detail potential interventions; execution requires governance validation "
                "or human approval. Response Planner does not execute actions."
            ),
        )
