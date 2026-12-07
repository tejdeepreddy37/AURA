import uuid
from datetime import datetime
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from app.models.audit import AuditEvent

LEGACY_CYBER_EVENT_TYPES = {
    "ATTACKER_SCENARIO_STARTED",
    "ATTACKER_SCENARIO_STEP",
    "CREDENTIAL_EXPOSURE_DETECTED",
    "LEDGER_IMPACT_RECORDED",
    "UNAUTHORIZED_TRANSACTION_DETECTED",
    "RECOVERY_VERIFICATION_COMPLETED",
}


class AuditService:
    
    @staticmethod
    def log_event(
        db: Session,
        event_type: str,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        action_status: str = "SUCCESS",
        details_json: Dict[str, Any] = {},
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None
    ) -> AuditEvent:
        """Create an append-only immutable audit event in the system audit log."""
        event = AuditEvent(
            id=str(uuid.uuid4()),
            event_type=event_type,
            user_id=user_id,
            session_id=session_id,
            resource_type=resource_type,
            resource_id=resource_id,
            action_status=action_status,
            details_json=details_json,
            ip_address=ip_address,
            user_agent=user_agent,
            timestamp=datetime.utcnow()
        )
        db.add(event)
        db.commit()
        db.refresh(event)
        return event

    @staticmethod
    def get_events(
        db: Session,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
        event_type: Optional[str] = None,
        category: Optional[str] = "operational",
        limit: int = 100,
        offset: int = 0
    ) -> List[AuditEvent]:
        """Query audit log events with optional category segregation ('operational', 'legacy_cyber', 'all')."""
        query = select(AuditEvent)
        if session_id:
            query = query.where(AuditEvent.session_id == session_id)
        if user_id:
            query = query.where(AuditEvent.user_id == user_id)
        if event_type:
            query = query.where(AuditEvent.event_type == event_type)
        elif category:
            cat_lower = category.strip().lower()
            if cat_lower in ("operational", "default"):
                query = query.where(~AuditEvent.event_type.in_(LEGACY_CYBER_EVENT_TYPES))
            elif cat_lower in ("legacy_cyber", "archived", "cyber"):
                query = query.where(AuditEvent.event_type.in_(LEGACY_CYBER_EVENT_TYPES))
            elif cat_lower in ("all", "*"):
                pass  # Return all records without category filtering
            
        query = query.order_by(desc(AuditEvent.timestamp)).offset(offset).limit(limit)
        return list(db.execute(query).scalars().all())
