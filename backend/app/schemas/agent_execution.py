"""
AURA Five-Agent Shared Execution Schemas & Contracts
"""
from enum import Enum
from typing import Dict, Any, List, Optional
from datetime import datetime
from pydantic import BaseModel, Field


class AgentIdentifier(str, Enum):
    """The exactly five registered runtime agents in AURA."""
    ORCHESTRATOR = "ORCHESTRATOR"
    DATA_INTELLIGENCE = "DATA_INTELLIGENCE"
    ANALYSIS_MODEL_INTELLIGENCE = "ANALYSIS_MODEL_INTELLIGENCE"
    REASONING_DECISION = "REASONING_DECISION"
    EVIDENCE_OUTCOME = "EVIDENCE_OUTCOME"


class TaskStatus(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


class ToolName(str, Enum):
    """Allowlisted deterministic tools invoked by the agents."""
    PLAN_WORKFLOW = "plan_workflow"
    PROFILE_DATASET = "profile_dataset"
    AUDIT_DATA_QUALITY = "audit_data_quality"
    PREVIEW_CLEANING = "preview_cleaning"
    APPLY_CLEANING = "apply_cleaning"
    COMPUTE_STATISTICS = "compute_statistics"
    COMPUTE_AGGREGATIONS = "compute_aggregations"
    COMPUTE_CORRELATIONS = "compute_correlations"
    RECOMMEND_VISUALIZATIONS = "recommend_visualizations"
    TRAIN_MODEL = "train_model"
    EXPLAIN_MODEL = "explain_model"
    QUERY_DATASET = "query_dataset"
    VERIFY_CLAIMS = "verify_claims"
    GENERATE_REPORT = "generate_report"
    BENCHMARK_EVALUATION = "benchmark_evaluation"


class AgentTaskStep(BaseModel):
    task_id: str
    agent: AgentIdentifier
    tool_name: ToolName
    purpose: str
    dependencies: List[str] = Field(default_factory=list)
    status: TaskStatus = TaskStatus.PENDING
    input_parameters: Dict[str, Any] = Field(default_factory=dict)
    output_result: Optional[Dict[str, Any]] = None
    artifact_references: List[str] = Field(default_factory=list)
    evidence_references: List[str] = Field(default_factory=list)
    validation_status: Optional[str] = None
    validation_notes: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    duration_ms: Optional[float] = None
    error_message: Optional[str] = None


class ExecutionPlan(BaseModel):
    execution_id: str
    objective: str
    dataset_id: str
    dataset_version_id: str
    created_at: str
    status: TaskStatus = TaskStatus.PENDING
    steps: List[AgentTaskStep] = Field(default_factory=list)
    summary: Optional[str] = None


class NaturalLanguageQueryRequest(BaseModel):
    dataset_id: Optional[str] = None
    dataset_version_id: Optional[str] = None
    query: str
    auto_execute_all: bool = True


class QueryResponse(BaseModel):
    execution_id: str
    objective: str
    dataset_id: str
    dataset_version_id: str
    answer: str
    data_points: Dict[str, Any] = Field(default_factory=dict)
    chart_specification: Optional[Dict[str, Any]] = None
    model_summary: Optional[Dict[str, Any]] = None
    plan: ExecutionPlan
    evidence_verification: Dict[str, Any] = Field(default_factory=dict)
    report_artifact_id: Optional[str] = None
