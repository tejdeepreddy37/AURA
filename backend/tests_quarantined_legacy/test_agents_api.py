import os
"""
Unit Tests for Agents API Endpoints & Audit Log Redaction
"""
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def _get_admin_token():
    login_res = client.post("/api/v1/auth/login", json={
        "email": "admin@aura.local",
        "password": os.getenv("AURA_SUPERADMIN_PASSWORD", "AuraAdminDev2026!")
    })
    return login_res.json()["access_token"]


def test_list_active_instances_endpoint():
    token = _get_admin_token()
    res = client.get("/api/v1/agents/instances", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert isinstance(res.json(), list)


def test_evidence_agent_analyze_endpoint():
    token = _get_admin_token()
    payload = {
        "instance_id": "sim_test_api_01",
        "window_size": 5,
        "min_required_observations": 2
    }
    res = client.post("/api/v1/agents/evidence/analyze", headers={"Authorization": f"Bearer {token}"}, json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["instance_id"] == "sim_test_api_01"
    assert "status" in data


def test_provenance_agent_analyze_endpoint():
    token = _get_admin_token()
    payload = {
        "instance_id": "sim_test_api_01",
        "window_size": 5,
        "min_required_observations": 2
    }
    res = client.post("/api/v1/agents/provenance/analyze", headers={"Authorization": f"Bearer {token}"}, json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["instance_id"] == "sim_test_api_01"
    assert "status" in data


def test_mission_coordinator_endpoint():
    token = _get_admin_token()
    payload = {
        "mission_id": "m_api_test_1",
        "instance_id": "sim_test_api_01",
        "window_size": 5,
        "min_required_observations": 2
    }
    res = client.post("/api/v1/agents/mission/coordinate", headers={"Authorization": f"Bearer {token}"}, json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["mission_id"] == "m_api_test_1"
    assert "status" in data


def test_audit_logs_sensitive_key_redaction():
    token = _get_admin_token()
    # Log an audit event with sensitive details via DB
    from app.core.database import SessionLocal
    from app.services.session_service import SessionService
    from app.services.audit_service import AuditService

    with SessionLocal() as db:
        sess = SessionService.create_session(db)
        AuditService.log_event(
            db=db,
            event_type="TEST_SENSITIVE_REDACTION",
            session_id=sess.id,
            action_status="SUCCESS",
            details_json={
                "username": "testuser",
                "password": "SecretPassword123!",
                "reset_token": "token_abc_123",
                "nested": {
                    "access_token": "secret_jwt_token",
                    "safe_field": "visible_value"
                }
            }
        )

    res = client.get("/api/v1/governance/audit-logs", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    logs = res.json()

    event = next((l for l in logs if l["event_type"] == "TEST_SENSITIVE_REDACTION"), None)
    assert event is not None
    details = event["details_json"]
    assert details["username"] == "testuser"
    assert details["password"] == "[REDACTED]"
    assert details["reset_token"] == "[REDACTED]"
    assert details["nested"]["access_token"] == "[REDACTED]"
    assert details["nested"]["safe_field"] == "visible_value"


def test_response_planner_endpoint():
    token = _get_admin_token()
    payload = {
        "plan_id": "p_api_test_1",
        "instance_id": "sim_test_api_01",
        "window_size": 5,
        "min_required_observations": 2
    }
    res = client.post("/api/v1/agents/planner/plan", headers={"Authorization": f"Bearer {token}"}, json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["plan_id"] == "p_api_test_1"
    assert data["instance_id"] == "sim_test_api_01"
    assert "status" in data
    assert "options" in data


def test_e2e_simulator_to_multi_agent_pipeline():
    """End-to-End Integration Test: Runs a real controlled AttackerSimulator scenario, records telemetry,

    and queries all 4 agents (BEA, CPA, MRC, Response Planner) via API endpoints.
    """
    from app.schemas.attacker import LatencySpikeAlphaConfig
    from app.services.simulation.attacker_simulator import AttackerSimulator
    from app.services.simulation.telemetry_history import get_telemetry_history_provider

    # Step 1: Run real simulator scenario and populate history
    history = get_telemetry_history_provider()
    sim = AttackerSimulator(LatencySpikeAlphaConfig(total_steps=5))
    history.record_step(sim.start())
    for _ in range(4):
        history.record_step(sim.step())

    instance_id = sim.instance_id
    token = _get_admin_token()

    # Step 2: Verify instance listed via API
    res_inst = client.get("/api/v1/agents/instances", headers={"Authorization": f"Bearer {token}"})
    assert res_inst.status_code == 200
    assert instance_id in res_inst.json()

    # Step 3: Analyze BEA via API
    res_bea = client.post("/api/v1/agents/evidence/analyze", headers={"Authorization": f"Bearer {token}"}, json={
        "instance_id": instance_id,
        "window_size": 5,
        "min_required_observations": 2
    })
    assert res_bea.status_code == 200
    bea_data = res_bea.json()
    assert bea_data["status"] == "EVIDENCE_FOUND"
    assert len(bea_data["measured_findings"]) >= 1

    # Step 4: Analyze CPA via API
    res_cpa = client.post("/api/v1/agents/provenance/analyze", headers={"Authorization": f"Bearer {token}"}, json={
        "instance_id": instance_id,
        "window_size": 5,
        "min_required_observations": 2
    })
    assert res_cpa.status_code == 200
    cpa_data = res_cpa.json()
    assert "status" in cpa_data

    # Step 5: Coordinate MRC via API
    res_mrc = client.post("/api/v1/agents/mission/coordinate", headers={"Authorization": f"Bearer {token}"}, json={
        "mission_id": f"m_e2e_{instance_id}",
        "instance_id": instance_id,
        "window_size": 5,
        "min_required_observations": 2
    })
    assert res_mrc.status_code == 200
    mrc_data = res_mrc.json()
    assert "status" in mrc_data
    assert len(mrc_data["hypotheses"]) >= 1

    # Step 6: Generate Response Plan via API
    res_plan = client.post("/api/v1/agents/planner/plan", headers={"Authorization": f"Bearer {token}"}, json={
        "plan_id": f"p_e2e_{instance_id}",
        "instance_id": instance_id,
        "window_size": 5,
        "min_required_observations": 2
    })
    assert res_plan.status_code == 200
    plan_data = res_plan.json()
    assert plan_data["status"] == "OPTIONS_GENERATED"
    assert len(plan_data["options"]) == 2

    # Verify governance boundaries in options
    canary_opt = next(o for o in plan_data["options"] if o["action_type"] == "CANARY_PROBE")
    assert canary_opt["executable"] is True
    assert canary_opt["requires_human_approval"] is False

    remed_opt = next(o for o in plan_data["options"] if o["action_type"] == "FULL_REMEDIATION")
    assert remed_opt["executable"] is False
    assert remed_opt["requires_human_approval"] is True


def test_run_simulator_scenario_endpoint():
    """Test launching a controlled simulator scenario via POST /api/v1/agents/simulator/run."""
    token = _get_admin_token()
    res = client.post("/api/v1/agents/simulator/run", headers={"Authorization": f"Bearer {token}"}, json={
        "scenario_id": "LATENCY_SPIKE_ALPHA",
        "total_steps": 5,
        "max_latency_spike_ms": 1500.0
    })
    assert res.status_code == 200
    data = res.json()
    assert "instance_id" in data
    assert data["scenario_id"] == "LATENCY_SPIKE_ALPHA"
    assert data["total_steps"] == 5
    assert data["status"] == "COMPLETED"

    # Verify canonical instance ID appears in GET /api/v1/agents/instances
    res_list = client.get("/api/v1/agents/instances", headers={"Authorization": f"Bearer {token}"})
    assert res_list.status_code == 200
    assert data["instance_id"] in res_list.json()


def test_unknown_instance_id_returns_insufficient_evidence_status():
    """Test that requesting an unknown/unrecorded instance ID returns HTTP 200 with INSUFFICIENT_EVIDENCE status."""
    token = _get_admin_token()
    res = client.post("/api/v1/agents/planner/plan", headers={"Authorization": f"Bearer {token}"}, json={
        "plan_id": "p_unknown_1",
        "instance_id": "sim_unknown_non_existent_99999",
        "window_size": 5,
        "min_required_observations": 2
    })
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "INSUFFICIENT_EVIDENCE"
    assert data["options"] == []


def test_unauthenticated_request_returns_401():
    """Test that requests without valid Authorization header return 401 UNAUTHORIZED."""
    res = client.get("/api/v1/agents/instances")
    assert res.status_code == 401



