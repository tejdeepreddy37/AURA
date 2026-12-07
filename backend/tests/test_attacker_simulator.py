"""
Unit Tests for Controlled Attacker Simulator Engine
"""
import pytest
from pydantic import ValidationError

from app.schemas.attacker import (
    ScenarioID,
    ScenarioLifecycle,
    LatencySpikeAlphaConfig,
    ErrorBurstBetaConfig,
    GatewayDegradationCascadeConfig,
    TrafficHijackStaleConfig,
)
from app.services.simulation.scenario_registry import get_default_scenario_config
from app.services.simulation.attacker_simulator import (
    AttackerSimulator,
    InvalidLifecycleTransitionError,
    ScenarioTerminatedError,
    ScenarioLifecycleError,
    log_attacker_scenario_audit_event,
)
from app.services.simulation.banking_sandbox import (
    BankingSimulationEngine,
    GatewayProfile,
    GatewayStatus,
    TwoGatewayRoutingState,
    DEFAULT_PROCESSORS,
    DEFAULT_GATEWAY_ALPHA,
    DEFAULT_GATEWAY_BETA,
)
from app.core.database import SessionLocal
from app.services.audit_service import AuditService


def test_scenario_latency_spike_alpha_deterministic_behavior():
    """Test 1: LATENCY_SPIKE_ALPHA progressively increases GATEWAY_ALPHA latency."""
    config = LatencySpikeAlphaConfig(max_latency_spike_ms=1000.0, total_steps=5)
    sim = AttackerSimulator(config)

    assert sim.lifecycle_state == ScenarioLifecycle.IDLE
    assert sim.current_step == 0
    assert sim.current_profiles["GATEWAY_ALPHA"].latency_ms == 680.0

    sim.start()
    assert sim.lifecycle_state == ScenarioLifecycle.RUNNING

    # Step 1
    res1 = sim.step()
    assert res1.step == 1
    assert sim.current_profiles["GATEWAY_ALPHA"].latency_ms == 680.0 + (1 / 5) * 1000.0

    # Step through completion
    sim.step()  # 2
    sim.step()  # 3
    sim.step()  # 4
    res5 = sim.step()  # 5 (Final)

    assert res5.step == 5
    assert res5.lifecycle_state == ScenarioLifecycle.COMPLETED
    assert sim.current_profiles["GATEWAY_ALPHA"].latency_ms == 1680.0
    # Success rate remains baseline
    assert sim.current_profiles["GATEWAY_ALPHA"].success_rate == 0.15


def test_scenario_error_burst_beta_deterministic_behavior():
    """Test 2: ERROR_BURST_BETA progressively drops GATEWAY_BETA success rate."""
    config = ErrorBurstBetaConfig(target_success_rate=0.40, total_steps=5)
    sim = AttackerSimulator(config)

    sim.start()
    for _ in range(5):
        sim.step()

    assert sim.lifecycle_state == ScenarioLifecycle.COMPLETED
    assert pytest.approx(sim.current_profiles["GATEWAY_BETA"].success_rate, abs=1e-5) == 0.40


def test_scenario_degradation_cascade_deterministic_behavior():
    """Test 3: GATEWAY_DEGRADATION_CASCADE progressively degrades latency and success rate."""
    config = GatewayDegradationCascadeConfig(max_latency_ms=2000.0, min_success_rate=0.05, total_steps=10)
    sim = AttackerSimulator(config)

    sim.start()
    for _ in range(10):
        sim.step()

    assert sim.lifecycle_state == ScenarioLifecycle.COMPLETED
    assert sim.current_profiles["GATEWAY_ALPHA"].latency_ms == 2000.0
    assert pytest.approx(sim.current_profiles["GATEWAY_ALPHA"].success_rate, abs=1e-5) == 0.05


def test_scenario_traffic_hijack_stale_deterministic_behavior():
    """Test 4: TRAFFIC_HIJACK_STALE increases stale route traffic fraction."""
    config = TrafficHijackStaleConfig(target_stale_fraction=1.0, total_steps=4)
    sim = AttackerSimulator(config)

    assert sim.current_routing_state.stale_fraction == 0.8
    sim.start()

    for _ in range(4):
        sim.step()

    assert sim.lifecycle_state == ScenarioLifecycle.COMPLETED
    assert pytest.approx(sim.current_routing_state.stale_fraction, abs=1e-5) == 1.0


def test_identical_input_replay():
    """Test 5: Identical scenario version, config, and baseline produce 100% identical telemetry."""
    config = LatencySpikeAlphaConfig(max_latency_spike_ms=1200.0, total_steps=5)

    sim1 = AttackerSimulator(config)
    sim1.start()
    t1_results = [sim1.step() for _ in range(5)]

    sim2 = AttackerSimulator(config)
    sim2.start()
    t2_results = [sim2.step() for _ in range(5)]

    assert sim1.initial_state_fingerprint == sim2.initial_state_fingerprint

    for r1, r2 in zip(t1_results, t2_results):
        assert r1.step == r2.step
        assert r1.success_rate == r2.success_rate
        assert r1.latency_ms == r2.latency_ms
        assert r1.stale_fraction == r2.stale_fraction


def test_instance_isolation():
    """Test 6: Two simulator instances execute in complete isolation without shared state."""
    config_a = LatencySpikeAlphaConfig(max_latency_spike_ms=1000.0, total_steps=5)
    config_b = ErrorBurstBetaConfig(target_success_rate=0.20, total_steps=5)

    sim_a = AttackerSimulator(config_a)
    sim_b = AttackerSimulator(config_b)

    sim_a.start()
    sim_a.step()
    sim_a.step()

    # Verify sim_b is still in IDLE with step 0
    assert sim_b.lifecycle_state == ScenarioLifecycle.IDLE
    assert sim_b.current_step == 0
    assert sim_b.current_profiles["GATEWAY_BETA"].success_rate == 0.998

    # Step sim_b
    sim_b.start()
    sim_b.step()

    assert sim_a.current_step == 2
    assert sim_b.current_step == 1
    assert sim_a.instance_id != sim_b.instance_id


def test_baseline_capture_and_reset():
    """Test 7: reset() restores exact captured baseline snapshot from any state."""
    config = LatencySpikeAlphaConfig(max_latency_spike_ms=1500.0, total_steps=5)
    sim = AttackerSimulator(config)

    sim.start()
    sim.step()
    sim.step()

    assert sim.current_step == 2
    assert sim.current_profiles["GATEWAY_ALPHA"].latency_ms > 680.0

    # Reset
    res_reset = sim.reset()

    assert res_reset.lifecycle_state == ScenarioLifecycle.IDLE
    assert res_reset.step == 0
    assert sim.lifecycle_state == ScenarioLifecycle.IDLE
    assert sim.current_step == 0
    assert sim.current_profiles["GATEWAY_ALPHA"].latency_ms == 680.0
    assert sim.current_profiles["GATEWAY_ALPHA"].success_rate == 0.15


def test_invalid_config_and_unknown_target_rejection():
    """Test 8: Strict Pydantic schemas reject invalid bounds or unknown target gateways."""
    # Out of range max_latency_spike_ms
    with pytest.raises(ValidationError):
        LatencySpikeAlphaConfig(max_latency_spike_ms=10000.0)

    # Wrong target gateway for scenario
    with pytest.raises(ValidationError):
        LatencySpikeAlphaConfig(target_gateway_id="GATEWAY_BETA")  # Must be GATEWAY_ALPHA


def test_immutable_defensively_copied_inputs():
    """Test 9: Callers cannot mutate captured baseline through input references."""
    mutable_profiles = {
        "GATEWAY_ALPHA": GatewayProfile("GATEWAY_ALPHA", GatewayStatus.DEGRADED, 0.15, 680.0),
        "GATEWAY_BETA": GatewayProfile("GATEWAY_BETA", GatewayStatus.HEALTHY, 0.998, 85.0),
    }

    sim = AttackerSimulator(LatencySpikeAlphaConfig(), initial_profiles=mutable_profiles)

    # Mutate original caller dictionary
    mutable_profiles["GATEWAY_ALPHA"] = GatewayProfile("GATEWAY_ALPHA", GatewayStatus.HEALTHY, 0.99, 10.0)

    # Simulator captured state remains unmutated
    assert sim.current_profiles["GATEWAY_ALPHA"].latency_ms == 680.0
    assert sim.current_profiles["GATEWAY_ALPHA"].success_rate == 0.15


def test_lifecycle_transition_errors():
    """Test 10: Invalid lifecycle transitions raise InvalidLifecycleTransitionError."""
    sim = AttackerSimulator(LatencySpikeAlphaConfig())

    # Cannot step from IDLE
    with pytest.raises(InvalidLifecycleTransitionError):
        sim.step()

    # Cannot stop from IDLE
    with pytest.raises(InvalidLifecycleTransitionError):
        sim.stop()

    sim.start()

    # Cannot start from RUNNING
    with pytest.raises(InvalidLifecycleTransitionError):
        sim.start()


def test_step_past_completion():
    """Test 11: Stepping after scenario completion raises ScenarioTerminatedError."""
    config = LatencySpikeAlphaConfig(total_steps=2)
    sim = AttackerSimulator(config)

    sim.start()
    sim.step()  # Step 1
    sim.step()  # Step 2 -> COMPLETED

    assert sim.lifecycle_state == ScenarioLifecycle.COMPLETED

    # Stepping past completion raises ScenarioTerminatedError
    with pytest.raises(ScenarioTerminatedError):
        sim.step()


def test_atomic_failure_behavior_and_reset_after_failure():
    """Test 12: Step failure retains previous valid state, transitions to FAILED, and allows clean reset."""
    sim = AttackerSimulator(LatencySpikeAlphaConfig(total_steps=5))
    sim.start()
    sim.step()  # Valid step 1

    valid_step = sim.current_step
    valid_latency = sim.current_profiles["GATEWAY_ALPHA"].latency_ms

    # Inject artificial failure into candidate calculation
    def broken_calc(step):
        raise ValueError("Simulated candidate calculation error")

    sim._calculate_candidate_state = broken_calc

    # Attempting step fails atomically
    with pytest.raises(ScenarioLifecycleError):
        sim.step()

    assert sim.lifecycle_state == ScenarioLifecycle.FAILED
    # State retains previous valid values without partial commit
    assert sim.current_step == valid_step
    assert sim.current_profiles["GATEWAY_ALPHA"].latency_ms == valid_latency

    # Reset after failure succeeds
    sim.reset()
    assert sim.lifecycle_state == ScenarioLifecycle.IDLE
    assert sim.current_step == 0
    assert sim.current_profiles["GATEWAY_ALPHA"].latency_ms == 680.0


def test_telemetry_calculated_via_banking_simulation_engine():
    """Test 13: Telemetry is computed strictly via BankingSimulationEngine.calculate_telemetry."""
    sim = AttackerSimulator(LatencySpikeAlphaConfig(total_steps=5))
    sim.start()
    sim.step()

    engine_telemetry = BankingSimulationEngine.calculate_telemetry(
        sim.current_routing_state, sim.current_profiles
    )

    assert sim.current_telemetry.success_rate == engine_telemetry.success_rate
    assert sim.current_telemetry.latency_ms == engine_telemetry.latency_ms
    assert sim.current_telemetry.stale_fraction == engine_telemetry.stale_fraction


def test_no_governance_proposal_or_remediation_invocation():
    """Test 14: Simulator operates in pure isolation without governance/remediation calls."""
    sim = AttackerSimulator(LatencySpikeAlphaConfig(total_steps=5))
    sim.start()
    for _ in range(5):
        sim.step()

    # Stale fraction remains unchanged since remediation functions were never called
    assert sim.current_routing_state.stale_fraction == 0.8


def test_audit_adapter_logging():
    """Test 15: Optional audit adapter logs immutable scenario events to database."""
    with SessionLocal() as db:
        sim = AttackerSimulator(LatencySpikeAlphaConfig(total_steps=2))
        res_start = sim.start()

        log_attacker_scenario_audit_event(db, "STARTED", res_start)

        events = AuditService.get_events(db=db, event_type="ATTACKER_STARTED")
        matching = [e for e in events if e.resource_id == "LATENCY_SPIKE_ALPHA"]
        assert len(matching) >= 1
        event = matching[0]

        assert event.user_id is None
        assert event.details_json["initiated_by"] == "ATTACKER_SIMULATOR"
        assert event.details_json["is_human_user"] is False
        assert event.details_json["instance_id"] == sim.instance_id
