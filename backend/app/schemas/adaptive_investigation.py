"""
AURA Mission 6: Adaptive Investigation Engine Schemas
Defines typed validation models for:
- Method Execution Contracts & Execution Records (MethodExecutionRecord, ExecutionState)
- Evaluated Evidence Ledger (EvaluatedEvidenceItem, EvidenceClassification, EvidenceQualityScore)
- Adaptive Decision Records & Causality Traces (AdaptiveDecision, AdaptiveDecisionType)
- Plan Versioning & Revisions (PlanRevision)
- Stopping Assessment & Progress Monitoring (StoppingAssessment, StoppingReason)
- Evidence-Grounded Final Synthesis (InvestigationSynthesis, SynthesisFinding)
"""
from typing import Dict, Any, List, Optional
from enum import Enum
from datetime import datetime, timezone
from pydantic import BaseModel, Field

from app.schemas.analytical_plan import AnalyticalPlanStep, DependencyGraph, MethodCategory


class ExecutionState(str, Enum):
    """Execution state of a single analytical step."""
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    SUCCESS = "SUCCESS"
    PARTIAL_SUCCESS = "PARTIAL_SUCCESS"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"
    SKIPPED = "SKIPPED"
    CANCELLED = "CANCELLED"


class EvidenceClassification(str, Enum):
    """Method-aware scientific classification of empirical evidence."""
    DESCRIPTIVE = "DESCRIPTIVE"
    EXPLORATORY = "EXPLORATORY"
    ASSOCIATIONAL = "ASSOCIATIONAL"
    ROBUST_ASSOCIATION = "ROBUST_ASSOCIATION"
    PREDICTIVE = "PREDICTIVE"
    VALIDATED_PREDICTIVE = "VALIDATED_PREDICTIVE"
    CONTRADICTORY = "CONTRADICTORY"
    POTENTIAL_DIVERGENCE = "POTENTIAL_DIVERGENCE"
    INCONCLUSIVE = "INCONCLUSIVE"
    INSUFFICIENT = "INSUFFICIENT"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    OBSERVED = "OBSERVED"
    INVALID = "INVALID"


class EvidenceDependencyType(str, Enum):
    """Dependency relationship between evidence items to prevent double-counting."""
    PRIMARY_DIRECT = "PRIMARY_DIRECT"
    SUPPORTING_DEPENDENT = "SUPPORTING_DEPENDENT"
    INDEPENDENT_CONFIRMATORY = "INDEPENDENT_CONFIRMATORY"
    ROBUSTNESS_CHECK = "ROBUSTNESS_CHECK"
    CONTRADICTORY = "CONTRADICTORY"


class AdaptiveDecisionType(str, Enum):
    """Justified decisions emitted by the adaptive decision engine."""
    EXECUTE_NEXT_PLANNED_STEP = "EXECUTE_NEXT_PLANNED_STEP"
    PRIORITIZE_STEP = "PRIORITIZE_STEP"
    ADD_SUPPORTED_ANALYSIS = "ADD_SUPPORTED_ANALYSIS"
    REVISE_PLAN = "REVISE_PLAN"
    REFINE_HYPOTHESIS = "REFINE_HYPOTHESIS"
    INVESTIGATE_CONTRADICTION = "INVESTIGATE_CONTRADICTION"
    BACKTRACK_TO_PREVIOUS_BRANCH = "BACKTRACK_TO_PREVIOUS_BRANCH"
    REQUEST_CLARIFICATION = "REQUEST_CLARIFICATION"
    DEFER_STEP = "DEFER_STEP"
    STOP_SUFFICIENT_EVIDENCE = "STOP_SUFFICIENT_EVIDENCE"
    STOP_BUDGET_EXHAUSTED = "STOP_BUDGET_EXHAUSTED"
    STOP_NO_PROGRESS = "STOP_NO_PROGRESS"
    STOP_UNSUPPORTED = "STOP_UNSUPPORTED"
    STOP_EXECUTION_FAILURE = "STOP_EXECUTION_FAILURE"
    STOP_USER_REQUEST = "STOP_USER_REQUEST"


class StoppingReason(str, Enum):
    """Explicit stopping condition triggered."""
    SUFFICIENT_EVIDENCE = "SUFFICIENT_EVIDENCE"
    BUDGET_EXHAUSTED = "BUDGET_EXHAUSTED"
    NO_PROGRESS = "NO_PROGRESS"
    UNSUPPORTED_SCOPE = "UNSUPPORTED_SCOPE"
    CRITICAL_FAILURE = "CRITICAL_FAILURE"
    CLARIFICATION_REQUIRED = "CLARIFICATION_REQUIRED"
    USER_CANCELLED = "USER_CANCELLED"


class MethodExecutionRecord(BaseModel):
    """
    Standard method execution contract capturing complete input/output provenance,
    execution state, duration, warnings, errors, and reproducible parameters.
    """
    execution_id: str = Field(description="Unique execution identifier")
    investigation_id: str = Field(description="Investigation identifier")
    plan_id: str = Field(description="Associated analytical plan identifier")
    step_id: str = Field(description="Associated plan step identifier")
    method_id: str = Field(description="Analytical method identifier executed")
    method_name: str = Field(description="Display name of the executed method")
    category: MethodCategory = Field(description="Method category")
    dataset_id: str = Field(description="Target dataset identifier")
    dataset_version_id: str = Field(description="Exact immutable dataset version evaluated")
    inputs: Dict[str, Any] = Field(default_factory=dict, description="Input parameters provided to method")
    execution_state: ExecutionState = Field(default=ExecutionState.PENDING, description="Execution status")
    start_time: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    end_time: Optional[str] = None
    duration_ms: float = Field(default=0.0, ge=0.0, description="Duration in milliseconds")
    output_result: Dict[str, Any] = Field(default_factory=dict, description="Raw deterministic output from calculation")
    result_schema: str = Field(default="UNKNOWN", description="Schema identifier of the output")
    is_valid: bool = Field(default=True, description="True if output satisfies structural validation")
    errors: List[str] = Field(default_factory=list, description="Execution errors if failed")
    warnings: List[str] = Field(default_factory=list, description="Execution warnings")
    cost: int = Field(default=1, ge=0, description="Budget cost consumed")
    seed: Optional[int] = Field(default=42, description="Random seed used for deterministic execution")
    evidence_ids: List[str] = Field(default_factory=list, description="IDs of evidence items generated")


class EvidenceQualityScore(BaseModel):
    """Granular, method-aware evidence quality evaluation."""
    sample_size: int = Field(ge=0, description="Total observations in analysis")
    sample_size_valid: bool = Field(default=True, description="True if meets minimum method threshold")
    assumptions_met: bool = Field(default=True, description="True if underlying statistical assumptions hold")
    effect_size_observed: Optional[float] = Field(default=None, description="Observed effect size (r, d, V, R2)")
    confidence_interval: Optional[List[float]] = Field(default=None, description="95% Confidence Interval [lower, upper]")
    uncertainty_quantified: bool = Field(default=True, description="True if uncertainty was rigorously quantified")
    uncertainty_notes: List[str] = Field(default_factory=list, description="Limitations or caveats regarding uncertainty")
    quality_rating: str = Field(default="HIGH", description="HIGH, MODERATE, LOW, UNACCEPTABLE")


class EvaluatedEvidenceItem(BaseModel):
    """
    Evidence item with full scientific validation, quality scoring, research-question
    relevance, and cryptographic integrity seal.
    """
    evidence_id: str = Field(description="Unique evidence identifier, e.g. evi_01a2b3")
    investigation_id: str = Field(description="Associated investigation identifier")
    source_step_id: str = Field(description="Plan step identifier that produced this evidence")
    source_method_id: str = Field(description="Method identifier that produced this evidence")
    claim: str = Field(description="Clear, evidence-grounded factual statement")
    classification: EvidenceClassification = Field(description="Classification of evidence")
    quality: EvidenceQualityScore = Field(description="Granular quality and uncertainty score")
    dependency_type: EvidenceDependencyType = Field(
        default=EvidenceDependencyType.PRIMARY_DIRECT,
        description="Dependency relationship between evidence items to prevent double-counting",
    )
    parent_evidence_id: Optional[str] = Field(
        default=None,
        description="Parent evidence ID if this item is dependent, confirmatory, or a robustness check",
    )
    relevance_to_question: str = Field(description="Explanation of how this evidence addresses the user's question")
    answered_objectives: List[str] = Field(default_factory=list, description="Subquestions or objectives addressed")
    unresolved_objectives: List[str] = Field(default_factory=list, description="Subquestions still unresolved")
    raw_values: Dict[str, Any] = Field(default_factory=dict, description="Underlying numerical output")
    limitations: List[str] = Field(default_factory=list, description="Documented statistical/observational limitations")
    sha256_seal: str = Field(description="Cryptographic seal of raw values and provenance")
    dataset_version_id: Optional[str] = Field(default=None, description="Exact dataset version ID evaluated")
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class AdaptiveDecision(BaseModel):
    """
    Traceable decision record emitted after evidence evaluation explaining why
    the next step was selected, deferred, added, or why the investigation stopped.
    """
    decision_id: str = Field(description="Unique decision identifier")
    investigation_id: str = Field(description="Investigation identifier")
    step_number: int = Field(description="Step index at which decision was taken")
    decision_type: AdaptiveDecisionType = Field(description="Type of adaptive decision")
    trigger: str = Field(description="Specific empirical evidence or condition triggering decision")
    decision_rationale: str = Field(description="Scientific rationale for the chosen action")
    evidence_ids_considered: List[str] = Field(default_factory=list, description="Evidence items evaluated")
    candidate_actions: List[str] = Field(default_factory=list, description="Actions evaluated")
    selected_action: str = Field(description="Chosen next operation or step ID")
    rejected_alternatives: List[Dict[str, str]] = Field(
        default_factory=list,
        description="Alternative actions evaluated and why they were not chosen"
    )
    budget_remaining: int = Field(description="Execution budget remaining after decision")
    cost_delta: int = Field(default=1, description="Budget cost associated with this action")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Confidence in the decision")
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class PlanRevision(BaseModel):
    """Versioned record of a plan adaptation triggered by empirical evidence."""
    revision_id: str = Field(description="Unique plan revision identifier")
    plan_id: str = Field(description="Root analytical plan identifier")
    version: int = Field(ge=2, description="Plan revision number (2, 3, ...)")
    trigger_evidence_id: Optional[str] = Field(default=None, description="Evidence triggering the revision")
    trigger_rationale: str = Field(description="Explanation of why the plan was revised")
    added_steps: List[AnalyticalPlanStep] = Field(default_factory=list, description="Newly planned steps")
    removed_step_ids: List[str] = Field(default_factory=list, description="Steps removed from the plan")
    deferred_step_ids: List[str] = Field(default_factory=list, description="Steps deferred pending more evidence")
    revised_dag: DependencyGraph = Field(description="Revalidated DAG reflecting new dependencies")
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class StoppingAssessment(BaseModel):
    """Audit of whether an investigation should stop or continue."""
    should_stop: bool = Field(description="True if a stopping condition is met")
    primary_reason: StoppingReason = Field(description="Primary stopping reason")
    explanation: str = Field(description="Detailed scientific/operational explanation")
    evidence_sufficiency_ratio: float = Field(default=1.0, ge=0.0, le=1.0)
    budget_remaining: int = Field(default=0)
    consecutive_no_progress_count: int = Field(default=0)


class FindingProvenanceTrace(BaseModel):
    """Complete provenance and scientific lineage for a synthesis finding."""
    primary_evidence_id: str = Field(description="Primary evidence supporting finding")
    robustness_evidence_ids: List[str] = Field(default_factory=list, description="Robustness check evidence IDs")
    dependent_evidence_ids: List[str] = Field(default_factory=list, description="Dependent evidence IDs (anti-double-counted)")
    source_opportunity_id: Optional[str] = Field(default=None, description="Discovered opportunity ID that initiated branch")
    subgroup_consistency: Optional[str] = Field(default=None, description="CONSISTENT, DIVERGENT, UNDERPOWERED, or NOT_APPLICABLE")
    multiplicity_adjusted: bool = Field(default=False, description="Whether p-values were multiplicity adjusted")
    sample_limitation_warning: Optional[str] = Field(default=None, description="Caveat regarding sample limitations")
    calibrated_claim_status: str = Field(default="OBSERVED", description="Calibrated claim status")


class SynthesisFinding(BaseModel):
    """Granular evidence-grounded finding in final synthesis."""
    finding_id: str = Field(description="Unique finding identifier")
    claim: str = Field(description="Factual assertion")
    evidence_ids: List[str] = Field(default_factory=list, description="Supporting evidence IDs")
    source_step_id: str = Field(description="Source plan step")
    relevant_variables: List[str] = Field(default_factory=list, description="Variables evaluated")
    quantitative_metrics: Dict[str, Any] = Field(default_factory=dict, description="Observed effect sizes/values")
    evidence_classification: EvidenceClassification = Field(description="Method classification")
    calibrated_claim_status: str = Field(
        default="OBSERVED",
        description="Calibrated claim status (OBSERVED, EXPLORATORY, ASSOCIATIONAL, ROBUST_ASSOCIATION, VALIDATED_PREDICTIVE, CONTRADICTORY, INSUFFICIENT_EVIDENCE)",
    )
    provenance_trace: Optional[FindingProvenanceTrace] = Field(
        default=None,
        description="Detailed provenance, robustness verification, and dependency lineage",
    )
    limitations: List[str] = Field(default_factory=list, description="Specific limitations")
    uncertainty: str = Field(description="Uncertainty quantification or bounds")


class InvestigationSynthesis(BaseModel):
    """
    Evidence-grounded final investigation synthesis generated when an investigation
    terminates, synthesizing all completed results into an executive brief.
    """
    investigation_id: str = Field(description="Investigation identifier")
    original_question: str = Field(description="User's exact natural language question")
    investigation_objective: str = Field(description="Formal analytical objective")
    executive_conclusion: str = Field(description="Clear, evidence-grounded direct answer")
    key_findings: List[SynthesisFinding] = Field(default_factory=list, description="Evidence-backed findings")
    contradictory_evidence: List[str] = Field(
        default_factory=list,
        description="Explicit documentation of conflicting or divergent findings"
    )
    hypothesis_outcomes: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Status of tested hypotheses (SUPPORTED, NOT_SUPPORTED, etc.)"
    )
    investigation_history_summary: List[str] = Field(default_factory=list, description="Chronological step execution log")
    adaptive_decision_summary: List[str] = Field(default_factory=list, description="Summary of adaptive branchings")
    unanswered_questions: List[str] = Field(default_factory=list, description="Questions left unresolved")
    risks_and_limitations: List[str] = Field(default_factory=list, description="Known analytical and domain limitations")
    stopping_rationale: str = Field(description="Why the investigation concluded")
    recommended_actions: List[str] = Field(default_factory=list, description="Traceable next recommendations")
    reproducibility_token: str = Field(description="SHA-256 seal for deterministic replay")
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
