import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.services.agents.agent_registry import AgentRegistry
from app.schemas.agent_execution import AgentIdentifier

client = TestClient(app)

def test_cyber_incident_endpoints_decommissioned():
    # Attempting to call legacy incident endpoints should return 404
    resp = client.get("/api/v1/incident/")
    assert resp.status_code == 404

    resp_sim = client.get("/api/v1/simulator/status")
    assert resp_sim.status_code == 404

def test_five_agents_registry_strictly_five():
    registry = AgentRegistry()
    registered = registry.list_agents()
    assert len(registered) == 5

    names = {a["identifier"] for a in registered}
    expected = {
        AgentIdentifier.ORCHESTRATOR.value,
        AgentIdentifier.DATA_INTELLIGENCE.value,
        AgentIdentifier.ANALYSIS_MODEL_INTELLIGENCE.value,
        AgentIdentifier.REASONING_DECISION.value,
        AgentIdentifier.EVIDENCE_OUTCOME.value,
    }
    assert names == expected

    # Verify no cyber agents exist in the registry
    assert "BEA" not in names
    assert "CPA" not in names
    assert "MRC" not in names
    assert "RESPONSE_PLANNER" not in names
