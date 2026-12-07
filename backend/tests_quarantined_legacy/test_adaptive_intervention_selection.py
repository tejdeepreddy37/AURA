import pytest
from app.core.database import SessionLocal
from app.models.mission import (
    Mission,
    MissionStatus,
    OperationalStateEnum,
    HypothesisStatus,
    SpecialistAgentType,
    ActionType,
    TrajectoryEventType,
    InterventionLifecycle,
    GovernanceLevel,
    InterventionModel
)
from app.schemas.mission import MissionCreateRequest
from app.services.session_service import SessionService
from app.services.mission.mission_service import MissionService
from app.services.mission.coordinator_engine import MissionCoordinatorEngine
from app.services.mission.trajectory_service import TrajectoryService
from app.services.mission.operational_sandbox import OperationalSandbox
from app.services.mission.action_registry import ActionRegistry, ActionDefinition
from app.services.mission.evidence_store import EvidenceStoreService
from app.services.mission.hypothesis_store import HypothesisStore


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def test_autonomous_failed_intervention_adaptive_loop(db):
    """VERIFICATION GATE: Autonomous failed intervention adaptive loop.
    
    Requirements:
    1. Starts from a clean mission with SCENARIO_FAILED_INTERVENTION.
    2. Zero manual pre-execution of any intervention.
    3. Coordinator autonomously investigates and supports H3.
    4. Coordinator autonomously selects REPLAY_PIPELINE as intervention #1.
    5. Real sandbox determines outcome (pipeline bug persists).
    6. Independent verification evaluates recovery criteria and FAILS.
    7. Genuine REPLAN_TRIGGERED event generated.
    8. Coordinator adapts and selects a DIFFERENT intervention (SIMULATE_ROLLBACK).
    9. Real sandbox mutates to REMEDIATED.
    10. Independent verification PASSES.
    11. Mission resolves with verified trajectory integrity.
    """
    # 1. Clean session and mission creation
    sess = SessionService.create_session(db)
    req = MissionCreateRequest(
        session_id=sess.id,
        dataset_id="ds_adapt_loop",
        dataset_version_id="v1",
        title="Acceptance Gate: Autonomous Failed Intervention Adaptation",
        scenario_id="SCENARIO_FAILED_INTERVENTION",
        action_budget=10,
        investigation_budget=20
    )
    mission = MissionService.create_mission(db, req)
    assert mission.status == MissionStatus.ACTIVE

    # 2. Step 1: Investigation of H1 via VALIDATE_DATA -> Refuted
    step1 = MissionCoordinatorEngine.step(db, mission.id)
    assert step1.action_type == "INVESTIGATION"
    assert step1.selected_agent == SpecialistAgentType.DATA_RELIABILITY

    # 3. Step 2: Investigation of H3 via COMPARE_PIPELINE_VERSIONS -> Supported
    step2 = MissionCoordinatorEngine.step(db, mission.id)
    assert step2.action_type == "INVESTIGATION"
    assert step2.selected_agent == SpecialistAgentType.SYSTEMS_PIPELINE

    # 4. Step 3: First intervention autonomously selected by Coordinator
    # Must choose REPLAY_PIPELINE (least-invasive component action first)
    step3 = MissionCoordinatorEngine.step(db, mission.id)
    assert step3.action_type == "INTERVENTION"
    assert step3.tool_or_action_name == ActionType.REPLAY_PIPELINE.value
    assert step3.selected_agent == SpecialistAgentType.INTERVENTION_VERIFICATION

    # Verify sandbox health after first intervention: fault persists in v2
    sb_after_first = OperationalSandbox.get_state(db, mission.id)
    assert sb_after_first["system_health"] == "FAULT_INJECTED"

    # 5. Step 4: Independent verification evaluates recovery criteria and FAILS -> triggers REPLAN
    step4 = MissionCoordinatorEngine.step(db, mission.id)
    assert step4.action_type == "REPLAN"
    assert step4.tool_or_action_name == "TRIGGER_REPLAN"
    assert step4.result_summary.get("verification_result") == "FAILED"
    assert step4.result_summary.get("recommended_focus") == "ALTERNATIVE_INTERVENTION"

    # Verify trajectory contains REPLAN_TRIGGERED event
    trajectory = TrajectoryService.get_trajectory(db, mission.id)
    replan_events = [e for e in trajectory if e.event_type == TrajectoryEventType.REPLAN_TRIGGERED]
    assert len(replan_events) >= 1

    # 6. Step 5: Coordinator adapts given failure and selects a DIFFERENT intervention
    step5 = MissionCoordinatorEngine.step(db, mission.id)
    assert step5.action_type == "INTERVENTION"
    # CRITICAL: Must be DIFFERENT from the failed action (no infinite retry loop)
    assert step5.tool_or_action_name != ActionType.REPLAY_PIPELINE.value
    assert step5.tool_or_action_name == ActionType.SIMULATE_ROLLBACK.value

    # Verify second intervention mutated the sandbox to REMEDIATED
    sb_after_second = OperationalSandbox.get_state(db, mission.id)
    assert sb_after_second["system_health"] == "REMEDIATED"
    assert sb_after_second["transformation_version"] == "v1"

    # 7. Step 6: Independent verification evaluates recovery criteria and PASSES -> RESOLVED
    step6 = MissionCoordinatorEngine.step(db, mission.id)
    assert step6.action_type == "VERIFICATION"
    assert step6.result_summary.get("verification_result") == "PASSED"
    assert step6.mission_status == MissionStatus.RESOLVED
    assert step6.operational_state == OperationalStateEnum.HEALTHY

    # 8. Deterministic trajectory integrity check
    integrity = TrajectoryService.verify_trajectory_integrity(db, mission.id)
    assert integrity["is_valid"] is True
    assert integrity["total_events"] >= 10


def test_mandatory_negative_context_sensitive_selection_same_domain(db):
    """MANDATORY NEGATIVE TEST:
    Verify that the Coordinator does NOT always select the same intervention
    for every transformation hypothesis.
    
    Proves that selection is strictly context-sensitive and not a static:
    domain -> first registry action.
    """
    sess = SessionService.create_session(db)

    # --- CONTEXT A: Normal Diagnostic Context (Budget = 10) ---
    req_a = MissionCreateRequest(
        session_id=sess.id,
        dataset_id="ds_ctx_a",
        dataset_version_id="v1",
        title="Context A: Normal Budget",
        scenario_id="SCENARIO_FAILED_INTERVENTION",
        action_budget=10,
        investigation_budget=20
    )
    mission_a = MissionService.create_mission(db, req_a)
    # Step through investigations to support H3
    MissionCoordinatorEngine.step(db, mission_a.id)
    MissionCoordinatorEngine.step(db, mission_a.id)
    # Next step selects intervention
    step_a = MissionCoordinatorEngine.step(db, mission_a.id)
    assert step_a.action_type == "INTERVENTION"
    # In normal context, selects least-invasive first: REPLAY_PIPELINE
    assert step_a.tool_or_action_name == ActionType.REPLAY_PIPELINE.value

    # --- CONTEXT B: Budget-Constrained Context (Budget = 1) ---
    # With only 1 action remaining, speculative retry cannot be afforded;
    # Coordinator must prioritize decisive version rollback.
    req_b = MissionCreateRequest(
        session_id=sess.id,
        dataset_id="ds_ctx_b",
        dataset_version_id="v1",
        title="Context B: Action Budget Constrained",
        scenario_id="SCENARIO_FAILED_INTERVENTION",
        action_budget=1,  # Only 1 action allowed
        investigation_budget=20
    )
    mission_b = MissionService.create_mission(db, req_b)
    # Step through investigations to support H3
    MissionCoordinatorEngine.step(db, mission_b.id)
    MissionCoordinatorEngine.step(db, mission_b.id)
    # Next step selects intervention
    step_b = MissionCoordinatorEngine.step(db, mission_b.id)
    assert step_b.action_type == "INTERVENTION"
    # CRITICAL DIVERGENCE: Same domain ("transformation"), same hypothesis ("H3"),
    # but DIFFERENT intervention selected (SIMULATE_ROLLBACK instead of REPLAY_PIPELINE)!
    assert step_b.tool_or_action_name == ActionType.SIMULATE_ROLLBACK.value
    assert step_b.tool_or_action_name != step_a.tool_or_action_name

    # --- CONTEXT C: Explicit Breaking Defect Evidence ---
    # When evidence explicitly mandates rollback, Coordinator selects SIMULATE_ROLLBACK
    req_c = MissionCreateRequest(
        session_id=sess.id,
        dataset_id="ds_ctx_c",
        dataset_version_id="v1",
        title="Context C: Explicit Breaking Change Evidence",
        scenario_id="SCENARIO_FAILED_INTERVENTION",
        action_budget=10,
        investigation_budget=20
    )
    mission_c = MissionService.create_mission(db, req_c)
    # Record explicit breaking evidence linked to H3
    ev = EvidenceStoreService.record_investigation_evidence(
        db=db,
        dataset_id=mission_c.dataset_id,
        dataset_version_id=mission_c.dataset_version_id,
        operation="AUDIT_CODE_DIFF",
        source_agent="SYSTEMS_PIPELINE",
        source_tool="COMPARE_PIPELINE_VERSIONS",
        computation_method="DiffAnalysis",
        parameters={},
        result={"breaking_change": True, "requires_rollback": True, "diff": "Breaking normalization syntax"}
    )
    from app.services.mission.hypothesis_store import HypothesisStore
    HypothesisStore.update_hypothesis_status(
        db=db,
        mission_id=mission_c.id,
        hypothesis_id="H3",
        new_status=HypothesisStatus.SUPPORTED,
        supporting_evidence_id=ev.id
    )
    # Directly select intervention for mission_c
    h3_c = HypothesisStore.get_hypothesis(db, mission_c.id, "H3")
    res_c = MissionCoordinatorEngine._select_adaptive_intervention(db, mission_c, h3_c)
    assert res_c is not None
    action_def_c, rationale_c = res_c
    assert action_def_c.action_name == ActionType.SIMULATE_ROLLBACK.value


def test_extensibility_newly_registered_corrective_action_selected_by_metadata(db):
    """TEST EXTENSIBILITY:
    Proves that a completely new corrective action with no prior mention in Coordinator
    is automatically evaluated, prioritized, or selected based solely on its registered metadata.
    """
    new_action_name = "HOTFIX_TRANSFORMATION_PATCH"
    new_action = ActionDefinition(
        action_name=new_action_name,
        category="CORRECTIVE",
        target_component="transformation",
        domain="transformation",
        applicable_questions=[],
        risk="LOW",
        cost="LOW",
        reversibility=True,
        authorization_level=GovernanceLevel.LEVEL_2_SAFE_INTERVENTION,
        preconditions={},
        expected_observable_effects="Applies targeted in-place patch to transformation logic.",
        default_verification_criteria={"decision_quality": {"op": ">=", "value": 0.85}},
        state_mutation_level="STRUCTURAL",
        recovery_value="DEFINITIVE",
        information_value="HIGH"
    )
    try:
        ActionRegistry.register_action(new_action)

        # 1. Verify ActionRegistry discovers it neutrally
        corrective = ActionRegistry.find_corrective_actions("transformation", "transformation")
        names = [c.action_name for c in corrective]
        assert new_action_name in names

        # 2. Create an unconstrained mission with H3 supported
        sess = SessionService.create_session(db)
        req = MissionCreateRequest(
            session_id=sess.id,
            dataset_id="ds_extensibility",
            dataset_version_id="v1",
            title="Extensibility Test Mission",
            action_budget=10,
            investigation_budget=20,
            initial_hypotheses=[{
                "id": "H3",
                "domain": "transformation",
                "target_component": "transformation",
                "description": "Pipeline defect hypothesis",
                "unresolved_questions": []
            }]
        )
        mission = MissionService.create_mission(db, req)
        HypothesisStore.update_hypothesis_status(
            db=db,
            mission_id=mission.id,
            hypothesis_id="H3",
            new_status=HypothesisStatus.SUPPORTED
        )
        h3 = HypothesisStore.get_hypothesis(db, mission.id, "H3")

        # 3. Under normal exploration, Least Invasiveness Principle (LIP) prefers
        # transient/speculative actions (e.g. REPLAY_PIPELINE) over structural actions.
        selected_res = MissionCoordinatorEngine._select_adaptive_intervention(db, mission, h3)
        assert selected_res is not None
        selected_def, rationale = selected_res
        assert selected_def.state_mutation_level == "TRANSIENT"
        assert selected_def.recovery_value == "SPECULATIVE"
        assert selected_def.action_name == ActionType.REPLAY_PIPELINE.value

        # 4. Simulate that REPLAY_PIPELINE failed on a prior attempt
        failed_replay = InterventionModel(
            mission_id=mission.id,
            proposing_agent=SpecialistAgentType.INTERVENTION_VERIFICATION,
            objective="Replay pipeline",
            target="transformation",
            action_type=ActionType.REPLAY_PIPELINE.value,
            expected_effect="Replay pipeline execution to test transient fault",
            execution_status=InterventionLifecycle.FAILED,
            parameters_json={"target_component": "transformation"}
        )
        db.add(failed_replay)
        db.commit()

        # 5. Now Coordinator must escalate to decisive structural remediation:
        # Available structural actions:
        # - SIMULATE_ROLLBACK (target_component="various", specificity=10)
        # - HOTFIX_TRANSFORMATION_PATCH (target_component="transformation", specificity=50)
        # By metadata evaluation (higher component specificity for the supported hypothesis),
        # the Coordinator selects HOTFIX_TRANSFORMATION_PATCH without ANY conditional for this action name!
        selected_res_2 = MissionCoordinatorEngine._select_adaptive_intervention(db, mission, h3)
        assert selected_res_2 is not None
        selected_def_2, rationale_2 = selected_res_2
        assert selected_def_2.action_name == new_action_name
        assert selected_def_2.state_mutation_level == "STRUCTURAL"
        assert selected_def_2.recovery_value == "DEFINITIVE"

    finally:
        # Clean up test registration
        ActionRegistry.ACTION_DEFINITIONS.pop(new_action_name, None)
        ActionRegistry.REGISTERED_INTERVENTIONS.discard(new_action_name)
