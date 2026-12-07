"""
AURA Read-Only Audit History Reader

Provides a narrow read-only interface for querying audit records without
modifying AuditService semantics or performing database writes.
"""
from typing import Dict, Any, List, Optional, Protocol
from pydantic import BaseModel, ConfigDict


class AuditRecord(BaseModel):
    """Immutable representation of a recorded audit event."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    event_type: str
    session_id: Optional[str] = None
    user_id: Optional[str] = None
    resource_type: Optional[str] = None
    resource_id: Optional[str] = None
    action_status: str = "SUCCESS"
    details_json: Dict[str, Any] = {}
    timestamp: str = ""


class AuditHistoryReader(Protocol):
    """Protocol for read-only audit history query adapters."""

    def is_available(self) -> bool:
        """Returns True if the audit log source is available, False otherwise."""
        ...

    def get_events_by_type(self, event_type: str, limit: int = 100) -> List[AuditRecord]:
        """Returns recorded audit events matching the specified event type."""
        ...

    def get_events_for_instance(self, instance_id: str) -> List[AuditRecord]:
        """Returns recorded audit events correlated to an instance ID."""
        ...


class InMemoryAuditHistoryReader:
    """Pure in-memory audit history reader adapter for unit testing and offline analysis."""

    def __init__(self, records: Optional[List[AuditRecord]] = None, available: bool = True) -> None:
        self._records: List[AuditRecord] = list(records) if records is not None else []
        self._available: bool = available

    def set_available(self, available: bool) -> None:
        """Configures audit source availability status."""
        self._available = available

    def is_available(self) -> bool:
        return self._available

    def add_record(self, record: AuditRecord) -> None:
        """Adds a record to the in-memory store."""
        self._records.append(record)

    def get_events_by_type(self, event_type: str, limit: int = 100) -> List[AuditRecord]:
        if not self._available:
            return []
        matching = [r for r in self._records if r.event_type == event_type]
        return matching[:limit]

    def get_events_for_instance(self, instance_id: str) -> List[AuditRecord]:
        if not self._available:
            return []
        matching = [
            r for r in self._records
            if r.details_json.get("instance_id") == instance_id or r.resource_id == instance_id
        ]
        return matching


class DatabaseAuditHistoryReader:
    """Database adapter that uses AuditService.get_events without performing DB writes."""

    def __init__(self, db: Any, available: bool = True) -> None:
        self._db = db
        self._available = available

    def is_available(self) -> bool:
        return self._available and self._db is not None

    def get_events_by_type(self, event_type: str, limit: int = 100) -> List[AuditRecord]:
        if not self.is_available():
            return []
        from app.services.audit_service import AuditService

        events = AuditService.get_events(db=self._db, event_type=event_type, limit=limit)
        records = []
        for e in events:
            records.append(
                AuditRecord(
                    id=e.id,
                    event_type=e.event_type,
                    session_id=e.session_id,
                    user_id=e.user_id,
                    resource_type=e.resource_type,
                    resource_id=e.resource_id,
                    action_status=e.action_status,
                    details_json=e.details_json or {},
                    timestamp=str(e.timestamp),
                )
            )
        return records

    def get_events_for_instance(self, instance_id: str) -> List[AuditRecord]:
        if not self.is_available():
            return []
        from app.services.audit_service import AuditService

        attacker_events = self.get_events_by_type("ATTACKER_SCENARIO_STEP", limit=100)
        attacker_started = self.get_events_by_type("ATTACKER_SCENARIO_STARTED", limit=100)
        gov_events = self.get_events_by_type("GOVERNANCE_DECISION", limit=100)
        recent_events = self.get_events_by_type("", limit=0)  # placeholder

        raw_events = AuditService.get_events(db=self._db, limit=200)
        db_records = [
            AuditRecord(
                id=e.id,
                event_type=e.event_type,
                session_id=e.session_id,
                user_id=e.user_id,
                resource_type=e.resource_type,
                resource_id=e.resource_id,
                action_status=e.action_status,
                details_json=e.details_json or {},
                timestamp=str(e.timestamp),
            )
            for e in raw_events
        ]

        all_events = attacker_events + attacker_started + gov_events + db_records
        seen_ids = set()
        unique_events = []
        for r in all_events:
            if r.id not in seen_ids:
                seen_ids.add(r.id)
                unique_events.append(r)

        matching = [
            r for r in unique_events
            if (r.details_json and r.details_json.get("instance_id") == instance_id) or r.resource_id == instance_id
        ]
        return matching

