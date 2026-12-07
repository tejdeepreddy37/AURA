"""
AURA Question Understanding Schemas & Contracts
Defines typed validation models for the Universal Question Understanding Engine:
- Intent taxonomy (10 canonical analytical intents + out of domain)
- Multi-evidence variable mapping grounded in Mission 3 Dataset Intelligence
- Question decomposition into dependency-aware subquestions
- Feasibility, dataset readiness vs implemented capability distinction
- Causal language detection and scientific observational limitations
- Ambiguity and clarification prompting
"""
from enum import Enum
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
import uuid
import re
from pydantic import BaseModel, Field, field_validator


class IntentType(str, Enum):
    DESCRIPTIVE = "DESCRIPTIVE"
    COMPARISON = "COMPARISON"
    ASSOCIATION = "ASSOCIATION"
    EXPLANATORY_INVESTIGATIVE = "EXPLANATORY_INVESTIGATIVE"
    PREDICTION = "PREDICTION"
    SEGMENTATION = "SEGMENTATION"
    ANOMALY_DETECTION = "ANOMALY_DETECTION"
    TEMPORAL_TREND = "TEMPORAL_TREND"
    CAUSAL = "CAUSAL"
    RELATIONAL_INVESTIGATION = "RELATIONAL_INVESTIGATION"
    OPEN_ENDED_EXPLORATION = "OPEN_ENDED_EXPLORATION"
    UNSUPPORTED_OUT_OF_DOMAIN = "UNSUPPORTED_OUT_OF_DOMAIN"


class MappingType(str, Enum):
    EXACT_MATCH = "EXACT_MATCH"
    CASE_INSENSITIVE_MATCH = "CASE_INSENSITIVE_MATCH"
    NORMALIZED_NAME_MATCH = "NORMALIZED_NAME_MATCH"
    SEMANTIC_TOKEN_MATCH = "SEMANTIC_TOKEN_MATCH"
    SEMANTIC_ROLE_MATCH = "SEMANTIC_ROLE_MATCH"
    SYNONYM_ALIAS_MATCH = "SYNONYM_ALIAS_MATCH"
    TARGET_INFERENCE_MATCH = "TARGET_INFERENCE_MATCH"


class ConfidenceLevel(str, Enum):
    HIGH = "HIGH"
    MODERATE = "MODERATE"
    LOW = "LOW"


class QuestionFeasibilityStatus(str, Enum):
    SUPPORTED = "SUPPORTED"
    PARTIALLY_SUPPORTED = "PARTIALLY_SUPPORTED"
    NEEDS_CLARIFICATION = "NEEDS_CLARIFICATION"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    UNSUPPORTED = "UNSUPPORTED"


class AmbiguityType(str, Enum):
    NONE = "NONE"
    MULTIPLE_CANDIDATE_VARIABLES = "MULTIPLE_CANDIDATE_VARIABLES"
    MISSING_GROUPING_VARIABLE = "MISSING_GROUPING_VARIABLE"
    MISSING_TARGET_VARIABLE = "MISSING_TARGET_VARIABLE"
    CONFLICTING_OBJECTIVES = "CONFLICTING_OBJECTIVES"
    VAGUE_REFERENT = "VAGUE_REFERENT"


class VariableMapping(BaseModel):
    user_phrase: str = Field(..., description="Original phrase or token from the user question")
    matched_variable: str = Field(..., description="Actual column name in the dataset")
    mapping_type: MappingType = Field(..., description="How the variable was identified")
    confidence: ConfidenceLevel = Field(default=ConfidenceLevel.MODERATE)
    evidence: List[str] = Field(default_factory=list, description="Concrete evidence supporting the match")
    alternative_candidates: List[str] = Field(default_factory=list, description="Other plausible candidate columns")
    is_ambiguous: bool = Field(default=False, description="True if multiple columns match with similar confidence")
    semantic_role: Optional[str] = Field(default=None, description="Mission 3 inferred semantic role")
    is_quarantined_identifier: bool = Field(default=False, description="True if column is quarantined from modeling")


class Subquestion(BaseModel):
    subquestion_id: str = Field(..., description="Identifier (e.g. sq_1)")
    question: str = Field(..., description="Natural language subquestion")
    intent: IntentType = Field(..., description="Specific analytical intent of this subquestion")
    target_variable: Optional[str] = Field(default=None, description="Identified outcome variable if applicable")
    focal_variables: List[str] = Field(default_factory=list, description="Columns to examine for this subquestion")
    execution_order: int = Field(..., ge=1, description="Sequential dependency order")
    rationale: str = Field(..., description="Why this subquestion is necessary to address the overall objective")


class CausalAssessment(BaseModel):
    has_causal_language: bool = Field(default=False, description="True if explicit causal words were used")
    detected_causal_phrases: List[str] = Field(default_factory=list, description="Causal terms found in query")
    dataset_is_observational: bool = Field(
        default=True,
        description="True for standard observational tables without experimental randomization"
    )
    causal_identification_possible: bool = Field(
        default=False,
        description="False when unobserved confounding cannot be ruled out"
    )
    can_only_address_via_association: bool = Field(
        default=True,
        description="True when causal questions must be downgraded to observational associations"
    )
    limitations_and_caveats: List[str] = Field(default_factory=list)
    required_assumptions_for_causal_inference: List[str] = Field(default_factory=list)


class AmbiguityAssessment(BaseModel):
    is_ambiguous: bool = Field(default=False)
    ambiguity_type: AmbiguityType = Field(default=AmbiguityType.NONE)
    details: Optional[str] = Field(default=None)
    candidate_interpretations: List[str] = Field(default_factory=list)
    clarification_needed: bool = Field(default=False)
    suggested_clarification_question: Optional[str] = Field(default=None)


class CapabilityReadinessComparison(BaseModel):
    dataset_suitable: bool = Field(..., description="True if dataset structure meets theoretical prerequisites")
    implemented_in_aura: bool = Field(..., description="True if AURA implements execution for this capability")
    readiness_notes: str = Field(...)
    unmet_prerequisites: List[str] = Field(default_factory=list)


class QuestionUnderstandingRequest(BaseModel):
    dataset_id: str = Field(..., min_length=3, description="Target dataset identifier (e.g. ds_af7d24644a57)")
    question: str = Field(..., min_length=2, max_length=2000, description="Natural language analytical question")
    version_id: Optional[str] = Field(default=None, description="Optional dataset version ID")

    @field_validator("dataset_id")
    @classmethod
    def validate_dataset_id(cls, v: str) -> str:
        if not v.startswith("ds_"):
            raise ValueError(f"dataset_id '{v}' must start with 'ds_'")
        return v


class QuestionUnderstandingResponse(BaseModel):
    understanding_id: str = Field(
        default_factory=lambda: f"und_{uuid.uuid4().hex[:12]}",
        description="Unique question understanding transaction ID"
    )
    dataset_id: str
    version_id: Optional[str] = None
    original_question: str
    normalized_question: str
    primary_intent: IntentType
    secondary_intents: List[IntentType] = Field(default_factory=list)
    all_detected_intents: List[IntentType] = Field(default_factory=list)
    objective_summary: str
    target_candidate: Optional[str] = None
    target_status: str = Field(default="IDENTIFIED", description="IDENTIFIED, NO_CLEAR_TARGET_IDENTIFIED, NOT_APPLICABLE")
    variable_mappings: List[VariableMapping] = Field(default_factory=list)
    unmapped_phrases: List[str] = Field(default_factory=list)
    subquestions: List[Subquestion] = Field(default_factory=list)
    feasibility_status: QuestionFeasibilityStatus
    feasibility_notes: str
    dataset_readiness: CapabilityReadinessComparison
    missing_requirements: List[str] = Field(default_factory=list)
    unsupported_aspects: List[str] = Field(default_factory=list)
    alternative_supported_formulation: Optional[str] = None
    ambiguity: AmbiguityAssessment
    causal_assessment: CausalAssessment
    overall_confidence: ConfidenceLevel = Field(default=ConfidenceLevel.HIGH)
    confidence_rationale: str
    next_step_recommendation: str
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
