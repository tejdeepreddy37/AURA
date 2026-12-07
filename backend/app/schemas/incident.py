"""
AURA Incident Lifecycle & Action Execution Schemas

Defines Pydantic v2 validation contracts for launching incidents, creating operational incidents,
attaching evidence, proposing actions, managing human approval workflows, executing single-use tokenized actions,
and reporting independent recovery verifications.
"""
from typing import List, Optional, Any, Dict, Union
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class LaunchIncidentRequest(BaseModel):
    """Payload for initiating a controlled incident scenario in Simulation Lab."""
    model_config = ConfigDict(extra="forbid")

    scenario_id: str = Field(default="LATENCY_SPIKE_ALPHA")
    total_steps: int = Field(default=5, ge=1, le=20)
    max_latency_spike_ms: float = Field(default=250.0, ge=10.0, le=5000.0)


class CreateIncidentRequest(BaseModel):
    """Payload for creating a real-world or operator incident."""
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=3, max_length=256)
    description: Optional[str] = Field(default=None, max_length=2048)
    affected_service: str = Field(default="GATEWAY_ALPHA", min_length=2, max_length=128)
    severity: str = Field(default="MEDIUM")  # LOW, MEDIUM, HIGH, CRITICAL
    source: str = Field(default="OPERATOR")  # OPERATOR, MANUAL_ALERT, SIMULATOR, WEBHOOK
    is_simulated: bool = Field(default=False)
    simulator_instance_id: Optional[str] = Field(default=None)
    time_detected: Optional[datetime] = Field(default=None)


class AttachEvidenceRequest(BaseModel):
    """Payload for attaching telemetry or audit log evidence to an incident."""
    model_config = ConfigDict(extra="forbid")

    evidence_type: str = Field(default="TELEMETRY_OBSERVATION")  # TELEMETRY_OBSERVATION, AUDIT_LOG_TRACE, OPERATOR_NOTE, METRIC_SERIES
    step: Optional[int] = None
    target_gateway_id: Optional[str] = None
    metrics_json: Optional[Dict[str, Any]] = None
    audit_payload_json: Optional[Dict[str, Any]] = None
    notes: Optional[str] = None


class ProposeActionRequest(BaseModel):
    """Payload for submitting an agent proposal for execution tracking."""
    model_config = ConfigDict(extra="forbid")

    incident_id: Optional[str] = None
    instance_id: Optional[str] = None
    proposal_id: str
    proposing_agent: str
    proposed_action: str  # CANARY_PROBE, FULL_REMEDIATION
    target_resource: str
    evidence_references: List[str] = Field(default_factory=list)
    risk_level: str = Field(default="LOW")
    reversibility: bool = Field(default=True)


class ApproveActionRequest(BaseModel):
    """Payload for human operator approval of a proposed action."""
    model_config = ConfigDict(extra="forbid")

    execution_id: str


class ExecuteActionRequest(BaseModel):
    """Payload for executing an approved or authorized action."""
    model_config = ConfigDict(extra="forbid")

    execution_id: str
    single_use_token: str


class ExecuteRecoveryRequest(BaseModel):
    """Payload for executing simulator recovery and triggering independent verification."""
    model_config = ConfigDict(extra="forbid")

    incident_id: Optional[str] = None
    instance_id: Optional[str] = None
    execution_id: Optional[str] = None


class IncidentEvidenceSchema(BaseModel):
    """Schema for individual evidence items."""
    model_config = ConfigDict(from_attributes=True)

    id: str
    incident_id: str
    simulator_instance_id: Optional[str] = None
    evidence_type: str
    step: Optional[int] = None
    target_gateway_id: Optional[str] = None
    metrics_json: Optional[Dict[str, Any]] = None
    audit_payload_json: Optional[Dict[str, Any]] = None
    notes: Optional[str] = None
    created_at: datetime


class ActionExecutionSchema(BaseModel):
    """Schema for action execution audit records."""
    model_config = ConfigDict(from_attributes=True)

    id: str
    incident_id: Optional[str] = None
    instance_id: Optional[str] = None
    proposal_id: str
    action_type: str
    status: str
    single_use_token: str
    token_used: bool
    requested_by_user_id: Optional[str] = None
    approved_by_user_id: Optional[str] = None
    executed_by_user_id: Optional[str] = None
    governance_reason_code: Optional[str] = None
    explanation: Optional[str] = None
    pre_action_telemetry: Optional[Dict[str, Any]] = None
    post_action_telemetry: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime
    executed_at: Optional[datetime] = None


class RecoveryVerificationSchema(BaseModel):
    """Schema for independent verification records."""
    model_config = ConfigDict(from_attributes=True)

    id: str
    incident_id: Optional[str] = None
    instance_id: Optional[str] = None
    action_execution_id: Optional[str] = None
    verification_outcome: str
    evaluated_criteria: Dict[str, Any]
    pre_recovery_telemetry: Optional[Dict[str, Any]] = None
    post_recovery_telemetry: Optional[Dict[str, Any]] = None
    verified_at: datetime


class IncidentRecordSchema(BaseModel):
    """Schema for incident metadata."""
    model_config = ConfigDict(from_attributes=True)

    id: str
    incident_number: str
    title: str
    description: Optional[str] = None
    affected_service: str
    severity: str
    source: str
    is_simulated: bool
    simulator_instance_id: Optional[str] = None
    instance_id: Optional[str] = None
    lifecycle_state: str
    scenario_id: Optional[str] = None
    scenario_version: Optional[str] = None
    total_steps: Optional[int] = 5
    initial_state_fingerprint: Optional[str] = None
    affected_account_id: Optional[str] = None
    potential_loss: Optional[float] = 0.0
    confirmed_loss: Optional[float] = 0.0
    prevented_loss: Optional[float] = 0.0
    recovered_amount: Optional[float] = 0.0
    time_detected: datetime
    created_by_user_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class AgentStatusSummary(BaseModel):
    """Agent lifecycle status breakdown for an incident."""
    bea_status: str = Field(default="NOT_RUN")  # NOT_RUN, WAITING_FOR_EVIDENCE, COMPLETE, INSUFFICIENT_EVIDENCE, FAILED
    cpa_status: str = Field(default="NOT_RUN")
    mrc_status: str = Field(default="NOT_RUN")
    planner_status: str = Field(default="NOT_RUN")


class IncidentDetailResponse(BaseModel):
    """Consolidated Incident Detail context."""
    model_config = ConfigDict(from_attributes=True)

    incident: IncidentRecordSchema
    agent_statuses: AgentStatusSummary
    evidence_timeline: List[IncidentEvidenceSchema] = Field(default_factory=list)
    bea_package: Optional[Dict[str, Any]] = None
    cpa_package: Optional[Dict[str, Any]] = None
    mrc_result: Optional[Dict[str, Any]] = None
    planner_result: Optional[Dict[str, Any]] = None
    current_telemetry: Optional[Dict[str, Any]] = None
    executions: List[ActionExecutionSchema] = Field(default_factory=list)
    verifications: List[RecoveryVerificationSchema] = Field(default_factory=list)
    audit_logs: List[Dict[str, Any]] = Field(default_factory=list)
    sandbox_ledger: Optional[Dict[str, Any]] = None


class IncidentLifecycleResponse(BaseModel):
    """Full incident lifecycle context returned to the UI."""
    model_config = ConfigDict(from_attributes=True)

    incident: IncidentRecordSchema
    current_telemetry: Optional[Dict[str, Any]] = None
    executions: List[ActionExecutionSchema] = Field(default_factory=list)
    verifications: List[RecoveryVerificationSchema] = Field(default_factory=list)


class CreateCandidateInvestigationRequest(BaseModel):
    """Payload for turning an analyst-reviewed CSV candidate into an investigation lead."""
    model_config = ConfigDict(extra="ignore")

    dataset_filename: str
    candidate_id: str
    row_index: int
    primary_identifier: str
    affected_entity: Optional[str] = None
    amount: Optional[float] = None
    timestamp: Optional[str] = None
    suggested_severity: str = Field(default="MEDIUM")
    detection_reasons: List[str] = Field(default_factory=list)
    supporting_records: Union[Dict[str, Any], List[Dict[str, Any]]] = Field(default_factory=dict)
    anomaly_score: float = Field(default=0.5, ge=0.0, le=1.0)
    dataset_summary: Optional[Dict[str, Any]] = None
    existing_incident_id: Optional[str] = None

