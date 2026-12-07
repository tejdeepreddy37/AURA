"""
AURA Change & Provenance Agent Schemas

Defines typed Pydantic v2 schemas for provenance requests, configuration changes,
provenance traces, findings, and provenance packages.
"""
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict


class ProvenanceStatus(str, Enum):
    """Overall status of provenance evaluation for an instance."""
    PROVENANCE_VERIFIED = "PROVENANCE_VERIFIED"
    UNAUTHORIZED_CHANGES_DETECTED = "UNAUTHORIZED_CHANGES_DETECTED"
    NO_CHANGES_DETECTED = "NO_CHANGES_DETECTED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class ChangeClassification(str, Enum):
    """Classification of an individual configuration change."""
    VERIFIED_AUTHORIZED_CHANGE = "VERIFIED_AUTHORIZED_CHANGE"
    UNAUTHORIZED_CHANGE = "UNAUTHORIZED_CHANGE"
    ATTACKER_SIMULATION_PERTURBATION = "ATTACKER_SIMULATION_PERTURBATION"
    INSUFFICIENT_PROVENANCE_DATA = "INSUFFICIENT_PROVENANCE_DATA"


class ProvenanceRequest(BaseModel):
    """Request contract for change and provenance analysis."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    instance_id: str = Field(..., min_length=1, description="Target simulator instance ID")
    window_size: int = Field(default=10, ge=1, le=100, description="Number of recent observations to evaluate")
    min_required_observations: int = Field(default=2, ge=1, le=10, description="Minimum observations required")


class ConfigurationChange(BaseModel):
    """Factual configuration change detected between step t-1 and step t."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    change_id: str
    step: int
    metric_name: str
    before_value: str
    after_value: str
    observation_id: str


class ProvenanceTrace(BaseModel):
    """Audit traceability metadata for a specific configuration change."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    classification: ChangeClassification
    traceable_audit_event_id: Optional[str] = None
    initiator_identity: Optional[str] = None
    authorization_status: Optional[str] = None
    explanation: str


class ProvenanceFinding(BaseModel):
    """Finding combining a configuration change and its audit provenance trace."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    change: ConfigurationChange
    provenance: ProvenanceTrace


class ProvenancePackage(BaseModel):
    """Immutable provenance analysis result package."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    package_id: str
    instance_id: str
    scenario_id: Optional[str] = None
    status: ProvenanceStatus
    findings: List[ProvenanceFinding] = Field(default_factory=list)
    fact_summary: str
    hypothesis_disclaimer: str = Field(
        default="Provenance traces verify audit log correlation only. Unverified changes indicate missing or incomplete audit records, not definitive root cause.",
        frozen=True,
    )
    evaluated_observation_count: int
    initial_state_fingerprint: Optional[str] = None
