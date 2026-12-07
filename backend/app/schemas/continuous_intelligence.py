"""
AURA M12 - Continuous Intelligence & Change Detection Schemas
Defines type-safe data structures for dataset version comparison, structural
and statistical change detection, finding lifecycle tracking, investigation
reopening decisions, and evidence-grounded intelligence alerts.
"""
from enum import Enum
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
from pydantic import BaseModel, Field


class ChangeType(str, Enum):
    # Structural Changes
    COLUMN_ADDED = "COLUMN_ADDED"
    COLUMN_REMOVED = "COLUMN_REMOVED"
    COLUMN_RENAMED_CANDIDATE = "COLUMN_RENAMED_CANDIDATE"
    DATA_TYPE_CHANGED = "DATA_TYPE_CHANGED"
    NULLABILITY_CHANGED = "NULLABILITY_CHANGED"
    IDENTIFIER_CHANGED = "IDENTIFIER_CHANGED"
    SEMANTIC_ROLE_CHANGED = "SEMANTIC_ROLE_CHANGED"

    # Volume & Quality Changes
    ROW_COUNT_CHANGED = "ROW_COUNT_CHANGED"
    CARDINALITY_CHANGED = "CARDINALITY_CHANGED"
    DUPLICATE_RATE_CHANGED = "DUPLICATE_RATE_CHANGED"
    MISSINGNESS_RATE_CHANGED = "MISSINGNESS_RATE_CHANGED"
    QUALITY_SCORE_CHANGED = "QUALITY_SCORE_CHANGED"
    COMPLETENESS_CHANGED = "COMPLETENESS_CHANGED"
    VALIDITY_CHANGED = "VALIDITY_CHANGED"

    # Distribution Drift
    NUMERIC_DISTRIBUTION_DRIFT = "NUMERIC_DISTRIBUTION_DRIFT"
    CATEGORICAL_DISTRIBUTION_DRIFT = "CATEGORICAL_DISTRIBUTION_DRIFT"
    NEW_ANOMALY_DETECTED = "NEW_ANOMALY_DETECTED"

    # Relational Changes
    RELATIONAL_TABLE_ADDED = "RELATIONAL_TABLE_ADDED"
    RELATIONAL_TABLE_REMOVED = "RELATIONAL_TABLE_REMOVED"
    RELATIONAL_CARDINALITY_CHANGED = "RELATIONAL_CARDINALITY_CHANGED"
    RELATIONAL_CONFIDENCE_CHANGED = "RELATIONAL_CONFIDENCE_CHANGED"
    RELATIONAL_ORPHAN_EMERGENCE = "RELATIONAL_ORPHAN_EMERGENCE"
    RELATIONAL_INTEGRITY_DEGRADED = "RELATIONAL_INTEGRITY_DEGRADED"


class ChangePriority(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    NEGLIGIBLE = "NEGLIGIBLE"


class FindingLifecycleState(str, Enum):
    NEW = "NEW"
    PERSISTING = "PERSISTING"
    STRENGTHENED = "STRENGTHENED"
    WEAKENED = "WEAKENED"
    RESOLVED = "RESOLVED"
    REVERSED = "REVERSED"
    INVALIDATED = "INVALIDATED"
    INSUFFICIENT_NEW_EVIDENCE = "INSUFFICIENT_NEW_EVIDENCE"
    NEEDS_REVALIDATION = "NEEDS_REVALIDATION"


class AlertCategory(str, Enum):
    DATA_QUALITY_REGRESSION = "DATA_QUALITY_REGRESSION"
    STRUCTURAL_CHANGE = "STRUCTURAL_CHANGE"
    DISTRIBUTION_DRIFT = "DISTRIBUTION_DRIFT"
    NEW_SIGNAL = "NEW_SIGNAL"
    FINDING_STRENGTHENED = "FINDING_STRENGTHENED"
    FINDING_WEAKENED = "FINDING_WEAKENED"
    FINDING_REVERSED = "FINDING_REVERSED"
    FINDING_RESOLVED = "FINDING_RESOLVED"
    INVESTIGATION_RECOMMENDED = "INVESTIGATION_RECOMMENDED"
    INVESTIGATION_REOPEN_RECOMMENDED = "INVESTIGATION_REOPEN_RECOMMENDED"
    RELATIONAL_CHANGE = "RELATIONAL_CHANGE"


class AlertSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class AlertLifecycleState(str, Enum):
    ACTIVE = "ACTIVE"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    DISMISSED = "DISMISSED"
    RESOLVED = "RESOLVED"


class MonitoringStatus(str, Enum):
    ENABLED = "ENABLED"
    PAUSED = "PAUSED"


class TargetType(str, Enum):
    DATASET = "DATASET"
    RELATIONAL_COLLECTION = "RELATIONAL_COLLECTION"


class ReopeningExecutionMode(str, Enum):
    AUTOMATIC_REOPEN = "AUTOMATIC_REOPEN"
    REOPEN_RECOMMENDED = "REOPEN_RECOMMENDED"


class DetectedChange(BaseModel):
    """Granular change record with empirical measurements and methodology."""
    change_id: str
    dataset_id: str
    source_version_id: str
    target_version_id: str
    target_entity: str  # Column name, table name, or metric name
    change_type: ChangeType
    actual_measurements: Dict[str, Any] = Field(default_factory=dict)
    method_used: str
    supporting_evidence: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    priority: ChangePriority
    priority_reason: str
    detected_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class StructuralDiff(BaseModel):
    """Structural schema comparison summary."""
    added_columns: List[str] = Field(default_factory=list)
    removed_columns: List[str] = Field(default_factory=list)
    renamed_candidates: List[Dict[str, Any]] = Field(default_factory=list)
    type_changes: List[Dict[str, Any]] = Field(default_factory=list)
    nullable_changes: List[Dict[str, Any]] = Field(default_factory=list)
    identifier_changes: List[Dict[str, Any]] = Field(default_factory=list)


class VolumeDiff(BaseModel):
    """Volume and basic distribution comparison."""
    source_rows: int
    target_rows: int
    row_count_delta: int
    row_growth_pct: float
    source_cols: int
    target_cols: int
    duplicate_rate_delta: float
    column_missingness_deltas: Dict[str, float] = Field(default_factory=dict)


class QualityDiff(BaseModel):
    """Data quality and integrity comparison."""
    source_completeness: float
    target_completeness: float
    source_validity: float
    target_validity: float
    quality_score_delta: float
    regressions_detected: List[str] = Field(default_factory=list)


class DriftMetric(BaseModel):
    """Distribution drift metric for a specific variable."""
    column_name: str
    data_type: str
    method: str
    statistic: float
    p_value: Optional[float] = None
    adjusted_p_value: Optional[float] = None
    is_significant: bool = False
    practical_significance: bool = False
    cohens_d: Optional[float] = None
    psi_score: Optional[float] = None
    tvd_score: Optional[float] = None
    summary_stats: Dict[str, Any] = Field(default_factory=dict)
    limitations: List[str] = Field(default_factory=list)


class FindingEvaluation(BaseModel):
    """Cross-version evaluation of a previously established analytical finding."""
    evaluation_id: str
    finding_id: str
    investigation_id: Optional[str] = None
    assertion: str
    previous_state: str
    new_state: FindingLifecycleState
    variables_involved: List[str] = Field(default_factory=list)
    original_metric_value: Optional[float] = None
    new_metric_value: Optional[float] = None
    effect_size_delta: Optional[float] = None
    direction_reversed: bool = False
    reasoning: str
    evidence_references: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    evaluated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ReopeningDecision(BaseModel):
    """Intelligent decision regarding whether an investigation warrants reopening."""
    decision_id: str
    investigation_id: str
    source_version_id: str
    target_version_id: str
    triggering_change_ids: List[str] = Field(default_factory=list)
    affected_finding_ids: List[str] = Field(default_factory=list)
    reason: str
    priority: ChangePriority
    recommended_scope: List[str] = Field(default_factory=list)
    execution_mode: ReopeningExecutionMode
    deduplication_fingerprint: str
    executed_investigation_id: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class IntelligenceAlert(BaseModel):
    """Evidence-grounded alert generated from confirmed changes."""
    alert_id: str
    category: AlertCategory
    target_id: str
    source_version_id: str
    target_version_id: str
    severity: AlertSeverity
    priority: ChangePriority
    title: str
    evidence_explanation: str
    actual_measurements: Dict[str, Any] = Field(default_factory=dict)
    relevant_change_ids: List[str] = Field(default_factory=list)
    relevant_finding_ids: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    recommended_action: str
    deduplication_fingerprint: str
    lifecycle_state: AlertLifecycleState = AlertLifecycleState.ACTIVE
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class MonitoringTarget(BaseModel):
    """Continuous intelligence monitoring configuration for a dataset or collection."""
    monitoring_id: str
    target_type: TargetType
    target_id: str
    name: str
    baseline_version_id: str
    last_evaluated_version_id: Optional[str] = None
    status: MonitoringStatus = MonitoringStatus.ENABLED
    config: Dict[str, Any] = Field(default_factory=dict)
    owner_id: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_evaluation_status: Optional[str] = None
    last_evaluation_summary: Optional[Dict[str, Any]] = None


class VersionComparisonResult(BaseModel):
    """Complete version transition evaluation bundle."""
    comparison_id: str
    dataset_id: str
    source_version_id: str
    target_version_id: str
    structural_diff: StructuralDiff
    volume_diff: VolumeDiff
    quality_diff: QualityDiff
    drift_metrics: List[DriftMetric] = Field(default_factory=list)
    detected_changes: List[DetectedChange] = Field(default_factory=list)
    findings_evaluations: List[FindingEvaluation] = Field(default_factory=list)
    reopening_decisions: List[ReopeningDecision] = Field(default_factory=list)
    alerts: List[IntelligenceAlert] = Field(default_factory=list)
    summary: str
    evaluated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
