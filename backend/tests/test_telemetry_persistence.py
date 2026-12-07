"""
AURA Telemetry DB Persistence & Server Restart Rehydration Tests

Verifies that simulation step observations are persisted to SQLite,
and that TelemetryHistoryProvider seamlessly rehydrates history after in-memory wipes/restarts.
"""
import pytest
from app.core.database import SessionLocal, Base, engine
from app.schemas.attacker import ScenarioID, LatencySpikeAlphaConfig
from app.services.simulation.attacker_simulator import AttackerSimulator
from app.services.simulation.telemetry_history import (
    get_telemetry_history_provider,
    UnknownInstanceError,
)
from app.models.incident import TelemetryObservationRecord


def test_telemetry_persistence_and_rehydration():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        provider = get_telemetry_history_provider()
        provider.clear()

        # Step 1: Run controlled simulation
        config = LatencySpikeAlphaConfig(total_steps=5, max_latency_spike_ms=1500.0)
        sim = AttackerSimulator(config)
        
        step0 = sim.start()
        provider.record_step(step0, db=db)
        
        for _ in range(4):
            step_res = sim.step()
            provider.record_step(step_res, db=db)

        instance_id = sim.instance_id

        # Verify DB contains 5 observations
        db_records = db.query(TelemetryObservationRecord).filter(
            TelemetryObservationRecord.instance_id == instance_id
        ).all()
        assert len(db_records) == 5

        # Step 2: Simulate backend restart memory wipe
        provider.clear()
        assert instance_id not in provider._history_by_instance

        # Step 3: Rehydrate via get_full_history
        history = provider.get_full_history(instance_id)
        assert len(history) == 5
        assert history[0].step == 0
        assert history[4].step == 4

        # Step 4: Verify get_instance_ids includes rehydrated instance
        active_ids = provider.get_instance_ids()
        assert instance_id in active_ids

        # Step 5: Verify invalid instance returns UnknownInstanceError
        with pytest.raises(UnknownInstanceError):
            provider.get_full_history("sim_nonexistent_12345")
    finally:
        db.close()
