"""
AURA Analytical Investigation Persistence Model
Additive SQLAlchemy model for persisting full analytical investigation state
(InvestigationResponse) in PostgreSQL/SQLite so investigations, agent steps,
evidence, findings, adaptive decisions, and ownership survive restarts.
"""
from datetime import datetime, timezone
from sqlalchemy import Column, String, DateTime, JSON, Text
from app.core.database import Base


class AnalyticalInvestigationRecord(Base):
    __tablename__ = "analytical_investigation_records"

    id = Column(String(36), primary_key=True)
    user_id = Column(String(36), nullable=True, index=True)
    dataset_id = Column(String(36), nullable=True, index=True)
    dataset_version_id = Column(String(36), nullable=True)
    status = Column(String(50), nullable=False, default="PLANNING", index=True)
    objective = Column(Text, nullable=False, default="")
    payload_json = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    completed_at = Column(DateTime, nullable=True)
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
