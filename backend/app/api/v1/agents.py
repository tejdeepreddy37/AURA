"""
AURA Five-Agent API Router
Exposes the active runtime registry containing EXACTLY the five collaborating AI agents:
1. ORCHESTRATOR
2. DATA_INTELLIGENCE
3. ANALYSIS_MODEL_INTELLIGENCE
4. REASONING_DECISION
5. EVIDENCE_OUTCOME
"""
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Body
from sqlalchemy.orm import Session as DbSession

from app.core.database import get_db
from app.core.auth_deps import get_optional_current_user, assert_resource_owner_or_superadmin
from app.models.auth import User
from app.models.dataset import Dataset
from app.services.agents.agent_registry import agent_registry
from app.services.agents.orchestrator_agent import OrchestratorAgent
from app.services.dataset_service import DatasetService
from app.schemas.agent_execution import QueryResponse, NaturalLanguageQueryRequest

router = APIRouter()
orchestrator = OrchestratorAgent()


@router.get("", response_model=List[Dict[str, Any]])
def list_registered_agents(
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> List[Dict[str, Any]]:
    """Returns the exactly five registered runtime agents in AURA."""
    return agent_registry.list_agents()


@router.get("/{agent_id}", response_model=Dict[str, Any])
def get_agent_detail(
    agent_id: str,
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> Dict[str, Any]:
    """Returns details for a registered agent."""
    try:
        agent = agent_registry.get_agent(agent_id.upper())
        return {
            "identifier": agent_id.upper(),
            "name": getattr(agent, "name", agent_id),
            "description": getattr(agent, "description", ""),
            "status": "ACTIVE",
        }
    except KeyError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent '{agent_id}' is not in the active AURA runtime registry."
        )


@router.post("/orchestrate", response_model=QueryResponse)
def orchestrate_task(
    payload: NaturalLanguageQueryRequest,
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> QueryResponse:
    """Invokes the Orchestrator agent to coordinate a multi-agent analytical workflow."""
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id).first()
    if ds:
        assert_resource_owner_or_superadmin(db, ds.user_id, current_user, "dataset")
    try:
        df = DatasetService.get_dataframe(payload.dataset_id, version_id=payload.dataset_version_id, db=db)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    v_id = payload.dataset_version_id or "v1"
    return orchestrator.execute_workflow(
        df=df,
        objective=payload.query,
        dataset_id=payload.dataset_id,
        version_id=v_id,
        auto_all=payload.auto_execute_all,
    )
