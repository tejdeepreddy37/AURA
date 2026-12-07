"""
AURA Controlled Attacker Simulator Schemas

Defines typed Pydantic v2 contracts for attacker scenario configurations,
step outcomes, and lifecycle states.
"""
from enum import Enum
from typing import Annotated, Literal, Union
import hashlib
import json
from pydantic import BaseModel, Field, field_validator, ConfigDict


class ScenarioID(str, Enum):
    LATENCY_SPIKE_ALPHA = "LATENCY_SPIKE_ALPHA"
    ERROR_BURST_BETA = "ERROR_BURST_BETA"
    GATEWAY_DEGRADATION_CASCADE = "GATEWAY_DEGRADATION_CASCADE"
    TRAFFIC_HIJACK_STALE = "TRAFFIC_HIJACK_STALE"
    PHISHING_UNAUTHORIZED_TRANSFER = "PHISHING_UNAUTHORIZED_TRANSFER"
    FAKE_OTP_ACCOUNT_COMPROMISE = "FAKE_OTP_ACCOUNT_COMPROMISE"
    ACCOUNT_TAKEOVER_RAPID_TRANSFERS = "ACCOUNT_TAKEOVER_RAPID_TRANSFERS"


class ScenarioLifecycle(str, Enum):
    IDLE = "IDLE"
    RUNNING = "RUNNING"
    STOPPED = "STOPPED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class BaseScenarioConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    scenario_version: str = Field(default="1.0.0", description="Explicit scenario definition version")
    total_steps: int = Field(default=10, ge=1, le=100, description="Total logical step count for scenario completion")


class LatencySpikeAlphaConfig(BaseScenarioConfig):
    scenario_id: Literal[ScenarioID.LATENCY_SPIKE_ALPHA] = ScenarioID.LATENCY_SPIKE_ALPHA
    target_gateway_id: Literal["GATEWAY_ALPHA"] = "GATEWAY_ALPHA"
    max_latency_spike_ms: float = Field(default=1500.0, ge=0.0, le=5000.0, description="Peak latency delta in milliseconds")


class ErrorBurstBetaConfig(BaseScenarioConfig):
    scenario_id: Literal[ScenarioID.ERROR_BURST_BETA] = ScenarioID.ERROR_BURST_BETA
    target_gateway_id: Literal["GATEWAY_BETA"] = "GATEWAY_BETA"
    target_success_rate: float = Field(default=0.40, ge=0.0, le=1.0, description="Target degraded success rate")


class GatewayDegradationCascadeConfig(BaseScenarioConfig):
    scenario_id: Literal[ScenarioID.GATEWAY_DEGRADATION_CASCADE] = ScenarioID.GATEWAY_DEGRADATION_CASCADE
    target_gateway_id: Literal["GATEWAY_ALPHA"] = "GATEWAY_ALPHA"
    max_latency_ms: float = Field(default=2000.0, ge=0.0, le=5000.0, description="Peak cascade latency in milliseconds")
    min_success_rate: float = Field(default=0.05, ge=0.0, le=1.0, description="Floor success rate during cascade")
    total_steps: int = Field(default=15, ge=1, le=100, description="Total cascade steps")


class TrafficHijackStaleConfig(BaseScenarioConfig):
    scenario_id: Literal[ScenarioID.TRAFFIC_HIJACK_STALE] = ScenarioID.TRAFFIC_HIJACK_STALE
    target_stale_gateway_id: Literal["GATEWAY_ALPHA"] = "GATEWAY_ALPHA"
    target_stale_fraction: float = Field(default=1.0, ge=0.0, le=1.0, description="Target stale route traffic fraction")
    total_steps: int = Field(default=5, ge=1, le=100, description="Steps to reach full traffic divert")


class PhishingUnauthorizedTransferConfig(BaseScenarioConfig):
    scenario_id: Literal[ScenarioID.PHISHING_UNAUTHORIZED_TRANSFER] = ScenarioID.PHISHING_UNAUTHORIZED_TRANSFER
    target_account_id: str = "ACC-10428"
    unauthorized_amount: float = Field(default=50000.0, ge=1.0)
    retry_amount: float = Field(default=25000.0, ge=1.0)
    total_steps: int = Field(default=10, ge=1, le=100)

class FakeOtpAccountCompromiseConfig(BaseScenarioConfig):
    scenario_id: Literal[ScenarioID.FAKE_OTP_ACCOUNT_COMPROMISE] = ScenarioID.FAKE_OTP_ACCOUNT_COMPROMISE
    target_account_id: str = "ACC-10428"
    unauthorized_amount: float = Field(default=35000.0, ge=1.0)
    total_steps: int = Field(default=8, ge=1, le=100)

class AccountTakeoverRapidTransfersConfig(BaseScenarioConfig):
    scenario_id: Literal[ScenarioID.ACCOUNT_TAKEOVER_RAPID_TRANSFERS] = ScenarioID.ACCOUNT_TAKEOVER_RAPID_TRANSFERS
    target_account_id: str = "ACC-10428"
    unauthorized_amount: float = Field(default=75000.0, ge=1.0)
    total_steps: int = Field(default=12, ge=1, le=100)

AttackerScenarioConfig = Annotated[
    Union[
        LatencySpikeAlphaConfig,
        ErrorBurstBetaConfig,
        GatewayDegradationCascadeConfig,
        TrafficHijackStaleConfig,
        PhishingUnauthorizedTransferConfig,
        FakeOtpAccountCompromiseConfig,
        AccountTakeoverRapidTransfersConfig,
    ],
    Field(discriminator="scenario_id")
]


class ScenarioStepResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    scenario_id: str
    scenario_version: str
    instance_id: str
    step: int
    total_steps: int
    lifecycle_state: ScenarioLifecycle
    target_gateway_id: str
    success_rate: float = Field(..., ge=0.0, le=1.0)
    latency_ms: float = Field(..., ge=0.0)
    stale_fraction: float = Field(..., ge=0.0, le=1.0)
    healthy_fraction: float = Field(..., ge=0.0, le=1.0)
    initial_state_fingerprint: str


class RunSimulatorRequest(BaseModel):
    """Request contract to run a controlled simulator scenario."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    scenario_id: ScenarioID = Field(default=ScenarioID.LATENCY_SPIKE_ALPHA, description="Scenario ID to run")
    total_steps: int = Field(default=5, ge=2, le=50, description="Total steps for scenario execution")
    max_latency_spike_ms: float = Field(default=1500.0, ge=0.0, le=5000.0, description="Max latency spike delta in ms")


class SimulatorRunResult(BaseModel):
    """Result contract after executing a simulator scenario."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    instance_id: str
    scenario_id: str
    total_steps: int
    evaluated_observation_count: int
    initial_state_fingerprint: str
    status: str = "COMPLETED"

