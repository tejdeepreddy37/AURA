"""
AURA Incident Lifecycle & Action Execution Database Models

Persists incident lifecycle status, action execution proposals & approvals,
single-use execution tokens, pre/post action telemetry, and independent recovery verifications.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Float, Boolean, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship

from app.core.database import Base


def _utc_now():
    return datetime.now(timezone.utc)


class IncidentRecord(Base):
    """Persists operational and simulated security/reliability incidents."""
    __tablename__ = "incident_records"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    incident_number = Column(String(32), unique=True, nullable=False, index=True)
    title = Column(String(256), nullable=False)
    description = Column(String(2048), nullable=True)
    affected_service = Column(String(128), nullable=False, index=True)
    severity = Column(String(32), nullable=False, default="MEDIUM", index=True)  # LOW, MEDIUM, HIGH, CRITICAL
    source = Column(String(32), nullable=False, default="OPERATOR", index=True)  # OPERATOR, MANUAL_ALERT, SIMULATOR, WEBHOOK
    is_simulated = Column(Boolean, nullable=False, default=False, index=True)
    simulator_instance_id = Column(String(64), nullable=True, index=True)
    instance_id = Column(String(64), nullable=True, index=True)  # Backward compatibility alias
    lifecycle_state = Column(String(32), nullable=False, default="OPEN", index=True)  # OPEN, INVESTIGATING, PROPOSED, APPROVED, RECOVERING, RESOLVED, CLOSED, ACTIVE, ESCALATED
    
    total_steps = Column(Integer, nullable=True, default=5)
    scenario_id = Column(String(64), nullable=True)
    scenario_version = Column(String(32), nullable=True, default="1.0.0")
    initial_state_fingerprint = Column(String(128), nullable=True)
    
    # Financial Impact & Account Tracking
    affected_account_id = Column(String(64), nullable=True, index=True)
    potential_loss = Column(Float, nullable=True, default=0.0)
    confirmed_loss = Column(Float, nullable=True, default=0.0)
    prevented_loss = Column(Float, nullable=True, default=0.0)
    recovered_amount = Column(Float, nullable=True, default=0.0)

    time_detected = Column(DateTime(timezone=True), default=_utc_now, nullable=False)
    created_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utc_now, onupdate=_utc_now, nullable=False)

    evidence = relationship("IncidentEvidenceRecord", back_populates="incident", cascade="all, delete-orphan")
    executions = relationship("ActionExecutionRecord", back_populates="incident", cascade="all, delete-orphan")
    verifications = relationship("RecoveryVerificationRecord", back_populates="incident", cascade="all, delete-orphan")


class IncidentEvidenceRecord(Base):
    """Persists evidence items attached to an incident (telemetry, audit traces, notes)."""
    __tablename__ = "incident_evidence_records"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    incident_id = Column(String(36), ForeignKey("incident_records.id", ondelete="CASCADE"), nullable=False, index=True)
    simulator_instance_id = Column(String(64), nullable=True, index=True)
    evidence_type = Column(String(32), nullable=False)  # TELEMETRY_OBSERVATION, AUDIT_LOG_TRACE, OPERATOR_NOTE, METRIC_SERIES
    step = Column(Integer, nullable=True)
    target_gateway_id = Column(String(64), nullable=True)
    metrics_json = Column(JSON, nullable=True)
    audit_payload_json = Column(JSON, nullable=True)
    notes = Column(String(1024), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)

    incident = relationship("IncidentRecord", back_populates="evidence")


class ActionExecutionRecord(Base):
    """Persists action proposals, approval workflows, single-use tokens, and execution audit trails."""
    __tablename__ = "action_execution_records"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    incident_id = Column(String(36), ForeignKey("incident_records.id", ondelete="CASCADE"), nullable=True, index=True)
    instance_id = Column(String(64), nullable=True, index=True)
    proposal_id = Column(String(64), nullable=False, index=True)
    action_type = Column(String(32), nullable=False)  # CANARY_PROBE, FULL_REMEDIATION
    status = Column(String(32), nullable=False, default="PROPOSED")  # PROPOSED, AWAITING_APPROVAL, APPROVED, EXECUTED, REJECTED, EXPIRED, FAILED
    single_use_token = Column(String(128), unique=True, nullable=False, index=True)
    token_used = Column(Boolean, nullable=False, default=False)

    requested_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    executed_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    governance_reason_code = Column(String(64), nullable=True)
    explanation = Column(String(512), nullable=True)

    pre_action_telemetry = Column(JSON, nullable=True)
    post_action_telemetry = Column(JSON, nullable=True)

    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utc_now, onupdate=_utc_now, nullable=False)
    executed_at = Column(DateTime(timezone=True), nullable=True)

    incident = relationship("IncidentRecord", back_populates="executions")


class RecoveryVerificationRecord(Base):
    """Persists independent verification outcomes following remediation/recovery actions."""
    __tablename__ = "recovery_verification_records"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    incident_id = Column(String(36), ForeignKey("incident_records.id", ondelete="CASCADE"), nullable=True, index=True)
    instance_id = Column(String(64), nullable=True, index=True)
    action_execution_id = Column(String(36), ForeignKey("action_execution_records.id", ondelete="SET NULL"), nullable=True)
    verification_outcome = Column(String(32), nullable=False)  # RECOVERED, NOT_RECOVERED, VERIFICATION_INCONCLUSIVE, ESCALATION_REQUIRED
    
    evaluated_criteria = Column(JSON, nullable=False)
    pre_recovery_telemetry = Column(JSON, nullable=True)
    post_recovery_telemetry = Column(JSON, nullable=True)

    verified_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)

    incident = relationship("IncidentRecord", back_populates="verifications")


class TelemetryObservationRecord(Base):
    """Persists simulation step observations in SQLite so telemetry history survives server process restarts."""
    __tablename__ = "telemetry_observation_records"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    observation_id = Column(String(64), unique=True, nullable=False, index=True)
    instance_id = Column(String(64), nullable=False, index=True)
    scenario_id = Column(String(64), nullable=False)
    scenario_version = Column(String(32), nullable=False, default="1.0.0")
    step = Column(Integer, nullable=False)
    total_steps = Column(Integer, nullable=False)
    lifecycle_state = Column(String(32), nullable=False)
    target_gateway_id = Column(String(64), nullable=False)
    success_rate = Column(Float, nullable=False)
    latency_ms = Column(Float, nullable=False)
    stale_fraction = Column(Float, nullable=False)
    healthy_fraction = Column(Float, nullable=False)
    initial_state_fingerprint = Column(String(128), nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)


