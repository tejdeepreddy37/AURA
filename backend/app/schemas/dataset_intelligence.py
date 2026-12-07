"""
AURA Universal Dataset Intelligence Schemas & Contracts
Defines typed validation models for Phase B through Phase H:
- Semantic Variable Intelligence & Multi-role Classification
- Dataset Structural Intelligence & Distribution Patterns
- Multidimensional Data Quality Assessment
- Analytical Readiness & Capability Mapping
- Target & Feature Candidate Discovery
- Data-grounded Analytical Opportunities & Non-causal Caveats
- Unified Dataset Intelligence Profile
"""
from enum import Enum
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field


class SemanticRole(str, Enum):
    # Identifiers & Keys
    IDENTIFIER = "IDENTIFIER"
    PRIMARY_KEY_CANDIDATE = "PRIMARY_KEY_CANDIDATE"
    FOREIGN_KEY_CANDIDATE = "FOREIGN_KEY_CANDIDATE"

    # Numeric & Measurements
    NUMERIC_MEASUREMENT = "NUMERIC_MEASUREMENT"
    MONETARY_FINANCIAL = "MONETARY_FINANCIAL"
    COUNT = "COUNT"
    PERCENTAGE_RATE = "PERCENTAGE_RATE"
    CONTINUOUS = "CONTINUOUS"
    DISCRETE = "DISCRETE"

    # Categorical & Segmentations
    BINARY = "BINARY"
    CATEGORICAL = "CATEGORICAL"
    ORDINAL = "ORDINAL"
    GROUPING_SEGMENT = "GROUPING_SEGMENT"

    # Temporal & Spatial
    TEMPORAL = "TEMPORAL"
    DATE = "DATE"
    TIMESTAMP = "TIMESTAMP"
    DURATION = "DURATION"
    GEOGRAPHIC = "GEOGRAPHIC"

    # Modeling Roles
    TARGET_OUTCOME_CANDIDATE = "TARGET_OUTCOME_CANDIDATE"
    FEATURE_PREDICTOR_CANDIDATE = "FEATURE_PREDICTOR_CANDIDATE"

    # Text & Structure
    TEXT = "TEXT"
    FREE_TEXT = "FREE_TEXT"
    CONSTANT = "CONSTANT"
    UNKNOWN_AMBIGUOUS = "UNKNOWN_AMBIGUOUS"


class ConfidenceLevel(str, Enum):
    HIGH = "HIGH"
    MODERATE = "MODERATE"
    LOW = "LOW"
    UNCERTAIN = "UNCERTAIN"


class CapabilityStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    CONDITIONALLY_AVAILABLE = "CONDITIONALLY_AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


class AnalyticalCapabilityType(str, Enum):
    DESCRIPTIVE_STATISTICS = "DESCRIPTIVE_STATISTICS"
    DISTRIBUTION_ANALYSIS = "DISTRIBUTION_ANALYSIS"
    CORRELATION_ANALYSIS = "CORRELATION_ANALYSIS"
    NUMERIC_ASSOCIATION = "NUMERIC_ASSOCIATION"
    CATEGORICAL_ASSOCIATION = "CATEGORICAL_ASSOCIATION"
    GROUP_COMPARISONS = "GROUP_COMPARISONS"
    STATISTICAL_SIGNIFICANCE_TESTING = "STATISTICAL_SIGNIFICANCE_TESTING"
    BINARY_OUTCOME_ANALYSIS = "BINARY_OUTCOME_ANALYSIS"
    REGRESSION = "REGRESSION"
    CLASSIFICATION = "CLASSIFICATION"
    OUTLIER_SENSITIVITY = "OUTLIER_SENSITIVITY"
    SUBGROUP_ANALYSIS = "SUBGROUP_ANALYSIS"
    MULTIVARIABLE_ANALYSIS = "MULTIVARIABLE_ANALYSIS"


class TargetType(str, Enum):
    BINARY_CLASSIFICATION = "BINARY_CLASSIFICATION"
    MULTICLASS_CLASSIFICATION = "MULTICLASS_CLASSIFICATION"
    CONTINUOUS_REGRESSION = "CONTINUOUS_REGRESSION"
    ORDINAL_OUTCOME = "ORDINAL_OUTCOME"
    COUNT_OUTCOME = "COUNT_OUTCOME"


class VariableIntelligence(BaseModel):
    name: str = Field(..., description="Column name")
    physical_type: str = Field(..., description="Pandas underlying dtype")
    inferred_type: str = Field(..., description="Coarse inferred type (INTEGER, FLOAT, CATEGORICAL, DATETIME, STRING, BOOLEAN, EMPTY)")
    primary_role: SemanticRole = Field(..., description="Primary semantic role classification")
    secondary_roles: List[SemanticRole] = Field(default_factory=list, description="Non-mutually exclusive secondary roles")
    confidence: ConfidenceLevel = Field(..., description="Interpretability confidence level")
    confidence_score: float = Field(default=1.0, ge=0.0, le=1.0, description="Heuristic confidence score")
    supporting_evidence: List[str] = Field(default_factory=list, description="Observable empirical or naming evidence supporting this role")
    contradicting_evidence: List[str] = Field(default_factory=list, description="Observable evidence running counter to this role")
    alternative_roles: List[SemanticRole] = Field(default_factory=list, description="Plausible alternative semantic roles")
    uncertainty_reason: Optional[str] = Field(default=None, description="Explicit rationale for uncertainty or ambiguity")
    cardinality: int = Field(..., ge=0, description="Count of distinct non-null values")
    unique_ratio: float = Field(..., ge=0.0, le=1.0, description="Ratio of distinct values to non-null row count")
    missing_count: int = Field(..., ge=0, description="Null value count")
    missing_percentage: float = Field(..., ge=0.0, le=100.0, description="Null percentage")
    is_constant: bool = Field(default=False, description="True if variable has 0 or 1 unique values")
    is_identifier: bool = Field(default=False, description="True if variable functions as an entity identifier")
    is_potential_target: bool = Field(default=False, description="True if variable qualifies as an analytical target candidate")
    is_potential_predictor: bool = Field(default=False, description="True if variable qualifies as a modeling predictor feature")
    numeric_characteristics: Optional[Dict[str, Any]] = Field(default=None, description="Detailed numeric distribution metrics")
    categorical_characteristics: Optional[Dict[str, Any]] = Field(default=None, description="Categorical frequencies and entropy")
    temporal_characteristics: Optional[Dict[str, Any]] = Field(default=None, description="Date/timestamp parsing properties")
    warnings: List[str] = Field(default_factory=list, description="Variable-level data quality or modeling caveats")


class TargetCandidate(BaseModel):
    column_name: str = Field(..., description="Target variable candidate column name")
    target_type: TargetType = Field(..., description="Target modeling category")
    confidence: ConfidenceLevel = Field(..., description="Confidence in this candidate assignment")
    suitability_score: float = Field(..., ge=0.0, le=1.0, description="Analytical suitability score")
    evidence: List[str] = Field(default_factory=list, description="Empirical and semantic evidence for target candidacy")
    limitations_or_leakage_risks: List[str] = Field(default_factory=list, description="Identified limitations or leakage risks")
    suitable_analytical_methods: List[str] = Field(default_factory=list, description="Compatible statistical and ML algorithms")


class FeatureCandidate(BaseModel):
    column_name: str = Field(..., description="Predictor feature column name")
    feature_type: str = Field(..., description="NUMERIC, CATEGORICAL, BINARY, or TEMPORAL_FEATURE")
    suitability_score: float = Field(..., ge=0.0, le=1.0, description="Predictor suitability score")
    importance_rationale: str = Field(..., description="Why this feature is an appropriate candidate")
    recommended_preprocessing: str = Field(..., description="Recommended preprocessing steps (e.g. median imputation, scaling, encoding)")


class CapabilityAssessment(BaseModel):
    capability: AnalyticalCapabilityType = Field(..., description="Canonical analytical capability")
    status: CapabilityStatus = Field(..., description="Readiness status")
    reason: str = Field(..., description="Detailed explanation of status determination")
    required_variables: List[str] = Field(default_factory=list, description="Required variable types or specific columns")
    eligible_variables: List[str] = Field(default_factory=list, description="Specific columns in this dataset satisfying requirements")
    sample_size_notes: str = Field(..., description="Observations on statistical power and row count suitability")
    key_assumptions: List[str] = Field(default_factory=list, description="Mathematical and statistical assumptions for valid execution")
    blocking_issues: List[str] = Field(default_factory=list, description="Issues preventing execution if UNAVAILABLE")
    warnings: List[str] = Field(default_factory=list, description="Advisories for execution under current dataset conditions")


class AnalyticalOpportunity(BaseModel):
    id: str = Field(..., description="Unique opportunity identifier (e.g. opp_churn_retention)")
    category: str = Field(..., description="Analytical category (e.g. OUTCOME_PREDICTION, SEGMENT_COMPARISON)")
    title: str = Field(..., description="Human-readable investigation title")
    explanation: str = Field(..., description="Analytical context grounded in dataset facts")
    target_variable: Optional[str] = Field(default=None, description="Primary outcome variable if applicable")
    candidate_predictors: List[str] = Field(default_factory=list, description="Key associated or predictor columns")
    available_methods: List[str] = Field(default_factory=list, description="Permitted deterministic analytical algorithms")
    recommended_pathway: List[str] = Field(default_factory=list, description="Step-by-step investigation execution pathway")
    assumptions_and_prerequisites: List[str] = Field(default_factory=list, description="Prerequisite conditions for valid findings")
    limitations_and_causal_caveats: List[str] = Field(default_factory=list, description="Explicit causal disclaimers and observational boundaries")


class DataQualityDimension(BaseModel):
    dimension: str = Field(..., description="Quality dimension name (e.g. COMPLETENESS, UNIQUENESS, VALIDITY)")
    score_pct: float = Field(..., ge=0.0, le=100.0, description="Component score out of 100")
    weight: float = Field(..., ge=0.0, le=1.0, description="Component weighting in overall formula")
    finding: str = Field(..., description="Summary finding for this dimension")
    details: Dict[str, Any] = Field(default_factory=dict, description="Underlying metric calculations")


class DataQualityAssessment(BaseModel):
    overall_quality_score: float = Field(..., ge=0.0, le=100.0, description="Composite health score percentage")
    quality_band: str = Field(..., description="EXCELLENT, GOOD, FAIR, or POOR")
    dimensions: List[DataQualityDimension] = Field(default_factory=list, description="Component dimensional breakdowns")
    primary_concerns: List[str] = Field(default_factory=list, description="Key data hygiene concerns prioritized by severity")
    remediation_recommendations: List[str] = Field(default_factory=list, description="Deterministic actionable steps to improve dataset quality")
    formula_explanation: str = Field(..., description="Transparent, mathematically explainable formula breakdown")


class StructuralSummary(BaseModel):
    row_count: int = Field(..., ge=0, description="Total record count")
    column_count: int = Field(..., ge=0, description="Total column count")
    cell_count: int = Field(..., ge=0, description="Total cell count (rows * columns)")
    memory_bytes: int = Field(..., ge=0, description="Deep memory footprint in bytes")
    duplicate_rows: int = Field(..., ge=0, description="Exact duplicate row count")
    duplicate_columns: List[str] = Field(default_factory=list, description="Columns with identical contents to another column")
    empty_columns: List[str] = Field(default_factory=list, description="Columns where all values are null")
    constant_columns: List[str] = Field(default_factory=list, description="Columns with zero variance (single unique value)")
    identifier_columns: List[str] = Field(default_factory=list, description="Columns functioning as entity identifiers")
    high_cardinality_columns: List[str] = Field(default_factory=list, description="Non-identifier columns with high distinct ratios")
    sparse_columns: List[str] = Field(default_factory=list, description="Columns with > 50% missing values")
    shape_description: str = Field(..., description="Dataset morphology summary (e.g. balanced, wide, tall, sparse)")


class RelationshipCandidate(BaseModel):
    source_col: str = Field(..., description="First variable in relationship")
    target_col: str = Field(..., description="Second variable in relationship")
    relationship_type: str = Field(..., description="NUMERIC_CORRELATION, CATEGORICAL_ASSOCIATION, or REDUNDANT_INFORMATION")
    strength: float = Field(..., description="Statistical association magnitude (-1.0 to 1.0 or 0.0 to 1.0)")
    metric_name: str = Field(..., description="Pearson r, Cramér's V, or exact match")
    p_value: Optional[float] = Field(default=None, description="Computed statistical significance p-value")
    notes: str = Field(..., description="Contextual interpretation")
    causal_disclaimer: str = Field(
        default="Empirical observational association does not establish or imply causal influence.",
        description="Mandatory causal boundary notice"
    )


class DatasetIntelligenceProfile(BaseModel):
    dataset_id: str = Field(..., description="Unique dataset identifier")
    version_id: Optional[str] = Field(default=None, description="Dataset version identifier")
    dataset_name: str = Field(..., description="Human-readable dataset name")
    sha256_hash: Optional[str] = Field(default=None, description="Cryptographic SHA-256 seal of the dataset version")
    profile_timestamp: str = Field(..., description="ISO 8601 generation timestamp")
    structural_summary: StructuralSummary = Field(..., description="Structural morphology and dimensionality")
    data_quality: DataQualityAssessment = Field(..., description="Multidimensional data quality audit")
    variables: List[VariableIntelligence] = Field(default_factory=list, description="Column-by-column universal semantic intelligence")
    primary_target_candidate: Optional[TargetCandidate] = Field(default=None, description="Highest-ranked outcome candidate if any, or None")
    target_candidates: List[TargetCandidate] = Field(default_factory=list, description="All identified candidate targets with confidence and rationale")
    feature_candidates: List[FeatureCandidate] = Field(default_factory=list, description="Eligible predictor features filtered for leakage and identifiers")
    capability_map: Dict[str, CapabilityAssessment] = Field(default_factory=dict, description="Exhaustive readiness assessment across all AURA analytical methods")
    opportunities: List[AnalyticalOpportunity] = Field(default_factory=list, description="Grounded investigation opportunities with recommended pathways")
    key_relationships: List[RelationshipCandidate] = Field(default_factory=list, description="Key statistical associations discovered across variables")
    global_limitations: List[str] = Field(default_factory=list, description="System-level caveats and analytical constraints")
    recommended_next_actions: List[str] = Field(default_factory=list, description="Prioritized recommendations for user investigations")
