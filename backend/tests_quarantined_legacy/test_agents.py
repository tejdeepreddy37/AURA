import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.schemas.agent import AgentType

client = TestClient(app)

def test_registry_contains_canonical_specialists_and_no_retired_agents():
    from app.services.mission.specialist_registry import SPECIALIST_REGISTRY
    from app.models.mission import SpecialistAgentType

    # Canonical specialist registry contains the current specialist roles plus Mission Coordinator
    expected_specialists = {
        SpecialistAgentType.MISSION_COORDINATOR,
        SpecialistAgentType.DATA_RELIABILITY,
        SpecialistAgentType.MODEL_INTELLIGENCE,
        SpecialistAgentType.SYSTEMS_PIPELINE,
        SpecialistAgentType.INTERVENTION_VERIFICATION,
    }
    assert set(SPECIALIST_REGISTRY.keys()) == expected_specialists

    # Verify no retired/legacy agent identities are present in specialist registry
    specialist_names = {s.value for s in SPECIALIST_REGISTRY.keys()}
    retired_identities = {
        "ORCHESTRATOR", "REASONING_DECISION",
        "DATA_INTELLIGENCE", "ANALYSIS_MODEL_INTELLIGENCE", "EVIDENCE_OUTCOME",
        "UNDERSTANDING", "QUALITY", "FEATURE",
        "ANALYTICS", "ML", "EXPLAINABILITY", "DECISION",
        "EVIDENCE_VALIDATION", "REASONING", "REPORT"
    }
    assert not (specialist_names & retired_identities)

    # Legacy /agents/registry endpoint returns empty as retired agent identity layer is deactivated
    resp = client.get("/api/v1/agents/registry")
    assert resp.status_code == 200
    assert resp.json() == []

def test_legacy_agent_lookup_rejected():
    legacy_types = [
        "ORCHESTRATOR", "REASONING_DECISION",
        "DATA_INTELLIGENCE", "ANALYSIS_MODEL_INTELLIGENCE", "EVIDENCE_OUTCOME",
        "UNDERSTANDING", "QUALITY", "FEATURE",
        "ANALYTICS", "ML", "EXPLAINABILITY", "DECISION",
        "EVIDENCE_VALIDATION", "REASONING", "REPORT"
    ]
    for leg in legacy_types:
        resp = client.get(f"/api/v1/agents/registry/{leg}")
        assert resp.status_code == 404, f"Retired agent {leg} should return 404"

def test_get_individual_agent_metadata():
    from app.services.mission.specialist_registry import SPECIALIST_REGISTRY

    # Verify canonical specialists have complete metadata
    for spec_type, spec in SPECIALIST_REGISTRY.items():
        assert spec.agent_type == spec_type
        assert len(spec.name) > 0
        assert len(spec.role_description) > 0
        assert isinstance(spec.supported_tools, list)

    # Verify retired agent identities cannot be queried via API
    for agent_type in [
        AgentType.ORCHESTRATOR,
        AgentType.REASONING_DECISION
    ]:
        resp = client.get(f"/api/v1/agents/registry/{agent_type.value}")
        assert resp.status_code == 404


def test_canonical_status_contract():
    from app.schemas.agent import AgentRunStatus, AgentExecutionStatus
    from app.models.agent import AgentRunStatus as ModelRunStatus
    
    # Verify canonical backend status enum values
    assert AgentRunStatus.COMPLETED.value == "COMPLETED"
    assert AgentRunStatus.RUNNING.value == "RUNNING"
    assert AgentRunStatus.QUEUED.value == "QUEUED"
    assert AgentRunStatus.FAILED.value == "FAILED"
    assert AgentRunStatus.SKIPPED.value == "SKIPPED"
    assert AgentRunStatus.BLOCKED.value == "BLOCKED"
    assert AgentRunStatus.CANCELLED.value == "CANCELLED"
    
    assert ModelRunStatus.COMPLETED.value == "COMPLETED"
    assert AgentExecutionStatus.COMPLETED.value == "COMPLETED"
