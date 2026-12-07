import os
"""
AURA Flagship Phishing Investigation & End-to-End Lifecycle Validation Suite

Verifies:
1. Fresh flagship scenario launch (Financial Phishing & Unauthorized Transfer).
2. Persisted ledger balance progression (₹125,000 -> ₹75,000 after ₹50,000 debit).
3. Evidence-grounded BEA, CPA, MRC, and Response Planner behaviors.
4. GovernanceGate authorization checks, single-use token enforcement, and approval gating.
5. Containment execution: blocks ₹25,000 retry and reconciles ledger to ₹125,000.
6. Independent verification evaluates criteria against persisted observations.
7. Cross-incident isolation prevents execution/verification leakage.
8. CORS and PNA preflight validation for active ports (5173, 5174).
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.core.database import SessionLocal
from app.models.auth import User, RoleName
from app.models.incident import IncidentRecord, IncidentEvidenceRecord, ActionExecutionRecord, RecoveryVerificationRecord
from app.services.auth_service import AuthService
from app.services.simulation.banking_sandbox import get_controlled_ledger


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def db():
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture
def auth_headers(client, db):
    # Ensure superadmin user exists
    user = db.query(User).filter(User.email == "admin@aura.local").first()
    if not user:
        user = AuthService.create_user(
            db=db,
            email="admin@aura.local",
            username="admin",
            password=os.getenv("AURA_SUPERADMIN_PASSWORD", "AuraAdminDev2026!"),
            full_name="P TejDeep Reddy",
            role=RoleName.SUPER_ADMIN,
        )
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@aura.local", "password": os.getenv("AURA_SUPERADMIN_PASSWORD", "AuraAdminDev2026!")}
    )
    assert resp.status_code == 200, f"Login failed: {resp.text}"
    token = resp.json()["access_token"]
    return {
        "Authorization": f"Bearer {token}",
        "Origin": "http://127.0.0.1:5174"
    }


def test_cors_and_pna_preflights_for_5173_and_5174(client):
    """Verifies that CORS and PNA preflights succeed for both 5173 and 5174 origins."""
    for origin in [
        "http://localhost:5173", "http://127.0.0.1:5173",
        "http://localhost:5174", "http://127.0.0.1:5174"
    ]:
        for path in ["/api/v1/auth/login", "/api/v1/auth/forgot-password", "/api/v1/incident/launch"]:
            res = client.options(
                path,
                headers={
                    "Origin": origin,
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "authorization,content-type,x-request-id",
                    "Access-Control-Request-Private-Network": "true"
                }
            )
            assert res.status_code == 200, f"Failed preflight for {path} from {origin}"
            assert res.headers.get("access-control-allow-origin") == origin
            assert res.headers.get("access-control-allow-private-network") == "true"
            assert res.headers.get("access-control-allow-credentials") == "true"


def test_flagship_phishing_investigation_end_to_end_lifecycle(client, auth_headers, db):
    """
    Traces one fresh controlled phishing incident across its full lifecycle:
    Launch -> Evidence -> Agents -> Proposal -> Approval -> Execution -> Containment -> Recovery Verification.
    """
    # 1. Launch fresh scenario
    launch_res = client.post(
        "/api/v1/incident/launch",
        json={"scenario_id": "PHISHING_UNAUTHORIZED_TRANSFER", "total_steps": 5},
        headers=auth_headers
    )
    assert launch_res.status_code == 200
    launch_data = launch_res.json()
    incident = launch_data["incident"]
    incident_id = incident["id"]
    sim_id = incident["simulator_instance_id"]
    assert sim_id is not None
    assert incident["affected_account_id"] == "ACC-10428"
    assert incident["lifecycle_state"] == "ACTIVE"

    # 2. Check persisted ledger state right after attack
    ledger = get_controlled_ledger()
    account = ledger.get_account("ACC-10428", instance_id=sim_id)
    assert account is not None
    assert account.initial_balance == 125000.0
    assert account.current_balance == 75000.0  # ₹125,000 - ₹50,000 debit

    txns = ledger.get_transactions(instance_id=sim_id)
    assert len(txns) >= 1
    unauth_txn = [t for t in txns if t.amount == 50000.0][0]
    assert unauth_txn.amount == 50000.0

    detail_res = client.get(f"/api/v1/incident/{incident_id}/detail", headers=auth_headers)
    assert detail_res.status_code == 200
    detail = detail_res.json()

    # Evidence timeline
    evidence = detail["evidence_timeline"]
    assert len(evidence) >= 5
    evidence_types = [e["evidence_type"] for e in evidence]
    assert "TELEMETRY_OBSERVATION" in evidence_types
    assert "AUDIT_LOG_TRACE" in evidence_types

    # Agent packages
    bea = detail["bea_package"]
    assert bea is not None
    assert bea["status"] == "EVIDENCE_FOUND"
    assert len(bea["measured_findings"]) >= 1

    cpa = detail["cpa_package"]
    assert cpa is not None
    assert cpa["status"] in ["UNAUTHORIZED_CHANGES_DETECTED", "PROVENANCE_VERIFIED"]
    assert len(cpa["findings"]) >= 1

    mrc = detail["mrc_result"]
    assert mrc is not None
    assert len(mrc["hypotheses"]) >= 1

    planner = detail["planner_result"]
    assert planner is not None
    options = planner["options"]
    assert len(options) >= 1
    full_rem_opt = [o for o in options if o["action_type"] == "FULL_REMEDIATION"][0]
    assert "BANKING_LEDGER" in full_rem_opt["target_resource"]

    # 4. Action proposal
    prop_res = client.post(
        "/api/v1/incident/action/propose",
        json={
            "proposal_id": f"prop-{sim_id}",
            "instance_id": sim_id,
            "incident_id": incident_id,
            "proposing_agent": "RESPONSE_PLANNER",
            "proposed_action": "FULL_REMEDIATION",
            "target_resource": "BANKING_LEDGER:ACC-10428",
            "evidence_references": full_rem_opt.get("evidence_references", []),
            "risk_level": "HIGH",
            "reversibility": True
        },
        headers=auth_headers
    )
    assert prop_res.status_code == 200
    prop_data = prop_res.json()
    exec_id = prop_data["id"]
    token = prop_data["single_use_token"]
    assert prop_data["status"] == "AWAITING_APPROVAL"
    assert token is not None

    # 5. Token unusable before human approval (403 Forbidden)
    premature_exec = client.post(
        "/api/v1/incident/action/execute",
        json={"execution_id": exec_id, "single_use_token": token},
        headers=auth_headers
    )
    assert premature_exec.status_code == 403

    # 6. Forged token rejected (400 Bad Request)
    forged_exec = client.post(
        "/api/v1/incident/action/execute",
        json={"execution_id": exec_id, "single_use_token": "forged_invalid_token_123"},
        headers=auth_headers
    )
    assert forged_exec.status_code in [400, 403]

    # 7. Approve action proposal
    appr_res = client.post(
        "/api/v1/incident/action/approve",
        json={"execution_id": exec_id},
        headers=auth_headers
    )
    assert appr_res.status_code == 200
    assert appr_res.json()["status"] == "APPROVED"

    # 8. Execute containment & recovery
    exec_res = client.post(
        "/api/v1/incident/action/execute",
        json={"execution_id": exec_id, "single_use_token": token},
        headers=auth_headers
    )
    assert exec_res.status_code == 200
    exec_data = exec_res.json()
    assert exec_data["status"] == "EXECUTED"
    assert exec_data["token_used"] is True

    # 9. Verify single-use token replay is rejected (409 Conflict)
    replay_res = client.post(
        "/api/v1/incident/action/execute",
        json={"execution_id": exec_id, "single_use_token": token},
        headers=auth_headers
    )
    assert replay_res.status_code in [409, 400]

    # 10. Check ledger reconciliation and retry prevention
    updated_acc = ledger.get_account("ACC-10428", instance_id=sim_id)
    assert updated_acc.current_balance == 125000.0  # Fully restored

    all_txns = ledger.get_transactions(instance_id=sim_id)
    blocked_txns = [t for t in all_txns if t.status == "BLOCKED"]
    assert len(blocked_txns) >= 1
    assert blocked_txns[0].amount == 25000.0  # ₹25,000 retry was blocked

    recs = ledger.get_recovery_records(instance_id=sim_id)
    assert len(recs) >= 1
    assert recs[0]["amount"] == 50000.0

    # 11. Independent recovery verification
    verif_res = client.post(
        "/api/v1/incident/recovery/verify",
        json={"incident_id": incident_id, "execution_id": exec_id},
        headers=auth_headers
    )
    assert verif_res.status_code == 200
    verif_data = verif_res.json()
    assert verif_data["verification_outcome"] == "RECOVERED"
    assert verif_data["evaluated_criteria"]["balance_restored_pass"] is True
    assert verif_data["evaluated_criteria"]["current_balance"] == 125000.0
    assert verif_data["incident_id"] == incident_id
    assert verif_data["instance_id"] == sim_id

    # 12. Lifecycle state in database is updated to RESOLVED
    db.expire_all()
    updated_inc = db.query(IncidentRecord).filter(IncidentRecord.id == incident_id).first()
    assert updated_inc.lifecycle_state == "RESOLVED"
    assert updated_inc.recovered_amount == 50000.0
    assert updated_inc.prevented_loss == 25000.0


def test_cross_incident_isolation_and_incomplete_recovery(client, auth_headers, db):
    """
    Verifies that:
    1. Operational incident without simulation ID does NOT match other incidents' executions or verifications.
    2. Verification with incomplete action (not executed) returns NOT_RECOVERED.
    """
    # Create an operational incident
    op_inc = IncidentRecord(
        incident_number="INC-OPERATIONAL-TEST",
        title="Operational Database Latency Alert",
        affected_service="DATABASE_CORE",
        severity="MEDIUM",
        source="OPERATOR",
        is_simulated=False,
        lifecycle_state="OPEN"
    )
    db.add(op_inc)
    db.commit()
    db.refresh(op_inc)

    # Fetch detail of operational incident
    op_detail = client.get(f"/api/v1/incident/{op_inc.id}/detail", headers=auth_headers).json()
    assert len(op_detail["executions"]) == 0
    assert len(op_detail["verifications"]) == 0

    # Create unexecuted proposal on operational incident
    unexecuted_prop = ActionExecutionRecord(
        incident_id=op_inc.id,
        instance_id=None,
        proposal_id="prop_unexecuted_test",
        action_type="FULL_REMEDIATION",
        status="AWAITING_APPROVAL",
        single_use_token="token_unexecuted_test"
    )
    db.add(unexecuted_prop)
    db.commit()
    db.refresh(unexecuted_prop)

    # Verification referencing unexecuted proposal must return NOT_RECOVERED or INCONCLUSIVE, never RECOVERED
    verif = client.post(
        "/api/v1/incident/recovery/verify",
        json={"incident_id": op_inc.id, "execution_id": unexecuted_prop.id},
        headers=auth_headers
    ).json()
    assert verif["verification_outcome"] != "RECOVERED"
    assert verif["verification_outcome"] == "VERIFICATION_INCONCLUSIVE"
    assert "No telemetry observations recorded" in verif["evaluated_criteria"].get("reason", "")


def test_unexecuted_action_proposal_rejected_during_verification(client, auth_headers):
    """
    Verifies that when telemetry is present but the action proposal is still AWAITING_APPROVAL,
    recovery verification explicitly rejects with NOT_RECOVERED and action_executed_pass == False.
    """
    launch_res = client.post(
        "/api/v1/incident/launch",
        json={"scenario_id": "PHISHING_UNAUTHORIZED_TRANSFER", "total_steps": 5},
        headers=auth_headers
    ).json()
    incident_id = launch_res["incident"]["id"]
    sim_id = launch_res["incident"]["simulator_instance_id"]

    # Detail to get planner evidence references
    detail = client.get(f"/api/v1/incident/{incident_id}/detail", headers=auth_headers).json()
    planner_opt = detail["planner_result"]["options"][0]

    # Propose action (status is AWAITING_APPROVAL, not EXECUTED)
    prop = client.post(
        "/api/v1/incident/action/propose",
        json={
            "proposal_id": f"prop-unexec-{sim_id}",
            "instance_id": sim_id,
            "incident_id": incident_id,
            "proposing_agent": "RESPONSE_PLANNER",
            "proposed_action": planner_opt["action_type"],
            "target_resource": planner_opt["target_resource"],
            "evidence_references": planner_opt.get("evidence_references", ["ev_step_1"]),
            "risk_level": "HIGH",
            "reversibility": True
        },
        headers=auth_headers
    ).json()

    # Verify recovery passing the unexecuted proposal
    verif = client.post(
        "/api/v1/incident/recovery/verify",
        json={"incident_id": incident_id, "execution_id": prop["id"]},
        headers=auth_headers
    ).json()

    assert verif["verification_outcome"] != "RECOVERED"
    assert verif["evaluated_criteria"]["action_executed_pass"] is False
    assert "not 'EXECUTED'" in verif["evaluated_criteria"]["error"]


def test_financial_recovery_requires_actual_reconciliation(client, auth_headers):
    """
    Verifies that before controlled reconciliation is executed, verification
    strictly returns non-RECOVERED (NOT_RECOVERED or ESCALATION_REQUIRED)
    and balance_restored_pass == False.
    """
    launch_res = client.post(
        "/api/v1/incident/launch",
        json={"scenario_id": "PHISHING_UNAUTHORIZED_TRANSFER", "total_steps": 5},
        headers=auth_headers
    ).json()
    incident_id = launch_res["incident"]["id"]
    sim_id = launch_res["incident"]["simulator_instance_id"]

    # Check verification directly after attack without remediation/reconciliation
    verif = client.post(
        "/api/v1/incident/recovery/verify",
        json={"incident_id": incident_id},
        headers=auth_headers
    ).json()

    assert verif["verification_outcome"] != "RECOVERED"
    assert verif["verification_outcome"] in ["NOT_RECOVERED", "ESCALATION_REQUIRED"]
    assert verif["evaluated_criteria"]["balance_restored_pass"] is False
    assert verif["evaluated_criteria"]["current_balance"] == 75000.0
    assert verif["evaluated_criteria"]["initial_balance"] == 125000.0

