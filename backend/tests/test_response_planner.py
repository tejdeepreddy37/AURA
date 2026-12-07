"""
Unit Tests for AURA Response Planner Agent
"""
import pytest
from unittest.mock import MagicMock

from app.schemas.agent import ActionType, ReasonCode
from app.schemas.attacker import LatencySpikeAlphaConfig, TrafficHijackStaleConfig
from app.schemas.provenance import ProvenanceRequest, ProvenanceStatus
from app.schemas.planner import PlannerRequest, PlannerStatus
from app.services.agents.behavioral_evidence_agent import BehavioralEvidenceAgent
from app.services.agents.change_provenance_agent import ChangeProvenanceAgent
from app.services.agents.mission_recovery_coordinator import MissionRecoveryCoordinator
from app.services.agents.response_planner import ResponsePlanner
from app.services.governance_gate import GovernanceGate
from app.services.simulation.attacker_simulator import AttackerSimulator
from app.services.simulation.telemetry_history import TelemetryHistoryProvider


def test_planner_insufficient_evidence():
    """Test 1: Returns INSUFFICIENT_EVIDENCE when observations are below minimum threshold."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(LatencySpikeAlphaConfig(total_steps=5))
    history.record_step(sim.start())  # Only 1 observation

    bea = BehavioralEvidenceAgent(history)
    cpa = ChangeProvenanceAgent(history)
    mrc = MissionRecoveryCoordinator(bea, cpa)
    planner = ResponsePlanner(bea, cpa, mrc)

    req = PlannerRequest(plan_id="p-001", instance_id=sim.instance_id, min_required_observations=2)
    res = planner.generate_plan(req)

    assert res.plan_id == "p-001"
    assert res.instance_id == sim.instance_id
    assert res.status == PlannerStatus.INSUFFICIENT_EVIDENCE
    assert res.options == []
    assert "insufficient" in res.summary.lower()


def test_planner_no_anomaly():
    """Test 2: Returns NO_ANOMALY status when telemetry observations show baseline normal behavior."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(LatencySpikeAlphaConfig(max_latency_spike_ms=0.0, total_steps=5))
    history.record_step(sim.start())
    # Steps without triggering attack active step
    history.record_step(sim.step())
    history.record_step(sim.step())

    bea = BehavioralEvidenceAgent(history)
    cpa = ChangeProvenanceAgent(history)
    mrc = MissionRecoveryCoordinator(bea, cpa)
    planner = ResponsePlanner(bea, cpa, mrc)

    req = PlannerRequest(plan_id="p-002", instance_id=sim.instance_id)
    res = planner.generate_plan(req)

    assert res.plan_id == "p-002"
    assert res.status == PlannerStatus.NO_ANOMALY
    assert res.options == []
    assert "no anomalous" in res.summary.lower()


def test_planner_unresolved_provenance():
    """Test 3: Returns PROVENANCE_UNRESOLVED when anomaly is present but cannot be correlated to attacker/config change."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(TrafficHijackStaleConfig(total_steps=5))
    history.record_step(sim.start())
    
    # Run through attack steps
    for _ in range(4):
        history.record_step(sim.step())

    bea = BehavioralEvidenceAgent(history)
    cpa = ChangeProvenanceAgent(history)
    
    # Mock CPA analyze_instance to return unresolved provenance package
    cpa_mock = MagicMock(wraps=cpa)
    prov_pkg = cpa.analyze_instance(ProvenanceRequest(instance_id=sim.instance_id))
    # Force provenance_verified to False
    prov_pkg_unresolved = prov_pkg.model_copy(update={"status": ProvenanceStatus.UNAUTHORIZED_CHANGES_DETECTED})
    cpa_mock.analyze_instance.return_value = prov_pkg_unresolved

    mrc = MissionRecoveryCoordinator(bea, cpa_mock)
    planner = ResponsePlanner(bea, cpa_mock, mrc)

    req = PlannerRequest(plan_id="p-003", instance_id=sim.instance_id)
    res = planner.generate_plan(req)

    assert res.status == PlannerStatus.PROVENANCE_UNRESOLVED
    assert res.options == []
    assert "provenance remains unresolved" in res.summary.lower()


def test_planner_options_generated_canary_and_remediation():
    """Test 4: Generates CANARY_PROBE (autonomously executable) and FULL_REMEDIATION (requires human approval) options when high severity attack is verified."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(LatencySpikeAlphaConfig(total_steps=5))
    history.record_step(sim.start())

    # Step through attack activation
    for _ in range(4):
        history.record_step(sim.step())

    bea = BehavioralEvidenceAgent(history)
    cpa = ChangeProvenanceAgent(history)
    mrc = MissionRecoveryCoordinator(bea, cpa)
    planner = ResponsePlanner(bea, cpa, mrc)

    req = PlannerRequest(plan_id="p-004", instance_id=sim.instance_id)
    res = planner.generate_plan(req)

    assert res.status == PlannerStatus.OPTIONS_GENERATED
    assert len(res.options) == 2

    # Option 1: CANARY_PROBE
    canary_opt = res.options[0]
    assert canary_opt.action_type == ActionType.CANARY_PROBE
    assert canary_opt.executable is True
    assert canary_opt.requires_human_approval is False
    assert canary_opt.governance_reason_code == ReasonCode.ALLOWED

    # Option 2: FULL_REMEDIATION
    remed_opt = res.options[1]
    assert remed_opt.action_type == ActionType.FULL_REMEDIATION
    assert remed_opt.executable is False
    assert remed_opt.requires_human_approval is True
    assert remed_opt.governance_reason_code == ReasonCode.REQUIRES_APPROVAL


def test_planner_never_executes_or_mutates_state():
    """Test 5: Verifies ResponsePlanner does not execute simulator actions or mutate state."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(LatencySpikeAlphaConfig(total_steps=5))
    history.record_step(sim.start())
    for _ in range(4):
        history.record_step(sim.step())

    bea = BehavioralEvidenceAgent(history)
    cpa = ChangeProvenanceAgent(history)
    mrc = MissionRecoveryCoordinator(bea, cpa)
    planner = ResponsePlanner(bea, cpa, mrc)

    # Initial state step count
    initial_history_count = len(history.get_full_history(sim.instance_id))

    req = PlannerRequest(plan_id="p-005", instance_id=sim.instance_id)
    res = planner.generate_plan(req)

    # State check: history length must remain unchanged
    final_history_count = len(history.get_full_history(sim.instance_id))
    assert initial_history_count == final_history_count
    assert res.status == PlannerStatus.OPTIONS_GENERATED


def test_planner_unknown_instance_id():
    """Test 6: Returns INSUFFICIENT_EVIDENCE when an unknown or unrecorded instance ID is requested."""
    history = TelemetryHistoryProvider()
    bea = BehavioralEvidenceAgent(history)
    cpa = ChangeProvenanceAgent(history)
    mrc = MissionRecoveryCoordinator(bea, cpa)
    planner = ResponsePlanner(bea, cpa, mrc)

    req = PlannerRequest(plan_id="p-006", instance_id="sim_unknown_non_existent_999")
    res = planner.generate_plan(req)

    assert res.plan_id == "p-006"
    assert res.instance_id == "sim_unknown_non_existent_999"
    assert res.status == PlannerStatus.INSUFFICIENT_EVIDENCE
    assert res.options == []
    assert "insufficient" in res.summary.lower()

