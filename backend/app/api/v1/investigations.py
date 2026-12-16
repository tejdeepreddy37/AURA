"""
AURA Investigation API Router
Provides REST endpoints to:
1. Start an adaptive, evidence-grounded investigation (POST /start)
2. Retrieve an existing investigation by ID (GET /{investigation_id})
3. Fetch schema-grounded investigation suggestions (POST /suggestions)
"""
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Body
from sqlalchemy.orm import Session as DbSession

from app.core.database import get_db
from app.core.auth_deps import get_optional_current_user, assert_resource_owner_or_superadmin
from app.models.auth import User, RoleName
from app.services.auth_service import AuthService
from app.schemas.investigation import (
    InvestigationStatus,
    InvestigationRequest,
    InvestigationResponse,
    InvestigationSuggestion,
    InvestigationStateTransition,
)
from app.schemas.question_understanding import (
    QuestionUnderstandingRequest,
    QuestionUnderstandingResponse,
)
from app.schemas.analytical_plan import (
    AnalyticalPlanRequest,
    AnalyticalPlan,
)
from app.schemas.workflow import WorkflowInvestigationView
from app.schemas.discovery import DiscoveryOpportunityProfile
from app.services.investigation_service import InvestigationService
from app.services.dataset_service import DatasetService
from app.services.question_understanding_service import QuestionUnderstandingService
from app.services.dataset_intelligence_service import DatasetIntelligenceService
from app.services.analytical_planning_service import AnalyticalPlanningService

router = APIRouter()


@router.post("/understand", response_model=QuestionUnderstandingResponse)
def understand_question_endpoint(
    payload: QuestionUnderstandingRequest,
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> QuestionUnderstandingResponse:
    """
    Translates natural-language analytical questions into structured understanding specifications
    grounded in Mission 3 Dataset Intelligence.
    Detects intent, maps variables, assesses feasibility, detects ambiguities, and flags causal limits.
    """
    try:
        df = DatasetService.get_dataframe(payload.dataset_id, version_id=payload.version_id, db=db)
    except KeyError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{payload.dataset_id}' not found."
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to load dataset: {str(e)}"
        )

    try:
        return QuestionUnderstandingService.understand_question(
            question=payload.question,
            dataset_id=payload.dataset_id,
            df=df,
            version_id=payload.version_id,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Question understanding failed: {str(e)}"
        )


@router.post("/plan", response_model=AnalyticalPlan)
def plan_investigation_endpoint(
    payload: AnalyticalPlanRequest,
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> AnalyticalPlan:
    """
    Synthesizes a scientifically defensible, minimum sufficient, capability-verified
    analytical investigation plan based on M3 Dataset Intelligence and M4 Question Understanding.
    """
    try:
        df = DatasetService.get_dataframe(payload.dataset_id, version_id=payload.version_id, db=db)
    except KeyError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{payload.dataset_id}' not found."
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to load dataset: {str(e)}"
        )

    try:
        profile = DatasetIntelligenceService.generate_intelligence_profile(
            df=df,
            dataset_id=payload.dataset_id,
            version_id=payload.version_id,
            use_cache=not payload.force_refresh,
        )
        q_res = QuestionUnderstandingService.understand_question(
            question=payload.question,
            dataset_id=payload.dataset_id,
            df=df,
            version_id=payload.version_id,
            force_refresh=payload.force_refresh,
        )
        return AnalyticalPlanningService.generate_plan(
            profile=profile,
            question_res=q_res,
            constraints=payload.constraints,
            force_refresh=payload.force_refresh,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Analytical planning failed: {str(e)}"
        )


@router.post("/start", response_model=InvestigationResponse)
def start_investigation(
    payload: InvestigationRequest,
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> InvestigationResponse:
    """
    Initiates a bounded, task-dependent multi-agent investigation over a dataset version.
    Coordinates the 5 canonical agents to evaluate hypotheses and compile an auditable Decision Brief.
    """
    user_id = current_user.id if current_user else None

    try:
        return InvestigationService.execute_investigation(
            request=payload,
            db=db,
            user_id=user_id
        )
    except KeyError as ke:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(ke)
        )
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(ve)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Investigation failed unexpectedly: {str(e)}"
        )


@router.get("", response_model=List[InvestigationResponse])
@router.get("/", response_model=List[InvestigationResponse])
def list_investigations(
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> List[InvestigationResponse]:
    """Lists active and persisted investigations scoped to the authenticated user (or all for SUPER_ADMIN)."""
    all_invs = InvestigationService.list_investigations()
    if current_user is None:
        return [inv for inv in all_invs if getattr(inv, "user_id", None) is None]
    roles = AuthService.get_user_roles(db, current_user.id)
    if RoleName.SUPER_ADMIN.value in roles:
        return all_invs
    return [
        inv for inv in all_invs
        if getattr(inv, "user_id", None) in (None, current_user.id)
    ]


@router.get("/{investigation_id}", response_model=InvestigationResponse)
def get_investigation_detail(
    investigation_id: str,
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> InvestigationResponse:
    """Fetches full execution state, timeline, evidence items, and Decision Brief for an investigation."""
    investigation = InvestigationService.get_investigation(investigation_id)
    if not investigation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Investigation '{investigation_id}' not found."
        )
    _check_investigation_access(db, investigation, current_user)
    return investigation


@router.post("/suggestions", response_model=List[InvestigationSuggestion])
def get_investigation_suggestions(
    payload: Dict[str, Any] = Body(...),
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> List[InvestigationSuggestion]:
    """Generates schema-grounded investigation suggestions from actual dataset columns and profiles."""
    dataset_id = payload.get("dataset_id")
    version_id = payload.get("version_id")

    if not dataset_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing required field 'dataset_id'"
        )

    try:
        df = DatasetService.get_dataframe(dataset_id, version_id=version_id, db=db)
    except KeyError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{dataset_id}' not found."
        )

    dataset_name = "Dataset"
    if db:
        from app.models.dataset import Dataset
        ds_rec = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        if ds_rec:
            dataset_name = ds_rec.name

    return InvestigationService.generate_suggestions(df, dataset_name=dataset_name)


@router.post("/{investigation_id}/cancel", response_model=InvestigationResponse)
def cancel_investigation_endpoint(
    investigation_id: str,
    payload: Dict[str, Any] = Body(default_factory=dict),
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> InvestigationResponse:
    """Cancels an active investigation, halting further step execution and logging the reason."""
    existing = InvestigationService.get_investigation(investigation_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Investigation '{investigation_id}' not found."
        )
    _check_investigation_access(db, existing, current_user)
    reason = payload.get("reason", "User requested cancellation")
    inv = InvestigationService.cancel_investigation(investigation_id, reason=reason)
    if not inv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Investigation '{investigation_id}' not found."
        )
    return inv


@router.post("/{investigation_id}/replay", response_model=InvestigationResponse)
def replay_investigation_endpoint(
    investigation_id: str,
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> InvestigationResponse:
    """Executes a deterministic replay of a previous investigation with identical seed and inputs."""
    existing = InvestigationService.get_investigation(investigation_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Investigation '{investigation_id}' not found."
        )
    _check_investigation_access(db, existing, current_user)
    try:
        return InvestigationService.replay_investigation(investigation_id, db=db)
    except KeyError as ke:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(ke)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Replay failed: {str(e)}"
        )


@router.get("/{investigation_id}/state-history", response_model=List[InvestigationStateTransition])
def get_investigation_state_history_endpoint(
    investigation_id: str,
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> List[InvestigationStateTransition]:
    """Retrieves the chronological state machine lifecycle transitions for an investigation."""
    inv = InvestigationService.get_investigation(investigation_id)
    if not inv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Investigation '{investigation_id}' not found."
        )
    _check_investigation_access(db, inv, current_user)
    return inv.state_history


@router.post("/adaptive/start", response_model=InvestigationResponse)
def start_adaptive_investigation_endpoint(
    payload: InvestigationRequest,
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> InvestigationResponse:
    """
    Mission 6: Initiates a controlled, evidence-driven adaptive analytical investigation.
    Executes M5 plan steps, evaluates empirical outputs, records causality traces,
    and synthesizes an evidence-grounded final brief.
    """
    user_id = current_user.id if current_user else None
    try:
        from app.services.adaptive_investigation_engine import AdaptiveInvestigationEngine
        resp = AdaptiveInvestigationEngine.run_investigation(payload, db=db, user_id=user_id)
        InvestigationService._ACTIVE_INVESTIGATIONS[resp.investigation_id] = resp
        InvestigationService.save_investigation_to_disk(resp)
        return resp
    except KeyError as ke:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ke))
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Adaptive investigation failed: {str(e)}"
        )


def _check_investigation_access(db: DbSession, inv: InvestigationResponse, current_user: Optional[User]) -> None:
    inv_user_id = getattr(inv, "user_id", None)
    assert_resource_owner_or_superadmin(db, inv_user_id, current_user, "investigation")


@router.get("/{investigation_id}/evidence-ledger", response_model=List[Dict[str, Any]])
def get_investigation_evidence_ledger_endpoint(
    investigation_id: str,
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> List[Dict[str, Any]]:
    """Mission 6: Retrieves the traceable evidence ledger for an investigation."""
    inv = InvestigationService.get_investigation(investigation_id)
    if not inv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Investigation '{investigation_id}' not found."
        )
    _check_investigation_access(db, inv, current_user)
    return inv.evidence_ledger or [e.model_dump() for e in inv.evidence_items]


@router.get("/{investigation_id}/synthesis", response_model=Dict[str, Any])
def get_investigation_synthesis_endpoint(
    investigation_id: str,
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> Dict[str, Any]:
    """Mission 6: Retrieves the final evidence-grounded synthesis brief."""
    inv = InvestigationService.get_investigation(investigation_id)
    if not inv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Investigation '{investigation_id}' not found."
        )
    _check_investigation_access(db, inv, current_user)
    if inv.investigation_synthesis:
        return inv.investigation_synthesis
    if inv.decision_brief:
        return inv.decision_brief.model_dump()
    return {"message": "Synthesis pending or investigation halted."}


@router.post("/{investigation_id}/pause", response_model=InvestigationResponse)
def pause_investigation_endpoint(
    investigation_id: str,
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> InvestigationResponse:
    """Mission 6: Pauses an in-progress investigation safely."""
    inv = InvestigationService.get_investigation(investigation_id)
    if not inv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Investigation '{investigation_id}' not found."
        )
    _check_investigation_access(db, inv, current_user)
    paused = InvestigationService.pause_investigation(investigation_id)
    return paused or inv


@router.post("/{investigation_id}/resume", response_model=InvestigationResponse)
def resume_investigation_endpoint(
    investigation_id: str,
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> InvestigationResponse:
    """Mission 6: Resumes a paused investigation."""
    inv = InvestigationService.get_investigation(investigation_id)
    if not inv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Investigation '{investigation_id}' not found."
        )
    _check_investigation_access(db, inv, current_user)
    resumed = InvestigationService.resume_investigation(investigation_id)
    return resumed or inv


@router.get("/{investigation_id}/workflow", response_model=WorkflowInvestigationView)
def get_investigation_workflow_endpoint(
    investigation_id: str,
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> WorkflowInvestigationView:
    """Mission 7: Returns the six-stage canonical investigation workflow and adaptive graph."""
    inv = InvestigationService.get_investigation(investigation_id)
    if not inv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Investigation '{investigation_id}' not found."
        )
    _check_investigation_access(db, inv, current_user)
    from app.services.workflow_engine_service import WorkflowEngineService
    inv_dict = inv.model_dump()
    return WorkflowEngineService.build_workflow_view(inv_dict)


@router.post("/discovery/opportunities", response_model=DiscoveryOpportunityProfile)
def get_discovery_opportunities_endpoint(
    payload: Dict[str, Any] = Body(...),
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> DiscoveryOpportunityProfile:
    """Mission 8: Generates prioritized, evidence-grounded investigative opportunities from dataset intelligence."""
    dataset_id = payload.get("dataset_id")
    version_id = payload.get("version_id")
    max_opps = int(payload.get("max_opportunities", 5))

    if not dataset_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing required field 'dataset_id'"
        )

    try:
        df = DatasetService.get_dataframe(dataset_id, version_id=version_id, db=db)
    except KeyError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{dataset_id}' not found."
        )

    from app.services.dataset_intelligence_service import DatasetIntelligenceService
    from app.services.discovery_intelligence_engine import DiscoveryIntelligenceEngine

    profile = DatasetIntelligenceService.generate_intelligence_profile(df, dataset_id, version_id=version_id)
    return DiscoveryIntelligenceEngine.generate_opportunities(df, profile, max_opportunities=max_opps)


