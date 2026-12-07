"""
AURA In-Memory Telemetry History Provider

Stores successful simulation step outcomes as immutable ordered observations.
Provides instance-isolated, bounded time-series history for downstream agent queries.
"""
from collections import deque
from typing import Dict, List, Optional
from pydantic import BaseModel, Field, ConfigDict

from app.schemas.attacker import ScenarioStepResult, ScenarioLifecycle


class TelemetryHistoryError(Exception):
    """Base exception for telemetry history errors."""
    pass


class UnknownInstanceError(TelemetryHistoryError):
    """Raised when querying history for an unrecorded instance ID."""
    pass


class InvalidQueryLimitError(TelemetryHistoryError):
    """Raised when an invalid query limit or count is passed."""
    pass


class TelemetryObservation(BaseModel):
    """Immutable, ordered telemetry observation captured from a successful simulation step."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    observation_id: str
    instance_id: str
    scenario_id: str
    scenario_version: str
    step: int
    total_steps: int
    lifecycle_state: str
    target_gateway_id: str
    success_rate: float = Field(..., ge=0.0, le=1.0)
    latency_ms: float = Field(..., ge=0.0)
    stale_fraction: float = Field(..., ge=0.0, le=1.0)
    healthy_fraction: float = Field(..., ge=0.0, le=1.0)
    initial_state_fingerprint: str

    @classmethod
    def from_step_result(cls, result: ScenarioStepResult) -> "TelemetryObservation":
        """Factory method to convert a ScenarioStepResult into an immutable TelemetryObservation."""
        return cls(
            observation_id=f"obs_{result.instance_id}_{result.step}",
            instance_id=result.instance_id,
            scenario_id=result.scenario_id,
            scenario_version=result.scenario_version,
            step=result.step,
            total_steps=result.total_steps,
            lifecycle_state=result.lifecycle_state.value,
            target_gateway_id=result.target_gateway_id,
            success_rate=result.success_rate,
            latency_ms=result.latency_ms,
            stale_fraction=result.stale_fraction,
            healthy_fraction=result.healthy_fraction,
            initial_state_fingerprint=result.initial_state_fingerprint,
        )


class TelemetryHistoryProvider:
    """In-memory telemetry history store for simulation scenarios.

    ISOLATION & BOUNDED RETENTION:
    - Stores observations isolated by instance_id.
    - Rejects failed or uncommitted step results (lifecycle_state == FAILED).
    - Maintains a bounded history per instance using FIFO eviction when capacity is reached.
    - Preserves the initial step-0 baseline observation per instance.
    """

    def __init__(self, max_history_per_instance: int = 100) -> None:
        if not isinstance(max_history_per_instance, int) or max_history_per_instance <= 0:
            raise ValueError("max_history_per_instance must be a positive integer > 0")

        self._max_history_per_instance: int = max_history_per_instance
        self._history_by_instance: Dict[str, deque[TelemetryObservation]] = {}
        self._initial_baselines: Dict[str, TelemetryObservation] = {}

    @property
    def max_history_per_instance(self) -> int:
        return self._max_history_per_instance

    def record_step(self, result: ScenarioStepResult, db=None) -> Optional[TelemetryObservation]:
        """Records a successful ScenarioStepResult. Rejects failed steps. Persists observation to DB."""
        if result.lifecycle_state == ScenarioLifecycle.FAILED:
            # Do NOT store failed or uncommitted steps
            return None

        instance_id = result.instance_id
        if instance_id not in self._history_by_instance:
            self._history_by_instance[instance_id] = deque(maxlen=self._max_history_per_instance)

        obs = TelemetryObservation.from_step_result(result)
        self._history_by_instance[instance_id].append(obs)

        # Retain initial step-0 baseline observation per instance
        if instance_id not in self._initial_baselines or result.step == 0:
            self._initial_baselines[instance_id] = obs

        # Persist to SQLite DB so telemetry survives backend restarts
        try:
            self._persist_observation_to_db(obs, db=db)
        except Exception:
            pass

        return obs

    def _persist_observation_to_db(self, obs: TelemetryObservation, db=None) -> None:
        from app.core.database import SessionLocal
        from app.models.incident import TelemetryObservationRecord

        close_db = False
        if db is None:
            db = SessionLocal()
            close_db = True

        try:
            existing = db.query(TelemetryObservationRecord).filter(
                TelemetryObservationRecord.observation_id == obs.observation_id
            ).first()
            if not existing:
                rec = TelemetryObservationRecord(
                    observation_id=obs.observation_id,
                    instance_id=obs.instance_id,
                    scenario_id=obs.scenario_id,
                    scenario_version=obs.scenario_version,
                    step=obs.step,
                    total_steps=obs.total_steps,
                    lifecycle_state=obs.lifecycle_state,
                    target_gateway_id=obs.target_gateway_id,
                    success_rate=obs.success_rate,
                    latency_ms=obs.latency_ms,
                    stale_fraction=obs.stale_fraction,
                    healthy_fraction=obs.healthy_fraction,
                    initial_state_fingerprint=obs.initial_state_fingerprint,
                )
                db.add(rec)
                db.commit()
        finally:
            if close_db:
                db.close()

    def rehydrate_instance_if_needed(self, instance_id: str) -> bool:
        if instance_id in self._history_by_instance and len(self._history_by_instance[instance_id]) > 0:
            return True

        from app.core.database import SessionLocal
        from app.models.incident import TelemetryObservationRecord

        db = SessionLocal()
        try:
            records = db.query(TelemetryObservationRecord).filter(
                TelemetryObservationRecord.instance_id == instance_id
            ).order_by(TelemetryObservationRecord.step.asc()).all()

            if not records:
                return False

            self._history_by_instance[instance_id] = deque(maxlen=self._max_history_per_instance)
            for r in records:
                obs = TelemetryObservation(
                    observation_id=r.observation_id,
                    instance_id=r.instance_id,
                    scenario_id=r.scenario_id,
                    scenario_version=r.scenario_version,
                    step=r.step,
                    total_steps=r.total_steps,
                    lifecycle_state=r.lifecycle_state,
                    target_gateway_id=r.target_gateway_id,
                    success_rate=r.success_rate,
                    latency_ms=r.latency_ms,
                    stale_fraction=r.stale_fraction,
                    healthy_fraction=r.healthy_fraction,
                    initial_state_fingerprint=r.initial_state_fingerprint,
                )
                self._history_by_instance[instance_id].append(obs)
                if instance_id not in self._initial_baselines or r.step == 0:
                    self._initial_baselines[instance_id] = obs
            return True
        except Exception:
            return False
        finally:
            db.close()

    def get_full_history(self, instance_id: str) -> List[TelemetryObservation]:
        """Returns the full ordered history of observations for a specific instance ID."""
        if not isinstance(instance_id, str) or not instance_id.strip():
            raise UnknownInstanceError("instance_id must be a non-empty string")
        if instance_id not in self._history_by_instance:
            self.rehydrate_instance_if_needed(instance_id)

        if instance_id not in self._history_by_instance:
            raise UnknownInstanceError(f"No history recorded for instance ID '{instance_id}'")

        return list(self._history_by_instance[instance_id])

    def get_latest_n(self, instance_id: str, n: int) -> List[TelemetryObservation]:
        """Returns the latest N observations for a specific instance ID in chronological order."""
        if not isinstance(n, int) or n <= 0:
            raise InvalidQueryLimitError(f"Query limit 'n' must be a positive integer > 0, got {n}")
        if not isinstance(instance_id, str) or not instance_id.strip():
            raise UnknownInstanceError("instance_id must be a non-empty string")
        if instance_id not in self._history_by_instance:
            self.rehydrate_instance_if_needed(instance_id)

        if instance_id not in self._history_by_instance:
            raise UnknownInstanceError(f"No history recorded for instance ID '{instance_id}'")

        history = list(self._history_by_instance[instance_id])
        return history[-n:]

    def get_initial_baseline(self, instance_id: str) -> TelemetryObservation:
        """Returns the initial step-0 baseline observation captured for an instance ID."""
        if not isinstance(instance_id, str) or not instance_id.strip():
            raise UnknownInstanceError("instance_id must be a non-empty string")
        if instance_id not in self._initial_baselines:
            self.rehydrate_instance_if_needed(instance_id)

        if instance_id not in self._initial_baselines:
            raise UnknownInstanceError(f"No initial baseline recorded for instance ID '{instance_id}'")

        return self._initial_baselines[instance_id]

    def get_instance_ids(self) -> List[str]:
        """Returns a list of all active recorded instance IDs with valid telemetry observations."""
        memory_ids = list(self._history_by_instance.keys())
        
        # Check DB for persisted observation records
        try:
            from app.core.database import SessionLocal
            from app.models.incident import TelemetryObservationRecord

            db = SessionLocal()
            try:
                db_records = db.query(TelemetryObservationRecord.instance_id).group_by(TelemetryObservationRecord.instance_id).order_by(TelemetryObservationRecord.created_at.desc()).all()
                db_ids = [r[0] for r in db_records]
            finally:
                db.close()
        except Exception:
            db_ids = []

        combined = []
        seen = set()
        for iid in memory_ids + db_ids:
            if iid not in seen:
                seen.add(iid)
                combined.append(iid)

        return combined

    def clear(self) -> None:
        """Clears all stored history."""
        self._history_by_instance.clear()
        self._initial_baselines.clear()


_global_telemetry_history_provider = TelemetryHistoryProvider()


def get_telemetry_history_provider() -> TelemetryHistoryProvider:
    """Returns the shared in-memory telemetry history provider instance."""
    return _global_telemetry_history_provider


