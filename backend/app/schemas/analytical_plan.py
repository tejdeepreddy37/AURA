"""
AURA Mission 5: Universal Analytical Planning Intelligence Schemas
Provides structured Pydantic contracts for:
- Analytical Investigation Plans (AnalyticalPlan)
- Investigation Plan Steps (AnalyticalPlanStep)
- DAG Dependency Graphs (DependencyGraph, DAGEdge)
- Method Capabilities & Rejection Records (MethodRequirement, RejectedMethod)
- Quality Audit & Validation Issues (ValidationIssue, IssueSeverity)
- Planning Constraints & Requests (PlanningConstraints, AnalyticalPlanRequest)
"""
from typing import Dict, Any, List, Optional
from enum import Enum
from datetime import datetime, timezone
from pydantic import BaseModel, Field


class PlanStatus(str, Enum):
    """Overall status of the generated analytical plan."""
    READY = "READY"
    READY_WITH_WARNINGS = "READY_WITH_WARNINGS"
    PARTIALLY_SUPPORTED = "PARTIALLY_SUPPORTED"
    NEEDS_CLARIFICATION = "NEEDS_CLARIFICATION"
    BLOCKED = "BLOCKED"
    UNSUPPORTED = "UNSUPPORTED"


class StepStatus(str, Enum):
    """Individual execution readiness status of an analytical step."""
    PLANNED = "PLANNED"
    READY = "READY"
    CONDITIONAL = "CONDITIONAL"
    BLOCKED = "BLOCKED"
    NOT_EXECUTABLE = "NOT_EXECUTABLE"


class MethodCategory(str, Enum):
    """Canonical analytical method categories."""
    DATA_QUALITY = "DATA_QUALITY"
    DESCRIPTIVE = "DESCRIPTIVE"
    DISTRIBUTION = "DISTRIBUTION"
    ASSOCIATION = "ASSOCIATION"
    GROUP_COMPARISON = "GROUP_COMPARISON"
    PREDICTIVE_CLASSIFICATION = "PREDICTIVE_CLASSIFICATION"
    PREDICTIVE_REGRESSION = "PREDICTIVE_REGRESSION"
    SEGMENTATION = "SEGMENTATION"
    ANOMALY_DETECTION = "ANOMALY_DETECTION"
    TEMPORAL_TREND = "TEMPORAL_TREND"
    CAUSAL = "CAUSAL"
    RELATIONAL_SQL = "RELATIONAL_SQL"


class IssueSeverity(str, Enum):
    """Severity levels for plan validation and audit findings."""
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class ExecutionReadinessStatus(str, Enum):
    """High-level readiness of the plan for execution."""
    READY_FOR_EXECUTION = "READY_FOR_EXECUTION"
    REQUIRES_USER_INPUT = "REQUIRES_USER_INPUT"
    DEGRADED_EXECUTION = "DEGRADED_EXECUTION"
    BLOCKED_MISSING_PREREQUISITES = "BLOCKED_MISSING_PREREQUISITES"
    UNSUPPORTED_OUT_OF_SCOPE = "UNSUPPORTED_OUT_OF_SCOPE"


class ValidationIssue(BaseModel):
    """Audited issue detected in an analytical plan or step."""
    issue_id: str = Field(description="Unique issue identifier")
    severity: IssueSeverity = Field(description="Issue severity level")
    code: str = Field(description="Machine-readable issue code")
    message: str = Field(description="Human-readable explanation of the issue")
    affected_step_id: Optional[str] = Field(default=None, description="Step ID implicated in the issue")
    affected_variable: Optional[str] = Field(default=None, description="Variable implicated in the issue")
    remediation_suggestion: Optional[str] = Field(default=None, description="Suggested action to remediate the issue")


class MethodRequirement(BaseModel):
    """Detailed capability record and precondition specification for an analytical method."""
    method_id: str = Field(description="Canonical method identifier")
    method_name: str = Field(description="Display name of the method")
    category: MethodCategory = Field(description="Method category")
    min_sample_size: int = Field(default=10, description="Minimum rows required")
    supported_target_types: List[str] = Field(default_factory=list, description="Supported target data types")
    supported_feature_types: List[str] = Field(default_factory=list, description="Supported feature data types")
    requires_target: bool = Field(default=False, description="True if a target variable is strictly required")
    requires_group: bool = Field(default=False, description="True if a categorical grouping column is strictly required")
    assumptions: List[str] = Field(default_factory=list, description="Statistical and methodological assumptions")
    limitations: List[str] = Field(default_factory=list, description="Known analytical limitations")
    is_implemented_in_aura: bool = Field(default=True, description="True if fully implemented in AURA backend")
    execution_source: str = Field(description="Service or module implementing this method")


class RejectedMethod(BaseModel):
    """Record explaining why a candidate analytical method was evaluated and rejected."""
    method_id: str = Field(description="Rejected method identifier")
    method_name: str = Field(description="Display name of the rejected method")
    category: MethodCategory = Field(description="Method category")
    rejection_reason: str = Field(description="Primary explanation for rejection")
    missing_requirements: List[str] = Field(default_factory=list, description="Unmet preconditions or data requirements")
    alternative_suggested: Optional[str] = Field(default=None, description="Recommended alternative method if applicable")


class DAGEdge(BaseModel):
    """Directed dependency edge between two plan steps."""
    from_step_id: str = Field(description="Predecessor step ID that must complete first")
    to_step_id: str = Field(description="Successor step ID that depends on predecessor")
    dependency_type: str = Field(
        default="hard_prerequisite",
        description="Type of dependency: hard_prerequisite, data_dependency, or contextual"
    )


class DependencyGraph(BaseModel):
    """Complete DAG representation of step dependencies in an analytical plan."""
    nodes: List[str] = Field(default_factory=list, description="Ordered list of step IDs")
    edges: List[DAGEdge] = Field(default_factory=list, description="List of dependency edges")
    is_acyclic: bool = Field(default=True, description="True if graph has zero cycles")
    topological_order: List[str] = Field(default_factory=list, description="Valid topological execution order")
    parallelizable_groups: List[List[str]] = Field(
        default_factory=list,
        description="Groups of step IDs that can safely execute concurrently"
    )
    critical_path: List[str] = Field(
        default_factory=list,
        description="Longest dependency chain determining minimum execution stages"
    )


class AnalyticalPlanStep(BaseModel):
    """Structured specification of a single analytical step within an investigation plan."""
    step_id: str = Field(description="Unique step identifier, e.g. plan_s1")
    step_order: int = Field(description="Sequential logical order index (1-based)")
    title: str = Field(description="Concise imperative title of the step")
    objective: str = Field(description="Specific analytical question or goal this step addresses")
    method_id: str = Field(description="Identifier of the analytical method to execute")
    method_name: str = Field(description="Human-readable method name")
    method_category: MethodCategory = Field(description="Canonical category of the method")
    status: StepStatus = Field(default=StepStatus.READY, description="Readiness status of this step")
    target_variable: Optional[str] = Field(default=None, description="Primary outcome variable if applicable")
    feature_variables: List[str] = Field(default_factory=list, description="Selected predictor or feature variables")
    grouping_variables: List[str] = Field(default_factory=list, description="Selected cohort/grouping variables")
    quarantined_variables: List[str] = Field(
        default_factory=list,
        description="Entity identifiers or leaky columns excluded from this step"
    )
    input_requirements: Dict[str, Any] = Field(default_factory=dict, description="Parameters needed for execution")
    preconditions: List[str] = Field(default_factory=list, description="Requirements that must hold before execution")
    assumptions: List[str] = Field(default_factory=list, description="Statistical assumptions for this method")
    validation_requirements: List[str] = Field(default_factory=list, description="Validation rules for output")
    dependencies: List[str] = Field(default_factory=list, description="Step IDs that must complete before this step")
    expected_output: str = Field(description="Description of expected computational output")
    expected_evidence: List[str] = Field(default_factory=list, description="Evidence items this step will produce")
    uncertainty_requirements: List[str] = Field(
        default_factory=list,
        description="Confidence intervals, p-values, or standard errors required"
    )
    limitations: List[str] = Field(default_factory=list, description="Methodological limitations of this step")
    warnings: List[str] = Field(default_factory=list, description="Non-blocking caveats or warnings")
    selection_rationale: str = Field(description="Explanation of why this method was chosen")
    estimated_cost: int = Field(default=1, description="Step budget cost units")
    can_execute: bool = Field(default=True, description="True if step is fully executable in AURA today")
    blocked_reason: Optional[str] = Field(default=None, description="Explanation if step is blocked or conditional")
    is_parallelizable: bool = Field(default=False, description="True if step can run in parallel with siblings")


class PlanningConstraints(BaseModel):
    """User-supplied or system-enforced constraints on analytical plan generation."""
    max_budget: int = Field(default=15, description="Maximum step budget allowed")
    allow_predictive_modeling: bool = Field(default=True, description="Allow ML training steps if justified")
    require_stratification: bool = Field(default=True, description="Enforce stratified splits for classification")
    enforce_strict_quarantine: bool = Field(default=True, description="Enforce strict exclusion of identifier columns")
    max_feature_count: int = Field(default=10, description="Maximum number of features per model")
    alpha_significance: float = Field(default=0.05, description="Statistical significance threshold")


class AnalyticalPlanRequest(BaseModel):
    """Payload to request generation of a structured analytical plan."""
    dataset_id: str = Field(description="Dataset ID to plan against")
    version_id: Optional[str] = Field(default=None, description="Optional specific dataset version ID")
    question: str = Field(description="User analytical question or research objective")
    constraints: Optional[PlanningConstraints] = Field(default=None, description="Optional planning constraints")
    force_refresh: bool = Field(default=False, description="Bypass planning cache if True")


class AnalyticalPlan(BaseModel):
    """Complete, structured, scientifically defensible analytical investigation plan."""
    plan_id: str = Field(description="Unique plan identifier, e.g. plan_abc123")
    dataset_id: str = Field(description="Target dataset ID")
    dataset_version_id: str = Field(description="Target dataset version ID")
    question: str = Field(description="Original user question")
    normalized_question: str = Field(description="Normalized question from Mission 4")
    overall_objective: str = Field(description="Synthesized analytical objective")
    primary_intent: str = Field(description="Primary analytical intent classified in Mission 4")
    secondary_intents: List[str] = Field(default_factory=list, description="Secondary intents")
    plan_status: PlanStatus = Field(description="Overall status of the plan")
    execution_readiness: ExecutionReadinessStatus = Field(description="High-level execution readiness")
    summary: str = Field(description="Executive summary of the investigation plan")
    selected_methods: List[str] = Field(default_factory=list, description="List of method IDs included in plan")
    rejected_methods: List[RejectedMethod] = Field(
        default_factory=list,
        description="Methods evaluated and rejected with explicit rationales"
    )
    steps: List[AnalyticalPlanStep] = Field(default_factory=list, description="Ordered analytical steps")
    dependency_graph: DependencyGraph = Field(description="DAG dependency graph of plan steps")
    expected_evidence: List[str] = Field(default_factory=list, description="Comprehensive list of evidence to produce")
    assumptions: List[str] = Field(default_factory=list, description="Global statistical assumptions")
    limitations: List[str] = Field(default_factory=list, description="Global methodological and causal limitations")
    warnings: List[str] = Field(default_factory=list, description="Non-blocking warnings across steps")
    blocking_issues: List[str] = Field(default_factory=list, description="Critical issues preventing full execution")
    clarification_requirements: List[str] = Field(
        default_factory=list,
        description="Clarifications needed from user if applicable"
    )
    validation_issues: List[ValidationIssue] = Field(
        default_factory=list,
        description="Audited issues detected by plan auditor"
    )
    budget: int = Field(default=15, description="Allocated step budget")
    estimated_complexity: str = Field(default="MODERATE", description="LOW, MODERATE, or HIGH")
    deterministic_plan_fingerprint: str = Field(
        description="SHA-256 fingerprint guaranteeing plan reproducibility"
    )
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(),
        description="Timestamp of plan creation"
    )
