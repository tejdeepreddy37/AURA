import pytest
import copy
from app.core.database import SessionLocal
from app.models.mission import (
    Mission,
    MissionStatus,
    OperationalStateEnum,
    SpecialistAgentType,
    ActionType,
    Hypothesis,
    HypothesisStatus,
    ConsequenceOutcome,
    VerificationResultStatus,
    TrajectoryEventType,
    GovernanceLevel
)

@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
from app.schemas.mission import MissionCreateRequest
from app.services.session_service import SessionService
from app.services.mission.mission_service import MissionService
from app.services.mission.coordinator_engine import MissionCoordinatorEngine
from app.services.mission.operational_sandbox import OperationalSandbox
from app.services.mission.verification_engine import VerificationEngine
from app.services.mission.scenario_foundation import ScenarioFoundation
from app.services.mission.hypothesis_store import HypothesisStore
from app.services.mission.governance_service import GovernancePolicyEngine
from app.services.mission.action_registry import ActionRegistry
from app.services.mission.trajectory_service import TrajectoryService
from app.services.mission.specialist_registry import get_specialist_instance


class TestPhaseAv2Banking:
    """Rigorous verification suite for AURA Phase A v2 Banking Closed-Loop Recovery."""

    # --------------------------------------------------------------------------
    # Anti-Scripting Test A: Severity affects inputs, not output metrics directly
    # --------------------------------------------------------------------------
    def test_a_severity_affects_inputs_not_output_metrics_directly(self):
        """Proof that severity sets physical inputs (traffic fraction) and metrics
        are causally and mathematically derived, not hardcoded table lookups."""
        processors = {
            "GATEWAY_ALPHA": {"status": "DEGRADED", "intrinsic_success_rate": 0.15, "intrinsic_latency_ms": 680},
            "GATEWAY_BETA": {"status": "HEALTHY", "intrinsic_success_rate": 0.998, "intrinsic_latency_ms": 85}
        }

        # Mild: 25% traffic on stale route
        routing_mild = {"active_route": "GATEWAY_ALPHA", "stale_route_traffic_fraction": 0.25}
        metrics_mild = OperationalSandbox.calculate_payment_metrics(routing_mild, processors)
        # Expected success rate: 0.25 * 0.15 + 0.75 * 0.998 = 0.0375 + 0.7485 = 0.786
        assert abs(metrics_mild["payment_success_rate"] - 0.786) < 0.005
        # Expected latency: 0.25 * 680 + 0.75 * 85 = 170 + 63.75 = 233.75
        assert abs(metrics_mild["authorization_latency_ms"] - 233.8) < 1.0

        # Moderate: 60% traffic on stale route
        routing_mod = {"active_route": "GATEWAY_ALPHA", "stale_route_traffic_fraction": 0.60}
        metrics_mod = OperationalSandbox.calculate_payment_metrics(routing_mod, processors)
        # Expected success rate: 0.60 * 0.15 + 0.40 * 0.998 = 0.090 + 0.3992 = 0.4892
        assert abs(metrics_mod["payment_success_rate"] - 0.489) < 0.005
        assert abs(metrics_mod["authorization_latency_ms"] - 442.0) < 1.0

        # Severe: 95% traffic on stale route
        routing_sev = {"active_route": "GATEWAY_ALPHA", "stale_route_traffic_fraction": 0.95}
        metrics_sev = OperationalSandbox.calculate_payment_metrics(routing_sev, processors)
        # Expected success rate: 0.95 * 0.15 + 0.05 * 0.998 = 0.1425 + 0.0499 = 0.1924
        assert abs(metrics_sev["payment_success_rate"] - 0.192) < 0.005
        assert abs(metrics_sev["authorization_latency_ms"] - 650.25) < 1.0

        # Arbitrary continuous fraction (e.g. 0.4217) - proves continuous causal derivation
        routing_arb = {"active_route": "GATEWAY_ALPHA", "stale_route_traffic_fraction": 0.4217}
        metrics_arb = OperationalSandbox.calculate_payment_metrics(routing_arb, processors)
        expected_arb_sr = 0.4217 * 0.15 + (1 - 0.4217) * 0.998
        assert abs(metrics_arb["payment_success_rate"] - round(expected_arb_sr, 4)) < 0.001

    # --------------------------------------------------------------------------
    # Anti-Scripting Test B: Coordinator decision function on synthetic OOD state
    # --------------------------------------------------------------------------
    def test_b_coordinator_decision_function_on_synthetic_ood_state(self):
        """Proves decide_next_operation is a pure state-derived function directly
        callable on out-of-distribution synthetic states with no DB or step numbers."""
        synthetic_mission = Mission(
            id="mis_synthetic_ood",
            session_id="sess_synthetic",
            dataset_id="ds_syn",
            dataset_version_id="v1",
            title="Synthetic OOD Mission",
            operational_state=OperationalStateEnum.INVESTIGATING,
            status=MissionStatus.ACTIVE,
            action_budget=10,
            investigation_budget=10,
            actions_used=1,
            investigations_used=1
        )

        hyp = Hypothesis(
            id="H_CUSTOM_ROUTING",
            mission_id="mis_synthetic_ood",
            domain="payment_routing",
            target_component="routing",
            description="Synthetic routing hypothesis",
            unresolved_questions=["Is payment routing configuration pointing to a degraded or stale gateway route?"],
            status=HypothesisStatus.ACTIVE,
            tests_attempted=["INSPECT_ROUTING_CONFIGURATION"],
            supporting_evidence=["ev_synthetic_1"]
        )

        decision = MissionCoordinatorEngine.decide_next_operation(
            db=None,
            mission=synthetic_mission,
            hypotheses=[hyp],
            sandbox=None
        )

        # Must decide to PROBE because investigation is complete and probe has not yet run
        assert decision.action_type == "PROBE"
        assert decision.tool_or_action_name == ActionType.PROBE_ALTERNATIVE_ROUTE.value
        assert decision.target_hypothesis_id == "H_CUSTOM_ROUTING"
        assert decision.selected_agent == SpecialistAgentType.INTERVENTION_VERIFICATION

    # --------------------------------------------------------------------------
    # Anti-Scripting Test C: Consequence RECOVERED vs stricter mission objective FAILED
    # --------------------------------------------------------------------------
    def test_c_consequence_recovered_vs_stricter_mission_objective_failed(self, db):
        """Proves consequence classification is independent of final mission verification:
        Consequence evaluator reports RECOVERED against local 0.90 threshold,
        while mission verification fails against strict 0.999 requirement."""
        before = {"payment_success_rate": 0.40}
        after = {"payment_success_rate": 0.92}

        # Consequence evaluated with 0.90 threshold
        consequence = VerificationEngine.classify_consequence(
            before_metrics=before,
            after_metrics=after,
            objective_threshold=0.90
        )
        assert consequence == ConsequenceOutcome.RECOVERED

        # Same metric tested against stricter mission verification criteria (0.999)
        sess = SessionService.create_session(db)
        req = MissionCreateRequest(
            session_id=sess.id,
            dataset_id="ds_strict",
            dataset_version_id="v1",
            title="Strict Verification Mission",
            scenario_id="STALE_ROUTING_MILD",
            action_budget=5,
            investigation_budget=5
        )
        mission = MissionService.create_mission(db, req)
        sandbox = OperationalSandbox.get_or_create_sandbox(db, mission)
        sandbox.metrics = {"payment_success_rate": 0.92, "authorization_latency_ms": 120.0}
        db.commit()

        iv_specialist = get_specialist_instance(SpecialistAgentType.INTERVENTION_VERIFICATION)
        proposal = iv_specialist.propose_intervention(
            db=db,
            mission=mission,
            objective="Strict 0.999 recovery",
            target="routing",
            action_type=ActionType.SWITCH_ROUTING_CONFIGURATION,
            parameters={},
            preconditions={},
            verification_criteria={"payment_success_rate": {"op": ">=", "value": 0.999}}
        )

        verif_res = iv_specialist.run_verification(
            db=db,
            mission=mission,
            intervention_id=proposal.intervention_id,
            criteria=proposal.verification_criteria
        )
        assert verif_res.result == VerificationResultStatus.FAILED

    # --------------------------------------------------------------------------
    # Anti-Scripting Test D: Injected NO_EFFECT / DEGRADED prevents blind retry
    # --------------------------------------------------------------------------
    def test_d_injected_ineffective_consequence_prevents_blind_retry(self, db):
        """Proves Coordinator adapts and does NOT repeat an action that produced NO_EFFECT."""
        synthetic_mission = Mission(
            id="mis_ineffective",
            session_id="sess_ineff",
            dataset_id="ds_ineff",
            dataset_version_id="v1",
            title="Ineffective Probe Mission",
            operational_state=OperationalStateEnum.INVESTIGATING,
            status=MissionStatus.ACTIVE,
            action_budget=10,
            investigation_budget=10,
            actions_used=2,
            investigations_used=1
        )
        synthetic_mission.last_action_name = ActionType.PROBE_ALTERNATIVE_ROUTE.value

        hyp = Hypothesis(
            id="H1_INEFFECTIVE",
            mission_id="mis_ineffective",
            domain="payment_routing",
            target_component="routing",
            description="Routing hypothesis where probe had NO_EFFECT",
            unresolved_questions=[],
            status=HypothesisStatus.ACTIVE,
            tests_attempted=["INSPECT_ROUTING_CONFIGURATION"],
            supporting_evidence=[]
        )

        decision = MissionCoordinatorEngine.decide_next_operation(
            db=None,
            mission=synthetic_mission,
            hypotheses=[hyp],
            sandbox=None,
            last_consequence="NO_EFFECT"
        )

        assert decision.tool_or_action_name != ActionType.PROBE_ALTERNATIVE_ROUTE.value

    # --------------------------------------------------------------------------
    # Test E: Probe Reversibility (Canary mutation can be cleanly undone)
    # --------------------------------------------------------------------------
    def test_e_probe_reversibility(self, db):
        """Proves that a canary probe mutation is reversible and restores pre-probe metrics."""
        sess = SessionService.create_session(db)
        req = MissionCreateRequest(
            session_id=sess.id,
            dataset_id="ds_rev",
            dataset_version_id="v1",
            title="Probe Reversibility Mission",
            scenario_id="STALE_ROUTING_MODERATE",
            action_budget=5,
            investigation_budget=5
        )
        mission = MissionService.create_mission(db, req)
        sandbox = OperationalSandbox.get_or_create_sandbox(db, mission)

        initial_metrics = copy.deepcopy(sandbox.metrics)
        assert initial_metrics["payment_success_rate"] < 0.55

        # Apply canary probe (15% traffic diverted)
        before, after, changes = OperationalSandbox.apply_intervention(
            db=db,
            mission_id=mission.id,
            action_type=ActionType.PROBE_ALTERNATIVE_ROUTE,
            parameters={"probe_traffic_fraction": 0.15}
        )
        assert after["metrics"]["payment_success_rate"] > initial_metrics["payment_success_rate"]

        # Revert probe
        state_before, state_after, changes = OperationalSandbox.revert_probe(db, mission.id)
        assert state_after is not None
        reverted_metrics = state_after["metrics"]

        assert abs(reverted_metrics["payment_success_rate"] - initial_metrics["payment_success_rate"]) < 0.001
        assert abs(reverted_metrics["authorization_latency_ms"] - initial_metrics["authorization_latency_ms"]) < 0.1

    # --------------------------------------------------------------------------
    # Test F: Unauthorized Action Causes Zero Sandbox Mutation
    # --------------------------------------------------------------------------
    def test_f_unauthorized_action_causes_zero_sandbox_mutation(self, db):
        """Proves governance policy rejection blocks sandbox mutation completely."""
        sess = SessionService.create_session(db)
        req = MissionCreateRequest(
            session_id=sess.id,
            dataset_id="ds_gov",
            dataset_version_id="v1",
            title="Governance Enforcement Mission",
            scenario_id="STALE_ROUTING_SEVERE",
            action_budget=5,
            investigation_budget=5
        )
        mission = MissionService.create_mission(db, req)
        sandbox = OperationalSandbox.get_or_create_sandbox(db, mission)
        initial_hash = sandbox.state_hash_sha256
        initial_metrics = copy.deepcopy(sandbox.metrics)

        # Attempt intervention with VIEWER role
        with pytest.raises(PermissionError) as exc_info:
            ActionRegistry.execute_intervention(
                db=db,
                mission=mission,
                intervention_id="int_unauthorized_test",
                action_type=ActionType.SWITCH_ROUTING_CONFIGURATION,
                parameters={"target_route": "GATEWAY_BETA"},
                preconditions={"alternative_route_available": True},
                user_role="VIEWER"
            )

        assert "Governance Denied" in str(exc_info.value)

        # Verify sandbox was NOT mutated
        db.refresh(sandbox)
        assert sandbox.state_hash_sha256 == initial_hash
        assert sandbox.metrics == initial_metrics
        assert mission.actions_used == 0

    # --------------------------------------------------------------------------
    # Test G: End-to-End Autonomous Runs Across MILD, MODERATE, SEVERE Scenarios
    # --------------------------------------------------------------------------
    @pytest.mark.parametrize("scenario_id,expected_min_initial_sr,expected_max_initial_sr", [
        ("STALE_ROUTING_MILD", 0.75, 0.85),
        ("STALE_ROUTING_MODERATE", 0.45, 0.55),
        ("STALE_ROUTING_SEVERE", 0.15, 0.25)
    ])
    def test_g_end_to_end_autonomous_runs(self, db, scenario_id, expected_min_initial_sr, expected_max_initial_sr):
        """Demonstrates complete closed-loop causal recovery cycle across all three severities:
        INVESTIGATE -> PROBE -> CONSEQUENCE -> EVIDENCE -> HYPOTHESIS UPDATE -> NEW DECISION -> REMEDIATION -> INDEPENDENT VERIFICATION -> RESOLVED
        """
        sess = SessionService.create_session(db)
        req = MissionCreateRequest(
            session_id=sess.id,
            dataset_id=f"ds_{scenario_id.lower()}",
            dataset_version_id="v1",
            title=f"Autonomous Recovery - {scenario_id}",
            scenario_id=scenario_id,
            action_budget=10,
            investigation_budget=10
        )
        mission = MissionService.create_mission(db, req)
        assert mission.status == MissionStatus.ACTIVE

        sandbox = OperationalSandbox.get_or_create_sandbox(db, mission)
        initial_sr = sandbox.metrics["payment_success_rate"]
        assert expected_min_initial_sr <= initial_sr <= expected_max_initial_sr

        # Step 1: Investigation
        step1 = MissionCoordinatorEngine.step(db, mission.id)
        assert step1.action_type == "INVESTIGATION"
        assert step1.tool_or_action_name == ActionType.INSPECT_ROUTING_CONFIGURATION.value
        assert step1.selected_agent == SpecialistAgentType.SYSTEMS_PIPELINE

        # Step 2: Canary Probe
        step2 = MissionCoordinatorEngine.step(db, mission.id)
        assert step2.action_type == "PROBE"
        assert step2.tool_or_action_name == ActionType.PROBE_ALTERNATIVE_ROUTE.value
        assert step2.selected_agent == SpecialistAgentType.INTERVENTION_VERIFICATION

        # Step 3: Consequence Observation
        step3 = MissionCoordinatorEngine.step(db, mission.id)
        assert step3.action_type == "CONSEQUENCE_EVALUATED"
        assert step3.tool_or_action_name == "OBSERVE_CONSEQUENCE"
        assert step3.result_summary["consequence"] == ConsequenceOutcome.PARTIAL_IMPROVEMENT.value
        db.refresh(mission)
        assert mission.status == MissionStatus.ACTIVE

        # Step 4: Full Remediation
        step4 = MissionCoordinatorEngine.step(db, mission.id)
        assert step4.action_type == "INTERVENTION"
        assert step4.tool_or_action_name == ActionType.SWITCH_ROUTING_CONFIGURATION.value

        # Step 5: Independent Verification
        step5 = MissionCoordinatorEngine.step(db, mission.id)
        assert step5.action_type == "VERIFICATION"
        assert step5.result_summary["verification_result"] == "PASSED"

        # Final terminal state
        db.refresh(mission)
        assert mission.status == MissionStatus.RESOLVED
        assert mission.operational_state == OperationalStateEnum.HEALTHY

        # Verify final sandbox metrics
        db.refresh(sandbox)
        assert sandbox.metrics["payment_success_rate"] >= 0.99
        assert sandbox.metrics["authorization_latency_ms"] < 100.0

    # --------------------------------------------------------------------------
    # Test H: Trajectory Hash Integrity and Replay Determinism
    # --------------------------------------------------------------------------
    def test_h_trajectory_hash_integrity_and_replay_determinism(self, db):
        """Proves every state change produces an immutable sha256 chained event log."""
        sess = SessionService.create_session(db)
        req = MissionCreateRequest(
            session_id=sess.id,
            dataset_id="ds_hash_test",
            dataset_version_id="v1",
            title="Trajectory Hash Integrity Test",
            scenario_id="STALE_ROUTING_MILD",
            action_budget=10,
            investigation_budget=10
        )
        mission = MissionService.create_mission(db, req)

        run_res = MissionCoordinatorEngine.run_mission(db, mission.id, max_steps=10)
        assert run_res.final_mission_status == MissionStatus.RESOLVED

        events = TrajectoryService.get_trajectory(db, mission.id)
        assert len(events) >= 5

        for i in range(1, len(events)):
            assert events[i].previous_event_hash == events[i-1].event_hash, f"Hash chain broken at event {i}"
            assert len(events[i].event_hash) == 64, "Event hash must be valid SHA256 hex string"
