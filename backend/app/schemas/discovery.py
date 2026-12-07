"""
AURA Mission 8 — Autonomous Discovery & Investigation Opportunity Intelligence Schemas
Defines structured Opportunity Categories, Discovery Opportunity models, Scoring Metrics,
and Prioritization Rationals.
"""
from enum import Enum
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class OpportunityCategory(str, Enum):
    DISTRIBUTIONAL_IRREGULARITY = "DISTRIBUTIONAL_IRREGULARITY"
    SEGMENT_DIFFERENCE = "SEGMENT_DIFFERENCE"
    VARIABLE_RELATIONSHIP = "VARIABLE_RELATIONSHIP"
    OUTCOME_ASSOCIATION = "OUTCOME_ASSOCIATION"
    OUTLIER_PATTERN = "OUTLIER_PATTERN"
    UNUSUAL_SUBGROUP = "UNUSUAL_SUBGROUP"
    AGGREGATE_SUBGROUP_DIVERGENCE = "AGGREGATE_SUBGROUP_DIVERGENCE"
    TEMPORAL_SHIFT = "TEMPORAL_SHIFT"
    RISK_CONCENTRATION = "RISK_CONCENTRATION"
    DATA_QUALITY_ANOMALY = "DATA_QUALITY_ANOMALY"


class OpportunityStatus(str, Enum):
    CANDIDATE = "CANDIDATE"
    ACTIVE = "ACTIVE"
    INVESTIGATING = "INVESTIGATING"
    CONFIRMED = "CONFIRMED"
    REVISED = "REVISED"
    RESOLVED = "RESOLVED"
    PRUNED = "PRUNED"
    INFEASIBLE = "INFEASIBLE"


class OpportunityEvidence(BaseModel):
    metric_name: str
    observed_value: Any
    baseline_value: Optional[Any] = None
    statistical_signal: Optional[float] = None
    sample_size: int
    data_grounding: str
    limitations: List[str] = Field(default_factory=list)


class DiscoveryScoreBreakdown(BaseModel):
    signal_strength: float = Field(..., ge=0.0, le=1.0, description="Empirical strength of observed pattern / divergence")
    data_adequacy: float = Field(..., ge=0.0, le=1.0, description="Sample size and completeness backing the signal")
    analytical_feasibility: float = Field(..., ge=0.0, le=1.0, description="Method readiness and absence of identifier contamination")
    potential_investigative_value: float = Field(..., ge=0.0, le=1.0, description="Novelty and decision relevance")
    composite_priority_score: float = Field(..., ge=0.0, le=100.0, description="Weighted composite score out of 100")
    scoring_formulation: str
    scoring_caveats: str


class InvestigationOpportunity(BaseModel):
    opportunity_id: str = Field(..., description="Unique opportunity ID (e.g. opp_disc_01)")
    dataset_id: str
    dataset_version_id: str
    title: str = Field(..., min_length=3)
    investigative_question: str = Field(..., min_length=10)
    category: OpportunityCategory
    target_variable: Optional[str] = None
    variables_involved: List[str] = Field(default_factory=list)
    discovery_evidence: OpportunityEvidence
    why_generated: str
    supporting_metrics: Dict[str, Any] = Field(default_factory=dict)
    candidate_methods: List[str] = Field(default_factory=list)
    analytical_feasibility: str = "FEASIBLE"
    priority_rank: int = 1
    priority_level: str = "HIGH"  # HIGH, MEDIUM, LOW
    score_breakdown: DiscoveryScoreBreakdown
    priority_rationale: str
    status: OpportunityStatus = OpportunityStatus.CANDIDATE
    recommended_next_step: str
    is_suppressed: bool = False
    suppression_reason: Optional[str] = None


class DiscoveryOpportunityProfile(BaseModel):
    dataset_id: str
    dataset_version_id: str
    total_candidates_detected: int
    prioritized_opportunities: List[InvestigationOpportunity] = Field(default_factory=list)
    suppressed_opportunities: List[InvestigationOpportunity] = Field(default_factory=list)
    discovery_summary: str
    method_readiness: Dict[str, bool] = Field(default_factory=dict)
    dataset_quality_notes: Optional[str] = None
    evaluated_at: str
