import os
"""
AURA Scenario Launch & Discovery Integration Tests

Verifies canonical scenario launch, simulator instance generation,
instance discovery listing, telemetry recording, agent analysis,
unknown scenario rejection, and unauthenticated protection.
"""
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

@pytest.fixture
def auth_header():
    res = client.post("/api/v1/auth/login", json={
        "email": "admin@aura.local",
        "password": os.getenv("AURA_SUPERADMIN_PASSWORD", "AuraAdminDev2026!")
    })
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_unauthenticated_launch_rejected():
    res = client.post("/api/v1/agents/simulator/run", json={
        "scenario_id": "LATENCY_SPIKE_ALPHA",
        "total_steps": 5
    })
    assert res.status_code == 401


def test_unknown_scenario_rejected(auth_header):
    res = client.post("/api/v1/agents/simulator/run", json={
        "scenario_id": "INVALID_UNKNOWN_SCENARIO",
        "total_steps": 5
    }, headers=auth_header)
    assert res.status_code in (400, 422)


def test_canonical_launch_all_preexisting_scenarios(auth_header):
    scenarios = [
        "LATENCY_SPIKE_ALPHA",
        "ERROR_BURST_BETA",
        "GATEWAY_DEGRADATION_CASCADE",
        "TRAFFIC_HIJACK_STALE",
    ]

    for scenario_id in scenarios:
        # 1. Launch scenario
        launch_res = client.post("/api/v1/agents/simulator/run", json={
            "scenario_id": scenario_id,
            "total_steps": 5
        }, headers=auth_header)
        assert launch_res.status_code == 200
        data = launch_res.json()

        # 2. Check returned instance ID
        instance_id = data.get("instance_id")
        assert instance_id is not None
        assert instance_id.startswith("sim_")
        assert data.get("status") == "COMPLETED"
        assert data.get("evaluated_observation_count") == 5

        # 3. Verify returned ID appears in instance-list endpoint
        inst_res = client.get("/api/v1/agents/instances", headers=auth_header)
        assert inst_res.status_code == 200
        instances_list = inst_res.json()
        assert instance_id in instances_list

        # 4. Verify BEA agent can analyze that exact ID
        bea_res = client.post("/api/v1/agents/evidence/analyze", json={
            "instance_id": instance_id
        }, headers=auth_header)
        assert bea_res.status_code == 200
        bea_data = bea_res.json()
        assert bea_data["instance_id"] == instance_id
        assert bea_data["evaluated_observation_count"] == 5

        # 5. Verify CPA agent can analyze that exact ID
        cpa_res = client.post("/api/v1/agents/provenance/analyze", json={
            "instance_id": instance_id
        }, headers=auth_header)
        assert cpa_res.status_code == 200
        cpa_data = cpa_res.json()
        assert cpa_data["instance_id"] == instance_id

        # 6. Verify MRC agent can coordinate mission for that exact ID
        mrc_res = client.post("/api/v1/agents/mission/coordinate", json={
            "mission_id": f"m_{instance_id}",
            "instance_id": instance_id
        }, headers=auth_header)
        assert mrc_res.status_code == 200
        mrc_data = mrc_res.json()
        assert mrc_data["instance_id"] == instance_id

        # 7. Verify Response Planner can synthesize plan for that exact ID
        plan_res = client.post("/api/v1/agents/planner/plan", json={
            "plan_id": f"p_{instance_id}",
            "instance_id": instance_id
        }, headers=auth_header)
        assert plan_res.status_code == 200
        plan_data = plan_res.json()
        assert plan_data["instance_id"] == instance_id
        if scenario_id in ("LATENCY_SPIKE_ALPHA", "GATEWAY_DEGRADATION_CASCADE", "TRAFFIC_HIJACK_STALE"):
            assert len(plan_data["options"]) > 0
