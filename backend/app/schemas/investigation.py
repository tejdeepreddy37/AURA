"""
AURA Investigation Schemas & Contracts
Defines typed validation models for the investigation-first workflow:
- Investigation lifecycle & status
- Testable hypotheses with statistical decision rules
- Chronological execution steps & agent rationales
- Evidence items with granular verification semantics & SHA-256 integrity seals
- Structured 10-section Decision Brief
"""
from enum import Enum
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
import re
from pydantic import BaseModel, Field, field_validator, model_validator
from app.schemas.agent_execution import AgentIdentifier, TaskStatus, ToolName


class InvestigationStatus(str, Enum):
    CREATED = "CREATED"
    PLANNING = "PLANNING"
    RUNNING = "RUNNING"
    WAITING_FOR_ANALYSIS = "WAITING_FOR_ANALYSIS"
    ADAPTIVE_DECISION = "ADAPTIVE_DECISION"
    VALIDATING = "VALIDATING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    HALTED = "HALTED"
    CANCELLED = "CANCELLED"
    QUEUED = "QUEUED"
    BLOCKED = "BLOCKED"


class DecisionAction(str, Enum):
    CONTINUE = "CONTINUE"
    BRANCH = "BRANCH"
    STOP = "STOP"
    REJECT = "REJECT"


class ValidationStatus(str, Enum):
    VALIDATED = "VALIDATED"
    WARNING = "WARNING"
    INVALID = "INVALID"
    UNAVAILABLE = "UNAVAILABLE"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class InvestigationStateTransition(BaseModel):
    from_status: Optional[InvestigationStatus] = Field(default=None)
    to_status: InvestigationStatus = Field(...)
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    initiating_agent: AgentIdentifier = Field(default=AgentIdentifier.ORCHESTRATOR)
    transition_reason: str = Field(..., min_length=3)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class AdaptiveDecisionTrace(BaseModel):
    """
    Persisted 13-field standard causality trace for every adaptive transition.
    Ensures complete explainability and reproducibility of agent decisions.
    """
    previous_operation: str = Field(..., description="Name or tool of previous analytical operation")
    previous_operation_id: str = Field(..., description="Task or operation ID of previous operation")
    previous_operation_output: Dict[str, Any] = Field(default_factory=dict, description="Summary or payload of previous output")
    evidence_extracted: List[str] = Field(default_factory=list, description="IDs or claims of evidence items extracted")
    current_hypothesis: Optional[str] = Field(default=None, description="Hypothesis ID or statement evaluated")
    decision_rule: str = Field(..., description="Documented rule evaluated (e.g. Tukey IQR count > 0 -> branch to sensitivity)")
    decision_action: DecisionAction = Field(default=DecisionAction.CONTINUE, description="CONTINUE, BRANCH, STOP, REJECT")
    selected_next_operation: Optional[str] = Field(default=None, description="Chosen next analytical tool or action")
    decision_rationale: str = Field(..., min_length=5, description="Full rationale for why the next operation was chosen")
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    input_data_version: str = Field(..., description="Exact dataset version ID evaluated")
    next_operation_input: Dict[str, Any] = Field(default_factory=dict, description="Parameters prepared for next operation")
    next_operation_output: Optional[Dict[str, Any]] = Field(default=None, description="Result produced by next operation")
    validation_status: ValidationStatus = Field(default=ValidationStatus.NOT_APPLICABLE, description="Validation layer status")


class HypothesisStatus(str, Enum):
    PROPOSED = "PROPOSED"
    TESTING = "TESTING"
    SUPPORTED = "SUPPORTED"
    REFUTED = "REFUTED"
    INCONCLUSIVE = "INCONCLUSIVE"


class DetailedHypothesisStatus(str, Enum):
    SUPPORTED = "SUPPORTED"
    PARTIALLY_SUPPORTED = "PARTIALLY_SUPPORTED"
    NOT_SUPPORTED = "NOT_SUPPORTED"
    REFUTED = "REFUTED"
    INCONCLUSIVE = "INCONCLUSIVE"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    INVALID = "INVALID"


class VerificationStatus(str, Enum):
    VERIFIED = "VERIFIED"
    DISCREPANCY_DETECTED = "DISCREPANCY_DETECTED"
    UNVERIFIABLE = "UNVERIFIABLE"
    PENDING_VERIFICATION = "PENDING_VERIFICATION"


class HypothesisMethod(str, Enum):
    BIVARIATE_CORRELATION = "BIVARIATE_CORRELATION"
    GROUP_RATE_DIFFERENCE = "GROUP_RATE_DIFFERENCE"
    FEATURE_IMPORTANCE = "FEATURE_IMPORTANCE"
    DISTRIBUTION_COMPARISON = "DISTRIBUTION_COMPARISON"
    DATA_QUALITY_ASSESSMENT = "DATA_QUALITY_ASSESSMENT"


class Hypothesis(BaseModel):
    id: str = Field(..., description="Unique identifier for the hypothesis (e.g. hyp_1)")
    statement: str = Field(..., min_length=5, description="The natural language hypothesis statement")
    method: HypothesisMethod = Field(
        default=HypothesisMethod.BIVARIATE_CORRELATION,
        description="Statistical method applied to evaluate the hypothesis"
    )
    status: HypothesisStatus = Field(default=HypothesisStatus.PROPOSED)
    detailed_status: Optional[str] = Field(
        default=None,
        description="Granular evidence status: SUPPORTED, PARTIALLY_SUPPORTED, NOT_SUPPORTED, INCONCLUSIVE, INSUFFICIENT_DATA, INVALID"
    )
    target_variable: Optional[str] = Field(default=None, description="Target column if applicable")
    predictor_variables: List[str] = Field(default_factory=list, description="Independent features tested")
    decision_rule: str = Field(
        ...,
        description="Documented rule explaining when the hypothesis is marked SUPPORTED, REFUTED, or INCONCLUSIVE"
    )
    effect_size_metric: Optional[str] = Field(
        default=None,
        description="Observed effect size (e.g. Pearson r = -0.684, Churn rate delta = +28.5%)"
    )
    p_value_or_ci: Optional[str] = Field(
        default=None,
        description="Statistical significance indicator or confidence interval (e.g. p < 0.001, 95% CI [-0.73, -0.63])"
    )
    statistical_explanation: Optional[str] = Field(
        default=None,
        description="Contextual explanation of sample size, effect size, and uncertainty"
    )
    uncertainty_notes: List[str] = Field(
        default_factory=list,
        description="Limitations and caveats, including explicit note that correlation does not imply causation"
    )
    evidence_citations: List[str] = Field(
        default_factory=list,
        description="List of evidence_ids supporting this hypothesis evaluation"
    )

    @field_validator("id")
    @classmethod
    def validate_id(cls, v: str) -> str:
        if not re.match(r"^hyp_[a-zA-Z0-9_-]+$", v):
            raise ValueError(f"Hypothesis ID '{v}' must match pattern '^hyp_[a-zA-Z0-9_-]+$'")
        return v


class InvestigationStep(BaseModel):
    step_number: int = Field(..., ge=0, description="Sequential 0-indexed or 1-indexed execution order")
    task_id: str = Field(..., description="Unique task identifier")
    agent: AgentIdentifier = Field(..., description="Responsible canonical agent")
    tool_name: ToolName = Field(..., description="Allowlisted deterministic computational tool invoked")
    purpose: str = Field(..., min_length=3, description="Analytical question or hypothesis being addressed")
    selection_rationale: str = Field(..., min_length=3, description="Justification for selecting this action")
    status: TaskStatus = Field(default=TaskStatus.PENDING)
    input_parameters: Dict[str, Any] = Field(default_factory=dict)
    output_result: Optional[Dict[str, Any]] = Field(default=None)
    evidence_references: List[str] = Field(
        default_factory=list,
        description="Evidence item IDs produced or inspected in this step"
    )
    impact_on_investigation: str = Field(
        ...,
        description="Explanation of how the step's findings shaped the ongoing investigation"
    )
    next_action_or_stopping_reason: str = Field(
        ...,
        description="The subsequent justified action or explicit reason for stopping"
    )
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    duration_ms: Optional[float] = Field(default=None, ge=0.0)
    error_message: Optional[str] = None
    is_adaptive_follow_up: bool = Field(
        default=False,
        description="Whether this step was selected adaptively based on observed intermediate analytical results"
    )
    adaptive_trigger: Optional[str] = Field(
        default=None,
        description="The specific empirical observation that triggered this follow-up test"
    )
    invocation_id: Optional[str] = Field(
        default=None,
        description="Unique execution identifier for this specific agent tool invocation"
    )
    upstream_dependencies: List[str] = Field(
        default_factory=list,
        description="Task IDs or Evidence IDs that directly fed into this step"
    )
    input_hash: Optional[str] = Field(
        default=None,
        description="SHA-256 hash of input parameters and data version"
    )
    output_reference: Optional[str] = Field(
        default=None,
        description="Reference to computational engine output"
    )
    validation_status: ValidationStatus = Field(
        default=ValidationStatus.NOT_APPLICABLE,
        description="Analytical validity status: VALIDATED, WARNING, INVALID, UNAVAILABLE, NOT_APPLICABLE"
    )
    validation_details: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Detailed validation findings (finiteness, bounds, Cochran's rule, sample consistency)"
    )

    @field_validator("duration_ms")
    @classmethod
    def validate_duration(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and v < 0:
            raise ValueError("duration_ms cannot be negative")
        return v


class EvidenceItem(BaseModel):
    evidence_id: str = Field(..., description="Unique evidence identifier (e.g. evi_01a2b3)")
    claim: str = Field(..., min_length=5, description="Factual claim or quantitative assertion")
    raw_output_reference: str = Field(
        ...,
        description="Stable reference to raw engine output (e.g. AnalyticsService.compute_correlations)"
    )
    raw_values: Dict[str, Any] = Field(
        ...,
        description="Deterministic ground truth numbers or categories produced by computation engine"
    )
    source_agent: AgentIdentifier = Field(..., description="Canonical agent that coordinated computation")
    computation_engine: str = Field(
        ...,
        description="Deterministic backend engine that produced the result (e.g. StatisticalAnalyticsEngine, MLService)"
    )
    dataset_id: str = Field(..., description="Associated dataset identifier")
    dataset_version_id: str = Field(..., description="Exact immutable dataset version identifier")
    metric_path: str = Field(..., description="Dot-notated path to metric (e.g. correlations.tenure_months.churn)")
    verification_status: VerificationStatus = Field(default=VerificationStatus.PENDING_VERIFICATION)
    verification_explanation: str = Field(
        ...,
        description="Detailed audit trail showing why the claim was marked VERIFIED, DISCREPANCY, or UNVERIFIABLE"
    )
    tolerance_rule: str = Field(
        default="EXACT_DISCRETE_OR_FLOAT_TOLERANCE",
        description="Specification of verification boundary: exact match for counts/categories, or relative float tolerance"
    )
    sha256_seal: Optional[str] = Field(
        default=None,
        description="Cryptographic integrity seal over raw values and provenance metadata (integrity mechanism, not truth proof)"
    )
    operation_id: Optional[str] = Field(default=None, description="Actual operation/task ID that generated this evidence")
    statistical_method: Optional[str] = Field(default=None, description="Statistical method applied (e.g. CHI_SQUARE, POINT_BISERIAL, TUKEY_IQR)")
    input_variables: List[str] = Field(default_factory=list, description="Input variables evaluated")
    sample_size: Optional[int] = Field(default=None, description="Total sample size evaluated")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Test parameters, significance thresholds, or tuning values")
    limitations: List[str] = Field(default_factory=list, description="Documented statistical or domain limitations")
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    @field_validator("evidence_id")
    @classmethod
    def validate_evidence_id(cls, v: str) -> str:
        if not re.match(r"^evi_[a-zA-Z0-9_-]+$", v):
            raise ValueError(f"Evidence ID '{v}' must match pattern '^evi_[a-zA-Z0-9_-]+$'")
        return v

    @field_validator("dataset_id")
    @classmethod
    def validate_dataset_id(cls, v: str) -> str:
        if not v.startswith("ds_"):
            raise ValueError(f"Dataset ID '{v}' must start with 'ds_'")
        return v

    @field_validator("dataset_version_id")
    @classmethod
    def validate_version_id(cls, v: str) -> str:
        if not v.startswith("dsv_"):
            raise ValueError(f"Dataset Version ID '{v}' must start with 'dsv_'")
        return v


class FindingClaim(BaseModel):
    finding_id: str
    assertion: str
    evidence_ids: List[str] = Field(default_factory=list)
    confidence_level: str = Field(default="HIGH", description="HIGH, MEDIUM, LOW, QUALIFIED")


class DecisionBrief(BaseModel):
    """
    Structured 16-section decision briefing produced by EvidenceOutcomeAgent and ReasoningDecisionAgent.
    Strictly separates descriptive facts, statistical associations, model predictions, uncertainties, and recommendations.
    """
    # Context
    business_question: Optional[str] = Field(default=None, description="Original business question or analytical objective")
    dataset_population: Optional[str] = Field(default=None, description="Dataset and target population under investigation")
    objective: Optional[str] = Field(default=None, description="Formal analytical objective")

    # Section 1: Executive Conclusion
    executive_conclusion: str = Field(..., min_length=10)

    # Section 2: Key Findings
    key_findings: List[FindingClaim] = Field(..., min_length=1)

    # Section 3: Competing Explanations or Hypotheses Considered
    competing_hypotheses_evaluated: List[Hypothesis] = Field(..., min_length=1)

    # Section 4: Effect Size and Uncertainty
    effect_size_and_uncertainty: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Observed effect sizes, confidence intervals, and uncertainty bounds"
    )

    # Section 5: Robustness and Sensitivity
    robustness_and_sensitivity: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Outlier sensitivity checks, full vs trimmed comparisons, and stability assessments"
    )

    # Section 6: Contradictory or Inconclusive Evidence
    contradictory_or_inconclusive_evidence: List[str] = Field(
        default_factory=list,
        description="Explicit documentation of inconclusive signals, contradictory subgroup patterns, or small cell counts"
    )

    # Section 7: Predictions and Uncertainty (when predictive model evaluated)
    predictions_and_uncertainty: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Model metrics, holdout test sample size, cross-validation scores, and feature importances"
    )

    # Section 8: Recommended Actions (traceable to evidence; empty list allowed when evidence is insufficient)
    recommended_actions: List[str] = Field(
        default_factory=list,
        description="Recommended actions supported by empirical evidence; empty list represents honest abstention when evidence is insufficient"
    )
    expected_outcomes: List[str] = Field(
        default_factory=list,
        description="Expected operational or quantitative outcomes"
    )

    # Section 9: Expected Direction of Impact
    expected_direction_of_impact: Optional[str] = Field(
        default=None,
        description="Expected qualitative or quantitative direction of business impact if recommendations are adopted"
    )

    # Section 10: Risk of Recommendation
    risk_of_recommendation: Optional[str] = Field(
        default=None,
        description="Operational, statistical, or strategic risks associated with acting on recommendations"
    )

    # Section 11: Risks and Limitations
    risks_and_limitations: List[str] = Field(..., min_length=1)

    # Section 12: What Cannot Be Concluded
    what_cannot_be_concluded: List[str] = Field(
        default_factory=list,
        description="Explicit statements of claims that CANNOT be made from the observational data"
    )

    # Section 13: Unanswered Questions & Further Information Needed
    unanswered_questions: List[str] = Field(default_factory=list)
    further_information_needed: List[str] = Field(
        default_factory=list,
        description="Recommended data collection or experimental interventions required to resolve uncertainties"
    )

    # Section 14: Confidence Level and Rationale
    confidence_level_and_rationale: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Overall confidence rating (HIGH, MEDIUM, LOW, QUALIFIED) and explicit justification"
    )

    # Section 15: Reproducibility & Provenance
    reproducibility_and_provenance: Dict[str, Any] = Field(
        ...,
        description="Dataset ID, active version ID, source file hash, sealed timestamp, receipt ID"
    )

    # Section 16: Causal Disclaimer
    causal_disclaimer: str = Field(
        default="All identified patterns, correlations, and feature importances reflect empirical observational associations within this dataset version snapshot. They do not constitute proof of causal influence or guarantee counterfactual outcomes.",
        description="Mandatory causal boundary disclaimer"
    )


class InvestigationRequest(BaseModel):
    dataset_id: str = Field(..., min_length=3, description="Target dataset identifier")
    dataset_version_id: Optional[str] = Field(default=None, description="Optional target version; defaults to active version")
    objective: str = Field(..., min_length=5, max_length=2000, description="Natural language analytical objective")
    scope_constraints: Optional[Dict[str, Any]] = Field(default=None, description="Optional analytical or feature constraints")
    source_opportunity_id: Optional[str] = Field(default=None, description="Discovered opportunity identifier from M8")
    max_steps: int = Field(default=15, ge=1, le=30, description="Maximum bounded execution steps")
    max_adaptive_steps: int = Field(default=5, ge=1, le=10, description="Maximum bounded adaptive follow-up iterations")

    @field_validator("dataset_id")
    @classmethod
    def validate_ds_id(cls, v: str) -> str:
        if not v.startswith("ds_"):
            raise ValueError(f"dataset_id '{v}' must start with 'ds_'")
        return v


class InvestigationFeasibility(BaseModel):
    is_feasible: bool
    status: str = Field(default="FEASIBLE", description="FEASIBLE, PARTIALLY_FEASIBLE, UNSUPPORTED_OUT_OF_DOMAIN")
    question_type: str = Field(
        default="DESCRIPTIVE",
        description="DESCRIPTIVE, COMPARATIVE, CORRELATION, PREDICTIVE_CLASSIFICATION, PREDICTIVE_REGRESSION, DATA_QUALITY, UNSUPPORTED"
    )
    target_candidate: Optional[str] = None
    identified_dimensions: List[str] = Field(default_factory=list)
    identified_measures: List[str] = Field(default_factory=list)
    missing_variables: List[str] = Field(default_factory=list)
    feasibility_notes: str
    question_understanding: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Mission 4 Universal Question Understanding specification"
    )
    analytical_plan: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Mission 5 Universal Analytical Planning Intelligence plan"
    )
    evidence_ledger: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Mission 6 Evaluated Evidence Ledger items"
    )
    execution_records: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Mission 6 Method Execution Contracts and Records"
    )
    plan_revisions: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Mission 6 Versioned Analytical Plan Revisions"
    )
    investigation_synthesis: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Mission 6 Evidence-Grounded Final Investigation Synthesis"
    )


class InvestigationResponse(BaseModel):
    investigation_id: str = Field(..., description="Unique investigation identifier (e.g. inv_01a2b3c4d5e6)")
    user_id: Optional[str] = Field(default=None, description="Owner user identifier")
    objective: str = Field(..., min_length=5)
    dataset_id: str
    dataset_version_id: str
    dataset_name: str
    status: InvestigationStatus = Field(default=InvestigationStatus.QUEUED)
    max_steps: int = Field(default=15, description="Configured maximum execution step budget")
    feasibility: InvestigationFeasibility
    questions_investigated: List[str] = Field(default_factory=list)
    hypotheses: List[Hypothesis] = Field(default_factory=list)
    steps: List[InvestigationStep] = Field(default_factory=list)
    evidence_items: List[EvidenceItem] = Field(default_factory=list)
    unresolved_questions: List[str] = Field(default_factory=list)
    decision_brief: Optional[DecisionBrief] = None
    statistical_summary: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Empirical distribution and group comparison statistics computed during investigation"
    )
    state_history: List[InvestigationStateTransition] = Field(
        default_factory=list,
        description="Formal lifecycle state transitions observed across the investigation"
    )
    question_understanding: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Mission 4 Universal Question Understanding specification"
    )
    analytical_plan: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Mission 5 Universal Analytical Planning Intelligence plan"
    )
    evidence_ledger: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Mission 6 Evaluated Evidence Ledger items"
    )
    execution_records: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Mission 6 Method Execution Contracts and Records"
    )
    plan_revisions: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Mission 6 Versioned Analytical Plan Revisions"
    )
    investigation_synthesis: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Mission 6 Evidence-Grounded Final Investigation Synthesis"
    )
    adaptive_decisions: List[AdaptiveDecisionTrace] = Field(
        default_factory=list,
        description="13-field standard causality traces for every adaptive decision taken"
    )
    deterministic_replay_token: Optional[str] = Field(
        default=None,
        description="Cryptographic token encapsulating seed, input parameters, and dataset version for bitwise replay"
    )
    cancellation_reason: Optional[str] = Field(
        default=None,
        description="Reason if the investigation was cancelled or halted prematurely"
    )
    stopping_reason: Optional[str] = None
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: Optional[str] = None
    total_duration_ms: Optional[float] = None

    @field_validator("investigation_id")
    @classmethod
    def validate_inv_id(cls, v: str) -> str:
        if not re.match(r"^inv_[a-zA-Z0-9_-]+$", v):
            raise ValueError(f"investigation_id '{v}' must match pattern '^inv_[a-zA-Z0-9_-]+$'")
        return v


class InvestigationSuggestion(BaseModel):
    title: str = Field(..., min_length=3)
    objective: str = Field(..., min_length=10)
    category: str = Field(default="GENERAL", description="DESCRIPTIVE, CORRELATION, PREDICTIVE_CLASSIFICATION, QUALITY_AUDIT")
    target_column: Optional[str] = None
    relevant_columns: List[str] = Field(default_factory=list)
    feasibility_rationale: str
    opportunity_id: Optional[str] = None
    priority_level: Optional[str] = None
    composite_priority_score: Optional[float] = None
    priority_rationale: Optional[str] = None
    discovery_evidence: Optional[Dict[str, Any]] = None
    recommended_next_step: Optional[str] = None
