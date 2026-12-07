"""
Unit Tests for In-Memory Telemetry History Provider
"""
import pytest
from pydantic import ValidationError

from app.schemas.attacker import (
    ScenarioID,
    ScenarioLifecycle,
    ScenarioStepResult,
    LatencySpikeAlphaConfig,
)
from app.services.simulation.attacker_simulator import AttackerSimulator
from app.services.simulation.telemetry_history import (
    TelemetryHistoryProvider,
    TelemetryObservation,
    UnknownInstanceError,
    InvalidQueryLimitError,
)


def test_record_and_retrieve_full_history_ordering():
    """Test 1: Recorded step results are stored in exact chronological order."""
    provider = TelemetryHistoryProvider(max_history_per_instance=10)
    sim = AttackerSimulator(LatencySpikeAlphaConfig(total_steps=3))

    res_start = sim.start()  # Step 0
    provider.record_step(res_start)

    res1 = sim.step()  # Step 1
    provider.record_step(res1)

    res2 = sim.step()  # Step 2
    provider.record_step(res2)

    res3 = sim.step()  # Step 3
    provider.record_step(res3)

    history = provider.get_full_history(sim.instance_id)

    assert len(history) == 4
    assert [obs.step for obs in history] == [0, 1, 2, 3]
    assert history[0].step == 0
    assert history[3].step == 3
    assert history[3].lifecycle_state == ScenarioLifecycle.COMPLETED.value


def test_instance_isolation():
    """Test 2: Observations are strictly isolated by instance_id."""
    provider = TelemetryHistoryProvider()

    sim_a = AttackerSimulator(LatencySpikeAlphaConfig(total_steps=2))
    sim_b = AttackerSimulator(LatencySpikeAlphaConfig(total_steps=2))

    res_a_start = sim_a.start()
    res_a_step1 = sim_a.step()
    provider.record_step(res_a_start)
    provider.record_step(res_a_step1)

    res_b_start = sim_b.start()
    provider.record_step(res_b_start)

    history_a = provider.get_full_history(sim_a.instance_id)
    history_b = provider.get_full_history(sim_b.instance_id)

    assert len(history_a) == 2
    assert len(history_b) == 1
    assert history_a[0].instance_id == sim_a.instance_id
    assert history_b[0].instance_id == sim_b.instance_id


def test_latest_n_retrieval():
    """Test 3: get_latest_n returns the last N observations in chronological order."""
    provider = TelemetryHistoryProvider()
    sim = AttackerSimulator(LatencySpikeAlphaConfig(total_steps=5))

    provider.record_step(sim.start())  # 0
    for _ in range(5):
        provider.record_step(sim.step())  # 1, 2, 3, 4, 5

    # Request latest 3
    latest_3 = provider.get_latest_n(sim.instance_id, 3)

    assert len(latest_3) == 3
    assert [obs.step for obs in latest_3] == [3, 4, 5]

    # Request N greater than total recorded returns all
    all_obs = provider.get_latest_n(sim.instance_id, 100)
    assert len(all_obs) == 6


def test_bounded_retention_fifo_eviction():
    """Test 4: Bounded history evicts oldest observations FIFO when max limit is reached."""
    # Max limit set to 3
    provider = TelemetryHistoryProvider(max_history_per_instance=3)
    sim = AttackerSimulator(LatencySpikeAlphaConfig(total_steps=5))

    provider.record_step(sim.start())  # Step 0
    provider.record_step(sim.step())   # Step 1
    provider.record_step(sim.step())   # Step 2
    provider.record_step(sim.step())   # Step 3
    provider.record_step(sim.step())   # Step 4

    history = provider.get_full_history(sim.instance_id)

    # Capped at max 3 observations
    assert len(history) == 3
    # Oldest steps 0 and 1 were evicted FIFO; steps 2, 3, 4 remain
    assert [obs.step for obs in history] == [2, 3, 4]


def test_failed_step_exclusion():
    """Test 5: Failed step results (lifecycle_state == FAILED) are rejected and not stored."""
    provider = TelemetryHistoryProvider()

    failed_result = ScenarioStepResult(
        scenario_id=ScenarioID.LATENCY_SPIKE_ALPHA.value,
        scenario_version="1.0.0",
        instance_id="sim_failed_test_01",
        step=2,
        total_steps=5,
        lifecycle_state=ScenarioLifecycle.FAILED,
        target_gateway_id="GATEWAY_ALPHA",
        success_rate=0.15,
        latency_ms=680.0,
        stale_fraction=0.8,
        healthy_fraction=0.2,
        initial_state_fingerprint="fp123",
    )

    rec = provider.record_step(failed_result)
    assert rec is None

    with pytest.raises(UnknownInstanceError):
        provider.get_full_history("sim_failed_test_01")


def test_unknown_instance_id_rejection():
    """Test 6: Querying unknown instance IDs raises UnknownInstanceError."""
    provider = TelemetryHistoryProvider()

    with pytest.raises(UnknownInstanceError):
        provider.get_full_history("non_existent_instance_id")

    with pytest.raises(UnknownInstanceError):
        provider.get_latest_n("non_existent_instance_id", 3)


def test_invalid_limit_rejection():
    """Test 7: Querying latest N with n <= 0 raises InvalidQueryLimitError."""
    provider = TelemetryHistoryProvider()
    sim = AttackerSimulator(LatencySpikeAlphaConfig())
    provider.record_step(sim.start())

    with pytest.raises(InvalidQueryLimitError):
        provider.get_latest_n(sim.instance_id, 0)

    with pytest.raises(InvalidQueryLimitError):
        provider.get_latest_n(sim.instance_id, -5)


def test_observation_immutability():
    """Test 8: TelemetryObservation objects are frozen and immutable."""
    sim = AttackerSimulator(LatencySpikeAlphaConfig())
    res = sim.start()
    obs = TelemetryObservation.from_step_result(res)

    with pytest.raises(ValidationError):
        obs.step = 99  # Frozen model raises ValidationError on mutation
