"""
AURA Behavioral Evidence Agent Schemas

Defines typed Pydantic v2 schemas for evidence requests, metric findings,
and evidence packages.
"""
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict


class AnomalyType(str, Enum):
    """Supported anomaly types detected by the Behavioral Evidence Agent."""
    LATENCY_ELEVATION = "LATENCY_ELEVATION"
    SUCCESS_RATE_DECLINE = "SUCCESS_RATE_DECLINE"
    STALE_ROUTE_SHIFT = "STALE_ROUTE_SHIFT"
    UNAUTHORIZED_TRANSACTION = "UNAUTHORIZED_TRANSACTION"
    AUTHENTICATION_ANOMALY = "AUTHENTICATION_ANOMALY"


class EvidenceStatus(str, Enum):
    """Status of evidence package evaluation."""
    EVIDENCE_FOUND = "EVIDENCE_FOUND"
    NO_ANOMALY_DETECTED = "NO_ANOMALY_DETECTED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class EvidenceRequest(BaseModel):
    """Request contract for evidence analysis."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    instance_id: str = Field(..., min_length=1, description="Target simulator instance ID")
    window_size: int = Field(default=5, ge=1, le=100, description="Number of recent observations to evaluate")
    min_required_observations: int = Field(default=2, ge=1, le=10, description="Minimum observations required for evaluation")


class MetricFinding(BaseModel):
    """Measured factual deviation for a specific metric. Strictly factual."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    anomaly_type: AnomalyType
    metric_name: str
    observed_value: float
    baseline_value: float
    absolute_deviation: float
    relative_deviation_pct: Optional[float] = None
    evaluated_steps: List[int]
    supporting_evidence_references: List[str]


class EvidencePackage(BaseModel):
    """Immutable evidence package output by BehavioralEvidenceAgent."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    package_id: str
    instance_id: str
    scenario_id: Optional[str] = None
    status: EvidenceStatus
    measured_findings: List[MetricFinding] = Field(default_factory=list)
    fact_summary: str
    hypothesis_disclaimer: str = Field(
        default="Telemetry deviations indicate metric anomalies only. Root cause and attacker intent cannot be inferred from telemetry alone.",
        frozen=True,
    )
    evaluated_observation_count: int
    initial_state_fingerprint: Optional[str] = None
