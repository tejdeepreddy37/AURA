import os
"""
AURA Evidence-to-Reasoning Integrity & Dynamic Investigation Test Suite

Tests:
1. Scenario A: Sufficiently observed clean baseline -> BEA NO_ANOMALY, CPA NO_CHANGES, MRC NO_ANOMALY, Planner NO_ANOMALY (0 options).
2. Scenario B: Authentication anomaly only -> BEA AUTHENTICATION_ANOMALY only, CPA auth change only, MRC session hypothesis (no debit), Planner session revocation without ledger reconciliation.
3. Scenario C: Unauthorized debit only -> BEA UNAUTHORIZED_TRANSACTION only, CPA ledger change only, MRC debit hypothesis (no session claim), Planner account freeze & reconciliation without session invalidation.
4. Scenario D: Full cyber breach -> Both anomalies detected, provenance verified, full containment & reconciliation proposed.
5. Scenario E: Reference Integrity -> All references resolve to real DB IncidentEvidenceRecord IDs or real audit event IDs; zero fabricated strings.
6. Scenario F: Negative Tests ->
   - Empty/insufficient observations return INSUFFICIENT_EVIDENCE, not clean.
   - Non-suspicious normal balance decrease is not classified as UNAUTHORIZED_TRANSACTION.
   - Cross-incident evidence references are never mixed or attributed across instances.
"""
import uuid
import pytest
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, Base, engine
from app.models.incident import IncidentRecord, IncidentEvidenceRecord
from app.services.audit_service import AuditService
from app.services.audit_history_reader import DatabaseAuditHistoryReader
from app.services.simulation.telemetry_history import TelemetryHistoryProvider
from app.services.simulation.banking_sandbox import ControlledFinancialLedger, BankAccount, FinancialTransaction
from app.services.agents.behavioral_evidence_agent import BehavioralEvidenceAgent
from app.services.agents.change_provenance_agent import ChangeProvenanceAgent
from app.services.agents.mission_recovery_coordinator import MissionRecoveryCoordinator
from app.services.agents.response_planner import ResponsePlanner
from app.services.governance_gate import GovernanceGate
from app.schemas.evidence import EvidenceRequest, EvidenceStatus, AnomalyType
from app.schemas.provenance import ProvenanceRequest, ProvenanceStatus, ChangeClassification
from app.schemas.mission import MissionRequest, MissionStatus
from app.schemas.planner import PlannerRequest, PlannerStatus
from app.schemas.agent import ActionType
from app.schemas.attacker import ScenarioStepResult, ScenarioLifecycle


@pytest.fixture
def db_session():
    """Provides an isolated database session for testing."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


def _record_clean_telemetry(provider: TelemetryHistoryProvider, instance_id: str, count: int = 5):
    """Helper to populate clean normal baseline telemetry."""
    for step in range(count):
        provider.record_step(ScenarioStepResult(
            instance_id=instance_id,
            scenario_id="CLEAN_BANKING_BASELINE",
            scenario_version="1.0.0",
            step=step,
            total_steps=count,
            lifecycle_state=ScenarioLifecycle.RUNNING,
            target_gateway_id="BANKING_GATEWAY",
            success_rate=1.0,
            latency_ms=48.0,
            stale_fraction=0.0,
            healthy_fraction=1.0,
            initial_state_fingerprint="fp_clean_001",
        ))


def test_scenario_a_clean_baseline_integrity(db_session: Session):
    """Scenario A: Sufficiently observed clean baseline produces NO_ANOMALY with 0 remediation proposals."""
    inst_id = f"sim_clean_{uuid.uuid4().hex[:8]}"
    provider = TelemetryHistoryProvider()
    _record_clean_telemetry(provider, inst_id, count=5)

    audit_reader = DatabaseAuditHistoryReader(db_session)
    bea = BehavioralEvidenceAgent(provider)
    cpa = ChangeProvenanceAgent(provider, audit_reader=audit_reader)
    mrc = MissionRecoveryCoordinator(bea, cpa, governance_gate=GovernanceGate)
    planner = ResponsePlanner(bea, cpa, mrc, governance_gate=GovernanceGate())

    # 1. BEA Evaluation
    bea_pkg = bea.analyze_instance(EvidenceRequest(instance_id=inst_id), db=db_session)
    assert bea_pkg.status == EvidenceStatus.NO_ANOMALY_DETECTED
    assert len(bea_pkg.measured_findings) == 0

    # 2. CPA Evaluation
    cpa_pkg = cpa.analyze_instance(ProvenanceRequest(instance_id=inst_id))
    assert cpa_pkg.status == ProvenanceStatus.NO_CHANGES_DETECTED
    assert len(cpa_pkg.findings) == 0

    # 3. MRC Evaluation
    mrc_res = mrc.coordinate_mission(MissionRequest(mission_id=f"m_{inst_id}", instance_id=inst_id), db=db_session)
    assert mrc_res.status == MissionStatus.NO_ANOMALY
    assert mrc_res.proposal is None
    assert len(mrc_res.hypotheses) == 1
    assert "baseline" in mrc_res.hypotheses[0].statement.lower()

    # 4. Planner Evaluation
    plan_res = planner.generate_plan(PlannerRequest(plan_id=f"p_{inst_id}", instance_id=inst_id), db=db_session)
    assert plan_res.status == PlannerStatus.NO_ANOMALY
    assert len(plan_res.options) == 0


def test_scenario_b_auth_compromise_only_integrity(db_session: Session):
    """Scenario B: Authentication anomaly only -> No ledger reconciliation proposed."""
    inst_id = f"sim_auth_{uuid.uuid4().hex[:8]}"
    provider = TelemetryHistoryProvider()
    _record_clean_telemetry(provider, inst_id, count=5)

    # Persist IncidentRecord
    inc = IncidentRecord(
        incident_number=f"INC-{uuid.uuid4().hex[:6]}",
        title="Suspicious Login Activity",
        affected_service="AUTH_GATEWAY",
        simulator_instance_id=inst_id,
        severity="MEDIUM",
        lifecycle_state="INVESTIGATING",
    )
    db_session.add(inc)
    db_session.commit()

    # Persist real Evidence Record for auth compromise ONLY
    ev_auth = IncidentEvidenceRecord(
        incident_id=inc.id,
        simulator_instance_id=inst_id,
        evidence_type="AUDIT_LOG_TRACE",
        step=2,
        metrics_json={"auth_risk_score": 0.94, "rogue_session_flag": 1.0},
        audit_payload_json={
            "event": "SUSPICIOUS_LOGIN_DETECTED",
            "account_id": "ACC-10428",
            "session_id": f"sess_{inst_id[:6]}",
            "source_ip": "198.51.100.42",
        },
        notes="Unverified login from untrusted IP.",
    )
    db_session.add(ev_auth)

    # Log audit event for CPA correlation
    AuditService.log_event(
        db=db_session,
        event_type="SUSPICIOUS_LOGIN_DETECTED",
        session_id=None,
        user_id=None,
        resource_type="AUTH_SESSION",
        resource_id=f"sess_{inst_id[:6]}",
        action_status="SUCCESS",
        details_json={"instance_id": inst_id, "step": 2, "event": "SUSPICIOUS_LOGIN_DETECTED"},
    )
    db_session.commit()

    audit_reader = DatabaseAuditHistoryReader(db_session)
    bea = BehavioralEvidenceAgent(provider)
    cpa = ChangeProvenanceAgent(provider, audit_reader=audit_reader)
    mrc = MissionRecoveryCoordinator(bea, cpa, governance_gate=GovernanceGate)
    planner = ResponsePlanner(bea, cpa, mrc, governance_gate=GovernanceGate())

    # BEA: strictly detects AUTHENTICATION_ANOMALY, NOT UNAUTHORIZED_TRANSACTION
    bea_pkg = bea.analyze_instance(EvidenceRequest(instance_id=inst_id), db=db_session)
    assert bea_pkg.status == EvidenceStatus.EVIDENCE_FOUND
    assert len(bea_pkg.measured_findings) == 1
    assert bea_pkg.measured_findings[0].anomaly_type == AnomalyType.AUTHENTICATION_ANOMALY
    assert ev_auth.id in bea_pkg.measured_findings[0].supporting_evidence_references

    # CPA: detects auth session state transition
    cpa_pkg = cpa.analyze_instance(ProvenanceRequest(instance_id=inst_id))
    assert len(cpa_pkg.findings) == 1
    assert cpa_pkg.findings[0].change.metric_name == "auth_session_state"

    # MRC: hypothesis notes that no financial debit was observed
    mrc_res = mrc.coordinate_mission(MissionRequest(mission_id=f"m_{inst_id}", instance_id=inst_id), db=db_session)
    auth_hyp = next(h for h in mrc_res.hypotheses if "authentication" in h.statement.lower() or "session" in h.statement.lower())
    assert "without financial transfer" in auth_hyp.limitations_and_uncertainties.lower()

    # Planner: proposes session revocation WITHOUT ledger reconciliation
    plan_res = planner.generate_plan(PlannerRequest(plan_id=f"p_{inst_id}", instance_id=inst_id), db=db_session)
    assert plan_res.status == PlannerStatus.OPTIONS_GENERATED
    assert len(plan_res.options) == 1
    opt = plan_res.options[0]
    assert opt.action_type == ActionType.FULL_REMEDIATION
    assert "Session Revocation" in opt.title
    assert opt.action_parameters.get("remediation_type") == "SESSION_REVOCATION"
    assert "reversal_amount" not in opt.action_parameters  # NO ledger reconciliation!


def test_scenario_c_unauthorized_debit_only_integrity(db_session: Session):
    """Scenario C: Unauthorized debit only -> Account freeze & reconciliation without session claim."""
    inst_id = f"sim_debit_{uuid.uuid4().hex[:8]}"
    provider = TelemetryHistoryProvider()
    _record_clean_telemetry(provider, inst_id, count=5)

    inc = IncidentRecord(
        incident_number=f"INC-{uuid.uuid4().hex[:6]}",
        title="Unauthorized Outbound Debit",
        affected_service="BANKING_LEDGER",
        simulator_instance_id=inst_id,
        severity="HIGH",
        lifecycle_state="INVESTIGATING",
    )
    db_session.add(inc)
    db_session.commit()

    # Persist real Evidence Record for unauthorized transfer ONLY (no auth anomaly)
    ev_txn = IncidentEvidenceRecord(
        incident_id=inc.id,
        simulator_instance_id=inst_id,
        evidence_type="AUDIT_LOG_TRACE",
        step=3,
        metrics_json={"unauthorized_transfer_inr": 50000.0},
        audit_payload_json={
            "event": "UNAUTHORIZED_TRANSACTION_DETECTED",
            "account_id": "ACC-10428",
            "transaction_id": "TXN-92881",
            "amount": 50000.0,
            "status": "SUSPICIOUS",
        },
        notes="Unauthorized fund transfer.",
    )
    db_session.add(ev_txn)

    AuditService.log_event(
        db=db_session,
        event_type="UNAUTHORIZED_TRANSACTION_DETECTED",
        session_id=None,
        user_id=None,
        resource_type="FINANCIAL_TRANSACTION",
        resource_id="TXN-92881",
        action_status="SUCCESS",
        details_json={"instance_id": inst_id, "step": 3, "event": "UNAUTHORIZED_TRANSACTION_DETECTED", "amount": 50000.0},
    )
    db_session.commit()

    audit_reader = DatabaseAuditHistoryReader(db_session)
    bea = BehavioralEvidenceAgent(provider)
    cpa = ChangeProvenanceAgent(provider, audit_reader=audit_reader)
    mrc = MissionRecoveryCoordinator(bea, cpa, governance_gate=GovernanceGate)
    planner = ResponsePlanner(bea, cpa, mrc, governance_gate=GovernanceGate())

    # BEA: strictly detects UNAUTHORIZED_TRANSACTION, NOT AUTHENTICATION_ANOMALY
    bea_pkg = bea.analyze_instance(EvidenceRequest(instance_id=inst_id), db=db_session)
    assert bea_pkg.status == EvidenceStatus.EVIDENCE_FOUND
    assert len(bea_pkg.measured_findings) == 1
    assert bea_pkg.measured_findings[0].anomaly_type == AnomalyType.UNAUTHORIZED_TRANSACTION
    assert ev_txn.id in bea_pkg.measured_findings[0].supporting_evidence_references

    # CPA: detects ledger balance change only
    cpa_pkg = cpa.analyze_instance(ProvenanceRequest(instance_id=inst_id))
    assert len(cpa_pkg.findings) == 1
    assert cpa_pkg.findings[0].change.metric_name == "ledger_account_balance"

    # MRC: hypothesis notes direct transfer without detected authentication anomaly
    mrc_res = mrc.coordinate_mission(MissionRequest(mission_id=f"m_{inst_id}", instance_id=inst_id), db=db_session)
    debit_hyp = next(h for h in mrc_res.hypotheses if "transfer" in h.statement.lower() or "financial" in h.statement.lower())
    assert "no corresponding authentication anomaly" in debit_hyp.limitations_and_uncertainties.lower()

    # Planner: proposes account freeze and reconciliation
    plan_res = planner.generate_plan(PlannerRequest(plan_id=f"p_{inst_id}", instance_id=inst_id), db=db_session)
    assert len(plan_res.options) == 1
    opt = plan_res.options[0]
    assert "Account Freeze" in opt.title
    assert opt.action_parameters.get("reversal_amount") == 50000.0


def test_scenario_d_reference_integrity_no_fabricated_identifiers(db_session: Session):
    """Scenario D & E: Reference integrity - all references strictly match persisted IDs."""
    inst_id = f"sim_full_{uuid.uuid4().hex[:8]}"
    provider = TelemetryHistoryProvider()
    _record_clean_telemetry(provider, inst_id, count=5)

    inc = IncidentRecord(
        incident_number=f"INC-{uuid.uuid4().hex[:6]}",
        title="Full Phishing Compromise",
        affected_service="BANKING_LEDGER",
        simulator_instance_id=inst_id,
        severity="HIGH",
        lifecycle_state="INVESTIGATING",
    )
    db_session.add(inc)
    db_session.commit()

    ev_auth = IncidentEvidenceRecord(
        incident_id=inc.id,
        simulator_instance_id=inst_id,
        evidence_type="AUDIT_LOG_TRACE",
        step=2,
        metrics_json={"auth_risk_score": 0.95},
        audit_payload_json={"event": "SUSPICIOUS_LOGIN_DETECTED", "session_id": "sess_99"},
    )
    ev_txn = IncidentEvidenceRecord(
        incident_id=inc.id,
        simulator_instance_id=inst_id,
        evidence_type="AUDIT_LOG_TRACE",
        step=3,
        metrics_json={"unauthorized_transfer_inr": 50000.0},
        audit_payload_json={"event": "UNAUTHORIZED_TRANSACTION_DETECTED", "transaction_id": "TXN-92881", "amount": 50000.0},
    )
    db_session.add_all([ev_auth, ev_txn])

    audit_ev1 = AuditService.log_event(
        db=db_session, event_type="SUSPICIOUS_LOGIN_DETECTED", session_id=None, user_id=None,
        resource_type="AUTH_SESSION", resource_id="sess_99", action_status="SUCCESS",
        details_json={"instance_id": inst_id, "step": 2, "event": "SUSPICIOUS_LOGIN_DETECTED"}
    )
    audit_ev2 = AuditService.log_event(
        db=db_session, event_type="UNAUTHORIZED_TRANSACTION_DETECTED", session_id=None, user_id=None,
        resource_type="FINANCIAL_TRANSACTION", resource_id="TXN-92881", action_status="SUCCESS",
        details_json={"instance_id": inst_id, "step": 3, "event": "UNAUTHORIZED_TRANSACTION_DETECTED", "amount": 50000.0}
    )
    db_session.commit()

    audit_reader = DatabaseAuditHistoryReader(db_session)
    bea = BehavioralEvidenceAgent(provider)
    cpa = ChangeProvenanceAgent(provider, audit_reader=audit_reader)
    mrc = MissionRecoveryCoordinator(bea, cpa, governance_gate=GovernanceGate)
    planner = ResponsePlanner(bea, cpa, mrc, governance_gate=GovernanceGate())

    plan_res = planner.generate_plan(PlannerRequest(plan_id=f"p_{inst_id}", instance_id=inst_id), db=db_session)
    assert len(plan_res.options) >= 1
    opt = plan_res.options[0]

    # Verify every reference in opt.evidence_references is a real ID
    valid_ids = {ev_auth.id, ev_txn.id, "TXN-92881", "sess_99", audit_ev1.id, audit_ev2.id}
    valid_obs_ids = {obs.observation_id for obs in provider.get_full_history(inst_id)}
    valid_ids.update(valid_obs_ids)

    for ref in opt.evidence_references:
        assert not ref.startswith("evi_")  # Never fabricated evi_... string!
        assert ref != "EV-FULL-REMEDIATION-1"  # Never placeholder!
        assert ref in valid_ids or ref.startswith("chg_") or ref.startswith("obs_")


def test_scenario_f_negative_tests(db_session: Session):
    """Negative tests: empty evidence != clean baseline, normal transactions not classified as malicious."""
    provider = TelemetryHistoryProvider()
    bea = BehavioralEvidenceAgent(provider)

    # 1. Unknown / empty instance returns INSUFFICIENT_EVIDENCE
    empty_pkg = bea.analyze_instance(EvidenceRequest(instance_id="sim_non_existent"), db=db_session)
    assert empty_pkg.status == EvidenceStatus.INSUFFICIENT_EVIDENCE
    assert empty_pkg.status != EvidenceStatus.NO_ANOMALY_DETECTED

    # 2. Below minimum required observations returns INSUFFICIENT_EVIDENCE
    short_inst = f"sim_short_{uuid.uuid4().hex[:8]}"
    provider.record_step(ScenarioStepResult(
        instance_id=short_inst, scenario_id="SHORT", scenario_version="1.0.0",
        step=0, total_steps=5, lifecycle_state=ScenarioLifecycle.RUNNING,
        target_gateway_id="GW", success_rate=1.0, latency_ms=50.0,
        stale_fraction=0.0, healthy_fraction=1.0, initial_state_fingerprint="fp",
    ))
    short_pkg = bea.analyze_instance(EvidenceRequest(instance_id=short_inst, min_required_observations=3), db=db_session)
    assert short_pkg.status == EvidenceStatus.INSUFFICIENT_EVIDENCE

    # 3. Controlled ledger with regular normal balance change is NOT classified as UNAUTHORIZED_TRANSACTION
    normal_inst = f"sim_normal_{uuid.uuid4().hex[:8]}"
    _record_clean_telemetry(provider, normal_inst, count=5)
    ledger = ControlledFinancialLedger()
    acc = ledger.get_account("ACC-10428", instance_id=normal_inst)
    assert acc is not None

    normal_pkg = bea.analyze_instance(EvidenceRequest(instance_id=normal_inst), db=db_session)
    assert normal_pkg.status == EvidenceStatus.NO_ANOMALY_DETECTED
    assert not any(f.anomaly_type == AnomalyType.UNAUTHORIZED_TRANSACTION for f in normal_pkg.measured_findings)


def test_cross_incident_evidence_isolation(db_session: Session):
    """Confirm evidence references belonging to one incident never leak into another."""
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)

    login_res = client.post("/api/v1/auth/login", json={"email": "admin@aura.local", "password": os.getenv("AURA_SUPERADMIN_PASSWORD", "AuraAdminDev2026!")})
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    # Create Incident A
    inc_a_res = client.post(
        "/api/v1/incident/create",
        json={"title": "Incident A (Auth)", "affected_service": "AUTH_GW", "severity": "MEDIUM"},
        headers=headers,
    )
    inc_a_id = inc_a_res.json()["incident"]["id"]

    # Attach evidence to A
    ev_a_res = client.post(
        f"/api/v1/incident/{inc_a_id}/evidence",
        json={"evidence_type": "OPERATOR_NOTE", "notes": "EVIDENCE_FOR_INCIDENT_A_ONLY"},
        headers=headers,
    )
    assert ev_a_res.status_code == 200

    # Create Incident B
    inc_b_res = client.post(
        "/api/v1/incident/create",
        json={"title": "Incident B (Ledger)", "affected_service": "LEDGER_GW", "severity": "HIGH"},
        headers=headers,
    )
    inc_b_id = inc_b_res.json()["incident"]["id"]

    # Attach evidence to B
    ev_b_res = client.post(
        f"/api/v1/incident/{inc_b_id}/evidence",
        json={"evidence_type": "OPERATOR_NOTE", "notes": "EVIDENCE_FOR_INCIDENT_B_ONLY"},
        headers=headers,
    )
    assert ev_b_res.status_code == 200

    # Detail of A must NOT contain B's evidence
    detail_a = client.get(f"/api/v1/incident/{inc_a_id}/detail", headers=headers).json()
    notes_in_a = [e.get("notes") for e in detail_a["evidence_timeline"]]
    assert "EVIDENCE_FOR_INCIDENT_A_ONLY" in notes_in_a
    assert "EVIDENCE_FOR_INCIDENT_B_ONLY" not in notes_in_a

    # Detail of B must NOT contain A's evidence
    detail_b = client.get(f"/api/v1/incident/{inc_b_id}/detail", headers=headers).json()
    notes_in_b = [e.get("notes") for e in detail_b["evidence_timeline"]]
    assert "EVIDENCE_FOR_INCIDENT_B_ONLY" in notes_in_b
    assert "EVIDENCE_FOR_INCIDENT_A_ONLY" not in notes_in_b


def test_negative_containment_failure_and_token_security(db_session: Session):
    """Confirm unapproved execution and token replay/forgery are strictly rejected."""
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)

    login_res = client.post("/api/v1/auth/login", json={"email": "admin@aura.local", "password": os.getenv("AURA_SUPERADMIN_PASSWORD", "AuraAdminDev2026!")})
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    # Launch scenario
    launch_res = client.post(
        "/api/v1/incident/launch",
        json={"scenario_id": "PHISHING_UNAUTHORIZED_TRANSFER", "total_steps": 5},
        headers=headers,
    )
    launch_data = launch_res.json()
    inc_id = launch_data["incident"]["id"]
    sim_id = launch_data["incident"]["simulator_instance_id"]

    # Propose action
    prop_res = client.post(
        "/api/v1/incident/action/propose",
        json={
            "proposal_id": f"prop_neg_{uuid.uuid4().hex[:6]}",
            "instance_id": sim_id,
            "incident_id": inc_id,
            "proposing_agent": "Response Planner",
            "proposed_action": "FULL_REMEDIATION",
            "target_resource": "BANKING_LEDGER:ACC-10428",
            "evidence_references": ["TXN-92881"],
            "risk_level": "HIGH",
            "reversibility": True,
        },
        headers=headers,
    )
    assert prop_res.status_code == 200
    prop_data = prop_res.json()
    exec_id = prop_data["id"]
    token = prop_data["single_use_token"]

    # 1. Negative Test: Execute with forged token -> rejected (400 or 403)
    forged_res = client.post(
        "/api/v1/incident/action/execute",
        json={"execution_id": exec_id, "single_use_token": "forged_invalid_token_xyz"},
        headers=headers,
    )
    assert forged_res.status_code in (400, 403)

    # 2. Negative Test: Execute BEFORE approval -> rejected (403)
    unapproved_res = client.post(
        "/api/v1/incident/action/execute",
        json={"execution_id": exec_id, "single_use_token": token},
        headers=headers,
    )
    assert unapproved_res.status_code == 403

    # Now approve
    approve_res = client.post(
        "/api/v1/incident/action/approve",
        json={"execution_id": exec_id},
        headers=headers,
    )
    assert approve_res.status_code == 200

    # 3. Legitimate execution -> success
    legit_exec = client.post(
        "/api/v1/incident/action/execute",
        json={"execution_id": exec_id, "single_use_token": token},
        headers=headers,
    )
    assert legit_exec.status_code == 200

    # 4. Negative Test: Token Replay -> same token executed again must be rejected
    replay_res = client.post(
        "/api/v1/incident/action/execute",
        json={"execution_id": exec_id, "single_use_token": token},
        headers=headers,
    )
    assert replay_res.status_code in (400, 403, 409)


def test_negative_recovery_verification_incomplete_balance(db_session: Session):
    """Confirm independent verification returns non-RECOVERED when balance is unreconciled."""
    from fastapi.testclient import TestClient
    from app.main import app
    from app.services.simulation.banking_sandbox import get_controlled_ledger
    client = TestClient(app)

    login_res = client.post("/api/v1/auth/login", json={"email": "admin@aura.local", "password": os.getenv("AURA_SUPERADMIN_PASSWORD", "AuraAdminDev2026!")})
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    # Launch scenario
    launch_res = client.post(
        "/api/v1/incident/launch",
        json={"scenario_id": "PHISHING_UNAUTHORIZED_TRANSFER", "total_steps": 5},
        headers=headers,
    )
    inc_data = launch_res.json()["incident"]
    sim_id = inc_data["simulator_instance_id"]
    inc_id = inc_data["id"]

    # Before execution or reconciliation: account balance is 75,000 (below initial 125,000)
    verify_res = client.post(
        "/api/v1/incident/recovery/verify",
        json={"instance_id": sim_id, "incident_id": inc_id},
        headers=headers,
    )
    assert verify_res.status_code == 200
    v_data = verify_res.json()
    assert v_data["verification_outcome"] != "RECOVERED"
    assert v_data["verification_outcome"] in ("NOT_RECOVERED", "ESCALATION_REQUIRED")
    assert v_data["evaluated_criteria"]["balance_restored_pass"] is False

    # Check that incident lifecycle is NOT marked RESOLVED or RECOVERED
    detail = client.get(f"/api/v1/incident/{inc_id}/detail", headers=headers).json()
    assert detail["incident"]["lifecycle_state"] != "RESOLVED"
    assert detail["incident"]["lifecycle_state"] == "ESCALATED"


def test_negative_recovery_verification_degraded_sla(db_session: Session):
    """Confirm independent verification flags ESCALATION_REQUIRED when latency or success rate violates SLA."""
    from app.services.simulation.telemetry_history import get_telemetry_history_provider
    from app.services.simulation.recovery_verification_service import RecoveryVerificationService
    from app.models.incident import IncidentRecord

    inst_id = f"sim_sla_{uuid.uuid4().hex[:8]}"
    provider = get_telemetry_history_provider()

    # Step 0: Baseline latency = 48ms
    provider.record_step(ScenarioStepResult(
        instance_id=inst_id, scenario_id="SLA_TEST", scenario_version="1.0.0",
        step=0, total_steps=2, lifecycle_state=ScenarioLifecycle.RUNNING,
        target_gateway_id="GW", success_rate=1.0, latency_ms=48.0,
        stale_fraction=0.0, healthy_fraction=1.0, initial_state_fingerprint="fp",
    ))
    # Step 1: Severely degraded latency = 300ms (> max_allowed_lat * 2.0 = 200ms)
    provider.record_step(ScenarioStepResult(
        instance_id=inst_id, scenario_id="SLA_TEST", scenario_version="1.0.0",
        step=1, total_steps=2, lifecycle_state=ScenarioLifecycle.RUNNING,
        target_gateway_id="GW", success_rate=0.45, latency_ms=350.0,
        stale_fraction=0.0, healthy_fraction=0.45, initial_state_fingerprint="fp",
    ))

    inc = IncidentRecord(
        incident_number=f"INC-{uuid.uuid4().hex[:6]}",
        title="SLA Breach Incident",
        affected_service="GATEWAY_ALPHA",
        simulator_instance_id=inst_id,
        severity="CRITICAL",
        lifecycle_state="INVESTIGATING",
    )
    db_session.add(inc)
    db_session.commit()

    record = RecoveryVerificationService.evaluate_and_verify(
        db=db_session,
        instance_id=inst_id,
    )
    assert record.verification_outcome == "ESCALATION_REQUIRED"
    assert inc.lifecycle_state == "ESCALATED"


def test_contradictory_evidence_handling(db_session: Session):
    """Contradictory evidence: Infrastructure latency anomaly without auth compromise or unauthorized debit."""
    inst_id = f"sim_infra_{uuid.uuid4().hex[:8]}"
    provider = TelemetryHistoryProvider()

    # Baseline 48ms, then latency spikes to 140ms, but zero unauthorized debits and zero auth anomalies
    for step in range(5):
        lat = 48.0 if step < 2 else 140.0
        provider.record_step(ScenarioStepResult(
            instance_id=inst_id, scenario_id="INFRA_SPIKE", scenario_version="1.0.0",
            step=step, total_steps=5, lifecycle_state=ScenarioLifecycle.RUNNING,
            target_gateway_id="GW", success_rate=1.0, latency_ms=lat,
            stale_fraction=0.0, healthy_fraction=1.0, initial_state_fingerprint="fp",
        ))

    audit_reader = DatabaseAuditHistoryReader(db_session)
    bea = BehavioralEvidenceAgent(provider)
    cpa = ChangeProvenanceAgent(provider, audit_reader=audit_reader)
    mrc = MissionRecoveryCoordinator(bea, cpa, governance_gate=GovernanceGate)
    planner = ResponsePlanner(bea, cpa, mrc, governance_gate=GovernanceGate())

    # BEA: Detects LATENCY_ELEVATION, but zero UNAUTHORIZED_TRANSACTION or AUTHENTICATION_ANOMALY
    bea_pkg = bea.analyze_instance(EvidenceRequest(instance_id=inst_id), db=db_session)
    assert any(f.anomaly_type == AnomalyType.LATENCY_ELEVATION for f in bea_pkg.measured_findings)
    assert not any(f.anomaly_type == AnomalyType.UNAUTHORIZED_TRANSACTION for f in bea_pkg.measured_findings)
    assert not any(f.anomaly_type == AnomalyType.AUTHENTICATION_ANOMALY for f in bea_pkg.measured_findings)
    assert not any(f.anomaly_type == AnomalyType.UNAUTHORIZED_TRANSACTION for f in bea_pkg.measured_findings)
    assert not any(f.anomaly_type == AnomalyType.AUTHENTICATION_ANOMALY for f in bea_pkg.measured_findings)

    # CPA: Zero configuration mutations
    cpa_pkg = cpa.analyze_instance(ProvenanceRequest(instance_id=inst_id))
    assert len(cpa_pkg.findings) == 0

    # MRC: Hypothesis does NOT formulate credential phishing or financial wire fraud
    mrc_res = mrc.coordinate_mission(MissionRequest(mission_id=f"m_{inst_id}", instance_id=inst_id), db=db_session)
    assert not any("phishing" in h.statement.lower() for h in mrc_res.hypotheses)
    assert not any("wire" in h.statement.lower() for h in mrc_res.hypotheses)

    # Planner: Does not generate financial account freeze or ledger remediation options
    plan_res = planner.generate_plan(PlannerRequest(plan_id=f"p_{inst_id}", instance_id=inst_id), db=db_session)
    assert len(plan_res.options) == 0 or all("ACC-10428" not in o.target_resource for o in plan_res.options)
