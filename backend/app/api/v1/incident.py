"""
AURA Incident Command Center API Router

Exposes endpoints for operational incident creation, filtering, evidence attachment,
honest multi-agent detail querying, scenario launching, action proposal/approval/execution,
independent recovery verification, and lifecycle tracking.
"""
import uuid
from typing import List, Optional
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.auth_deps import get_current_user
from app.models.auth import User
from app.models.incident import (
    IncidentRecord,
    IncidentEvidenceRecord,
    ActionExecutionRecord,
    RecoveryVerificationRecord,
)
from app.schemas.incident import (
    LaunchIncidentRequest,
    CreateIncidentRequest,
    AttachEvidenceRequest,
    ProposeActionRequest,
    ApproveActionRequest,
    ExecuteActionRequest,
    ExecuteRecoveryRequest,
    ActionExecutionSchema,
    RecoveryVerificationSchema,
    IncidentLifecycleResponse,
    IncidentRecordSchema,
    IncidentEvidenceSchema,
    AgentStatusSummary,
    IncidentDetailResponse,
)
from app.schemas.attacker import (
    ScenarioID,
    LatencySpikeAlphaConfig,
    ErrorBurstBetaConfig,
    GatewayDegradationCascadeConfig,
    TrafficHijackStaleConfig,
    PhishingUnauthorizedTransferConfig,
    FakeOtpAccountCompromiseConfig,
    AccountTakeoverRapidTransfersConfig,
)
from app.services.simulation.banking_sandbox import get_controlled_ledger
from app.schemas.evidence import EvidenceRequest
from app.schemas.provenance import ProvenanceRequest
from app.schemas.mission import MissionRequest
from app.schemas.planner import PlannerRequest
from app.services.simulation.attacker_simulator import (
    AttackerSimulator,
    log_attacker_scenario_audit_event,
)
from app.services.audit_service import AuditService
from app.services.session_service import SessionService
from app.services.simulation.telemetry_history import get_telemetry_history_provider
from app.services.audit_history_reader import DatabaseAuditHistoryReader
from app.services.agents.behavioral_evidence_agent import BehavioralEvidenceAgent
from app.services.agents.change_provenance_agent import ChangeProvenanceAgent
from app.services.agents.mission_recovery_coordinator import MissionRecoveryCoordinator
from app.services.agents.response_planner import ResponsePlanner
from app.services.governance_gate import GovernanceGate
from app.services.simulation.action_execution_service import (
    ActionExecutionService,
    TokenAlreadyUsedError,
    InvalidTokenError,
    AlreadyExecutedError,
    ActionNotApprovedError,
    ActionExecutionError,
)
from app.services.simulation.recovery_verification_service import RecoveryVerificationService

router = APIRouter()


def _generate_incident_number(db: Session) -> str:
    count = db.query(IncidentRecord).count()
    return f"INC-2026-{(count + 1):04d}"


def _find_incident(db: Session, identifier: str) -> Optional[IncidentRecord]:
    """Look up an incident by UUID id, incident_number, or simulator_instance_id."""
    return db.query(IncidentRecord).filter(
        (IncidentRecord.id == identifier) |
        (IncidentRecord.incident_number == identifier) |
        (IncidentRecord.simulator_instance_id == identifier) |
        (IncidentRecord.instance_id == identifier)
    ).first()


@router.post("/create", response_model=IncidentDetailResponse)
def create_incident(
    payload: CreateIncidentRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Creates a new operational or simulated incident in AURA Command Center."""
    inc_number = _generate_incident_number(db)
    time_det = payload.time_detected or datetime.now(timezone.utc)

    incident = IncidentRecord(
        incident_number=inc_number,
        title=payload.title,
        description=payload.description,
        affected_service=payload.affected_service,
        severity=payload.severity,
        source=payload.source,
        is_simulated=payload.is_simulated,
        simulator_instance_id=payload.simulator_instance_id,
        instance_id=payload.simulator_instance_id,
        lifecycle_state="OPEN",
        time_detected=time_det,
        created_by_user_id=current_user.id,
    )
    db.add(incident)
    db.commit()
    db.refresh(incident)

    return get_incident_detail(incident_id=incident.id, db=db, current_user=current_user)


@router.get("/list", response_model=List[IncidentRecordSchema])
def list_incidents(
    include_simulated: bool = Query(default=False, description="Whether to include simulated sandbox incidents"),
    severity: Optional[str] = Query(default=None),
    lifecycle_state: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Lists incidents with environment data segregation (excludes simulated by default)."""
    query = db.query(IncidentRecord)
    if not include_simulated:
        query = query.filter(IncidentRecord.is_simulated == False)
    if severity:
        query = query.filter(IncidentRecord.severity == severity)
    if lifecycle_state:
        query = query.filter(IncidentRecord.lifecycle_state == lifecycle_state)

    records = query.order_by(IncidentRecord.created_at.desc()).limit(limit).all()
    return [IncidentRecordSchema.model_validate(r) for r in records]


@router.post("/{incident_id}/evidence", response_model=IncidentDetailResponse)
def attach_evidence(
    incident_id: str,
    payload: AttachEvidenceRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Attaches telemetry or audit evidence to an existing incident."""
    incident = _find_incident(db, incident_id)
    if not incident:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Incident '{incident_id}' not found.",
        )

    evidence_item = IncidentEvidenceRecord(
        incident_id=incident.id,
        simulator_instance_id=incident.simulator_instance_id,
        evidence_type=payload.evidence_type,
        step=payload.step,
        target_gateway_id=payload.target_gateway_id or incident.affected_service,
        metrics_json=payload.metrics_json,
        audit_payload_json=payload.audit_payload_json,
        notes=payload.notes,
    )
    db.add(evidence_item)

    if incident.lifecycle_state == "OPEN":
        incident.lifecycle_state = "INVESTIGATING"

    db.commit()
    db.refresh(incident)

    return get_incident_detail(incident_id=incident.id, db=db, current_user=current_user)


@router.get("/{incident_id}/detail", response_model=IncidentDetailResponse)
def get_incident_detail(
    incident_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns consolidated Incident Detail with honest multi-agent status and evidence evaluation."""
    incident = _find_incident(db, incident_id)
    if not incident:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Incident '{incident_id}' not found.",
        )

    evidence_items = db.query(IncidentEvidenceRecord).filter(
        IncidentEvidenceRecord.incident_id == incident.id
    ).order_by(IncidentEvidenceRecord.created_at.asc()).all()

    sim_id = incident.simulator_instance_id or incident.instance_id
    provider = get_telemetry_history_provider()
    
    # Check simulator telemetry history if linked
    sim_history = []
    if sim_id:
        try:
            sim_history = provider.get_full_history(sim_id)
        except Exception:
            sim_history = []

    has_telemetry_evidence = bool(sim_history) or any(
        e.evidence_type == "TELEMETRY_OBSERVATION" and e.metrics_json for e in evidence_items
    )
    has_audit_evidence = any(
        e.evidence_type == "AUDIT_LOG_TRACE" and e.audit_payload_json for e in evidence_items
    )

    # Honest Agent Statuses
    bea_status = "COMPLETE" if has_telemetry_evidence else ("WAITING_FOR_EVIDENCE" if incident.lifecycle_state in ("OPEN", "INVESTIGATING") else "NOT_RUN")
    cpa_status = "COMPLETE" if has_audit_evidence else "NOT_RUN"
    mrc_status = "COMPLETE" if (has_telemetry_evidence or has_audit_evidence) else "WAITING_FOR_EVIDENCE"
    planner_status = "COMPLETE" if mrc_status == "COMPLETE" else "WAITING_FOR_EVIDENCE"

    # Evaluate agents ONLY if required evidence is present (no manufactured findings!)
    bea_pkg = None
    cpa_pkg = None
    mrc_res = None
    planner_res = None
    latest_telemetry = None

    if sim_history:
        latest_telemetry = sim_history[-1].model_dump()
    elif evidence_items:
        t_items = [e for e in evidence_items if e.metrics_json]
        if t_items:
            latest_telemetry = t_items[-1].metrics_json

    if has_telemetry_evidence and sim_id:
        try:
            bea = BehavioralEvidenceAgent(provider)
            bea_pkg = bea.analyze_instance(EvidenceRequest(instance_id=sim_id), db=db).model_dump()
        except Exception:
            bea_status = "FAILED"

    if has_audit_evidence and sim_id:
        try:
            audit_reader = DatabaseAuditHistoryReader(db)
            cpa = ChangeProvenanceAgent(provider, audit_reader=audit_reader)
            cpa_pkg = cpa.analyze_instance(ProvenanceRequest(instance_id=sim_id)).model_dump()
        except Exception:
            cpa_status = "FAILED"

    if (bea_pkg or cpa_pkg) and sim_id:
        try:
            audit_reader = DatabaseAuditHistoryReader(db)
            bea = BehavioralEvidenceAgent(provider)
            cpa = ChangeProvenanceAgent(provider, audit_reader=audit_reader)
            mrc = MissionRecoveryCoordinator(bea, cpa, governance_gate=GovernanceGate)
            mrc_res = mrc.coordinate_mission(MissionRequest(mission_id=f"m_{sim_id}", instance_id=sim_id), db=db, user_id=current_user.id).model_dump()

            planner = ResponsePlanner(bea=bea, cpa=cpa, mrc=mrc, governance_gate=GovernanceGate())
            planner_res = planner.generate_plan(PlannerRequest(plan_id=f"p_{sim_id}", instance_id=sim_id), db=db, current_user_id=current_user.id).model_dump()
        except Exception:
            mrc_status = "FAILED"
            planner_status = "FAILED"

    if sim_id:
        executions = db.query(ActionExecutionRecord).filter(
            (ActionExecutionRecord.incident_id == incident.id) |
            (ActionExecutionRecord.instance_id == sim_id)
        ).order_by(ActionExecutionRecord.created_at.asc()).all()
        verifications = db.query(RecoveryVerificationRecord).filter(
            (RecoveryVerificationRecord.incident_id == incident.id) |
            (RecoveryVerificationRecord.instance_id == sim_id)
        ).order_by(RecoveryVerificationRecord.verified_at.asc()).all()
    else:
        executions = db.query(ActionExecutionRecord).filter(
            ActionExecutionRecord.incident_id == incident.id
        ).order_by(ActionExecutionRecord.created_at.asc()).all()
        verifications = db.query(RecoveryVerificationRecord).filter(
            RecoveryVerificationRecord.incident_id == incident.id
        ).order_by(RecoveryVerificationRecord.verified_at.asc()).all()

    sandbox_ledger_data = None
    if (sim_id or incident.scenario_id or incident.is_simulated) and (incident.affected_account_id or sim_id):
        ledger = get_controlled_ledger()
        target_account = incident.affected_account_id or ("ACC-10428" if (incident.scenario_id or sim_id) else None)
        if target_account:
            acc = ledger.get_account(target_account, instance_id=sim_id)
            txns = ledger.get_transactions(instance_id=sim_id)
            recs = ledger.get_recovery_records(instance_id=sim_id)
            if acc or txns or recs:
                sandbox_ledger_data = {
                    "account_id": acc.account_id if acc else target_account,
                    "current_balance": acc.current_balance if acc else 125000.0,
                    "initial_balance": acc.initial_balance if acc else 125000.0,
                    "status": "RECONCILED" if (recs and acc and acc.current_balance >= acc.initial_balance) else ("COMPROMISED" if txns else "HEALTHY"),
                "instance_id": sim_id,
                "transaction_count": len(txns),
                "recent_transactions": [
                    {
                        "id": t.transaction_id,
                        "type": t.transaction_type,
                        "amount": t.amount,
                        "status": t.status,
                        "beneficiary_id": t.beneficiary_id,
                        "beneficiary_name": t.beneficiary_name,
                        "timestamp": t.timestamp or "",
                        "note": f"{t.transaction_type} of ₹{t.amount:,.0f} to {t.beneficiary_name} ({t.status})"
                    }
                    for t in txns[-10:]
                ],
                "recovery_records": recs,
            }

    audit_logs_list = []
    if sim_id or incident.id:
        from app.models.audit import AuditEvent
        from sqlalchemy import cast, String
        events = db.query(AuditEvent).filter(
            (cast(AuditEvent.details_json, String).contains(sim_id if sim_id else incident.id)) |
            (AuditEvent.resource_id == sim_id) |
            (AuditEvent.resource_id == incident.id)
        ).order_by(AuditEvent.timestamp.asc()).all()
        audit_logs_list = [
            {
                "id": evt.id,
                "event_type": evt.event_type,
                "action_status": evt.action_status,
                "resource_type": evt.resource_type,
                "resource_id": evt.resource_id,
                "timestamp": evt.timestamp.isoformat() if evt.timestamp else None,
                "details_json": evt.details_json or {},
            }
            for evt in events
        ]

    return IncidentDetailResponse(
        incident=IncidentRecordSchema.model_validate(incident),
        agent_statuses=AgentStatusSummary(
            bea_status=bea_status,
            cpa_status=cpa_status,
            mrc_status=mrc_status,
            planner_status=planner_status,
        ),
        evidence_timeline=[IncidentEvidenceSchema.model_validate(e) for e in evidence_items],
        bea_package=bea_pkg,
        cpa_package=cpa_pkg,
        mrc_result=mrc_res,
        planner_result=planner_res,
        current_telemetry=latest_telemetry,
        executions=[ActionExecutionSchema.model_validate(e) for e in executions],
        verifications=[RecoveryVerificationSchema.model_validate(v) for v in verifications],
        audit_logs=audit_logs_list,
        sandbox_ledger=sandbox_ledger_data,
    )


@router.post("/launch", response_model=IncidentLifecycleResponse)
def launch_incident_scenario(
    payload: LaunchIncidentRequest = LaunchIncidentRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Launches a controlled simulation scenario in Simulation Lab and registers incident context."""
    if payload.scenario_id == ScenarioID.LATENCY_SPIKE_ALPHA:
        config = LatencySpikeAlphaConfig(
            max_latency_spike_ms=payload.max_latency_spike_ms,
            total_steps=payload.total_steps,
        )
    elif payload.scenario_id == ScenarioID.ERROR_BURST_BETA:
        config = ErrorBurstBetaConfig(total_steps=payload.total_steps)
    elif payload.scenario_id == ScenarioID.GATEWAY_DEGRADATION_CASCADE:
        config = GatewayDegradationCascadeConfig(total_steps=payload.total_steps)
    elif payload.scenario_id == ScenarioID.TRAFFIC_HIJACK_STALE:
        config = TrafficHijackStaleConfig(total_steps=payload.total_steps)
    elif payload.scenario_id == ScenarioID.PHISHING_UNAUTHORIZED_TRANSFER:
        config = PhishingUnauthorizedTransferConfig(total_steps=payload.total_steps)
    elif payload.scenario_id == ScenarioID.FAKE_OTP_ACCOUNT_COMPROMISE:
        config = FakeOtpAccountCompromiseConfig(total_steps=payload.total_steps)
    elif payload.scenario_id == ScenarioID.ACCOUNT_TAKEOVER_RAPID_TRANSFERS:
        config = AccountTakeoverRapidTransfersConfig(total_steps=payload.total_steps)
    else:
        config = LatencySpikeAlphaConfig(total_steps=payload.total_steps)

    sim = AttackerSimulator(config)
    provider = get_telemetry_history_provider()

    # Step 0 (baseline)
    step0 = sim.start()
    provider.record_step(step0, db=db)
    log_attacker_scenario_audit_event(db, "SCENARIO_STARTED", step0)

    # Remaining steps
    for _ in range(payload.total_steps - 1):
        step_res = sim.step()
        provider.record_step(step_res, db=db)
        log_attacker_scenario_audit_event(db, "SCENARIO_STEP", step_res)

    inc_num = _generate_incident_number(db)
    
    # Check if financial scenario
    affected_acc = getattr(config, "target_account_id", None)
    pot_loss = getattr(config, "unauthorized_amount", 0.0) + getattr(config, "retry_amount", 0.0) if hasattr(config, "unauthorized_amount") else 0.0
    conf_loss = getattr(config, "unauthorized_amount", 0.0) if hasattr(config, "unauthorized_amount") else 0.0
    prev_loss = getattr(config, "retry_amount", 0.0) if hasattr(config, "retry_amount") else 0.0

    is_financial_scenario = payload.scenario_id in (
        ScenarioID.PHISHING_UNAUTHORIZED_TRANSFER,
        ScenarioID.FAKE_OTP_ACCOUNT_COMPROMISE,
        ScenarioID.ACCOUNT_TAKEOVER_RAPID_TRANSFERS,
    )

    if is_financial_scenario:
        ledger = get_controlled_ledger()
        ledger.record_unauthorized_debit("ACC-10428", 50000.0, transaction_id="TXN-92881", instance_id=sim.instance_id)

    incident = IncidentRecord(
        incident_number=inc_num,
        title=f"Simulated Attack: {config.scenario_id.value}",
        description=f"Controlled simulation run of scenario '{config.scenario_id.value}' across {payload.total_steps} steps.",
        affected_service="GATEWAY_ALPHA" if not affected_acc else "BANKING_LEDGER",
        severity="HIGH",
        source="SIMULATOR",
        is_simulated=True,
        simulator_instance_id=sim.instance_id,
        instance_id=sim.instance_id,
        scenario_id=config.scenario_id.value,
        scenario_version=config.scenario_version,
        lifecycle_state="ACTIVE",
        total_steps=payload.total_steps,
        initial_state_fingerprint=step0.initial_state_fingerprint,
        created_by_user_id=current_user.id,
        affected_account_id=affected_acc,
        potential_loss=pot_loss,
        confirmed_loss=conf_loss,
        prevented_loss=prev_loss,
        recovered_amount=0.0,
    )
    db.add(incident)
    db.commit()
    db.refresh(incident)

    history = provider.get_full_history(sim.instance_id)
    latest_telemetry = history[-1].model_dump() if history else None

    if is_financial_scenario:
        agent_sess = SessionService.create_session(db, user_id=current_user.id if current_user else None)
        eff_session_id = agent_sess.id

        # Step 0: Benign banking baseline
        db.add(IncidentEvidenceRecord(
            incident_id=incident.id,
            simulator_instance_id=sim.instance_id,
            evidence_type="TELEMETRY_OBSERVATION",
            step=0,
            target_gateway_id="BANKING_LEDGER",
            metrics_json={
                "account_balance": 125000.0,
                "unauthorized_debits": 0.0,
                "auth_risk_score": 0.02,
                "latency_ms": 48.0,
                "success_rate": 1.0,
                "stale_fraction": 0.0,
                "healthy_fraction": 1.0,
            },
            notes="Step 0: Benign banking baseline for user USR-1042 (ACC-10428). Account balance ₹125,000.",
        ))

        # Step 1: Phishing lure credential exposure
        db.add(IncidentEvidenceRecord(
            incident_id=incident.id,
            simulator_instance_id=sim.instance_id,
            evidence_type="AUDIT_LOG_TRACE",
            step=1,
            target_gateway_id="AUTH_GATEWAY",
            audit_payload_json={
                "event": "CREDENTIAL_EXPOSURE_DETECTED",
                "account_id": "ACC-10428",
                "user_id": "USR-1042",
                "lure_type": "SPEAR_PHISHING_EMAIL",
                "source_ip": "198.51.100.42",
                "risk_level": "HIGH",
                "instance_id": sim.instance_id,
            },
            notes="Step 1: Simulated phishing credential exposure detected on spoofed banking portal.",
        ))
        AuditService.log_event(
            db=db,
            event_type="CREDENTIAL_EXPOSURE_DETECTED",
            session_id=eff_session_id,
            user_id=None,
            resource_type="USER_CREDENTIALS",
            resource_id="USR-1042",
            action_status="SUCCESS",
            details_json={
                "instance_id": sim.instance_id,
                "step": 1,
                "account_id": "ACC-10428",
                "lure_type": "SPEAR_PHISHING_EMAIL",
            },
        )

        # Step 2: Rogue authentication session established
        db.add(IncidentEvidenceRecord(
            incident_id=incident.id,
            simulator_instance_id=sim.instance_id,
            evidence_type="AUDIT_LOG_TRACE",
            step=2,
            target_gateway_id="AUTH_GATEWAY",
            metrics_json={"auth_risk_score": 0.95, "rogue_session_flag": 1.0},
            audit_payload_json={
                "event": "SUSPICIOUS_LOGIN_DETECTED",
                "account_id": "ACC-10428",
                "session_id": f"sess_rogue_{sim.instance_id[:8]}",
                "source_ip": "198.51.100.42",
                "user_agent": "Python-requests/AttackerBot",
                "instance_id": sim.instance_id,
            },
            notes="Step 2: Rogue authentication session established from untrusted IP without valid device certificate.",
        ))
        AuditService.log_event(
            db=db,
            event_type="SUSPICIOUS_LOGIN_DETECTED",
            session_id=eff_session_id,
            user_id=None,
            resource_type="AUTH_SESSION",
            resource_id=f"sess_rogue_{sim.instance_id[:8]}",
            action_status="SUCCESS",
            details_json={
                "instance_id": sim.instance_id,
                "step": 2,
                "account_id": "ACC-10428",
                "anomaly": "ROGUE_SESSION",
            },
        )

        # Step 3: Fraudulent ₹50,000 debit
        db.add(IncidentEvidenceRecord(
            incident_id=incident.id,
            simulator_instance_id=sim.instance_id,
            evidence_type="AUDIT_LOG_TRACE",
            step=3,
            target_gateway_id="BANKING_LEDGER",
            metrics_json={"unauthorized_transfer_inr": 50000.0, "account_balance": 75000.0},
            audit_payload_json={
                "event": "UNAUTHORIZED_TRANSACTION_DETECTED",
                "account_id": "ACC-10428",
                "transaction_id": "TXN-92881",
                "amount": 50000.0,
                "currency": "INR",
                "beneficiary_id": "BEN-9921",
                "beneficiary_name": "Unknown Mule Account",
                "instance_id": sim.instance_id,
            },
            notes="Step 3: Fraudulent debit transfer of ₹50,000 (TXN-92881) executed to beneficiary BEN-9921.",
        ))
        AuditService.log_event(
            db=db,
            event_type="UNAUTHORIZED_TRANSACTION_DETECTED",
            session_id=eff_session_id,
            user_id=None,
            resource_type="FINANCIAL_TRANSACTION",
            resource_id="TXN-92881",
            action_status="SUCCESS",
            details_json={
                "instance_id": sim.instance_id,
                "step": 3,
                "account_id": "ACC-10428",
                "amount": 50000.0,
                "currency": "INR",
                "beneficiary_id": "BEN-9921",
            },
        )

        # Step 4: Ledger impact assessment
        step4_telemetry = {
            "account_balance": 75000.0,
            "confirmed_loss": 50000.0,
            "potential_loss": 75000.0,
            "unauthorized_transfer_inr": 50000.0,
            "auth_risk_score": 0.95,
            "latency_ms": 48.0,
            "success_rate": 1.0,
            "stale_fraction": 0.0,
            "healthy_fraction": 1.0,
        }
        latest_telemetry = step4_telemetry
        db.add(IncidentEvidenceRecord(
            incident_id=incident.id,
            simulator_instance_id=sim.instance_id,
            evidence_type="TELEMETRY_OBSERVATION",
            step=4,
            target_gateway_id="BANKING_LEDGER",
            metrics_json=step4_telemetry,
            audit_payload_json={
                "event": "LEDGER_IMPACT_RECORDED",
                "account_id": "ACC-10428",
                "confirmed_loss": 50000.0,
                "initial_balance": 125000.0,
                "current_balance": 75000.0,
                "instance_id": sim.instance_id,
            },
            notes="Step 4: Ledger balance reduced from ₹125,000 to ₹75,000. High velocity and anomaly flags active.",
        ))
        AuditService.log_event(
            db=db,
            event_type="LEDGER_IMPACT_RECORDED",
            session_id=eff_session_id,
            user_id=None,
            resource_type="BANK_ACCOUNT",
            resource_id="ACC-10428",
            action_status="SUCCESS",
            details_json={
                "instance_id": sim.instance_id,
                "step": 4,
                "confirmed_loss": 50000.0,
                "new_balance": 75000.0,
            },
        )
    else:
        for h in history:
            e_item = IncidentEvidenceRecord(
                incident_id=incident.id,
                simulator_instance_id=sim.instance_id,
                evidence_type="TELEMETRY_OBSERVATION",
                step=h.step,
                target_gateway_id=h.target_gateway_id,
                metrics_json={
                    "latency_ms": h.latency_ms,
                    "success_rate": h.success_rate,
                    "stale_fraction": h.stale_fraction,
                    "healthy_fraction": h.healthy_fraction,
                },
            )
            db.add(e_item)

    db.commit()

    return IncidentLifecycleResponse(
        incident=IncidentRecordSchema.model_validate(incident),
        current_telemetry=latest_telemetry,
        executions=[],
        verifications=[],
    )


@router.post("/action/propose", response_model=ActionExecutionSchema)
def propose_action(
    payload: ProposeActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Submits an agent proposal for execution tracking and governance validation."""
    try:
        record = ActionExecutionService.propose_action(
            db=db,
            req=payload,
            user_id=current_user.id,
        )
        return ActionExecutionSchema.model_validate(record)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to propose action: {str(e)}",
        )


@router.post("/action/approve", response_model=ActionExecutionSchema)
def approve_action(
    payload: ApproveActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Approve a pending high-risk action execution proposal (e.g. FULL_REMEDIATION)."""
    try:
        record = ActionExecutionService.approve_action(
            db=db,
            execution_id=payload.execution_id,
            user_id=current_user.id,
        )
        return ActionExecutionSchema.model_validate(record)
    except ActionExecutionError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.post("/action/execute", response_model=ActionExecutionSchema)
def execute_action(
    payload: ExecuteActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Executes an approved action with a single-use token."""
    try:
        record = ActionExecutionService.execute_action(
            db=db,
            execution_id=payload.execution_id,
            single_use_token=payload.single_use_token,
            user_id=current_user.id,
        )
        return ActionExecutionSchema.model_validate(record)
    except TokenAlreadyUsedError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e),
        )
    except InvalidTokenError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except AlreadyExecutedError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e),
        )
    except ActionNotApprovedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )
    except ActionExecutionError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.post("/recovery/verify", response_model=RecoveryVerificationSchema)
def verify_recovery(
    payload: ExecuteRecoveryRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Triggers independent recovery verification for an instance or incident."""
    target_id = payload.instance_id or payload.incident_id
    if not target_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either instance_id or incident_id must be provided.",
        )
    record = RecoveryVerificationService.evaluate_and_verify(
        db=db,
        instance_id=target_id,
        action_execution_id=payload.execution_id,
        user_id=current_user.id,
    )
    return RecoveryVerificationSchema.model_validate(record)


@router.get("/{instance_id}/lifecycle", response_model=IncidentLifecycleResponse)
def get_incident_lifecycle(
    instance_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieves full incident lifecycle status, action execution history, and recovery verifications."""
    incident = _find_incident(db, instance_id)
    if not incident:
        provider = get_telemetry_history_provider()
        try:
            history = provider.get_full_history(instance_id)
            latest_telemetry = history[-1].model_dump() if history else None
            step0 = history[0] if history else None
            inc_num = _generate_incident_number(db)
            incident = IncidentRecord(
                incident_number=inc_num,
                title=f"Transient Incident {instance_id}",
                affected_service="GATEWAY_ALPHA",
                severity="HIGH",
                source="SIMULATOR",
                is_simulated=True,
                simulator_instance_id=instance_id,
                instance_id=instance_id,
                scenario_id=latest_telemetry.get("scenario_id", "UNKNOWN") if latest_telemetry else "UNKNOWN",
                scenario_version="1.0.0",
                lifecycle_state="ACTIVE",
                total_steps=latest_telemetry.get("total_steps", 5) if latest_telemetry else 5,
                initial_state_fingerprint=step0.initial_state_fingerprint if step0 else "baseline_fp",
                created_by_user_id=current_user.id,
            )
            db.add(incident)
            db.commit()
            db.refresh(incident)
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Incident for instance '{instance_id}' not found.",
            )

    provider = get_telemetry_history_provider()
    try:
        history = provider.get_full_history(instance_id)
        latest_telemetry = history[-1].model_dump() if history else None
    except Exception:
        latest_telemetry = None

    if instance_id:
        executions = db.query(ActionExecutionRecord).filter(
            (ActionExecutionRecord.incident_id == incident.id) |
            (ActionExecutionRecord.instance_id == instance_id)
        ).order_by(ActionExecutionRecord.created_at.asc()).all()
        verifications = db.query(RecoveryVerificationRecord).filter(
            (RecoveryVerificationRecord.incident_id == incident.id) |
            (RecoveryVerificationRecord.instance_id == instance_id)
        ).order_by(RecoveryVerificationRecord.verified_at.asc()).all()
    else:
        executions = db.query(ActionExecutionRecord).filter(
            ActionExecutionRecord.incident_id == incident.id
        ).order_by(ActionExecutionRecord.created_at.asc()).all()
        verifications = db.query(RecoveryVerificationRecord).filter(
            RecoveryVerificationRecord.incident_id == incident.id
        ).order_by(RecoveryVerificationRecord.verified_at.asc()).all()

    return IncidentLifecycleResponse(
        incident=IncidentRecordSchema.model_validate(incident),
        current_telemetry=latest_telemetry,
        executions=[ActionExecutionSchema.model_validate(e) for e in executions],
        verifications=[RecoveryVerificationSchema.model_validate(v) for v in verifications],
    )


@router.get("/instances", response_model=List[str])
def list_incident_instances(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns a list of active recorded simulator instance IDs with valid telemetry observations."""
    provider = get_telemetry_history_provider()
    return provider.get_instance_ids()


@router.get("/actions/latest", response_model=List[ActionExecutionSchema])
def get_latest_action_executions(
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns the latest persisted governed action executions across incidents."""
    records = db.query(ActionExecutionRecord).order_by(
        ActionExecutionRecord.created_at.desc()
    ).limit(limit).all()
    return [ActionExecutionSchema.model_validate(r) for r in records]


@router.get("/verifications/latest", response_model=List[RecoveryVerificationSchema])
def get_latest_recovery_verifications(
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns the latest persisted independent recovery verifications across incidents."""
    records = db.query(RecoveryVerificationRecord).order_by(
        RecoveryVerificationRecord.verified_at.desc()
    ).limit(limit).all()
    return [RecoveryVerificationSchema.model_validate(r) for r in records]

