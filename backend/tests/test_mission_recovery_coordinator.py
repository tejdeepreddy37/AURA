"""
Unit Tests for AURA Mission & Recovery Coordinator
"""
import pytest
from unittest.mock import MagicMock

from app.schemas.attacker import LatencySpikeAlphaConfig
from app.schemas.evidence import (
    EvidenceStatus,
    EvidenceRequest,
)
from app.schemas.provenance import (
    ProvenanceRequest,
    ProvenanceStatus,
)
from app.schemas.mission import (
    MissionRequest,
    MissionStatus,
)
from app.schemas.agent import (
    ActionType,
    AgentName,
    ReasonCode,
    GovernanceValidationResult,
)
from app.services.simulation.attacker_simulator import AttackerSimulator
from app.services.simulation.telemetry_history import TelemetryHistoryProvider
from app.services.agents.behavioral_evidence_agent import BehavioralEvidenceAgent
from app.services.agents.change_provenance_agent import ChangeProvenanceAgent
from app.services.governance_gate import GovernanceGate
from app.services.agents.mission_recovery_coordinator import MissionRecoveryCoordinator


def test_mrc_calls_bea_and_cpa_with_correct_parameters():
    """Test 1: MRC invokes BEA and CPA with correct instance ID and request parameters."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(LatencySpikeAlphaConfig(total_steps=5))

    history.record_step(sim.start())
    for _ in range(3):
        history.record_step(sim.step())

    bea = BehavioralEvidenceAgent(history)
    cpa = ChangeProvenanceAgent(history)

    bea_spy = MagicMock(wraps=bea)
    cpa_spy = MagicMock(wraps=cpa)

    mrc = MissionRecoveryCoordinator(bea_spy, cpa_spy)
    req = MissionRequest(mission_id="m_101", instance_id=sim.instance_id, window_size=4, min_required_observations=2)

    res = mrc.coordinate_mission(req)

    assert res.mission_id == "m_101"
    assert res.instance_id == sim.instance_id

    bea_spy.analyze_instance.assert_called_once()
    ev_req_arg = bea_spy.analyze_instance.call_args[0][0]
    assert isinstance(ev_req_arg, EvidenceRequest)
    assert ev_req_arg.instance_id == sim.instance_id
    assert ev_req_arg.window_size == 4

    cpa_spy.analyze_instance.assert_called_once()
    prov_req_arg = cpa_spy.analyze_instance.call_args[0][0]
    assert isinstance(prov_req_arg, ProvenanceRequest)
    assert prov_req_arg.instance_id == sim.instance_id
    assert prov_req_arg.window_size == 4


def test_mrc_preserves_specialist_outputs_in_mission_result():
    """Test 2: Specialist outputs (behavioral_package and provenance_package) are preserved in MissionResult."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(LatencySpikeAlphaConfig(total_steps=5))

    history.record_step(sim.start())
    for _ in range(3):
        history.record_step(sim.step())

    bea = BehavioralEvidenceAgent(history)
    cpa = ChangeProvenanceAgent(history)
    mrc = MissionRecoveryCoordinator(bea, cpa)

    req = MissionRequest(mission_id="m_102", instance_id=sim.instance_id)
    res = mrc.coordinate_mission(req)

    assert res.behavioral_package is not None
    assert res.behavioral_package.instance_id == sim.instance_id
    assert res.provenance_package is not None
    assert res.provenance_package.instance_id == sim.instance_id


def test_insufficient_evidence_produces_no_proposal_and_no_governance_call():
    """Test 3: When BEA returns INSUFFICIENT_EVIDENCE, no proposal is constructed and GovernanceGate is not called."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(LatencySpikeAlphaConfig(total_steps=5))
    # Only step 0 recorded (below min_required_observations=2)
    history.record_step(sim.start())

    bea = BehavioralEvidenceAgent(history)
    cpa = ChangeProvenanceAgent(history)
    gate_mock = MagicMock()

    mrc = MissionRecoveryCoordinator(bea, cpa, governance_gate=gate_mock)
    req = MissionRequest(mission_id="m_103", instance_id=sim.instance_id, min_required_observations=2)

    res = mrc.coordinate_mission(req)

    assert res.status == MissionStatus.INSUFFICIENT_EVIDENCE
    assert res.proposal is None
    assert res.governance_result is None
    gate_mock.validate_proposal.assert_not_called()


def test_no_anomaly_produces_no_proposal_and_no_governance_call():
    """Test 4: When BEA returns NO_ANOMALY_DETECTED, no proposal is constructed and GovernanceGate is not called."""
    history = TelemetryHistoryProvider()
    # Scenario with 0 latency spike -> normal behavior
    sim = AttackerSimulator(LatencySpikeAlphaConfig(max_latency_spike_ms=0.0, total_steps=5))

    history.record_step(sim.start())
    for _ in range(5):
        history.record_step(sim.step())

    bea = BehavioralEvidenceAgent(history)
    cpa = ChangeProvenanceAgent(history)
    gate_mock = MagicMock()

    mrc = MissionRecoveryCoordinator(bea, cpa, governance_gate=gate_mock)
    req = MissionRequest(mission_id="m_104", instance_id=sim.instance_id)

    res = mrc.coordinate_mission(req)

    assert res.status == MissionStatus.NO_ANOMALY
    assert res.proposal is None
    assert res.governance_result is None
    gate_mock.validate_proposal.assert_not_called()


def test_relevant_anomaly_produces_canary_probe_proposal_with_real_evidence_refs():
    """Test 5: Measured anomaly produces a CANARY_PROBE proposal with real evidence references and GovernanceGate submission."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(LatencySpikeAlphaConfig(max_latency_spike_ms=1000.0, total_steps=5))

    history.record_step(sim.start())
    for _ in range(5):
        history.record_step(sim.step())

    bea = BehavioralEvidenceAgent(history)
    cpa = ChangeProvenanceAgent(history)
    mrc = MissionRecoveryCoordinator(bea, cpa, governance_gate=GovernanceGate)

    req = MissionRequest(mission_id="m_105", instance_id=sim.instance_id)
    res = mrc.coordinate_mission(req)

    assert res.status == MissionStatus.GOVERNANCE_APPROVED
    assert res.proposal is not None
    assert res.proposal.mission_id == "m_105"
    assert res.proposal.proposing_agent == AgentName.MISSION_RECOVERY_COORDINATOR.value
    assert res.proposal.proposed_action == ActionType.CANARY_PROBE
    assert res.proposal.action_parameters == {"probe_fraction": 0.1}

    # Confirm proposal evidence_references cite real observation IDs from history provider
    latest_obs = history.get_latest_n(sim.instance_id, 5)
    real_ids = [obs.observation_id for obs in latest_obs]
    for ref in res.proposal.evidence_references:
        assert ref in real_ids

    # Confirm governance result returned separately
    assert res.governance_result is not None
    assert res.governance_result.allowed is True
    assert res.governance_result.executable is True


def test_governance_denial_or_approval_required_represented_accurately():
    """Test 6: GovernanceGate decision outcomes (approval required / denied) are represented accurately in MissionResult."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(LatencySpikeAlphaConfig(max_latency_spike_ms=1000.0, total_steps=5))

    history.record_step(sim.start())
    for _ in range(5):
        history.record_step(sim.step())

    bea = BehavioralEvidenceAgent(history)
    cpa = ChangeProvenanceAgent(history)

    # Return a typed GovernanceValidationResult indicating explicit human approval required
    mock_gate = MagicMock()
    mock_gate.validate_proposal.return_value = GovernanceValidationResult(
        proposal_id="prop_mrc_mock_1",
        allowed=True,
        executable=False,
        requires_approval=True,
        reason_code=ReasonCode.REQUIRES_APPROVAL,
        explanation="Action requires explicit human approval",
        evidence_status="STRUCTURALLY_PRESENT",
    )

    mrc = MissionRecoveryCoordinator(bea, cpa, governance_gate=mock_gate)
    res = mrc.coordinate_mission(MissionRequest(mission_id="m_106", instance_id=sim.instance_id))

    assert res.status == MissionStatus.REQUIRES_HUMAN_APPROVAL
    assert res.governance_result.requires_approval is True
    assert res.governance_result.executable is False


def test_unmatched_provenance_does_not_become_claim_of_safety():
    """Test 7: Unmatched/missing provenance produces explicit uncertainty limitations and does NOT claim safety."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(LatencySpikeAlphaConfig(total_steps=5))

    history.record_step(sim.start())
    history.record_step(sim.step())

    bea = BehavioralEvidenceAgent(history)
    cpa = ChangeProvenanceAgent(history)
    mrc = MissionRecoveryCoordinator(bea, cpa)

    res = mrc.coordinate_mission(MissionRequest(mission_id="m_107", instance_id=sim.instance_id))

    # Verify hypotheses explicitly state non-claims and limitations
    assert len(res.hypotheses) >= 1
    for hyp in res.hypotheses:
        assert hyp.limitations_and_uncertainties != ""
        assert "cannot be inferred" in hyp.limitations_and_uncertainties or "does NOT imply" in hyp.limitations_and_uncertainties or "verify recorded events only" in hyp.limitations_and_uncertainties


def test_mrc_never_executes_simulator_actions_or_remediation():
    """Test 8: Executing MRC coordination causes zero mutations on simulator state."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(LatencySpikeAlphaConfig(max_latency_spike_ms=1000.0, total_steps=5))

    history.record_step(sim.start())
    history.record_step(sim.step())

    step_before = sim.current_step
    routing_before = sim.current_routing_state.stale_fraction

    bea = BehavioralEvidenceAgent(history)
    cpa = ChangeProvenanceAgent(history)
    mrc = MissionRecoveryCoordinator(bea, cpa)

    res = mrc.coordinate_mission(MissionRequest(mission_id="m_108", instance_id=sim.instance_id))

    assert res.status is not None
    # Confirm zero state mutations on simulator instance!
    assert sim.current_step == step_before
    assert sim.current_routing_state.stale_fraction == routing_before


def test_hypotheses_cite_actual_evidence_and_separate_facts_from_interpretation():
    """Test 9: Hypotheses cite real evidence references and separate statement from interpretation and limitations."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(LatencySpikeAlphaConfig(max_latency_spike_ms=1000.0, total_steps=5))

    history.record_step(sim.start())
    for _ in range(5):
        history.record_step(sim.step())

    bea = BehavioralEvidenceAgent(history)
    cpa = ChangeProvenanceAgent(history)
    mrc = MissionRecoveryCoordinator(bea, cpa)

    res = mrc.coordinate_mission(MissionRequest(mission_id="m_109", instance_id=sim.instance_id))

    assert len(res.hypotheses) >= 1
    for hyp in res.hypotheses:
        assert hyp.hypothesis_id.startswith("hyp_")
        assert len(hyp.statement) > 0
        assert len(hyp.interpretation) > 0
        assert len(hyp.limitations_and_uncertainties) > 0
