"""
AURA Mission 7 — Autonomous Investigation Workflow Architecture Schemas
Defines the canonical Six-Stage Investigation Workflow, dynamic Operation records,
and the Adaptive Investigation Graph.
"""
from enum import Enum
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class WorkflowStageId(str, Enum):
    STAGE_01_DATA_INTELLIGENCE = "STAGE_01_DATA_INTELLIGENCE"
    STAGE_02_DISCOVERY_EXPLORATION = "STAGE_02_DISCOVERY_EXPLORATION"
    STAGE_03_INVESTIGATION_PLANNING = "STAGE_03_INVESTIGATION_PLANNING"
    STAGE_04_ANALYTICAL_INVESTIGATION = "STAGE_04_ANALYTICAL_INVESTIGATION"
    STAGE_05_EVIDENCE_VALIDATION = "STAGE_05_EVIDENCE_VALIDATION"
    STAGE_06_INTELLIGENCE_SYNTHESIS = "STAGE_06_INTELLIGENCE_SYNTHESIS"


class WorkflowStageStatus(str, Enum):
    NOT_STARTED = "NOT_STARTED"
    QUEUED = "QUEUED"
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    PAUSED = "PAUSED"
    SKIPPED = "SKIPPED"


class OperationStatus(str, Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    REJECTED = "REJECTED"
    SKIPPED = "SKIPPED"
    PRUNED = "PRUNED"
    SUPERSEDED = "SUPERSEDED"


class OperationRecord(BaseModel):
    operation_id: str = Field(..., description="Unique operation identifier")
    investigation_id: str = Field(..., description="Parent investigation identifier")
    stage_id: WorkflowStageId = Field(..., description="Stage container")
    operation_name: str = Field(..., description="Human-readable operation title")
    operation_type: str = Field(..., description="Categorical classification of the operation")
    purpose: str = Field(..., description="Scientific or analytical purpose of this operation")
    trigger: str = Field(..., description="Event or condition that triggered this operation")
    execution_status: OperationStatus = Field(default=OperationStatus.QUEUED)
    parent_operation_id: Optional[str] = Field(default=None, description="Direct parent operation in lineage")
    dependency_ids: List[str] = Field(default_factory=list, description="IDs of operations that must precede this")
    method: Optional[str] = Field(default=None, description="Analytical or algorithmic method used")
    inputs: Optional[Dict[str, Any]] = Field(default=None, description="Actual input parameters")
    dataset_version_ref: Optional[str] = Field(default=None, description="Dataset and version evaluated")
    results: Optional[Dict[str, Any]] = Field(default=None, description="Structured execution result")
    metrics: Optional[Dict[str, Any]] = Field(default=None, description="Extracted mathematical or statistical metrics")
    sql_query: Optional[str] = Field(default=None, description="Underlying SQL query if executed or applicable")
    decision: Optional[str] = Field(default=None, description="Adaptive decision or conclusion reached")
    evidence_refs: List[str] = Field(default_factory=list, description="IDs of evidence generated or referenced")
    error_details: Optional[str] = Field(default=None, description="Error message if failed or rejected")
    next_action: Optional[str] = Field(default=None, description="Next operation or step spawned")
    start_time: Optional[str] = Field(default=None)
    completion_time: Optional[str] = Field(default=None)
    duration_ms: Optional[float] = Field(default=None)


class StageSummary(BaseModel):
    stage_id: WorkflowStageId
    title: str
    description: str
    status: WorkflowStageStatus = Field(default=WorkflowStageStatus.NOT_STARTED)
    total_operations: int = 0
    completed_operations: int = 0
    failed_operations: int = 0
    skipped_operations: int = 0
    active_operation_id: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    stage_summary_notes: Optional[str] = None
    operations: List[OperationRecord] = Field(default_factory=list)


class GraphNode(BaseModel):
    id: str
    label: str
    stage_id: WorkflowStageId
    operation_type: str
    status: OperationStatus
    method: Optional[str] = None
    metrics_preview: Optional[str] = None
    decision: Optional[str] = None


class GraphEdge(BaseModel):
    source: str
    target: str
    edge_type: str = "dependency"  # dependency, generated_by, validation, contradiction_branch
    description: Optional[str] = None


class AdaptiveInvestigationGraph(BaseModel):
    investigation_id: str
    nodes: List[GraphNode] = Field(default_factory=list)
    edges: List[GraphEdge] = Field(default_factory=list)
    active_branches: List[str] = Field(default_factory=list)
    pruned_branches: List[str] = Field(default_factory=list)


class WorkflowInvestigationView(BaseModel):
    investigation_id: str
    objective: str
    dataset_id: str
    dataset_version_id: str
    dataset_name: str
    overall_status: str
    active_stage_id: Optional[WorkflowStageId] = None
    stages: List[StageSummary] = Field(default_factory=list)
    graph: AdaptiveInvestigationGraph
    total_duration_ms: Optional[float] = None
    created_at: str
    completed_at: Optional[str] = None
    stopping_reason: Optional[str] = None
    deterministic_replay_token: Optional[str] = None
