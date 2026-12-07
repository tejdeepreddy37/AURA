"""
Unit Tests for AURA Deterministic Banking Simulation Engine
Verifies pure mathematical operations, boundary vectors, input validation, and immutability.
"""
import math
import pytest
from dataclasses import FrozenInstanceError

from app.services.simulation.banking_sandbox import (
    GatewayStatus,
    ConsequenceOutcome,
    GatewayProfile,
    TwoGatewayRoutingState,
    BankingTelemetry,
    DEFAULT_GATEWAY_ALPHA,
    DEFAULT_GATEWAY_BETA,
    DEFAULT_PROCESSORS,
    BankingSimulationEngine
)


# ==============================================================================
# 1. Source-Derived Test Vectors (Specifications from legacy test_phase_a_v2_banking)
# ==============================================================================

def test_source_vector_1_mild_stale_routing():
    """Vector 1: STALE_ROUTING_MILD (stale fraction 0.25).
    Source: test_phase_a_v2_banking.py:53-59
    Expected: SR = 0.7860, Latency = 233.75 ms, Error Rate = 0.2140
    """
    routing = TwoGatewayRoutingState(
        stale_gateway_id=DEFAULT_GATEWAY_ALPHA.gateway_id,
        healthy_gateway_id=DEFAULT_GATEWAY_BETA.gateway_id,
        stale_fraction=0.25
    )
    telemetry = BankingSimulationEngine.calculate_telemetry(routing, DEFAULT_PROCESSORS)

    expected_sr = 0.25 * 0.15 + 0.75 * 0.998  # 0.7860
    expected_lat = 0.25 * 680.0 + 0.75 * 85.0  # 233.75
    expected_er = 1.0 - expected_sr            # 0.2140

    assert math.isclose(telemetry.success_rate, expected_sr, rel_tol=1e-9)
    assert math.isclose(telemetry.latency_ms, expected_lat, rel_tol=1e-9)
    assert math.isclose(telemetry.error_rate, expected_er, rel_tol=1e-9)
    assert math.isclose(telemetry.stale_fraction, 0.25, rel_tol=1e-9)
    assert math.isclose(telemetry.healthy_fraction, 0.75, rel_tol=1e-9)


def test_source_vector_2_moderate_stale_routing():
    """Vector 2: STALE_ROUTING_MODERATE (stale fraction 0.60).
    Source: test_phase_a_v2_banking.py:61-66
    Expected: SR = 0.4892, Latency = 442.00 ms, Error Rate = 0.5108
    """
    routing = TwoGatewayRoutingState(
        stale_gateway_id=DEFAULT_GATEWAY_ALPHA.gateway_id,
        healthy_gateway_id=DEFAULT_GATEWAY_BETA.gateway_id,
        stale_fraction=0.60
    )
    telemetry = BankingSimulationEngine.calculate_telemetry(routing, DEFAULT_PROCESSORS)

    expected_sr = 0.60 * 0.15 + 0.40 * 0.998  # 0.4892
    expected_lat = 0.60 * 680.0 + 0.40 * 85.0  # 442.00
    expected_er = 1.0 - expected_sr            # 0.5108

    assert math.isclose(telemetry.success_rate, expected_sr, rel_tol=1e-9)
    assert math.isclose(telemetry.latency_ms, expected_lat, rel_tol=1e-9)
    assert math.isclose(telemetry.error_rate, expected_er, rel_tol=1e-9)


def test_source_vector_3_severe_stale_routing():
    """Vector 3: STALE_ROUTING_SEVERE (stale fraction 0.95).
    Source: test_phase_a_v2_banking.py:68-73
    Expected: SR = 0.1924, Latency = 650.25 ms, Error Rate = 0.8076
    """
    routing = TwoGatewayRoutingState(
        stale_gateway_id=DEFAULT_GATEWAY_ALPHA.gateway_id,
        healthy_gateway_id=DEFAULT_GATEWAY_BETA.gateway_id,
        stale_fraction=0.95
    )
    telemetry = BankingSimulationEngine.calculate_telemetry(routing, DEFAULT_PROCESSORS)

    expected_sr = 0.95 * 0.15 + 0.05 * 0.998  # 0.1924
    expected_lat = 0.95 * 680.0 + 0.05 * 85.0  # 650.25
    expected_er = 1.0 - expected_sr            # 0.8076

    assert math.isclose(telemetry.success_rate, expected_sr, rel_tol=1e-9)
    assert math.isclose(telemetry.latency_ms, expected_lat, rel_tol=1e-9)
    assert math.isclose(telemetry.error_rate, expected_er, rel_tol=1e-9)


def test_source_vector_4_arbitrary_continuous_fraction():
    """Vector 4: Arbitrary continuous fraction (stale fraction 0.4217).
    Source: test_phase_a_v2_banking.py:75-80
    Expected: SR = 0.6403984, Latency = 335.9115 ms, Error Rate = 0.3596016
    """
    routing = TwoGatewayRoutingState(
        stale_gateway_id=DEFAULT_GATEWAY_ALPHA.gateway_id,
        healthy_gateway_id=DEFAULT_GATEWAY_BETA.gateway_id,
        stale_fraction=0.4217
    )
    telemetry = BankingSimulationEngine.calculate_telemetry(routing, DEFAULT_PROCESSORS)

    expected_sr = 0.4217 * 0.15 + (1.0 - 0.4217) * 0.998
    expected_lat = 0.4217 * 680.0 + (1.0 - 0.4217) * 85.0
    expected_er = 1.0 - expected_sr

    assert math.isclose(telemetry.success_rate, expected_sr, rel_tol=1e-9)
    assert math.isclose(telemetry.latency_ms, expected_lat, rel_tol=1e-9)
    assert math.isclose(telemetry.error_rate, expected_er, rel_tol=1e-9)


def test_source_vector_5_canary_probe_on_moderate_incident():
    """Vector 5: Canary probe on moderate incident (0.60 initial - 0.15 probe = 0.45).
    Source: test_phase_a_v2_banking.py:244-250, 345
    Expected: SR = 0.6164, Latency = 352.75 ms, Outcome = PARTIAL_IMPROVEMENT
    """
    initial_routing = TwoGatewayRoutingState(
        stale_gateway_id=DEFAULT_GATEWAY_ALPHA.gateway_id,
        healthy_gateway_id=DEFAULT_GATEWAY_BETA.gateway_id,
        stale_fraction=0.60
    )
    before_telemetry = BankingSimulationEngine.calculate_telemetry(initial_routing, DEFAULT_PROCESSORS)

    probed_routing = BankingSimulationEngine.apply_canary_probe(initial_routing, probe_fraction=0.15)
    assert math.isclose(probed_routing.stale_fraction, 0.45, rel_tol=1e-9)

    after_telemetry = BankingSimulationEngine.calculate_telemetry(probed_routing, DEFAULT_PROCESSORS)

    expected_sr = 0.45 * 0.15 + 0.55 * 0.998  # 0.6164
    expected_lat = 0.45 * 680.0 + 0.55 * 85.0  # 352.75
    expected_er = 1.0 - expected_sr            # 0.3836

    assert math.isclose(after_telemetry.success_rate, expected_sr, rel_tol=1e-9)
    assert math.isclose(after_telemetry.latency_ms, expected_lat, rel_tol=1e-9)
    assert math.isclose(after_telemetry.error_rate, expected_er, rel_tol=1e-9)

    outcome = BankingSimulationEngine.classify_consequence(
        before=before_telemetry,
        after=after_telemetry,
        objective_threshold=0.90,
        epsilon=0.005
    )
    assert outcome == ConsequenceOutcome.PARTIAL_IMPROVEMENT


def test_source_vector_6_fully_remediated_healthy():
    """Vector 6: Fully remediated route (stale fraction 0.0).
    Source: test_phase_a_v2_banking.py:366-367
    Expected: SR = 0.9980, Latency = 85.00 ms, Error Rate = 0.0020, Outcome = RECOVERED
    """
    degraded_routing = TwoGatewayRoutingState(
        stale_gateway_id=DEFAULT_GATEWAY_ALPHA.gateway_id,
        healthy_gateway_id=DEFAULT_GATEWAY_BETA.gateway_id,
        stale_fraction=0.60
    )
    before_telemetry = BankingSimulationEngine.calculate_telemetry(degraded_routing, DEFAULT_PROCESSORS)

    remediated_routing = BankingSimulationEngine.apply_remediation(degraded_routing)
    assert remediated_routing.stale_fraction == 0.0

    after_telemetry = BankingSimulationEngine.calculate_telemetry(remediated_routing, DEFAULT_PROCESSORS)

    assert math.isclose(after_telemetry.success_rate, 0.9980, rel_tol=1e-9)
    assert math.isclose(after_telemetry.latency_ms, 85.00, rel_tol=1e-9)
    assert math.isclose(after_telemetry.error_rate, 0.0020, rel_tol=1e-9)

    outcome = BankingSimulationEngine.classify_consequence(
        before=before_telemetry,
        after=after_telemetry,
        objective_threshold=0.90,
        epsilon=0.005
    )
    assert outcome == ConsequenceOutcome.RECOVERED


# ==============================================================================
# 2. Proposed Boundary Test Vector
# ==============================================================================

def test_proposed_boundary_vector_100_percent_stale():
    """[PROPOSED BOUNDARY TEST]: 100% traffic on stale/degraded route (stale fraction 1.0).
    Calculated from source equations:
    SR = 1.0 * 0.15 + 0.0 * 0.998 = 0.1500
    Latency = 1.0 * 680.0 + 0.0 * 85.0 = 680.00 ms
    Error Rate = 1.0 - 0.1500 = 0.8500
    """
    routing = TwoGatewayRoutingState(
        stale_gateway_id=DEFAULT_GATEWAY_ALPHA.gateway_id,
        healthy_gateway_id=DEFAULT_GATEWAY_BETA.gateway_id,
        stale_fraction=1.0
    )
    telemetry = BankingSimulationEngine.calculate_telemetry(routing, DEFAULT_PROCESSORS)

    assert math.isclose(telemetry.success_rate, 0.1500, rel_tol=1e-9)
    assert math.isclose(telemetry.latency_ms, 680.00, rel_tol=1e-9)
    assert math.isclose(telemetry.error_rate, 0.8500, rel_tol=1e-9)
    assert math.isclose(telemetry.stale_fraction, 1.0, rel_tol=1e-9)
    assert math.isclose(telemetry.healthy_fraction, 0.0, rel_tol=1e-9)


# ==============================================================================
# 3. Input Validation & Exception Handling
# ==============================================================================

def test_validation_rejects_negative_and_out_of_bounds_fractions():
    """Fractions must be bounded in [0.0, 1.0]."""
    # Negative stale fraction
    with pytest.raises(ValueError, match="stale_fraction must be in \\[0.0, 1.0\\]"):
        TwoGatewayRoutingState(
            stale_gateway_id="ALPHA",
            healthy_gateway_id="BETA",
            stale_fraction=-0.01
        )

    # Stale fraction > 1.0
    with pytest.raises(ValueError, match="stale_fraction must be in \\[0.0, 1.0\\]"):
        TwoGatewayRoutingState(
            stale_gateway_id="ALPHA",
            healthy_gateway_id="BETA",
            stale_fraction=1.0001
        )

    # Negative probe fraction
    valid_routing = TwoGatewayRoutingState(
        stale_gateway_id="ALPHA",
        healthy_gateway_id="BETA",
        stale_fraction=0.5
    )
    with pytest.raises(ValueError, match="probe_fraction must be in \\[0.0, 1.0\\]"):
        BankingSimulationEngine.apply_canary_probe(valid_routing, probe_fraction=-0.1)

    # Probe fraction > 1.0
    with pytest.raises(ValueError, match="probe_fraction must be in \\[0.0, 1.0\\]"):
        BankingSimulationEngine.apply_canary_probe(valid_routing, probe_fraction=1.01)

    # Negative success rate in profile
    with pytest.raises(ValueError, match="success_rate must be in \\[0.0, 1.0\\]"):
        GatewayProfile(
            gateway_id="GAMMA",
            status=GatewayStatus.HEALTHY,
            success_rate=-0.05,
            latency_ms=100.0
        )

    # Success rate > 1.0 in profile
    with pytest.raises(ValueError, match="success_rate must be in \\[0.0, 1.0\\]"):
        GatewayProfile(
            gateway_id="GAMMA",
            status=GatewayStatus.HEALTHY,
            success_rate=1.05,
            latency_ms=100.0
        )


def test_validation_rejects_negative_latency():
    """Latency must be >= 0.0."""
    with pytest.raises(ValueError, match="latency_ms must be >= 0.0"):
        GatewayProfile(
            gateway_id="GAMMA",
            status=GatewayStatus.HEALTHY,
            success_rate=0.95,
            latency_ms=-1.0
        )


def test_validation_rejects_non_finite_inputs():
    """NaN and +/- infinity must be rejected in all numeric fields."""
    nan = float("nan")
    inf = float("inf")
    neg_inf = float("-inf")

    # NaN in routing stale_fraction
    with pytest.raises(ValueError, match="must be a finite real number"):
        TwoGatewayRoutingState(
            stale_gateway_id="ALPHA",
            healthy_gateway_id="BETA",
            stale_fraction=nan
        )

    # Inf in routing stale_fraction
    with pytest.raises(ValueError, match="must be a finite real number"):
        TwoGatewayRoutingState(
            stale_gateway_id="ALPHA",
            healthy_gateway_id="BETA",
            stale_fraction=inf
        )

    # NaN in profile success_rate
    with pytest.raises(ValueError, match="must be a finite real number"):
        GatewayProfile(
            gateway_id="GAMMA",
            status=GatewayStatus.HEALTHY,
            success_rate=nan,
            latency_ms=100.0
        )

    # Inf in profile latency
    with pytest.raises(ValueError, match="must be a finite real number"):
        GatewayProfile(
            gateway_id="GAMMA",
            status=GatewayStatus.HEALTHY,
            success_rate=0.9,
            latency_ms=neg_inf
        )

    # NaN in probe fraction
    valid_routing = TwoGatewayRoutingState(
        stale_gateway_id="ALPHA",
        healthy_gateway_id="BETA",
        stale_fraction=0.5
    )
    with pytest.raises(ValueError, match="must be a finite real number"):
        BankingSimulationEngine.apply_canary_probe(valid_routing, probe_fraction=nan)


def test_validation_rejects_identical_gateway_ids():
    """Stale and healthy gateway IDs cannot be the same processor."""
    with pytest.raises(ValueError, match="cannot be identical"):
        TwoGatewayRoutingState(
            stale_gateway_id="GATEWAY_ALPHA",
            healthy_gateway_id="GATEWAY_ALPHA",
            stale_fraction=0.5
        )


def test_validation_rejects_missing_gateway_profiles():
    """Calculation must raise KeyError if routing references an unregistered gateway."""
    routing_missing_stale = TwoGatewayRoutingState(
        stale_gateway_id="GATEWAY_UNKNOWN",
        healthy_gateway_id=DEFAULT_GATEWAY_BETA.gateway_id,
        stale_fraction=0.5
    )
    with pytest.raises(KeyError, match="Stale gateway profile 'GATEWAY_UNKNOWN' not found"):
        BankingSimulationEngine.calculate_telemetry(routing_missing_stale, DEFAULT_PROCESSORS)

    routing_missing_healthy = TwoGatewayRoutingState(
        stale_gateway_id=DEFAULT_GATEWAY_ALPHA.gateway_id,
        healthy_gateway_id="GATEWAY_UNKNOWN",
        stale_fraction=0.5
    )
    with pytest.raises(KeyError, match="Healthy gateway profile 'GATEWAY_UNKNOWN' not found"):
        BankingSimulationEngine.calculate_telemetry(routing_missing_healthy, DEFAULT_PROCESSORS)


def test_validation_rejects_invalid_telemetry_construction():
    """BankingTelemetry direct construction must reject non-finite and out-of-bounds fields."""
    nan = float("nan")
    inf = float("inf")
    neg_inf = float("-inf")

    base = {
        "success_rate": 0.95,
        "error_rate": 0.05,
        "latency_ms": 100.0,
        "stale_fraction": 0.1,
        "healthy_fraction": 0.9
    }

    # Non-finite rejection for all 5 fields
    for field in base.keys():
        for bad_val in (nan, inf, neg_inf):
            kwargs = dict(base)
            kwargs[field] = bad_val
            with pytest.raises(ValueError, match="must be a finite real number"):
                BankingTelemetry(**kwargs)

    # Out-of-bounds rejection for rates and fractions: [0.0, 1.0]
    unit_interval_fields = ["success_rate", "error_rate", "stale_fraction", "healthy_fraction"]
    for field in unit_interval_fields:
        for bad_val in (-0.01, 1.0001, -100.0, 2.0):
            kwargs = dict(base)
            kwargs[field] = bad_val
            with pytest.raises(ValueError, match=f"{field} must be in \\[0.0, 1.0\\]"):
                BankingTelemetry(**kwargs)

    # Negative latency rejection
    for bad_val in (-0.001, -1.0, -500.0):
        kwargs = dict(base)
        kwargs["latency_ms"] = bad_val
        with pytest.raises(ValueError, match="latency_ms must be >= 0.0"):
            BankingTelemetry(**kwargs)


def test_validation_rejects_invalid_classify_consequence_parameters():
    """classify_consequence must reject non-finite and out-of-bounds thresholds."""
    nan = float("nan")
    inf = float("inf")
    neg_inf = float("-inf")

    tel1 = BankingTelemetry(
        success_rate=0.5,
        error_rate=0.5,
        latency_ms=100.0,
        stale_fraction=0.5,
        healthy_fraction=0.5
    )
    tel2 = BankingTelemetry(
        success_rate=0.6,
        error_rate=0.4,
        latency_ms=90.0,
        stale_fraction=0.4,
        healthy_fraction=0.6
    )

    # Non-finite objective_threshold
    for bad_val in (nan, inf, neg_inf):
        with pytest.raises(ValueError, match="objective_threshold must be a finite real number"):
            BankingSimulationEngine.classify_consequence(tel1, tel2, objective_threshold=bad_val)

    # Out-of-bounds objective_threshold
    for bad_val in (-0.01, 1.0001, -1.0, 2.5):
        with pytest.raises(ValueError, match="objective_threshold must be in \\[0.0, 1.0\\]"):
            BankingSimulationEngine.classify_consequence(tel1, tel2, objective_threshold=bad_val)

    # Non-finite epsilon
    for bad_val in (nan, inf, neg_inf):
        with pytest.raises(ValueError, match="epsilon must be a finite real number"):
            BankingSimulationEngine.classify_consequence(tel1, tel2, epsilon=bad_val)

    # Negative epsilon
    for bad_val in (-0.0001, -1.0, -10.0):
        with pytest.raises(ValueError, match="epsilon must be >= 0.0"):
            BankingSimulationEngine.classify_consequence(tel1, tel2, epsilon=bad_val)


# ==============================================================================
# 4. Canary Probe Clamping & Reversibility
# ==============================================================================

def test_canary_probe_clamping_behavior():
    """Canary probe clamping: stale fraction cannot drop below 0.0."""
    routing = TwoGatewayRoutingState(
        stale_gateway_id=DEFAULT_GATEWAY_ALPHA.gateway_id,
        healthy_gateway_id=DEFAULT_GATEWAY_BETA.gateway_id,
        stale_fraction=0.10
    )

    # Probe fraction (0.25) > stale fraction (0.10) clamps to 0.0
    probed = BankingSimulationEngine.apply_canary_probe(routing, probe_fraction=0.25)
    assert probed.stale_fraction == 0.0

    # Exact boundary: probe (0.10) == stale (0.10) yields 0.0
    probed_exact = BankingSimulationEngine.apply_canary_probe(routing, probe_fraction=0.10)
    assert probed_exact.stale_fraction == 0.0

    # Zero probe: stale fraction unchanged
    probed_zero = BankingSimulationEngine.apply_canary_probe(routing, probe_fraction=0.0)
    assert probed_zero.stale_fraction == 0.10


def test_canary_probe_reversibility():
    """Probe state can be restored to pre-probe state cleanly."""
    initial_routing = TwoGatewayRoutingState(
        stale_gateway_id=DEFAULT_GATEWAY_ALPHA.gateway_id,
        healthy_gateway_id=DEFAULT_GATEWAY_BETA.gateway_id,
        stale_fraction=0.60
    )
    initial_telemetry = BankingSimulationEngine.calculate_telemetry(initial_routing, DEFAULT_PROCESSORS)

    probed_routing = BankingSimulationEngine.apply_canary_probe(initial_routing, probe_fraction=0.15)
    probed_telemetry = BankingSimulationEngine.calculate_telemetry(probed_routing, DEFAULT_PROCESSORS)
    assert probed_telemetry.success_rate > initial_telemetry.success_rate

    # Revert by re-instantiating initial routing state
    reverted_routing = TwoGatewayRoutingState(
        stale_gateway_id=initial_routing.stale_gateway_id,
        healthy_gateway_id=initial_routing.healthy_gateway_id,
        stale_fraction=initial_routing.stale_fraction
    )
    reverted_telemetry = BankingSimulationEngine.calculate_telemetry(reverted_routing, DEFAULT_PROCESSORS)

    assert math.isclose(reverted_telemetry.success_rate, initial_telemetry.success_rate, rel_tol=1e-9)
    assert math.isclose(reverted_telemetry.latency_ms, initial_telemetry.latency_ms, rel_tol=1e-9)


# ==============================================================================
# 5. Consequence Classification Threshold & Epsilon Boundaries
# ==============================================================================

def test_consequence_classification_boundaries():
    """Verify consequence classification precedence and boundary transitions."""
    # Helper to construct minimal telemetry
    def make_tel(sr: float) -> BankingTelemetry:
        return BankingTelemetry(
            success_rate=sr,
            error_rate=1.0 - sr,
            latency_ms=100.0,
            stale_fraction=0.5,
            healthy_fraction=0.5
        )

    # 1. RECOVERED when after.success_rate == 0.90 (exact threshold)
    assert BankingSimulationEngine.classify_consequence(
        before=make_tel(0.70),
        after=make_tel(0.90),
        objective_threshold=0.90
    ) == ConsequenceOutcome.RECOVERED

    # 2. RECOVERED takes precedence even if delta is negative (e.g. 0.95 -> 0.92, both >= 0.90)
    assert BankingSimulationEngine.classify_consequence(
        before=make_tel(0.95),
        after=make_tel(0.92),
        objective_threshold=0.90
    ) == ConsequenceOutcome.RECOVERED

    # 3. PARTIAL_IMPROVEMENT when delta > epsilon (0.005) and after < threshold (0.90)
    # delta = 0.005001 > 0.005
    assert BankingSimulationEngine.classify_consequence(
        before=make_tel(0.50),
        after=make_tel(0.505001),
        objective_threshold=0.90,
        epsilon=0.005
    ) == ConsequenceOutcome.PARTIAL_IMPROVEMENT

    # 4a. NO_EFFECT at upper epsilon boundary (delta == epsilon == +0.005)
    assert BankingSimulationEngine.classify_consequence(
        before=make_tel(0.50),
        after=make_tel(0.505),
        objective_threshold=0.90,
        epsilon=0.005
    ) == ConsequenceOutcome.NO_EFFECT

    # 4b. NO_EFFECT inside upper epsilon boundary (delta == +0.004999 < epsilon)
    assert BankingSimulationEngine.classify_consequence(
        before=make_tel(0.50),
        after=make_tel(0.504999),
        objective_threshold=0.90,
        epsilon=0.005
    ) == ConsequenceOutcome.NO_EFFECT

    # 5. NO_EFFECT when delta == 0.0
    assert BankingSimulationEngine.classify_consequence(
        before=make_tel(0.50),
        after=make_tel(0.50),
        objective_threshold=0.90,
        epsilon=0.005
    ) == ConsequenceOutcome.NO_EFFECT

    # 6a. NO_EFFECT inside lower epsilon boundary (delta == -0.004999 > -epsilon)
    assert BankingSimulationEngine.classify_consequence(
        before=make_tel(0.50),
        after=make_tel(0.495001),
        objective_threshold=0.90,
        epsilon=0.005
    ) == ConsequenceOutcome.NO_EFFECT

    # 6b. NO_EFFECT at lower epsilon boundary (delta == -epsilon == -0.005)
    assert BankingSimulationEngine.classify_consequence(
        before=make_tel(0.50),
        after=make_tel(0.495),
        objective_threshold=0.90,
        epsilon=0.005
    ) == ConsequenceOutcome.NO_EFFECT

    # 7. DEGRADED when delta < -epsilon (delta = -0.005001 < -0.005)
    assert BankingSimulationEngine.classify_consequence(
        before=make_tel(0.50),
        after=make_tel(0.494999),
        objective_threshold=0.90,
        epsilon=0.005
    ) == ConsequenceOutcome.DEGRADED


# ==============================================================================
# 6. Determinism & Immutability
# ==============================================================================

def test_simulation_determinism_and_immutability():
    """Engine must be 100% deterministic and data structures must be frozen/immutable."""
    routing = TwoGatewayRoutingState(
        stale_gateway_id=DEFAULT_GATEWAY_ALPHA.gateway_id,
        healthy_gateway_id=DEFAULT_GATEWAY_BETA.gateway_id,
        stale_fraction=0.3333333333
    )

    t1 = BankingSimulationEngine.calculate_telemetry(routing, DEFAULT_PROCESSORS)
    t2 = BankingSimulationEngine.calculate_telemetry(routing, DEFAULT_PROCESSORS)

    # Determinism: bitwise equality
    assert t1.success_rate == t2.success_rate
    assert t1.latency_ms == t2.latency_ms
    assert t1.error_rate == t2.error_rate
    assert t1.stale_fraction == t2.stale_fraction
    assert t1.healthy_fraction == t2.healthy_fraction

    # Immutability: frozen dataclass mutation raises FrozenInstanceError
    with pytest.raises(FrozenInstanceError):
        routing.stale_fraction = 0.5  # type: ignore

    with pytest.raises(FrozenInstanceError):
        t1.success_rate = 1.0  # type: ignore

    with pytest.raises(FrozenInstanceError):
        DEFAULT_GATEWAY_ALPHA.success_rate = 0.5  # type: ignore
