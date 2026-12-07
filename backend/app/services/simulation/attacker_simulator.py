"""
AURA Controlled Attacker Simulator Engine

Pure, isolated mathematical step-engine for controlled simulation perturbations.
Does NOT invoke GovernanceGate, AgentProposal, remediation pure functions,
or external network/database services.
"""
from typing import Dict, Mapping, Optional, Callable, Any
import hashlib
import json
import uuid

from app.schemas.attacker import (
    AttackerScenarioConfig,
    ScenarioID,
    ScenarioLifecycle,
    ScenarioStepResult,
    LatencySpikeAlphaConfig,
    ErrorBurstBetaConfig,
    GatewayDegradationCascadeConfig,
    TrafficHijackStaleConfig,
    PhishingUnauthorizedTransferConfig,
    FakeOtpAccountCompromiseConfig,
    AccountTakeoverRapidTransfersConfig,
)
from app.services.simulation.banking_sandbox import (
    BankingSimulationEngine,
    BankingTelemetry,
    GatewayProfile,
    TwoGatewayRoutingState,
    DEFAULT_PROCESSORS,
    DEFAULT_GATEWAY_ALPHA,
    DEFAULT_GATEWAY_BETA,
)
from app.services.simulation.scenario_registry import (
    calculate_latency_spike_alpha,
    calculate_error_burst_beta,
    calculate_degradation_cascade,
    calculate_traffic_hijack,
)


class ScenarioLifecycleError(Exception):
    """Base exception for attacker scenario lifecycle violations."""
    pass


class InvalidLifecycleTransitionError(ScenarioLifecycleError):
    """Raised when an invalid lifecycle transition is attempted."""
    pass


class ScenarioTerminatedError(ScenarioLifecycleError):
    """Raised when stepping after scenario completion, stop, or failure."""
    pass


def _compute_initial_state_fingerprint(
    profiles: Mapping[str, GatewayProfile],
    routing: TwoGatewayRoutingState
) -> str:
    """Computes a canonical SHA-256 fingerprint of the initial simulation state."""
    profile_data = {
        gid: {
            "status": p.status.value,
            "success_rate": p.success_rate,
            "latency_ms": p.latency_ms,
        }
        for gid, p in sorted(profiles.items())
    }
    routing_data = {
        "stale_gateway_id": routing.stale_gateway_id,
        "healthy_gateway_id": routing.healthy_gateway_id,
        "stale_fraction": routing.stale_fraction,
    }
    payload = json.dumps({"profiles": profile_data, "routing": routing_data}, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class AttackerSimulator:
    """Isolated step-driven simulator instance.

    CRITICAL ISOLATION BOUNDARIES:
    - Pure in-memory engine: no network, subprocesses, DB sessions, or module globals.
    - Zero invocation of GovernanceGate, AgentProposal, or remediation logic.
    - Telemetry is calculated exclusively via BankingSimulationEngine.calculate_telemetry.
    """

    def __init__(
        self,
        config: AttackerScenarioConfig,
        initial_profiles: Optional[Mapping[str, GatewayProfile]] = None,
        initial_routing_state: Optional[TwoGatewayRoutingState] = None,
        audit_callback: Optional[Callable[[str, ScenarioStepResult], None]] = None
    ) -> None:
        self._instance_id: str = f"sim_{uuid.uuid4().hex[:12]}"
        self._config: AttackerScenarioConfig = config
        self._audit_callback = audit_callback

        # Baseline capture: defensively copy profiles and routing state
        if initial_profiles is None:
            raw_profiles = dict(DEFAULT_PROCESSORS)
        else:
            raw_profiles = dict(initial_profiles)

        if initial_routing_state is None:
            raw_routing = TwoGatewayRoutingState(
                stale_gateway_id=DEFAULT_GATEWAY_ALPHA.gateway_id,
                healthy_gateway_id=DEFAULT_GATEWAY_BETA.gateway_id,
                stale_fraction=0.8,
            )
        else:
            raw_routing = TwoGatewayRoutingState(
                stale_gateway_id=initial_routing_state.stale_gateway_id,
                healthy_gateway_id=initial_routing_state.healthy_gateway_id,
                stale_fraction=initial_routing_state.stale_fraction,
            )

        # Immutably captured baseline state
        self._initial_profiles: Dict[str, GatewayProfile] = dict(raw_profiles)
        self._initial_routing: TwoGatewayRoutingState = raw_routing
        self._initial_state_fingerprint: str = _compute_initial_state_fingerprint(
            self._initial_profiles, self._initial_routing
        )

        # Active instance state
        self._current_profiles: Dict[str, GatewayProfile] = dict(self._initial_profiles)
        self._current_routing: TwoGatewayRoutingState = self._initial_routing
        self._current_telemetry: BankingTelemetry = BankingSimulationEngine.calculate_telemetry(
            self._current_routing, self._current_profiles
        )
        self._current_step: int = 0
        self._lifecycle_state: ScenarioLifecycle = ScenarioLifecycle.IDLE

    @property
    def instance_id(self) -> str:
        return self._instance_id

    @property
    def config(self) -> AttackerScenarioConfig:
        return self._config

    @property
    def lifecycle_state(self) -> ScenarioLifecycle:
        return self._lifecycle_state

    @property
    def current_step(self) -> int:
        return self._current_step

    @property
    def current_profiles(self) -> Dict[str, GatewayProfile]:
        """Returns a defensive shallow copy of current gateway profiles."""
        return dict(self._current_profiles)

    @property
    def current_routing_state(self) -> TwoGatewayRoutingState:
        return self._current_routing

    @property
    def current_telemetry(self) -> BankingTelemetry:
        return self._current_telemetry

    @property
    def initial_state_fingerprint(self) -> str:
        return self._initial_state_fingerprint

    def start(self) -> ScenarioStepResult:
        """Starts scenario execution. Valid only from IDLE state."""
        if self._lifecycle_state != ScenarioLifecycle.IDLE:
            raise InvalidLifecycleTransitionError(
                f"Cannot start scenario from state '{self._lifecycle_state.value}'. Must be in 'IDLE'."
            )

        self._lifecycle_state = ScenarioLifecycle.RUNNING
        res = self._build_result()
        self._notify_audit("SCENARIO_STARTED", res)
        return res

    def step(self) -> ScenarioStepResult:
        """Advances scenario execution by one logical step. Valid only from RUNNING state."""
        if self._lifecycle_state in (ScenarioLifecycle.COMPLETED, ScenarioLifecycle.STOPPED, ScenarioLifecycle.FAILED):
            raise ScenarioTerminatedError(
                f"Cannot step scenario in terminal state '{self._lifecycle_state.value}'."
            )
        if self._lifecycle_state != ScenarioLifecycle.RUNNING:
            raise InvalidLifecycleTransitionError(
                f"Cannot step scenario from state '{self._lifecycle_state.value}'. Must be 'RUNNING'."
            )

        cand_step = self._current_step + 1

        # Phase 1: Candidate State Calculation
        try:
            cand_profiles, cand_routing = self._calculate_candidate_state(cand_step)
            cand_telemetry = BankingSimulationEngine.calculate_telemetry(cand_routing, cand_profiles)
        except Exception as e:
            # Atomic Failure: Transition to FAILED, retain last valid state without partial commit
            self._lifecycle_state = ScenarioLifecycle.FAILED
            self._notify_audit("SCENARIO_FAILED", self._build_result())
            raise ScenarioLifecycleError(f"Step calculation failed at step {cand_step}: {e}") from e

        # Phase 2: Commit State
        self._current_step = cand_step
        self._current_profiles = cand_profiles
        self._current_routing = cand_routing
        self._current_telemetry = cand_telemetry

        if self._current_step >= self._config.total_steps:
            self._lifecycle_state = ScenarioLifecycle.COMPLETED
            res = self._build_result()
            self._notify_audit("SCENARIO_COMPLETED", res)
        else:
            res = self._build_result()
            self._notify_audit("SCENARIO_STEP", res)

        return res

    def stop(self) -> ScenarioStepResult:
        """Stops scenario execution. Valid only from RUNNING state."""
        if self._lifecycle_state != ScenarioLifecycle.RUNNING:
            raise InvalidLifecycleTransitionError(
                f"Cannot stop scenario from state '{self._lifecycle_state.value}'. Must be 'RUNNING'."
            )

        self._lifecycle_state = ScenarioLifecycle.STOPPED
        res = self._build_result()
        self._notify_audit("SCENARIO_STOPPED", res)
        return res

    def reset(self) -> ScenarioStepResult:
        """Restores exact captured baseline state and transitions to IDLE from ANY state."""
        self._current_profiles = dict(self._initial_profiles)
        self._current_routing = self._initial_routing
        self._current_telemetry = BankingSimulationEngine.calculate_telemetry(
            self._current_routing, self._current_profiles
        )
        self._current_step = 0
        self._lifecycle_state = ScenarioLifecycle.IDLE

        res = self._build_result()
        self._notify_audit("SCENARIO_RESET", res)
        return res

    def _calculate_candidate_state(
        self,
        step: int
    ) -> tuple[Dict[str, GatewayProfile], TwoGatewayRoutingState]:
        """Calculates candidate profiles and routing state relative to captured initial baseline."""
        profiles = dict(self._current_profiles)
        routing = self._current_routing
        cfg = self._config

        if isinstance(cfg, LatencySpikeAlphaConfig):
            base_profile = self._initial_profiles[cfg.target_gateway_id]
            updated_profile = calculate_latency_spike_alpha(
                step=step,
                total_steps=cfg.total_steps,
                base_profile=base_profile,
                max_spike_ms=cfg.max_latency_spike_ms,
            )
            profiles[cfg.target_gateway_id] = updated_profile

        elif isinstance(cfg, ErrorBurstBetaConfig):
            base_profile = self._initial_profiles[cfg.target_gateway_id]
            updated_profile = calculate_error_burst_beta(
                step=step,
                total_steps=cfg.total_steps,
                base_profile=base_profile,
                target_success_rate=cfg.target_success_rate,
            )
            profiles[cfg.target_gateway_id] = updated_profile

        elif isinstance(cfg, GatewayDegradationCascadeConfig):
            base_profile = self._initial_profiles[cfg.target_gateway_id]
            updated_profile = calculate_degradation_cascade(
                step=step,
                total_steps=cfg.total_steps,
                base_profile=base_profile,
                max_latency_ms=cfg.max_latency_ms,
                min_success_rate=cfg.min_success_rate,
            )
            profiles[cfg.target_gateway_id] = updated_profile

        elif isinstance(cfg, TrafficHijackStaleConfig):
            routing = calculate_traffic_hijack(
                step=step,
                total_steps=cfg.total_steps,
                base_routing=self._initial_routing,
                target_stale_fraction=cfg.target_stale_fraction,
            )

        elif isinstance(cfg, (PhishingUnauthorizedTransferConfig, FakeOtpAccountCompromiseConfig, AccountTakeoverRapidTransfersConfig)):
            # Financial scenarios maintain unperturbed baseline network profiles & routing state
            profiles = dict(self._initial_profiles)
            routing = self._initial_routing

        return profiles, routing

    def _build_result(self) -> ScenarioStepResult:
        target_gw = getattr(
            self._config,
            "target_gateway_id",
            getattr(self._config, "target_stale_gateway_id", getattr(self._config, "target_account_id", "ACC-10428"))
        )
        return ScenarioStepResult(
            scenario_id=self._config.scenario_id.value,
            scenario_version=self._config.scenario_version,
            instance_id=self._instance_id,
            step=self._current_step,
            total_steps=self._config.total_steps,
            lifecycle_state=self._lifecycle_state,
            target_gateway_id=target_gw,
            success_rate=self._current_telemetry.success_rate,
            latency_ms=self._current_telemetry.latency_ms,
            stale_fraction=self._current_telemetry.stale_fraction,
            healthy_fraction=self._current_telemetry.healthy_fraction,
            initial_state_fingerprint=self._initial_state_fingerprint,
        )

    def _notify_audit(self, event_type: str, result: ScenarioStepResult) -> None:
        if self._audit_callback is not None:
            try:
                self._audit_callback(event_type, result)
            except Exception:
                # Core simulation step outcome remains uncorrupted if callback fails
                pass


def log_attacker_scenario_audit_event(
    db: Any,
    event_type: str,
    result: ScenarioStepResult,
    session_id: Optional[str] = None
) -> None:
    """Optional helper adapter for DB audit logging without coupling core simulator to SQLAlchemy."""
    from app.services.audit_service import AuditService
    from app.services.session_service import SessionService

    if not session_id:
        agent_session = SessionService.create_session(db, user_id=None)
        effective_session_id = agent_session.id
    else:
        effective_session_id = session_id

    details = {
        "initiated_by": "ATTACKER_SIMULATOR",
        "is_human_user": False,
        "instance_id": result.instance_id,
        "scenario_id": result.scenario_id,
        "scenario_version": result.scenario_version,
        "step": result.step,
        "total_steps": result.total_steps,
        "lifecycle_state": result.lifecycle_state.value,
        "target_gateway_id": result.target_gateway_id,
        "metrics": {
            "success_rate": result.success_rate,
            "latency_ms": result.latency_ms,
            "stale_fraction": result.stale_fraction,
            "healthy_fraction": result.healthy_fraction,
        },
        "initial_state_fingerprint": result.initial_state_fingerprint,
    }

    AuditService.log_event(
        db=db,
        event_type=f"ATTACKER_{event_type}",
        session_id=effective_session_id,
        user_id=None,
        resource_type="ATTACKER_SCENARIO",
        resource_id=result.scenario_id,
        action_status="SUCCESS" if result.lifecycle_state != ScenarioLifecycle.FAILED else "FAILURE",
        details_json=details,
    )
