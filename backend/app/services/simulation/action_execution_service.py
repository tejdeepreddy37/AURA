"""
AURA Controlled Action Execution Service

Enforces state transitions (PROPOSED -> AWAITING_APPROVAL -> APPROVED -> EXECUTED),
evaluates proposal authorization via GovernanceGate, enforces single-use token nonces,
prevents duplicate execution, captures pre/post action telemetry, and logs audit events.
"""
import uuid
from datetime import datetime, timezone
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session

from app.models.incident import IncidentRecord, ActionExecutionRecord, IncidentEvidenceRecord
from app.schemas.agent import AgentProposal, RiskAssessment, RiskLevel, ActionType, ReasonCode, AgentName
from app.schemas.incident import ProposeActionRequest
from app.services.governance_gate import GovernanceGate
from app.services.audit_service import AuditService
from app.services.session_service import SessionService
from app.services.simulation.telemetry_history import (
    get_telemetry_history_provider,
    TelemetryObservation,
)
from app.schemas.attacker import ScenarioStepResult, ScenarioLifecycle
from app.services.simulation.banking_sandbox import get_controlled_ledger


class ActionExecutionError(Exception):
    """Base exception for action execution errors."""
    pass


class TokenAlreadyUsedError(ActionExecutionError):
    """Raised when a single-use token is presented more than once."""
    pass


class InvalidTokenError(ActionExecutionError):
    """Raised when an invalid execution token is supplied."""
    pass


class AlreadyExecutedError(ActionExecutionError):
    """Raised when attempting to execute an action that has already completed."""
    pass


class ActionNotApprovedError(ActionExecutionError):
    """Raised when attempting to execute an action without explicit human approval when required."""
    pass


class ActionExecutionService:
    """Service for managing governed execution workflows against simulated banking instances."""

    @classmethod
    def propose_action(
        cls,
        db: Session,
        req: ProposeActionRequest,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
    ) -> ActionExecutionRecord:
        """Evaluates proposal with GovernanceGate, assigns a single-use execution token, and persists record."""
        # Convert request to AgentProposal domain model
        try:
            action_type_enum = ActionType(req.proposed_action)
        except ValueError:
            raise ActionExecutionError(f"Invalid proposed action type '{req.proposed_action}'")

        # Map agent name strings to canonical AgentName values if short names provided
        agent_name = req.proposing_agent
        if agent_name == "MISSION_RECOVERY_COORDINATOR":
            agent_name = AgentName.MISSION_RECOVERY_COORDINATOR.value
        elif agent_name == "RESPONSE_PLANNER":
            agent_name = AgentName.RESPONSE_PLANNER.value
        elif agent_name == "BEHAVIORAL_EVIDENCE_AGENT":
            agent_name = AgentName.BEHAVIORAL_EVIDENCE_AGENT.value
        elif agent_name == "CHANGE_PROVENANCE_AGENT":
            agent_name = AgentName.CHANGE_PROVENANCE_AGENT.value

        proposal = AgentProposal(
            proposal_id=req.proposal_id,
            mission_id=f"mission_{req.instance_id}",
            proposing_agent=agent_name,
            proposed_action=action_type_enum,
            target_resource=req.target_resource,
            evidence_references=req.evidence_references,
            rationale=f"Automated proposal for {req.proposed_action} on {req.target_resource}",
            expected_outcome="Restoration of normal telemetry baseline metrics",
            risk_assessment=RiskAssessment(
                risk_level=RiskLevel(req.risk_level),
                impact_analysis="Potential disruption to active routing during probe/remediation execution.",
                reversibility=req.reversibility,
                estimated_recovery_time_seconds=60,
                potential_financial_impact="SIMULATED",
            )
        )

        gov_res = GovernanceGate.validate_proposal(proposal, db=db, session_id=session_id, user_id=user_id)

        # Determine initial execution status
        if not gov_res.allowed:
            status = "REJECTED"
        elif gov_res.requires_approval or action_type_enum == ActionType.FULL_REMEDIATION:
            status = "AWAITING_APPROVAL"
        elif gov_res.executable:
            status = "APPROVED"  # Autonomous CANARY_PROBE pre-authorized
        else:
            status = "PROPOSED"

        token = f"tok_{uuid.uuid4().hex[:16]}"

        inst_id = req.instance_id or req.incident_id or f"inst_{uuid.uuid4().hex[:8]}"
        incident = db.query(IncidentRecord).filter(
            (IncidentRecord.id == inst_id) | 
            (IncidentRecord.instance_id == inst_id) | 
            (IncidentRecord.simulator_instance_id == inst_id)
        ).first()

        if not incident:
            count = db.query(IncidentRecord).count()
            inc_num = f"INC-2026-{(count + 1):04d}"
            incident = IncidentRecord(
                incident_number=inc_num,
                title=f"Incident {inst_id}",
                affected_service="GATEWAY_ALPHA",
                severity="HIGH",
                source="SIMULATOR" if str(inst_id).startswith("sim_") else "OPERATOR",
                is_simulated=str(inst_id).startswith("sim_"),
                simulator_instance_id=inst_id if str(inst_id).startswith("sim_") else None,
                instance_id=inst_id,
                scenario_id="UNKNOWN",
                lifecycle_state="INVESTIGATING",
                created_by_user_id=user_id,
            )
            db.add(incident)
            db.commit()
            db.refresh(incident)
        else:
            incident.lifecycle_state = "INVESTIGATING"
            db.commit()

        record = ActionExecutionRecord(
            incident_id=incident.id,
            instance_id=inst_id,
            proposal_id=req.proposal_id,
            action_type=req.proposed_action,
            status=status,
            single_use_token=token,
            token_used=False,
            requested_by_user_id=user_id,
            governance_reason_code=gov_res.reason_code.value,
            explanation=gov_res.explanation,
        )

        db.add(record)
        db.commit()
        db.refresh(record)

        return record

    @classmethod
    def approve_action(
        cls,
        db: Session,
        execution_id: str,
        user_id: str,
        session_id: Optional[str] = None,
    ) -> ActionExecutionRecord:
        """Allows a human operator to approve a pending action execution proposal."""
        record = db.query(ActionExecutionRecord).filter(ActionExecutionRecord.id == execution_id).first()
        if not record:
            raise ActionExecutionError(f"Action execution record '{execution_id}' not found.")

        if record.status in ("EXECUTED", "FAILED"):
            raise ActionExecutionError(f"Cannot approve action in terminal state '{record.status}'.")

        record.status = "APPROVED"
        record.approved_by_user_id = user_id
        record.updated_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(record)

        # Audit log
        if not session_id:
            s = SessionService.create_session(db, user_id=user_id)
            eff_sess = s.id
        else:
            eff_sess = session_id

        AuditService.log_event(
            db=db,
            event_type="HUMAN_APPROVAL_GRANTED",
            session_id=eff_sess,
            user_id=user_id,
            resource_type="ACTION_EXECUTION",
            resource_id=record.id,
            action_status="SUCCESS",
            details_json={
                "execution_id": record.id,
                "proposal_id": record.proposal_id,
                "action_type": record.action_type,
                "approved_by_user_id": user_id,
            },
        )

        return record

    @classmethod
    def execute_action(
        cls,
        db: Session,
        execution_id: str,
        single_use_token: str,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
    ) -> ActionExecutionRecord:
        """Executes an approved action, enforcing single-use tokens, capturing telemetry, and updating simulator state."""
        record = db.query(ActionExecutionRecord).filter(ActionExecutionRecord.id == execution_id).first()
        if not record:
            raise ActionExecutionError(f"Action execution record '{execution_id}' not found.")

        # Single-use token enforcement
        if record.single_use_token != single_use_token:
            raise InvalidTokenError("Invalid execution token supplied for this action.")

        if record.token_used:
            raise TokenAlreadyUsedError("Execution token has already been consumed and cannot be reused.")

        if record.status == "EXECUTED":
            raise AlreadyExecutedError("Action has already been executed.")

        if record.status not in ("APPROVED", "PROPOSED"):
            raise ActionNotApprovedError(
                f"Action '{record.id}' is in status '{record.status}' and requires approval before execution."
            )

        # Capture pre-action telemetry observation
        provider = get_telemetry_history_provider()
        try:
            history = provider.get_full_history(record.instance_id)
            latest_obs = history[-1] if history else None
            pre_telemetry = latest_obs.model_dump() if latest_obs else None
        except Exception:
            pre_telemetry = None

        record.pre_action_telemetry = pre_telemetry
        step_num = (latest_obs.step + 1) if latest_obs else 1
        total_steps = latest_obs.total_steps if latest_obs else 5
        scenario_id = latest_obs.scenario_id if latest_obs else "LATENCY_SPIKE_ALPHA"
        scenario_version = latest_obs.scenario_version if latest_obs else "1.0.0"
        target_gw = latest_obs.target_gateway_id if latest_obs else "gw_alpha_primary"
        fp = latest_obs.initial_state_fingerprint if latest_obs else "baseline_fp"

        # Apply simulation action consequences
        if record.action_type == "CANARY_PROBE":
            # CANARY_PROBE isolates probe traffic, revealing metric improvement without full remediation
            post_obs_result = ScenarioStepResult(
                scenario_id=scenario_id,
                scenario_version=scenario_version,
                instance_id=record.instance_id,
                step=step_num,
                total_steps=total_steps,
                lifecycle_state=ScenarioLifecycle.RUNNING,
                target_gateway_id=target_gw,
                success_rate=min(1.0, (latest_obs.success_rate + 0.15) if latest_obs else 0.90),
                latency_ms=max(45.0, (latest_obs.latency_ms * 0.5) if latest_obs else 80.0),
                stale_fraction=0.0,
                healthy_fraction=1.0,
                initial_state_fingerprint=fp,
            )
        elif record.action_type == "FULL_REMEDIATION":
            # FULL_REMEDIATION restores healthy baseline metrics across all gateways
            post_obs_result = ScenarioStepResult(
                scenario_id=scenario_id,
                scenario_version=scenario_version,
                instance_id=record.instance_id,
                step=step_num,
                total_steps=total_steps,
                lifecycle_state=ScenarioLifecycle.COMPLETED,
                target_gateway_id=target_gw,
                success_rate=0.998,
                latency_ms=45.0,
                stale_fraction=0.0,
                healthy_fraction=1.0,
                initial_state_fingerprint=fp,
            )
        else:
            raise ActionExecutionError(f"Unsupported action type '{record.action_type}' for execution.")

        post_obs = provider.record_step(post_obs_result)
        record.post_action_telemetry = post_obs.model_dump() if post_obs else post_obs_result.model_dump()

        # Mark execution record as executed and invalidate token
        record.status = "EXECUTED"
        record.token_used = True
        record.executed_at = datetime.now(timezone.utc)
        record.executed_by_user_id = user_id
        record.updated_at = datetime.now(timezone.utc)

        db.commit()

        # Update IncidentRecord lifecycle
        incident = None
        if record.incident_id:
            incident = db.query(IncidentRecord).filter(IncidentRecord.id == record.incident_id).first()
        if not incident and record.instance_id:
            incident = db.query(IncidentRecord).filter(
                (IncidentRecord.instance_id == record.instance_id) |
                (IncidentRecord.simulator_instance_id == record.instance_id) |
                (IncidentRecord.id == record.instance_id)
            ).first()
        if incident:
            if record.action_type == "CANARY_PROBE":
                incident.lifecycle_state = "PROBED"
            elif record.action_type == "FULL_REMEDIATION":
                incident.lifecycle_state = "RECOVERING"
                if incident.affected_account_id:
                    ledger = get_controlled_ledger()
                    retry_txn_id = "TXN-92882"
                    recovery_id = "REC-92881"
                    try:
                        ledger.record_blocked_retry(
                            incident.affected_account_id,
                            25000.0,
                            transaction_id=retry_txn_id,
                            instance_id=record.instance_id,
                        )
                        db.add(IncidentEvidenceRecord(
                            incident_id=incident.id,
                            simulator_instance_id=record.instance_id,
                            evidence_type="AUDIT_LOG_TRACE",
                            step=5,
                            target_gateway_id="BANKING_LEDGER",
                            audit_payload_json={
                                "event": "ATTACKER_RETRY_BLOCKED",
                                "transaction_id": retry_txn_id,
                                "account_id": incident.affected_account_id,
                                "amount": 25000.0,
                                "status": "BLOCKED",
                                "reason": "Account contained under active incident response",
                                "instance_id": record.instance_id,
                            },
                            notes=f"Post-containment attacker retry of ₹25,000 ({retry_txn_id}) blocked by containment policy.",
                        ))
                    except Exception:
                        pass
                    try:
                        rec_entry = ledger.execute_controlled_recovery(
                            incident_id=incident.id,
                            account_id=incident.affected_account_id,
                            amount=incident.confirmed_loss or 50000.0,
                            recovery_id=recovery_id,
                            instance_id=record.instance_id,
                        )
                        db.add(IncidentEvidenceRecord(
                            incident_id=incident.id,
                            simulator_instance_id=record.instance_id,
                            evidence_type="AUDIT_LOG_TRACE",
                            step=6,
                            target_gateway_id="BANKING_LEDGER",
                            audit_payload_json={
                                "event": "LEDGER_RECOVERY_RECONCILED",
                                "recovery_id": recovery_id,
                                "account_id": incident.affected_account_id,
                                "amount": incident.confirmed_loss or 50000.0,
                                "status": "RECONCILED",
                                "reconciled_balance": rec_entry.get("reconciled_balance", 125000.0),
                                "instance_id": record.instance_id,
                            },
                            notes=f"Controlled ledger reconciliation {recovery_id}: restored ₹50,000 to {incident.affected_account_id}.",
                        ))
                    except Exception:
                        pass
                    incident.recovered_amount = incident.confirmed_loss or 50000.0
                    incident.prevented_loss = 25000.0
            incident.updated_at = datetime.now(timezone.utc)
            db.commit()

        # Audit log execution
        if not session_id:
            s = SessionService.create_session(db, user_id=user_id)
            eff_sess = s.id
        else:
            eff_sess = session_id

        AuditService.log_event(
            db=db,
            event_type="ACTION_EXECUTED",
            session_id=eff_sess,
            user_id=user_id,
            resource_type="ACTION_EXECUTION",
            resource_id=record.id,
            action_status="SUCCESS",
            details_json={
                "execution_id": record.id,
                "proposal_id": record.proposal_id,
                "action_type": record.action_type,
                "single_use_token_consumed": single_use_token,
                "executed_by_user_id": user_id,
            },
        )

        return record
