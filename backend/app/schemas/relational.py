"""
AURA Mission 11: Enterprise SQL & Relational Intelligence Schemas
Defines structured contracts for:
- Relational Collections & Source Tables
- Column-Level Profile & Constraint Contracts
- Relationship Inference & Inferred Relationship Types
- Safe SQL Generation & Validation Receipts
- SQL Execution Outputs, Provenance & Lineage
- Relational Interpretations & Follow-up Triggers
"""
from typing import Dict, Any, List, Optional, Union
from enum import Enum
from datetime import datetime, timezone
from pydantic import BaseModel, Field


class RelationshipType(str, Enum):
    """Cardinality classification of an inferred table relationship."""
    ONE_TO_ONE = "ONE_TO_ONE"
    ONE_TO_MANY = "ONE_TO_MANY"
    MANY_TO_ONE = "MANY_TO_ONE"
    MANY_TO_MANY = "MANY_TO_MANY"
    UNKNOWN = "UNKNOWN"


class RelationshipConfidence(str, Enum):
    """Epistemic confidence tier for an inferred relationship."""
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    UNCERTAIN = "UNCERTAIN"


class RelationshipValidationStatus(str, Enum):
    """Validation standing of an inferred relationship."""
    VALIDATED = "VALIDATED"
    PLAUSIBLE = "PLAUSIBLE"
    UNCONFIRMED = "UNCONFIRMED"
    REJECTED = "REJECTED"


class ColumnDefinition(BaseModel):
    """Comprehensive profiling metrics for a table column in a relational context."""
    name: str = Field(..., description="Column name")
    data_type: str = Field(..., description="Inferred physical or SQL data type (INTEGER, REAL, TEXT, DATE, BOOLEAN)")
    nullable: bool = Field(False, description="Whether column contains null values")
    null_rate: float = Field(0.0, description="Percentage of missing or null records (0.0 to 100.0)")
    unique_count: int = Field(0, description="Distinct count of non-null entries")
    unique_ratio: float = Field(0.0, description="Ratio of unique values to non-null entries")
    is_identifier: bool = Field(False, description="Whether column is tagged as an entity key or identifier")
    is_candidate_key: bool = Field(False, description="Whether column satisfies primary key uniqueness (unique_ratio == 1.0 and null_rate == 0.0)")
    sample_values: List[Any] = Field(default_factory=list, description="Small representative sample of non-null values")


class TableSchema(BaseModel):
    """Schema and profiling intelligence for an individual table within a collection."""
    table_name: str = Field(..., description="Normalized table identifier")
    dataset_id: str = Field(..., description="Underlying AURA dataset ID")
    dataset_version_id: str = Field(..., description="Underlying AURA dataset version ID")
    columns: List[ColumnDefinition] = Field(default_factory=list, description="Column definitions")
    row_count: int = Field(0, description="Total row volume")
    primary_key_candidates: List[str] = Field(default_factory=list, description="List of columns eligible as primary keys")
    foreign_key_candidates: List[str] = Field(default_factory=list, description="List of columns eligible as foreign keys")
    identifier_columns: List[str] = Field(default_factory=list, description="Columns representing entity identifiers")
    quality_concerns: List[str] = Field(default_factory=list, description="Known table quality warnings or caveats")


class InferredRelationship(BaseModel):
    """An empirically grounded candidate join relationship between two tables."""
    relationship_id: str = Field(..., description="Unique relationship ID")
    source_table: str = Field(..., description="Source table name")
    source_column: str = Field(..., description="Source join key column")
    target_table: str = Field(..., description="Target table name")
    target_column: str = Field(..., description="Target join key column")
    relationship_type: RelationshipType = Field(RelationshipType.UNKNOWN, description="Cardinality classification")
    confidence_score: float = Field(..., ge=0.0, le=1.0, description="Continuous confidence metric (0.0 to 1.0)")
    confidence_level: RelationshipConfidence = Field(RelationshipConfidence.UNCERTAIN, description="Categorical confidence tier")
    supporting_evidence: List[str] = Field(default_factory=list, description="Empirical evidence supporting the relationship")
    validation_status: RelationshipValidationStatus = Field(RelationshipValidationStatus.UNCONFIRMED, description="Validation standing")
    overlap_ratio: float = Field(0.0, description="Overlap ratio of distinct keys between source and target")
    cardinality_ratio: float = Field(1.0, description="Ratio of maximum key frequency in source vs target")
    has_null_keys: bool = Field(False, description="Whether join key contains null values requiring COALESCE or filtering")
    limitations: List[str] = Field(default_factory=list, description="Boundaries, uncertainties, or caveats")


class RelationalCollection(BaseModel):
    """A multi-table relational schema collection backed by underlying dataset versions."""
    collection_id: str = Field(..., description="Unique relational collection ID")
    name: str = Field(..., description="Human-readable collection name")
    description: Optional[str] = Field(None, description="Collection description or domain narrative")
    tables: List[TableSchema] = Field(default_factory=list, description="Member tables in the collection")
    inferred_relationships: List[InferredRelationship] = Field(default_factory=list, description="Discovered relationships")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Custom metadata and domain flags")
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class RelationalCollectionCreate(BaseModel):
    """Request model for creating a relational collection from existing datasets."""
    name: str = Field(..., min_length=2, max_length=120)
    description: Optional[str] = None
    dataset_ids: List[str] = Field(..., min_length=1, description="List of dataset IDs to include as tables")
    table_name_overrides: Optional[Dict[str, str]] = Field(None, description="Optional custom table names keyed by dataset_id")


class GeneratedSQLQuery(BaseModel):
    """A structured, explainable SQL query generated to answer an investigative question."""
    query_id: str = Field(..., description="Unique generated query ID")
    collection_id: str = Field(..., description="Associated relational collection ID")
    question: str = Field(..., description="Investigative question being addressed")
    rationale: str = Field(..., description="Analytical justification for chosen tables, joins, and aggregations")
    sql: str = Field(..., description="Executable read-only SQL string")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Bound query parameters")
    referenced_tables: List[str] = Field(default_factory=list, description="Tables selected in the query")
    referenced_columns: List[str] = Field(default_factory=list, description="Columns selected in projection or filters")
    join_relationships: List[str] = Field(default_factory=list, description="Relationship IDs utilized in join paths")
    aggregation_type: Optional[str] = Field(None, description="Primary aggregation method (e.g. SUM, COUNT, AVG, COHORT_GROUP)")
    generated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class SQLValidationResult(BaseModel):
    """Validation report verifying syntax, safety, table authorization, and read-only status."""
    is_valid: bool = Field(..., description="Whether SQL query passed all validation checks")
    query_type: str = Field("SELECT", description="Statement type (strictly SELECT or WITH-SELECT)")
    validated_tables: List[str] = Field(default_factory=list, description="Authorized tables parsed from query")
    validated_columns: List[str] = Field(default_factory=list, description="Authorized columns verified against schema")
    join_validity: bool = Field(True, description="Whether joins are bounded and avoid Cartesian products")
    warnings: List[str] = Field(default_factory=list, description="Validation warnings or non-fatal remarks")
    errors: List[str] = Field(default_factory=list, description="Fatal validation errors preventing execution")
    estimated_complexity: str = Field("LOW", description="Complexity tier (LOW, MEDIUM, HIGH)")


class SQLExecutionResult(BaseModel):
    """Execution receipt and row payload from safe, isolated query execution."""
    execution_id: str = Field(..., description="Unique SQL execution ID")
    query_id: str = Field(..., description="Source generated query ID")
    collection_id: str = Field(..., description="Target relational collection ID")
    sql: str = Field(..., description="Exact SQL query executed")
    execution_time_ms: float = Field(..., description="Execution duration in milliseconds")
    row_count: int = Field(..., description="Total rows returned")
    columns: List[str] = Field(default_factory=list, description="Result schema columns")
    rows: List[Dict[str, Any]] = Field(default_factory=list, description="Execution rows (capped to safe limit)")
    summary_statistics: Dict[str, Any] = Field(default_factory=dict, description="Summary aggregations of result rows")
    limitations: List[str] = Field(default_factory=list, description="Row caps, truncation warnings, or observational notes")
    sha256_seal: str = Field(..., description="Cryptographic integrity seal of execution payload")
    executed_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class SQLResultInterpretation(BaseModel):
    """Scientific interpretation of executed SQL results."""
    question: str = Field(..., description="Original investigative question")
    key_findings: List[str] = Field(default_factory=list, description="Direct empirical answers grounded in query rows")
    significant_patterns: List[str] = Field(default_factory=list, description="Detected patterns, disparities, or trends")
    cohort_comparisons: List[Dict[str, Any]] = Field(default_factory=list, description="Group or cohort performance metrics")
    suggested_follow_ups: List[str] = Field(default_factory=list, description="Justified adaptive next steps")
    limitations: List[str] = Field(default_factory=list, description="Scientific limitations of query results")
