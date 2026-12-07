"""
Test Suite: AURA Exact Five Agents Runtime Registry
Verifies that the active runtime registry contains EXACTLY the five required agents:
1. ORCHESTRATOR
2. DATA_INTELLIGENCE
3. ANALYSIS_MODEL_INTELLIGENCE
4. REASONING_DECISION
5. EVIDENCE_OUTCOME
And rejects unknown, cyber, or legacy agent identifiers.
"""
import pytest
from app.schemas.agent_execution import AgentIdentifier
from app.services.agents.agent_registry import agent_registry


def test_registry_contains_exactly_five_agents():
    """Verify runtime registry has exactly five registered agents."""
    agents = agent_registry.list_agents()
    assert len(agents) == 5
    assert agent_registry.count() == 5

    agent_ids = {a["identifier"] for a in agents}
    expected_ids = {
        AgentIdentifier.ORCHESTRATOR.value,
        AgentIdentifier.DATA_INTELLIGENCE.value,
        AgentIdentifier.ANALYSIS_MODEL_INTELLIGENCE.value,
        AgentIdentifier.REASONING_DECISION.value,
        AgentIdentifier.EVIDENCE_OUTCOME.value,
    }
    assert agent_ids == expected_ids


def test_get_each_agent_successfully():
    """Verify each of the 5 agents can be retrieved and has correct attributes."""
    for expected_id in [
        "ORCHESTRATOR",
        "DATA_INTELLIGENCE",
        "ANALYSIS_MODEL_INTELLIGENCE",
        "REASONING_DECISION",
        "EVIDENCE_OUTCOME",
    ]:
        agent = agent_registry.get_agent(expected_id)
        assert agent is not None
        assert agent.name == expected_id
        assert hasattr(agent, "description")
        assert len(agent.description) > 5


def test_unknown_or_cyber_agent_rejected():
    """Verify legacy cyber agents are not in the active registry and raise KeyError."""
    for cyber_id in [
        "BEHAVIORAL_EVIDENCE_AGENT",
        "CHANGE_PROVENANCE_AGENT",
        "MISSION_RECOVERY_COORDINATOR",
        "ATTACKER_SIMULATOR",
        "UNKNOWN_AGENT",
    ]:
        with pytest.raises(KeyError):
            agent_registry.get_agent(cyber_id)
