"""
Unit Tests for AURA Change & Provenance Agent
"""
import pytest
from pydantic import ValidationError

from app.schemas.attacker import (
    ScenarioID,
    ScenarioLifecycle,
    ScenarioStepResult,
    LatencySpikeAlphaConfig,
    TrafficHijackStaleConfig,
)
from app.schemas.provenance import (
    ProvenanceRequest,
    ProvenanceStatus,
    ChangeClassification,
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
from app.services.audit_history_reader import (
    InMemoryAuditHistoryReader,
    AuditRecord,
)
from app.services.agents.change_provenance_agent import ChangeProvenanceAgent


def test_no_configuration_changes():
    """Test 1: No configuration changes across valid observations returns NO_CHANGES_DETECTED."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(LatencySpikeAlphaConfig(max_latency_spike_ms=1000.0, total_steps=5))

    history.record_step(sim.start())  # 0
    history.record_step(sim.step())   # 1
    history.record_step(sim.step())   # 2

    # LatencySpikeAlpha changes latency, but stale_fraction (0.8) and target_gateway_id (GATEWAY_ALPHA) stay constant
    reader = InMemoryAuditHistoryReader(available=True)
    agent = ChangeProvenanceAgent(history, reader)

    req = ProvenanceRequest(instance_id=sim.instance_id, window_size=5)
    pkg = agent.analyze_instance(req)

    assert pkg.status == ProvenanceStatus.NO_CHANGES_DETECTED
    assert len(pkg.findings) == 0


def test_stale_fraction_change_detected():
    """Test 2: stale_fraction change is detected with correct before/after values."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(TrafficHijackStaleConfig(target_stale_fraction=1.0, total_steps=2))

    history.record_step(sim.start())  # 0: stale_fraction = 0.8
    history.record_step(sim.step())   # 1: stale_fraction = 0.9
    history.record_step(sim.step())   # 2: stale_fraction = 1.0

    reader = InMemoryAuditHistoryReader(available=True)
    agent = ChangeProvenanceAgent(history, reader)

    pkg = agent.analyze_instance(ProvenanceRequest(instance_id=sim.instance_id, window_size=5))

    assert len(pkg.findings) >= 1
    stale_findings = [f for f in pkg.findings if f.change.metric_name == "stale_fraction"]
    assert len(stale_findings) == 2

    first_change = stale_findings[0].change
    assert first_change.step == 1
    assert first_change.before_value == "0.8"
    assert first_change.after_value == "0.9"


def test_target_gateway_id_change_detected():
    """Test 3: target_gateway_id change across observations is detected."""
    history = TelemetryHistoryProvider()
    sim1 = AttackerSimulator(LatencySpikeAlphaConfig(total_steps=1))
    history.record_step(sim1.start())
    res1 = sim1.step()

    # Manually construct an observation where target_gateway_id changes
    modified_res = ScenarioStepResult(
        scenario_id="ERROR_BURST_BETA",
        scenario_version="1.0.0",
        instance_id=sim1.instance_id,
        step=2,
        total_steps=2,
        lifecycle_state=ScenarioLifecycle.RUNNING,
        target_gateway_id="GATEWAY_BETA",  # Changed target
        success_rate=0.40,
        latency_ms=85.0,
        stale_fraction=0.8,
        healthy_fraction=0.2,
        initial_state_fingerprint=res1.initial_state_fingerprint,
    )
    history.record_step(modified_res)

    reader = InMemoryAuditHistoryReader(available=True)
    agent = ChangeProvenanceAgent(history, reader)

    pkg = agent.analyze_instance(ProvenanceRequest(instance_id=sim1.instance_id, window_size=5))

    target_findings = [f for f in pkg.findings if f.change.metric_name == "target_gateway_id"]
    assert len(target_findings) == 1
    assert target_findings[0].change.before_value == "GATEWAY_ALPHA"
    assert target_findings[0].change.after_value == "GATEWAY_BETA"


def test_attacker_event_matched_exact_instance_and_step():
    """Test 4: Attacker scenario audit event is matched using actual event type and exact instance/step."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(TrafficHijackStaleConfig(target_stale_fraction=1.0, total_steps=2))

    history.record_step(sim.start())
    res1 = sim.step()
    history.record_step(res1)

    reader = InMemoryAuditHistoryReader(available=True)
    # Add matching attacker scenario step audit event
    reader.add_record(
        AuditRecord(
            id="aud_atk_100",
            event_type="ATTACKER_SCENARIO_STEP",
            resource_type="ATTACKER_SCENARIO",
            resource_id="TRAFFIC_HIJACK_STALE",
            action_status="SUCCESS",
            details_json={
                "initiated_by": "ATTACKER_SIMULATOR",
                "instance_id": sim.instance_id,
                "scenario_id": "TRAFFIC_HIJACK_STALE",
                "step": 1,
            },
            timestamp="2026-09-30T22:27:00Z",
        )
    )

    agent = ChangeProvenanceAgent(history, reader)
    pkg = agent.analyze_instance(ProvenanceRequest(instance_id=sim.instance_id, window_size=5))

    assert pkg.status == ProvenanceStatus.PROVENANCE_VERIFIED
    finding = pkg.findings[0]
    assert finding.provenance.classification == ChangeClassification.ATTACKER_SIMULATION_PERTURBATION
    assert finding.provenance.traceable_audit_event_id == "aud_atk_100"
    assert finding.provenance.initiator_identity == "ATTACKER_SIMULATOR"


def test_attacker_event_from_another_instance_not_matched():
    """Test 5: Attacker event from a different instance ID is not matched."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(TrafficHijackStaleConfig(target_stale_fraction=1.0, total_steps=2))

    history.record_step(sim.start())
    res1 = sim.step()
    history.record_step(res1)

    reader = InMemoryAuditHistoryReader(available=True)
    # Add attacker event for DIFFERENT instance ID
    reader.add_record(
        AuditRecord(
            id="aud_atk_other",
            event_type="ATTACKER_SCENARIO_STEP",
            resource_type="ATTACKER_SCENARIO",
            resource_id="TRAFFIC_HIJACK_STALE",
            action_status="SUCCESS",
            details_json={
                "initiated_by": "ATTACKER_SIMULATOR",
                "instance_id": "sim_other_unrelated_instance",
                "step": 1,
            },
            timestamp="2026-09-30T22:27:00Z",
        )
    )

    agent = ChangeProvenanceAgent(history, reader)
    pkg = agent.analyze_instance(ProvenanceRequest(instance_id=sim.instance_id, window_size=5))

    finding = pkg.findings[0]
    # Rejects match from another instance; returns INSUFFICIENT_PROVENANCE_DATA
    assert finding.provenance.classification == ChangeClassification.INSUFFICIENT_PROVENANCE_DATA
    assert finding.provenance.traceable_audit_event_id is None


def test_governance_event_sharing_gateway_name_only_not_treated_as_proof():
    """Test 6: Governance event sharing gateway target name without explicit instance link is NOT proof of authorization."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(TrafficHijackStaleConfig(target_stale_fraction=1.0, total_steps=2))

    history.record_step(sim.start())
    res1 = sim.step()
    history.record_step(res1)

    reader = InMemoryAuditHistoryReader(available=True)
    # Governance decision matching target_resource "gateway:GATEWAY_ALPHA" but NO instance_id link
    reader.add_record(
        AuditRecord(
            id="aud_gov_loose",
            event_type="GOVERNANCE_DECISION",
            resource_type="AGENT_PROPOSAL",
            resource_id="prop_loose_01",
            action_status="SUCCESS",
            details_json={
                "proposing_agent": "Response Planner",
                "proposed_action": "CANARY_PROBE",
                "target_resource": "gateway:GATEWAY_ALPHA",
                "allowed": True,
                "executable": True,
                # Crucially: instance_id is missing!
            },
            timestamp="2026-09-30T22:27:00Z",
        )
    )

    agent = ChangeProvenanceAgent(history, reader)
    pkg = agent.analyze_instance(ProvenanceRequest(instance_id=sim.instance_id, window_size=5))

    finding = pkg.findings[0]
    # Gateway name alone is NOT proof -> returns INSUFFICIENT_PROVENANCE_DATA
    assert finding.provenance.classification == ChangeClassification.INSUFFICIENT_PROVENANCE_DATA
    assert finding.provenance.traceable_audit_event_id is None


def test_unmatched_change_with_uncertain_completeness_returns_insufficient_provenance():
    """Test 7: Unmatched change returns INSUFFICIENT_PROVENANCE_DATA, NEVER UNAUTHORIZED_CHANGE."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(TrafficHijackStaleConfig(target_stale_fraction=1.0, total_steps=2))

    history.record_step(sim.start())
    history.record_step(sim.step())

    reader = InMemoryAuditHistoryReader(available=True)  # Empty audit history
    agent = ChangeProvenanceAgent(history, reader)

    pkg = agent.analyze_instance(ProvenanceRequest(instance_id=sim.instance_id, window_size=5))

    finding = pkg.findings[0]
    # Strictly enforces safety rule: INSUFFICIENT_PROVENANCE_DATA, NOT UNAUTHORIZED_CHANGE
    assert finding.provenance.classification == ChangeClassification.INSUFFICIENT_PROVENANCE_DATA
    assert finding.provenance.classification != ChangeClassification.UNAUTHORIZED_CHANGE


def test_audit_provider_unavailable_returns_insufficient_evidence():
    """Test 8: Audit reader unavailable returns INSUFFICIENT_EVIDENCE package status for detected changes."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(TrafficHijackStaleConfig(target_stale_fraction=1.0, total_steps=2))

    history.record_step(sim.start())
    history.record_step(sim.step())

    reader = InMemoryAuditHistoryReader(available=False)  # Audit source unavailable
    agent = ChangeProvenanceAgent(history, reader)

    pkg = agent.analyze_instance(ProvenanceRequest(instance_id=sim.instance_id, window_size=5))

    assert pkg.status == ProvenanceStatus.INSUFFICIENT_EVIDENCE
    assert pkg.findings[0].provenance.classification == ChangeClassification.INSUFFICIENT_PROVENANCE_DATA


def test_baseline_fingerprint_constant_does_not_create_finding():
    """Test 9: Baseline initial_state_fingerprint remaining constant does NOT generate a change finding."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(LatencySpikeAlphaConfig(total_steps=3))

    history.record_step(sim.start())
    history.record_step(sim.step())
    history.record_step(sim.step())

    agent = ChangeProvenanceAgent(history, InMemoryAuditHistoryReader())
    pkg = agent.analyze_instance(ProvenanceRequest(instance_id=sim.instance_id, window_size=5))

    # All observations share the same initial_state_fingerprint, zero change findings generated
    fingerprint_findings = [f for f in pkg.findings if f.change.metric_name == "initial_state_fingerprint"]
    assert len(fingerprint_findings) == 0


def test_duplicate_out_of_order_inconsistent_instance_handled_safely():
    """Test 10: Duplicates, out-of-order steps, and inconsistent instance observations are safely handled."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(TrafficHijackStaleConfig(target_stale_fraction=1.0, total_steps=2))

    res_start = sim.start()  # 0
    res1 = sim.step()        # 1

    history.record_step(res1)       # Out-of-order 1 first
    history.record_step(res_start)   # Step 0 second
    history.record_step(res1)       # Duplicate step 1

    agent = ChangeProvenanceAgent(history, InMemoryAuditHistoryReader())
    pkg = agent.analyze_instance(ProvenanceRequest(instance_id=sim.instance_id, window_size=5))

    # Agent sorts observations by step (0, 1) and removes duplicate step 1 safely
    assert pkg.evaluated_observation_count == 2
    assert len(pkg.findings) == 1
    assert pkg.findings[0].change.step == 1


def test_read_only_boundary():
    """Test 11: Agent execution is purely read-only and causes zero state mutations or DB writes."""
    history = TelemetryHistoryProvider()
    sim = AttackerSimulator(TrafficHijackStaleConfig(total_steps=2))

    history.record_step(sim.start())
    history.record_step(sim.step())

    reader = InMemoryAuditHistoryReader(available=True)
    agent = ChangeProvenanceAgent(history, reader)

    pkg1 = agent.analyze_instance(ProvenanceRequest(instance_id=sim.instance_id))
    pkg2 = agent.analyze_instance(ProvenanceRequest(instance_id=sim.instance_id))

    assert pkg1.status == pkg2.status
    assert pkg1.findings == pkg2.findings
    assert sim.current_step == 1
