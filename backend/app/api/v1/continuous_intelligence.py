"""
AURA Continuous Intelligence & Change Detection REST API Endpoints
Provides endpoints for monitoring targets, dataset version comparisons,
finding lifecycle tracking, investigation reopening, and intelligence alerts.
"""
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.auth import User
from app.core.auth_deps import get_optional_current_user
from app.schemas.continuous_intelligence import (
    TargetType,
    AlertCategory,
    AlertSeverity,
    AlertLifecycleState,
    MonitoringTarget,
    IntelligenceAlert,
    ReopeningDecision,
    VersionComparisonResult,
)
from app.services.continuous_intelligence_service import ContinuousIntelligenceService

router = APIRouter()


class CreateMonitoringTargetRequest(BaseModel):
    target_type: TargetType = TargetType.DATASET
    target_id: str
    name: str
    baseline_version_id: str
    config: Optional[Dict[str, Any]] = None


class CompareVersionsRequest(BaseModel):
    dataset_id: str
    source_version_id: str
    target_version_id: str
    prior_findings: Optional[List[Dict[str, Any]]] = None
    investigation_id: Optional[str] = None


@router.post("/targets", response_model=MonitoringTarget, status_code=status.HTTP_201_CREATED)
def create_monitoring_target(
    req: CreateMonitoringTargetRequest,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db)
):
    """Creates a new continuous intelligence monitoring target."""
    return ContinuousIntelligenceService.create_monitoring_target(
        target_type=req.target_type,
        target_id=req.target_id,
        name=req.name,
        baseline_version_id=req.baseline_version_id,
        config=req.config,
        owner_id=current_user.id if current_user else None,
        db=db
    )


@router.get("/targets", response_model=List[MonitoringTarget])
def list_monitoring_targets(
    target_type: Optional[TargetType] = None,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db)
):
    """Lists continuous intelligence monitoring targets."""
    return ContinuousIntelligenceService.list_monitoring_targets(
        owner_id=current_user.id if current_user else None,
        target_type=target_type,
        db=db
    )


@router.get("/targets/{monitoring_id}", response_model=MonitoringTarget)
def get_monitoring_target(
    monitoring_id: str,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db)
):
    """Retrieves a specific continuous intelligence monitoring target."""
    target = ContinuousIntelligenceService.get_monitoring_target(monitoring_id, db=db)
    if not target:
        raise HTTPException(status_code=404, detail="Monitoring target not found")
    return target


@router.post("/targets/{monitoring_id}/pause", response_model=MonitoringTarget)
def pause_monitoring_target(
    monitoring_id: str,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db)
):
    """Pauses monitoring for a specific target."""
    target = ContinuousIntelligenceService.pause_monitoring(monitoring_id, db=db)
    if not target:
        raise HTTPException(status_code=404, detail="Monitoring target not found")
    return target


@router.post("/targets/{monitoring_id}/resume", response_model=MonitoringTarget)
def resume_monitoring_target(
    monitoring_id: str,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db)
):
    """Resumes monitoring for a paused target."""
    target = ContinuousIntelligenceService.resume_monitoring(monitoring_id, db=db)
    if not target:
        raise HTTPException(status_code=404, detail="Monitoring target not found")
    return target


@router.post("/compare", response_model=VersionComparisonResult)
def compare_dataset_versions(
    req: CompareVersionsRequest,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db)
):
    """Compares two dataset versions and evaluates changes, findings, reopening, and alerts."""
    try:
        return ContinuousIntelligenceService.compare_dataset_versions(
            dataset_id=req.dataset_id,
            source_version_id=req.source_version_id,
            target_version_id=req.target_version_id,
            prior_findings=req.prior_findings,
            investigation_id=req.investigation_id,
            db=db
        )
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Comparison evaluation failed: {str(e)}")


@router.get("/alerts", response_model=List[IntelligenceAlert])
def list_alerts(
    target_id: Optional[str] = None,
    category: Optional[AlertCategory] = None,
    severity: Optional[AlertSeverity] = None,
    lifecycle_state: Optional[AlertLifecycleState] = None,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db)
):
    """Retrieves filtered intelligence alerts."""
    return ContinuousIntelligenceService.list_alerts(
        target_id=target_id,
        category=category,
        severity=severity,
        lifecycle_state=lifecycle_state,
        db=db
    )


@router.post("/alerts/{alert_id}/acknowledge", response_model=IntelligenceAlert)
def acknowledge_alert(
    alert_id: str,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db)
):
    """Acknowledges an intelligence alert."""
    alt = ContinuousIntelligenceService.acknowledge_alert(alert_id, db=db)
    if not alt:
        raise HTTPException(status_code=404, detail="Alert not found")
    return alt


@router.post("/alerts/{alert_id}/dismiss", response_model=IntelligenceAlert)
def dismiss_alert(
    alert_id: str,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db)
):
    """Dismisses an intelligence alert."""
    alt = ContinuousIntelligenceService.dismiss_alert(alert_id, db=db)
    if not alt:
        raise HTTPException(status_code=404, detail="Alert not found")
    return alt


@router.get("/reopening-decisions", response_model=List[ReopeningDecision])
def list_reopening_decisions(
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db)
):
    """Lists investigation reopening decisions."""
    return list(ContinuousIntelligenceService._REOPENING_DECISIONS.values())


@router.get("/summary", response_model=Dict[str, Any])
def get_system_summary(
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db)
):
    """Retrieves high-level continuous intelligence posture summary."""
    return ContinuousIntelligenceService.get_system_summary(db=db)
