"""
Unit Tests for AURA Behavioral Evidence Agent
"""
import pytest

from app.schemas.attacker import (
    LatencySpikeAlphaConfig,
    ErrorBurstBetaConfig,
    TrafficHijackStaleConfig,
)
from app.schemas.evidence import (
    EvidenceRequest,
    EvidenceStatus,
    AnomalyType,
)
from app.services.simulation.attacker_simulator import AttackerSimulator
from app.services.simulation.telemetry_history import (
    TelemetryHistoryProvider,
    TelemetryObservation,
)
from app.services.simulation.banking_sandbox import (
    GatewayProfile,
    GatewayStatus,
    TwoGatewayRoutingState,
)
from app.services.agents.behavioral_evidence_agent import BehavioralEvidenceAgent


def test_latency_elevation_anomaly_detection():
    """Test 1: Detects LATENCY_ELEVATION when latency spikes over 15% above baseline."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(LatencySpikeAlphaConfig(max_latency_spike_ms=1000.0, total_steps=5))

    history.record_step(sim.start())  # Step 0 (Baseline)
    for _ in range(5):
        history.record_step(sim.step())

    agent = BehavioralEvidenceAgent(history)
    req = EvidenceRequest(instance_id=sim.instance_id, window_size=5, min_required_observations=2)
    pkg = agent.analyze_instance(req)

    assert pkg.status == EvidenceStatus.EVIDENCE_FOUND
    assert len(pkg.measured_findings) >= 1

    latency_finding = next(f for f in pkg.measured_findings if f.anomaly_type == AnomalyType.LATENCY_ELEVATION)
    assert latency_finding.metric_name == "latency_ms"
    assert latency_finding.observed_value > latency_finding.baseline_value
    assert latency_finding.absolute_deviation > 0.0
    assert latency_finding.relative_deviation_pct is not None
    assert latency_finding.relative_deviation_pct > 15.0

    # Confirm references match real observation_ids from history provider
    latest_obs = history.get_latest_n(sim.instance_id, 5)
    expected_ids = [obs.observation_id for obs in latest_obs]
    assert latency_finding.supporting_evidence_references == expected_ids


def test_success_rate_decline_anomaly_detection():
    """Test 2: Detects SUCCESS_RATE_DECLINE when GATEWAY_BETA success rate drops."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(ErrorBurstBetaConfig(target_success_rate=0.40, total_steps=5))

    history.record_step(sim.start())
    for _ in range(5):
        history.record_step(sim.step())

    agent = BehavioralEvidenceAgent(history)
    req = EvidenceRequest(instance_id=sim.instance_id, window_size=5)
    pkg = agent.analyze_instance(req)

    assert pkg.status == EvidenceStatus.EVIDENCE_FOUND

    success_finding = next(f for f in pkg.measured_findings if f.anomaly_type == AnomalyType.SUCCESS_RATE_DECLINE)
    assert success_finding.metric_name == "success_rate"
    assert success_finding.observed_value < success_finding.baseline_value
    assert success_finding.absolute_deviation < 0.0


def test_stale_route_shift_anomaly_detection():
    """Test 3: Detects STALE_ROUTE_SHIFT when stale route fraction shifts."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(TrafficHijackStaleConfig(target_stale_fraction=1.0, total_steps=4))

    history.record_step(sim.start())
    for _ in range(4):
        history.record_step(sim.step())

    agent = BehavioralEvidenceAgent(history)
    req = EvidenceRequest(instance_id=sim.instance_id, window_size=4)
    pkg = agent.analyze_instance(req)

    assert pkg.status == EvidenceStatus.EVIDENCE_FOUND

    shift_finding = next(f for f in pkg.measured_findings if f.anomaly_type == AnomalyType.STALE_ROUTE_SHIFT)
    assert shift_finding.metric_name == "stale_fraction"
    assert shift_finding.observed_value == 1.0
    assert shift_finding.baseline_value == 0.8
    assert pytest.approx(shift_finding.absolute_deviation, abs=1e-5) == 0.20


def test_baseline_no_anomaly_detected():
    """Test 4: Returns NO_ANOMALY_DETECTED when observations remain within baseline boundaries."""
    history = TelemetryHistoryProvider()
    # Scenario with 0 latency spike
    sim = AttackerSimulator(LatencySpikeAlphaConfig(max_latency_spike_ms=0.0, total_steps=5))

    history.record_step(sim.start())
    for _ in range(5):
        history.record_step(sim.step())

    agent = BehavioralEvidenceAgent(history)
    req = EvidenceRequest(instance_id=sim.instance_id, window_size=5)
    pkg = agent.analyze_instance(req)

    assert pkg.status == EvidenceStatus.NO_ANOMALY_DETECTED
    assert len(pkg.measured_findings) == 0


def test_custom_initial_baseline_usage():
    """Test 5: Uses instance's actual initial baseline, not hardcoded global baseline constants."""
    custom_profiles = {
        "GATEWAY_ALPHA": GatewayProfile("GATEWAY_ALPHA", GatewayStatus.HEALTHY, 0.95, 200.0),
        "GATEWAY_BETA": GatewayProfile("GATEWAY_BETA", GatewayStatus.HEALTHY, 0.99, 50.0),
    }
    custom_routing = TwoGatewayRoutingState("GATEWAY_ALPHA", "GATEWAY_BETA", 0.50)

    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(
        LatencySpikeAlphaConfig(max_latency_spike_ms=500.0, total_steps=5),
        initial_profiles=custom_profiles,
        initial_routing_state=custom_routing,
    )

    history.record_step(sim.start())
    for _ in range(5):
        history.record_step(sim.step())

    agent = BehavioralEvidenceAgent(history)
    pkg = agent.analyze_instance(EvidenceRequest(instance_id=sim.instance_id, window_size=5))

    assert pkg.status == EvidenceStatus.EVIDENCE_FOUND
    finding = pkg.measured_findings[0]

    # Baseline value must equal custom aggregate baseline: 0.5*200 + 0.5*50 = 125.0
    assert pytest.approx(finding.baseline_value, abs=1e-5) == 125.0


def test_insufficient_history_missing_instance():
    """Test 6: Returns INSUFFICIENT_EVIDENCE for non-existent instance ID."""
    history = TelemetryHistoryProvider()
    agent = BehavioralEvidenceAgent(history)

    pkg = agent.analyze_instance(EvidenceRequest(instance_id="sim_non_existent_99"))

    assert pkg.status == EvidenceStatus.INSUFFICIENT_EVIDENCE
    assert len(pkg.measured_findings) == 0
    assert pkg.evaluated_observation_count == 0


def test_insufficient_history_below_min_required_count():
    """Test 7: Returns INSUFFICIENT_EVIDENCE when observation count < min_required_observations."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(LatencySpikeAlphaConfig(total_steps=5))

    history.record_step(sim.start())  # 1 observation

    agent = BehavioralEvidenceAgent(history)
    req = EvidenceRequest(instance_id=sim.instance_id, window_size=5, min_required_observations=3)
    pkg = agent.analyze_instance(req)

    assert pkg.status == EvidenceStatus.INSUFFICIENT_EVIDENCE
    assert pkg.evaluated_observation_count == 1


def test_fifo_eviction_preserves_initial_baseline():
    """Test 8: get_initial_baseline preserves step-0 baseline even after step 0 is evicted from FIFO deque."""
    history = TelemetryHistoryProvider(max_history_per_instance=3)
    sim = AttackerSimulator(LatencySpikeAlphaConfig(max_latency_spike_ms=1000.0, total_steps=6))

    history.record_step(sim.start())  # Step 0 (evicted later)
    for _ in range(6):
        history.record_step(sim.step())

    # Deque retains only steps 4, 5, 6
    history_list = history.get_full_history(sim.instance_id)
    assert len(history_list) == 3
    assert history_list[0].step == 4

    agent = BehavioralEvidenceAgent(history)
    pkg = agent.analyze_instance(EvidenceRequest(instance_id=sim.instance_id, window_size=3))

    # Baseline is still successfully retrieved from step 0 via get_initial_baseline!
    assert pkg.status == EvidenceStatus.EVIDENCE_FOUND
    finding = pkg.measured_findings[0]
    assert finding.baseline_value == 561.0  # Initial baseline preserved!


def test_zero_baseline_relative_pct_is_none():
    """Test 9: Sets relative_deviation_pct to None when baseline value is zero."""
    # Create zero baseline latency
    zero_profiles = {
        "GATEWAY_ALPHA": GatewayProfile("GATEWAY_ALPHA", GatewayStatus.HEALTHY, 1.0, 0.0),
        "GATEWAY_BETA": GatewayProfile("GATEWAY_BETA", GatewayStatus.HEALTHY, 1.0, 0.0),
    }
    zero_routing = TwoGatewayRoutingState("GATEWAY_ALPHA", "GATEWAY_BETA", 0.5)

    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(
        LatencySpikeAlphaConfig(max_latency_spike_ms=500.0, total_steps=5),
        initial_profiles=zero_profiles,
        initial_routing_state=zero_routing,
    )

    history.record_step(sim.start())
    for _ in range(5):
        history.record_step(sim.step())

    agent = BehavioralEvidenceAgent(history)
    pkg = agent.analyze_instance(EvidenceRequest(instance_id=sim.instance_id, window_size=5))

    assert pkg.status == EvidenceStatus.EVIDENCE_FOUND
    finding = pkg.measured_findings[0]
    assert finding.baseline_value == 0.0
    assert finding.relative_deviation_pct is None  # Zero baseline safeguard!


def test_exact_evidence_references_no_fabricated_ids():
    """Test 10: Supporting evidence references strictly match obs.observation_id returned by history provider."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(LatencySpikeAlphaConfig(max_latency_spike_ms=1000.0, total_steps=3))

    history.record_step(sim.start())
    for _ in range(3):
        history.record_step(sim.step())

    agent = BehavioralEvidenceAgent(history)
    pkg = agent.analyze_instance(EvidenceRequest(instance_id=sim.instance_id, window_size=3))

    latest_obs = history.get_latest_n(sim.instance_id, 3)
    real_ids = [obs.observation_id for obs in latest_obs]

    for finding in pkg.measured_findings:
        assert finding.supporting_evidence_references == real_ids


def test_read_only_isolation_behavior():
    """Test 11: Agent execution is purely read-only and causes zero state mutations."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(LatencySpikeAlphaConfig(total_steps=5))

    history.record_step(sim.start())
    history.record_step(sim.step())

    agent = BehavioralEvidenceAgent(history)
    pkg1 = agent.analyze_instance(EvidenceRequest(instance_id=sim.instance_id))
    pkg2 = agent.analyze_instance(EvidenceRequest(instance_id=sim.instance_id))

    # Multiple analyses yield identical immutable results
    assert pkg1.measured_findings == pkg2.measured_findings
    assert sim.current_step == 1
