"""
AURA Controlled Attacker Scenario Registry

Provides blueprint configurations and deterministic perturbation formulas
for controlled attacker scenarios.
"""
from typing import Dict
from app.models.auth import RoleName  # noqa - unused import check
from app.schemas.attacker import (
    ScenarioID,
    LatencySpikeAlphaConfig,
    ErrorBurstBetaConfig,
    GatewayDegradationCascadeConfig,
    TrafficHijackStaleConfig,
    AttackerScenarioConfig,
)
from app.services.simulation.banking_sandbox import (
    GatewayProfile,
    TwoGatewayRoutingState,
)


def get_default_scenario_config(scenario_id: ScenarioID) -> AttackerScenarioConfig:
    """Returns the default validated blueprint configuration for a given ScenarioID."""
    if scenario_id == ScenarioID.LATENCY_SPIKE_ALPHA:
        return LatencySpikeAlphaConfig()
    elif scenario_id == ScenarioID.ERROR_BURST_BETA:
        return ErrorBurstBetaConfig()
    elif scenario_id == ScenarioID.GATEWAY_DEGRADATION_CASCADE:
        return GatewayDegradationCascadeConfig()
    elif scenario_id == ScenarioID.TRAFFIC_HIJACK_STALE:
        return TrafficHijackStaleConfig()
    elif scenario_id == ScenarioID.PHISHING_UNAUTHORIZED_TRANSFER:
        from app.schemas.attacker import PhishingUnauthorizedTransferConfig
        return PhishingUnauthorizedTransferConfig()
    elif scenario_id == ScenarioID.FAKE_OTP_ACCOUNT_COMPROMISE:
        from app.schemas.attacker import FakeOtpAccountCompromiseConfig
        return FakeOtpAccountCompromiseConfig()
    elif scenario_id == ScenarioID.ACCOUNT_TAKEOVER_RAPID_TRANSFERS:
        from app.schemas.attacker import AccountTakeoverRapidTransfersConfig
        return AccountTakeoverRapidTransfersConfig()
    else:
        raise ValueError(f"Unknown scenario_id: {scenario_id}")


def calculate_latency_spike_alpha(
    step: int,
    total_steps: int,
    base_profile: GatewayProfile,
    max_spike_ms: float
) -> GatewayProfile:
    """Pure mathematical curve for LATENCY_SPIKE_ALPHA."""
    progress = min(1.0, max(0.0, float(step) / float(total_steps)))
    new_latency = max(0.0, base_profile.latency_ms + progress * max_spike_ms)

    return GatewayProfile(
        gateway_id=base_profile.gateway_id,
        status=base_profile.status,
        success_rate=base_profile.success_rate,
        latency_ms=new_latency,
    )


def calculate_error_burst_beta(
    step: int,
    total_steps: int,
    base_profile: GatewayProfile,
    target_success_rate: float
) -> GatewayProfile:
    """Pure mathematical curve for ERROR_BURST_BETA."""
    progress = min(1.0, max(0.0, float(step) / float(total_steps)))
    delta_rate = base_profile.success_rate - target_success_rate
    new_success_rate = min(1.0, max(0.0, base_profile.success_rate - progress * delta_rate))

    return GatewayProfile(
        gateway_id=base_profile.gateway_id,
        status=base_profile.status,
        success_rate=new_success_rate,
        latency_ms=base_profile.latency_ms,
    )


def calculate_degradation_cascade(
    step: int,
    total_steps: int,
    base_profile: GatewayProfile,
    max_latency_ms: float,
    min_success_rate: float
) -> GatewayProfile:
    """Pure mathematical curve for GATEWAY_DEGRADATION_CASCADE."""
    progress = min(1.0, max(0.0, float(step) / float(total_steps)))

    latency_delta = max(0.0, max_latency_ms - base_profile.latency_ms)
    new_latency = base_profile.latency_ms + progress * latency_delta

    rate_delta = base_profile.success_rate - min_success_rate
    new_success_rate = min(1.0, max(0.0, base_profile.success_rate - progress * rate_delta))

    return GatewayProfile(
        gateway_id=base_profile.gateway_id,
        status=base_profile.status,
        success_rate=new_success_rate,
        latency_ms=new_latency,
    )


def calculate_traffic_hijack(
    step: int,
    total_steps: int,
    base_routing: TwoGatewayRoutingState,
    target_stale_fraction: float
) -> TwoGatewayRoutingState:
    """Pure mathematical curve for TRAFFIC_HIJACK_STALE."""
    progress = min(1.0, max(0.0, float(step) / float(total_steps)))
    fraction_delta = target_stale_fraction - base_routing.stale_fraction
    new_stale = min(1.0, max(0.0, base_routing.stale_fraction + progress * fraction_delta))

    return TwoGatewayRoutingState(
        stale_gateway_id=base_routing.stale_gateway_id,
        healthy_gateway_id=base_routing.healthy_gateway_id,
        stale_fraction=new_stale,
    )
