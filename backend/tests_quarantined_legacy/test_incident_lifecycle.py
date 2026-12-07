"""
Tests for AURA Incident Lifecycle, Controlled Action Execution, and Independent Recovery Verification.
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import SessionLocal, engine, Base
from app.models.auth import User, Role, UserRole, RoleName
from app.services.auth_service import AuthService, hash_password, create_jwt_token
from app.services.simulation.telemetry_history import get_telemetry_history_provider


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    provider = get_telemetry_history_provider()
    provider.clear()
    yield
    provider.clear()


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def test_user(client):
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == "incident_operator@aura.internal").first()
        if not user:
            user = User(
                email="incident_operator@aura.internal",
                full_name="Incident Operator",
                password_hash=hash_password("SecurePass123!"),
                is_active=True,
            )
            db.add(user)
            db.commit()
            db.refresh(user)

            # Assign Analyst role
            role = db.query(Role).filter(Role.name == RoleName.ANALYST.value).first()
            if role:
                ur = UserRole(user_id=user.id, role_id=role.id)
                db.add(ur)
                db.commit()

        # Generate JWT token
        token = create_jwt_token({"sub": user.id, "email": user.email})
        return {"user": user, "token": token, "headers": {"Authorization": f"Bearer {token}"}}
    finally:
        db.close()


def test_launch_incident_scenario(client, test_user):
    resp = client.post(
        "/api/v1/incident/launch",
        json={"scenario_id": "LATENCY_SPIKE_ALPHA", "total_steps": 5, "max_latency_spike_ms": 250.0},
        headers=test_user["headers"],
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["incident"]["instance_id"].startswith("sim_")
    assert data["incident"]["scenario_id"] == "LATENCY_SPIKE_ALPHA"
    assert data["incident"]["lifecycle_state"] == "ACTIVE"
    assert data["current_telemetry"] is not None
    assert len(data["executions"]) == 0
    assert len(data["verifications"]) == 0


def test_propose_and_execute_canary_probe(client, test_user):
    # 1. Launch incident
    launch_resp = client.post(
        "/api/v1/incident/launch",
        json={"scenario_id": "LATENCY_SPIKE_ALPHA", "total_steps": 5},
        headers=test_user["headers"],
    )
    instance_id = launch_resp.json()["incident"]["instance_id"]

    # 2. Propose CANARY_PROBE
    prop_resp = client.post(
        "/api/v1/incident/action/propose",
        json={
            "instance_id": instance_id,
            "proposal_id": "prop_canary_01",
            "proposing_agent": "MISSION_RECOVERY_COORDINATOR",
            "proposed_action": "CANARY_PROBE",
            "target_resource": "gw_alpha_primary",
            "evidence_references": ["ev_bea_101"],
            "risk_level": "LOW",
            "reversibility": True,
        },
        headers=test_user["headers"],
    )
    assert prop_resp.status_code == 200, f"Error response: {prop_resp.json()}"
    prop_data = prop_resp.json()
    execution_id = prop_data["id"]
    token = prop_data["single_use_token"]
    assert prop_data["status"] == "APPROVED"  # Pre-authorized CANARY_PROBE
    assert prop_data["token_used"] is False

    # 3. Execute CANARY_PROBE
    exec_resp = client.post(
        "/api/v1/incident/action/execute",
        json={"execution_id": execution_id, "single_use_token": token},
        headers=test_user["headers"],
    )
    assert exec_resp.status_code == 200
    exec_data = exec_resp.json()
    assert exec_data["status"] == "EXECUTED"
    assert exec_data["token_used"] is True
    assert exec_data["pre_action_telemetry"] is not None
    assert exec_data["post_action_telemetry"] is not None

    # 4. Attempt token reuse (Must fail with 409 CONFLICT)
    reuse_resp = client.post(
        "/api/v1/incident/action/execute",
        json={"execution_id": execution_id, "single_use_token": token},
        headers=test_user["headers"],
    )
    assert reuse_resp.status_code == 409
    assert "token has already been consumed" in reuse_resp.json()["detail"].lower()


def test_full_remediation_human_approval_workflow(client, test_user):
    # 1. Launch incident
    launch_resp = client.post(
        "/api/v1/incident/launch",
        json={"scenario_id": "LATENCY_SPIKE_ALPHA", "total_steps": 5},
        headers=test_user["headers"],
    )
    instance_id = launch_resp.json()["incident"]["instance_id"]

    # 2. Propose FULL_REMEDIATION (Requires human approval)
    prop_resp = client.post(
        "/api/v1/incident/action/propose",
        json={
            "instance_id": instance_id,
            "proposal_id": "prop_remediate_01",
            "proposing_agent": "RESPONSE_PLANNER",
            "proposed_action": "FULL_REMEDIATION",
            "target_resource": "gw_alpha_primary",
            "evidence_references": ["ev_bea_101", "prov_cpa_202"],
            "risk_level": "HIGH",
            "reversibility": True,
        },
        headers=test_user["headers"],
    )
    assert prop_resp.status_code == 200
    prop_data = prop_resp.json()
    execution_id = prop_data["id"]
    token = prop_data["single_use_token"]
    assert prop_data["status"] == "AWAITING_APPROVAL"

    # 3. Attempt execution before approval (Must fail with 403 FORBIDDEN)
    unapp_exec = client.post(
        "/api/v1/incident/action/execute",
        json={"execution_id": execution_id, "single_use_token": token},
        headers=test_user["headers"],
    )
    assert unapp_exec.status_code == 403

    # 4. Human operator approves proposal
    app_resp = client.post(
        "/api/v1/incident/action/approve",
        json={"execution_id": execution_id},
        headers=test_user["headers"],
    )
    assert app_resp.status_code == 200
    assert app_resp.json()["status"] == "APPROVED"

    # 5. Execute FULL_REMEDIATION
    exec_resp = client.post(
        "/api/v1/incident/action/execute",
        json={"execution_id": execution_id, "single_use_token": token},
        headers=test_user["headers"],
    )
    assert exec_resp.status_code == 200
    assert exec_resp.json()["status"] == "EXECUTED"

    # 6. Trigger independent recovery verification
    verify_resp = client.post(
        "/api/v1/incident/recovery/verify",
        json={"instance_id": instance_id, "execution_id": execution_id},
        headers=test_user["headers"],
    )
    assert verify_resp.status_code == 200
    verify_data = verify_resp.json()
    assert verify_data["verification_outcome"] == "RECOVERED"
    assert verify_data["evaluated_criteria"]["success_rate_pass"] is True
    assert verify_data["evaluated_criteria"]["latency_pass"] is True
    assert verify_data["evaluated_criteria"]["stale_fraction_pass"] is True

    # 7. Check full lifecycle endpoint
    lc_resp = client.get(
        f"/api/v1/incident/{instance_id}/lifecycle",
        headers=test_user["headers"],
    )
    assert lc_resp.status_code == 200
    lc_data = lc_resp.json()
    assert lc_data["incident"]["lifecycle_state"] == "RESOLVED"
    assert len(lc_data["executions"]) == 1
    assert len(lc_data["verifications"]) == 1
