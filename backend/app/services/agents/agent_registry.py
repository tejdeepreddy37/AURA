"""
AURA Five-Agent Runtime Registry
Guarantees that active runtime registry contains EXACTLY the five required agents.
"""
from typing import Dict, Any, List
from app.schemas.agent_execution import AgentIdentifier
from app.services.agents.orchestrator_agent import OrchestratorAgent
from app.services.agents.data_intelligence_agent import DataIntelligenceAgent
from app.services.agents.analysis_model_intelligence_agent import AnalysisModelIntelligenceAgent
from app.services.agents.reasoning_decision_agent import ReasoningDecisionAgent
from app.services.agents.evidence_outcome_agent import EvidenceOutcomeAgent


class AgentRegistry:
    _AGENTS: Dict[str, Any] = {
        AgentIdentifier.ORCHESTRATOR.value: OrchestratorAgent(),
        AgentIdentifier.DATA_INTELLIGENCE.value: DataIntelligenceAgent(),
        AgentIdentifier.ANALYSIS_MODEL_INTELLIGENCE.value: AnalysisModelIntelligenceAgent(),
        AgentIdentifier.REASONING_DECISION.value: ReasoningDecisionAgent(),
        AgentIdentifier.EVIDENCE_OUTCOME.value: EvidenceOutcomeAgent(),
    }

    @classmethod
    def get_agent(cls, identifier: str) -> Any:
        if identifier not in cls._AGENTS:
            raise KeyError(f"Agent '{identifier}' is not registered in the active AURA runtime registry.")
        return cls._AGENTS[identifier]

    @classmethod
    def list_agents(cls) -> List[Dict[str, Any]]:
        """Returns structured metadata for all registered runtime agents."""
        return [
            {
                "identifier": k,
                "name": getattr(v, "name", k),
                "description": getattr(v, "description", ""),
                "status": "ACTIVE",
            }
            for k, v in cls._AGENTS.items()
        ]

    @classmethod
    def count(cls) -> int:
        return len(cls._AGENTS)


# Singleton instance
agent_registry = AgentRegistry()
