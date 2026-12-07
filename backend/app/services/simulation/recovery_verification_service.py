"""
AURA Independent Recovery Verification Engine

Evaluates post-action/recovery telemetry against strict baseline criteria
to issue independent verification judgments:
- RECOVERED
- NOT_RECOVERED
- VERIFICATION_INCONCLUSIVE
- ESCALATION_REQUIRED
"""
from datetime import datetime, timezone
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session

from app.models.incident import IncidentRecord, ActionExecutionRecord, RecoveryVerificationRecord
from app.services.audit_service import AuditService
from app.services.session_service import SessionService
from app.services.simulation.telemetry_history import get_telemetry_history_provider


class RecoveryVerificationService:
    """Independent verifier evaluating post-recovery telemetry metrics."""

    @classmethod
    def evaluate_and_verify(
        cls,
        db: Session,
        instance_id: str,
        action_execution_id: Optional[str] = None,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
    ) -> RecoveryVerificationRecord:
        """Executes independent evaluation of latest telemetry against recovery criteria."""
        provider = get_telemetry_history_provider()

        incident = db.query(IncidentRecord).filter(
            (IncidentRecord.id == instance_id) |
            (IncidentRecord.incident_number == instance_id) |
            (IncidentRecord.instance_id == instance_id) |
            (IncidentRecord.simulator_instance_id == instance_id)
        ).first()

        eff_inst_id = (incident.simulator_instance_id or incident.instance_id) if incident else instance_id

        try:
            baseline_obs = provider.get_initial_baseline(eff_inst_id)
            baseline_telemetry = baseline_obs.model_dump()
        except Exception:
            baseline_telemetry = None

        try:
            history = provider.get_full_history(eff_inst_id)
            latest_obs = history[-1] if history else None
            post_telemetry = latest_obs.model_dump() if latest_obs else None
        except Exception:
            latest_obs = None
            post_telemetry = None

        # Determine pre-recovery telemetry from action execution if available
        pre_telemetry = None
        action_executed_pass = True
        if action_execution_id:
            exec_rec = db.query(ActionExecutionRecord).filter(ActionExecutionRecord.id == action_execution_id).first()
            if exec_rec:
                pre_telemetry = exec_rec.pre_action_telemetry
                if exec_rec.status != "EXECUTED":
                    action_executed_pass = False
            else:
                action_executed_pass = False

        if not latest_obs:
            outcome = "VERIFICATION_INCONCLUSIVE"
            criteria = {
                "success_rate_pass": False,
                "latency_pass": False,
                "stale_fraction_pass": False,
                "reason": "No telemetry observations recorded for instance.",
            }
        else:
            sr = latest_obs.success_rate
            lat = latest_obs.latency_ms
            stale = latest_obs.stale_fraction

            base_lat = baseline_obs.latency_ms if baseline_obs else 50.0
            max_allowed_lat = max(100.0, base_lat * 1.25)

            sr_pass = sr >= 0.95
            lat_pass = lat <= max_allowed_lat
            stale_pass = stale == 0.0

            criteria = {
                "measured_success_rate": sr,
                "required_success_rate": 0.95,
                "success_rate_pass": sr_pass,
                "measured_latency_ms": lat,
                "max_allowed_latency_ms": max_allowed_lat,
                "latency_pass": lat_pass,
                "measured_stale_fraction": stale,
                "stale_fraction_pass": stale_pass,
            }

            from app.services.simulation.banking_sandbox import get_controlled_ledger
            ledger = get_controlled_ledger()
            balance_pass = True
            if incident and incident.affected_account_id:
                acc = ledger.get_account(incident.affected_account_id, instance_id=eff_inst_id)
                txns = ledger.get_transactions(instance_id=eff_inst_id)
                recs = ledger.get_recovery_records(instance_id=eff_inst_id)
                if acc:
                    # Balance is only restored if current balance is at or above initial balance AND
                    # if unauthorized debits were present, recovery reconciliation records must exist
                    has_debits = any(t.transaction_type == "UNAUTHORIZED_DEBIT" for t in txns)
                    has_recs = len(recs) > 0
                    if has_debits and not has_recs:
                        balance_pass = False
                    else:
                        balance_pass = acc.current_balance >= acc.initial_balance

                    criteria["account_id"] = incident.affected_account_id
                    criteria["initial_balance"] = acc.initial_balance
                    criteria["current_balance"] = acc.current_balance
                    criteria["balance_restored_pass"] = balance_pass
                    criteria["confirmed_loss"] = incident.confirmed_loss or (50000.0 if txns else 0.0)
                    criteria["recovered_amount"] = incident.recovered_amount or (50000.0 if recs else 0.0)
                    criteria["prevented_loss"] = incident.prevented_loss or 0.0
                else:
                    balance_pass = False
                    criteria["account_id"] = incident.affected_account_id
                    criteria["balance_restored_pass"] = False
                    criteria["error"] = "Target banking ledger account not found."

            if action_execution_id:
                exec_rec = db.query(ActionExecutionRecord).filter(ActionExecutionRecord.id == action_execution_id).first()
                if exec_rec:
                    criteria["action_type"] = exec_rec.action_type
                    criteria["execution_id"] = exec_rec.id
                    criteria["action_executed_pass"] = action_executed_pass
                    if not action_executed_pass:
                        criteria["error"] = f"Action proposal {exec_rec.id} is in status '{exec_rec.status}', not 'EXECUTED'."
                else:
                    criteria["action_executed_pass"] = False
                    criteria["error"] = f"Action execution '{action_execution_id}' not found."

            if sr < 0.50 or lat > (max_allowed_lat * 2.0):
                outcome = "ESCALATION_REQUIRED"
            elif sr_pass and lat_pass and stale_pass and balance_pass and action_executed_pass:
                outcome = "RECOVERED"
            else:
                outcome = "NOT_RECOVERED"

        record = RecoveryVerificationRecord(
            incident_id=incident.id if incident else None,
            instance_id=eff_inst_id,
            action_execution_id=action_execution_id,
            verification_outcome=outcome,
            evaluated_criteria=criteria,
            pre_recovery_telemetry=pre_telemetry,
            post_recovery_telemetry=post_telemetry,
        )

        db.add(record)
        db.commit()
        db.refresh(record)

        # Update IncidentRecord state based on outcome
        if incident:
            if outcome == "RECOVERED":
                incident.lifecycle_state = "RESOLVED"
            elif outcome in ("NOT_RECOVERED", "ESCALATION_REQUIRED"):
                incident.lifecycle_state = "ESCALATED"
            incident.updated_at = datetime.now(timezone.utc)
            db.commit()

        # Audit log verification outcome
        if not session_id:
            s = SessionService.create_session(db, user_id=user_id)
            eff_sess = s.id
        else:
            eff_sess = session_id

        AuditService.log_event(
            db=db,
            event_type="RECOVERY_VERIFICATION_COMPLETED",
            session_id=eff_sess,
            user_id=user_id,
            resource_type="RECOVERY_VERIFICATION",
            resource_id=record.id,
            action_status="SUCCESS",
            details_json={
                "verification_id": record.id,
                "instance_id": instance_id,
                "verification_outcome": outcome,
                "criteria": criteria,
            },
        )

        return record
