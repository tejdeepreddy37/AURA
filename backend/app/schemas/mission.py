"""
AURA Mission & Recovery Coordinator Schemas

Defines typed Pydantic v2 contracts for mission requests, evidence hypotheses,
and mission coordination results.
"""
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict

from app.schemas.agent import AgentProposal, GovernanceValidationResult
from app.schemas.evidence import EvidencePackage
from app.schemas.provenance import ProvenancePackage


class MissionStatus(str, Enum):
    """Status of mission coordination execution."""
    NO_ANOMALY = "NO_ANOMALY"
    EVIDENCE_COLLECTED = "EVIDENCE_COLLECTED"
    PROPOSAL_GENERATED = "PROPOSAL_GENERATED"
    GOVERNANCE_APPROVED = "GOVERNANCE_APPROVED"
    GOVERNANCE_DENIED = "GOVERNANCE_DENIED"
    REQUIRES_HUMAN_APPROVAL = "REQUIRES_HUMAN_APPROVAL"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class MissionRequest(BaseModel):
    """Request contract for Mission & Recovery Coordinator analysis."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    mission_id: str = Field(..., min_length=1, description="Unique mission identifier")
    instance_id: str = Field(..., min_length=1, description="Target simulator instance ID")
    window_size: int = Field(default=5, ge=1, le=100, description="Number of recent observations to evaluate")
    min_required_observations: int = Field(default=2, ge=1, le=10, description="Minimum observations required for evaluation")


class Hypothesis(BaseModel):
    """Structured, evidence-grounded hypothesis synthesizing specialist findings."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    hypothesis_id: str = Field(..., min_length=1, description="Stable identifier for the hypothesis")
    statement: str = Field(..., min_length=1, description="Observation-supported finding statement")
    supporting_evidence_references: List[str] = Field(default_factory=list, description="Exact evidence reference IDs from BEA/CPA")
    evidence_summary: str = Field(..., description="Factual summary of measured evidence")
    interpretation: str = Field(..., description="Reasoned interpretation strictly separated from raw facts")
    limitations_and_uncertainties: str = Field(..., description="Explicit uncertainties, missing data boundaries, and non-claims")


class MissionResult(BaseModel):
    """Immutable result contract produced by the Mission & Recovery Coordinator."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    mission_id: str
    instance_id: str
    status: MissionStatus
    hypotheses: List[Hypothesis] = Field(default_factory=list)
    behavioral_package: Optional[EvidencePackage] = None
    provenance_package: Optional[ProvenancePackage] = None
    proposal: Optional[AgentProposal] = None
    governance_result: Optional[GovernanceValidationResult] = None
    summary: str
