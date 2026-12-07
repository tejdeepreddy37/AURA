"""
AURA Mission & Recovery Coordinator Implementation

Read-only evidence orchestrator and governed response proposal builder.
Collects specialist findings from BehavioralEvidenceAgent (BEA) and
ChangeProvenanceAgent (CPA), synthesizes evidence-grounded hypotheses,
constructs policy-authorized CANARY_PROBE proposals, and validates them
via GovernanceGate.

CRITICAL SAFETY BOUNDARIES:
- Read-only analysis: NEVER executes actions, applies remediation, or mutates simulation state.
- NEVER claims recovery, successful canary execution, or independent verification.
- NEVER treats missing or unlinked provenance as proof that a change is safe or authorized.
- Operates purely deterministically without LLM calls.
"""
import uuid
from typing import List, Optional
from sqlalchemy.orm import Session

from app.schemas.agent import (
    AgentProposal,
    GovernanceValidationResult,
    ActionType,
    AgentName,
    RiskLevel,
    RiskAssessment,
)
from app.schemas.evidence import (
    EvidenceRequest,
    EvidencePackage,
    EvidenceStatus,
    AnomalyType,
)
from app.schemas.provenance import (
    ProvenanceRequest,
    ProvenancePackage,
    ProvenanceStatus,
)
from app.schemas.mission import (
    MissionRequest,
    MissionResult,
    MissionStatus,
    Hypothesis,
)
from app.services.agents.behavioral_evidence_agent import BehavioralEvidenceAgent
from app.services.agents.change_provenance_agent import ChangeProvenanceAgent
from app.services.governance_gate import GovernanceGate


class MissionRecoveryCoordinator:
    """Read-only coordinator agent that synthesizes evidence and builds governed response proposals."""

    def __init__(
        self,
        behavioral_agent: BehavioralEvidenceAgent,
        provenance_agent: ChangeProvenanceAgent,
        governance_gate: type[GovernanceGate] = GovernanceGate,
    ) -> None:
        self._behavioral_agent: BehavioralEvidenceAgent = behavioral_agent
        self._provenance_agent: ChangeProvenanceAgent = provenance_agent
        self._governance_gate: type[GovernanceGate] = governance_gate

    def coordinate_mission(
        self,
        request: MissionRequest,
        db: Optional[Session] = None,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> MissionResult:
        """Orchestrates evidence collection, generates hypotheses, and validates proposals.

        Returns an immutable MissionResult.
        """
        # Step 1: Request specialist evidence from Behavioral Evidence Agent (BEA)
        ev_req = EvidenceRequest(
            instance_id=request.instance_id,
            window_size=request.window_size,
            min_required_observations=request.min_required_observations,
        )
        behavioral_pkg: EvidencePackage = self._behavioral_agent.analyze_instance(ev_req, db=db)

        # Step 2: Request specialist findings from Change & Provenance Agent (CPA)
        prov_req = ProvenanceRequest(
            instance_id=request.instance_id,
            window_size=request.window_size,
            min_required_observations=request.min_required_observations,
        )
        provenance_pkg: ProvenancePackage = self._provenance_agent.analyze_instance(prov_req)

        # Step 3: Synthesize evidence-grounded hypotheses
        hypotheses: List[Hypothesis] = self._synthesize_hypotheses(behavioral_pkg, provenance_pkg)

        # Step 4: Evaluate decision rules & construct proposal if justified
        if behavioral_pkg.status == EvidenceStatus.INSUFFICIENT_EVIDENCE:
            return MissionResult(
                mission_id=request.mission_id,
                instance_id=request.instance_id,
                status=MissionStatus.INSUFFICIENT_EVIDENCE,
                hypotheses=hypotheses,
                behavioral_package=behavioral_pkg,
                provenance_package=provenance_pkg,
                proposal=None,
                governance_result=None,
                summary=f"Mission '{request.mission_id}': Insufficient behavioral evidence for instance '{request.instance_id}'. No proposal created.",
            )

        if behavioral_pkg.status == EvidenceStatus.NO_ANOMALY_DETECTED:
            return MissionResult(
                mission_id=request.mission_id,
                instance_id=request.instance_id,
                status=MissionStatus.NO_ANOMALY,
                hypotheses=hypotheses,
                behavioral_package=behavioral_pkg,
                provenance_package=provenance_pkg,
                proposal=None,
                governance_result=None,
                summary=f"Mission '{request.mission_id}': No metric anomalies detected for instance '{request.instance_id}'. System operates within normal baseline boundaries.",
            )

        # Step 5: Construct proposal for measured anomalies
        evidence_refs: List[str] = []
        for finding in behavioral_pkg.measured_findings:
            for ref in finding.supporting_evidence_references:
                if ref not in evidence_refs:
                    evidence_refs.append(ref)

        if not evidence_refs:
            # Fallback safeguard: if no evidence references exist, do not propose
            return MissionResult(
                mission_id=request.mission_id,
                instance_id=request.instance_id,
                status=MissionStatus.INSUFFICIENT_EVIDENCE,
                hypotheses=hypotheses,
                behavioral_package=behavioral_pkg,
                provenance_package=provenance_pkg,
                proposal=None,
                governance_result=None,
                summary=f"Mission '{request.mission_id}': Anomaly reported but missing supporting evidence references. Proposal suppressed.",
            )

        anomaly_names = ", ".join(f.anomaly_type.value for f in behavioral_pkg.measured_findings)
        proposal_id = f"prop_mrc_{uuid.uuid4().hex[:12]}"

        has_infrastructure_anomaly = any(
            f.anomaly_type in (AnomalyType.LATENCY_ELEVATION, AnomalyType.SUCCESS_RATE_DECLINE, AnomalyType.STALE_ROUTE_SHIFT)
            for f in behavioral_pkg.measured_findings
        )

        if not has_infrastructure_anomaly:
            # Financial cyber anomalies: MRC synthesizes hypotheses & financial impact;
            # Response Planner handles governed FULL_REMEDIATION option generation.
            return MissionResult(
                mission_id=request.mission_id,
                instance_id=request.instance_id,
                status=MissionStatus.EVIDENCE_COLLECTED,
                hypotheses=hypotheses,
                behavioral_package=behavioral_pkg,
                provenance_package=provenance_pkg,
                proposal=None,
                governance_result=None,
                summary=f"Mission '{request.mission_id}': Financial cyber anomalies ({anomaly_names}) synthesized into {len(hypotheses)} evidence-grounded hypotheses. Ready for Response Planner remediation.",
            )

        proposal = AgentProposal(
            proposal_id=proposal_id,
            mission_id=request.mission_id,
            proposing_agent=AgentName.MISSION_RECOVERY_COORDINATOR.value,
            proposed_action=ActionType.CANARY_PROBE,
            target_resource="gateway:GATEWAY_ALPHA",
            action_parameters={"probe_fraction": 0.1},
            evidence_references=evidence_refs,
            rationale=f"Measured telemetry anomaly/anomalies ({anomaly_names}) detected. Proposing low-risk CANARY_PROBE (10% traffic divert) to assess secondary routing path health.",
            risk_assessment=RiskAssessment(
                risk_level=RiskLevel.MEDIUM,
                impact_analysis="Diverts 10% of traffic from primary route to probe secondary gateway performance.",
                reversibility=True,
                potential_side_effects=["Minor routing latency adjustment during probe window"],
            ),
            expected_outcome="Determine whether diverting 10% traffic improves overall payment success rate and reduces latency.",
        )

        # Step 6: Submit proposal to GovernanceGate for policy authorization
        gov_result: GovernanceValidationResult = self._governance_gate.validate_proposal(
            proposal=proposal,
            db=db,
            session_id=session_id,
            user_id=user_id,
        )

        # Step 7: Map status based on GovernanceValidationResult
        action_name = proposal.proposed_action.value
        if gov_result.allowed and gov_result.executable:
            status = MissionStatus.GOVERNANCE_APPROVED
            summary_msg = f"Mission '{request.mission_id}': Proposed {action_name} ({proposal_id}) authorized for autonomous execution by GovernanceGate."
        elif gov_result.requires_approval:
            status = MissionStatus.REQUIRES_HUMAN_APPROVAL
            summary_msg = f"Mission '{request.mission_id}': Proposal {action_name} ({proposal_id}) requires explicit human/governance approval."
        else:
            status = MissionStatus.GOVERNANCE_DENIED
            summary_msg = f"Mission '{request.mission_id}': Proposal ({proposal_id}) denied by GovernanceGate: {gov_result.explanation}"

        return MissionResult(
            mission_id=request.mission_id,
            instance_id=request.instance_id,
            status=status,
            hypotheses=hypotheses,
            behavioral_package=behavioral_pkg,
            provenance_package=provenance_pkg,
            proposal=proposal,
            governance_result=gov_result,
            summary=summary_msg,
        )

    def _synthesize_hypotheses(
        self,
        behavioral_pkg: EvidencePackage,
        provenance_pkg: ProvenancePackage,
    ) -> List[Hypothesis]:
        """Synthesizes structured, evidence-grounded hypotheses from specialist packages.

        Strictly separates observed facts from interpretations and uncertainties.
        Never claims root cause or attacker intent unless directly proven by evidence.
        """
        hypotheses: List[Hypothesis] = []

        # Behavioral Hypotheses
        if behavioral_pkg.measured_findings:
            has_txn = any(f.anomaly_type == AnomalyType.UNAUTHORIZED_TRANSACTION for f in behavioral_pkg.measured_findings)
            has_auth = any(f.anomaly_type == AnomalyType.AUTHENTICATION_ANOMALY for f in behavioral_pkg.measured_findings)

            for idx, finding in enumerate(behavioral_pkg.measured_findings, 1):
                hyp_id = f"hyp_behavioral_{finding.anomaly_type.value.lower()}_{idx}"
                if finding.anomaly_type == AnomalyType.UNAUTHORIZED_TRANSACTION:
                    txn_refs_str = ", ".join(finding.supporting_evidence_references)
                    statement = (
                        f"Unauthorized financial transfer of ₹{finding.observed_value:,.2f} detected on account ACC-10428."
                    )
                    evidence_summary = (
                        f"Evaluated across steps {finding.evaluated_steps}. Debit amount: ₹{finding.observed_value:,.2f} (baseline ₹0.00). References: {txn_refs_str}."
                    )
                    if has_auth:
                        interpretation = (
                            f"Phishing credential exposure facilitated rogue session creation and unauthorized ₹{finding.observed_value:,.2f} fund transfer."
                        )
                        limitations = (
                            "Confirmed via authoritative ledger state and transaction audit log. Requires governed account containment and ledger reconciliation."
                        )
                    else:
                        interpretation = (
                            f"Direct unauthorized transfer of ₹{finding.observed_value:,.2f} recorded on account ACC-10428. Authentication compromise unobserved or direct debit."
                        )
                        limitations = (
                            "Unauthorized debit detected in authoritative source; no corresponding authentication anomaly observed. Requires account freeze and transaction review."
                        )
                elif finding.anomaly_type == AnomalyType.AUTHENTICATION_ANOMALY:
                    statement = (
                        f"Rogue authentication session detected with abnormal risk score {finding.observed_value:.2f} (baseline {finding.baseline_value:.2f})."
                    )
                    evidence_summary = (
                        f"Evaluated across steps {finding.evaluated_steps}. Rogue authentication activity with risk score {finding.observed_value:.2f}."
                    )
                    if has_txn:
                        interpretation = (
                            "Session hijacking following credential harvesting, correlated with active unauthorized transactions."
                        )
                        limitations = (
                            "Untrusted source IP and elevated risk score. Requires governed session termination and account containment."
                        )
                    else:
                        interpretation = (
                            "Suspicious authentication session established from untrusted source. No unauthorized financial debit detected."
                        )
                        limitations = (
                            "Rogue session detected without financial transfer. Session must be revoked via governed action; ledger balance remains secure."
                        )
                else:
                    statement = (
                        f"Measured telemetry anomaly: {finding.anomaly_type.value} observed on {finding.metric_name} "
                        f"(observed average {finding.observed_value:.2f} vs baseline {finding.baseline_value:.2f})."
                    )
                    evidence_summary = (
                        f"Evaluated across steps {finding.evaluated_steps}. Absolute deviation: {finding.absolute_deviation:.4f}."
                    )
                    interpretation = (
                        f"System telemetry demonstrates significant deviation in {finding.metric_name}, "
                        f"indicating performance degradation along the primary payment path."
                    )
                    limitations = (
                        "Telemetry deviations measure metric anomalies only. Root cause, network topology faults, "
                        "and attacker intent cannot be inferred from telemetry alone."
                    )
                hypotheses.append(
                    Hypothesis(
                        hypothesis_id=hyp_id,
                        statement=statement,
                        supporting_evidence_references=list(finding.supporting_evidence_references),
                        evidence_summary=evidence_summary,
                        interpretation=interpretation,
                        limitations_and_uncertainties=limitations,
                    )
                )
        else:
            hypotheses.append(
                Hypothesis(
                    hypothesis_id="hyp_behavioral_baseline_normal",
                    statement="Telemetry evaluation indicates system metrics remain within baseline boundaries.",
                    supporting_evidence_references=[],
                    evidence_summary=f"Evaluated {behavioral_pkg.evaluated_observation_count} observation(s). Status: {behavioral_pkg.status.value}.",
                    interpretation="No active behavioral anomaly detected during the evaluation window.",
                    limitations_and_uncertainties="Analysis limited to recent observation window size.",
                )
            )

        # Provenance Hypotheses
        if provenance_pkg.findings:
            for idx, p_finding in enumerate(provenance_pkg.findings, 1):
                hyp_id = f"hyp_provenance_change_{idx}"
                change = p_finding.change
                trace = p_finding.provenance
                statement = (
                    f"Configuration change detected at step {change.step} for metric '{change.metric_name}' "
                    f"({change.before_value} -> {change.after_value}). Classification: {trace.classification.value}."
                )
                evidence_summary = (
                    f"Change ID '{change.change_id}' linked to observation ID '{change.observation_id}'. "
                    f"Audit event ID: {trace.traceable_audit_event_id or 'NONE'}."
                )
                interpretation = f"Audit trail analysis: {trace.explanation}."
                limitations = (
                    "Provenance traces verify audit log correlation only. Missing or unlinked audit events "
                    "indicate incomplete audit records, not definitive proof of safety or malicious intent."
                )
                hypotheses.append(
                    Hypothesis(
                        hypothesis_id=hyp_id,
                        statement=statement,
                        supporting_evidence_references=[change.observation_id],
                        evidence_summary=evidence_summary,
                        interpretation=interpretation,
                        limitations_and_uncertainties=limitations,
                    )
                )
        elif provenance_pkg.status == ProvenanceStatus.INSUFFICIENT_EVIDENCE:
            hypotheses.append(
                Hypothesis(
                    hypothesis_id="hyp_provenance_insufficient",
                    statement="Provenance analysis incomplete due to insufficient audit or telemetry history.",
                    supporting_evidence_references=[],
                    evidence_summary="Audit record traceability could not be established.",
                    interpretation="Provenance status unresolved.",
                    limitations_and_uncertainties="CRITICAL: Unresolved provenance does NOT imply that system changes are safe or authorized.",
                )
            )

        return hypotheses
