"""
AURA Response Planner Schemas

Defines typed Pydantic v2 contracts for response planning requests,
response options, and planning results.
"""
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, ConfigDict

from app.schemas.agent import ActionType, ReasonCode, RiskAssessment
from app.schemas.mission import MissionResult


class PlannerStatus(str, Enum):
    """Status of response planning evaluation."""
    NO_ANOMALY = "NO_ANOMALY"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    PROVENANCE_UNRESOLVED = "PROVENANCE_UNRESOLVED"
    GOVERNANCE_RESTRICTED = "GOVERNANCE_RESTRICTED"
    OPTIONS_GENERATED = "OPTIONS_GENERATED"


class PlannerRequest(BaseModel):
    """Request contract for Response Planner analysis."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    plan_id: str = Field(..., min_length=1, description="Unique plan identifier")
    instance_id: str = Field(..., min_length=1, description="Target simulator instance ID")
    window_size: int = Field(default=5, ge=1, le=100, description="Number of recent observations to evaluate")
    min_required_observations: int = Field(default=2, ge=1, le=10, description="Minimum observations required for evaluation")


class ResponseOption(BaseModel):
    """Structured response option detailing potential mitigation actions."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    option_id: str = Field(..., min_length=1, description="Unique identifier for the response option")
    action_type: ActionType = Field(..., description="Action type for the proposed response")
    title: str = Field(..., min_length=1, description="Human-readable title of the option")
    target_resource: str = Field(..., min_length=1, description="Target resource identifier")
    action_parameters: Dict[str, Any] = Field(default_factory=dict, description="Action parameters")
    evidence_references: List[str] = Field(default_factory=list, description="Associated evidence reference IDs")
    rationale: str = Field(..., min_length=5, description="Detailed rationale for offering this option")
    risk_assessment: RiskAssessment = Field(..., description="Risk evaluation for this option")
    executable: bool = Field(..., description="Whether option is autonomously executable")
    requires_human_approval: bool = Field(..., description="Whether explicit human approval is required")
    governance_reason_code: Optional[ReasonCode] = Field(default=None, description="Governance validation reason code")
    governance_explanation: Optional[str] = Field(default=None, description="Governance validation explanation")


class PlannerResult(BaseModel):
    """Immutable result contract produced by the Response Planner."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    plan_id: str
    instance_id: str
    status: PlannerStatus
    options: List[ResponseOption] = Field(default_factory=list)
    mission_result: Optional[MissionResult] = None
    summary: str
    limitations: str
