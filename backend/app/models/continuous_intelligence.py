"""
AURA Continuous Intelligence & Change Detection Database Models
Additive persistence models for monitoring targets, evaluation records,
intelligence alerts, and reopening decisions.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, DateTime, JSON, Text
from app.core.database import Base


class MonitoringTargetModel(Base):
    __tablename__ = "monitoring_targets"

    id = Column(String(36), primary_key=True, default=lambda: f"mon_{uuid.uuid4().hex[:12]}")
    target_type = Column(String(50), nullable=False, default="DATASET")
    target_id = Column(String(36), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    baseline_version_id = Column(String(36), nullable=False)
    last_evaluated_version_id = Column(String(36), nullable=True)
    status = Column(String(20), nullable=False, default="ENABLED")
    config_json = Column(JSON, nullable=False, default=dict)
    owner_id = Column(String(36), nullable=True, index=True)
    last_evaluation_status = Column(String(50), nullable=True)
    last_evaluation_summary_json = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)


class ContinuousIntelligenceEvaluationModel(Base):
    __tablename__ = "continuous_intelligence_evaluations"

    id = Column(String(36), primary_key=True, default=lambda: f"cie_{uuid.uuid4().hex[:12]}")
    target_id = Column(String(36), nullable=False, index=True)
    source_version_id = Column(String(36), nullable=False)
    target_version_id = Column(String(36), nullable=False)
    summary = Column(Text, nullable=False)
    metrics_json = Column(JSON, nullable=False, default=dict)
    changes_json = Column(JSON, nullable=False, default=list)
    findings_json = Column(JSON, nullable=False, default=list)
    reopening_decisions_json = Column(JSON, nullable=False, default=list)
    alerts_json = Column(JSON, nullable=False, default=list)
    evaluated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class IntelligenceAlertModel(Base):
    __tablename__ = "intelligence_alerts"

    id = Column(String(36), primary_key=True, default=lambda: f"alt_{uuid.uuid4().hex[:12]}")
    category = Column(String(50), nullable=False)
    target_id = Column(String(36), nullable=False, index=True)
    source_version_id = Column(String(36), nullable=False)
    target_version_id = Column(String(36), nullable=False)
    severity = Column(String(20), nullable=False, default="MEDIUM")
    priority = Column(String(20), nullable=False, default="MEDIUM")
    title = Column(String(255), nullable=False)
    evidence_explanation = Column(Text, nullable=False)
    actual_measurements_json = Column(JSON, nullable=False, default=dict)
    relevant_change_ids_json = Column(JSON, nullable=False, default=list)
    deduplication_fingerprint = Column(String(64), nullable=False, index=True)
    lifecycle_state = Column(String(20), nullable=False, default="ACTIVE")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class InvestigationReopeningDecisionModel(Base):
    __tablename__ = "investigation_reopening_decisions"

    id = Column(String(36), primary_key=True, default=lambda: f"rod_{uuid.uuid4().hex[:12]}")
    investigation_id = Column(String(36), nullable=False, index=True)
    source_version_id = Column(String(36), nullable=False)
    target_version_id = Column(String(36), nullable=False)
    reason = Column(Text, nullable=False)
    priority = Column(String(20), nullable=False, default="MEDIUM")
    recommended_scope_json = Column(JSON, nullable=False, default=list)
    execution_mode = Column(String(50), nullable=False, default="REOPEN_RECOMMENDED")
    deduplication_fingerprint = Column(String(64), nullable=False, index=True)
    executed_investigation_id = Column(String(36), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
