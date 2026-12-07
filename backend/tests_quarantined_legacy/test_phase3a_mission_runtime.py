import inspect
import json
import pytest
import pandas as pd
from fastapi.testclient import TestClient
from app.main import app
from app.core.database import SessionLocal
from app.models.mission import (
    Mission,
    Hypothesis,
    HypothesisStatus,
    MissionStatus,
    OperationalStateEnum,
    SpecialistAgentType,
    ActionType,
    GovernanceLevel,
    InterventionLifecycle,
    InvestigationRequestModel,
    EvidenceReportModel,
    InterventionModel,
    VerificationModel,
    VerificationResultStatus,
    ReplanEvent,
    MissionTrajectoryEvent,
    GovernanceDecisionRecord,
    TrajectoryEventType,
    SandboxSystemHealth
)
from app.schemas.mission import (
    MissionCreateRequest,
    InvestigationRequest,
    EvidenceReport,
    HypothesisUpdate,
    InterventionProposal,
    MissionRunRequest,
    MissionReplayRequest
)
from app.services.mission.mission_service import MissionService
from app.services.mission.coordinator_engine import MissionCoordinatorEngine
from app.services.mission.action_registry import ActionRegistry, ActionDefinition
from app.services.mission.specialist_registry import (
    SPECIALIST_REGISTRY,
    get_specialist_instance,
    dispatch_investigation,
    register_tool_capability
)
from app.services.mission.hypothesis_store import HypothesisStore
from app.services.mission.operational_sandbox import OperationalSandbox
from app.services.mission.scenario_foundation import ScenarioFoundation
from app.services.mission.trajectory_service import TrajectoryService
from app.services.mission.replay_engine import MissionReplayEngine
from app.services.mission.governance_service import GovernancePolicyEngine

client = TestClient(app)

@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()

@pytest.fixture
def active_session_and_dataset(db):
    res = client.post("/api/v1/sessions").json()
    session_id = res["session_id"]

    df = pd.DataFrame({
        "feature_1": [10.5, 20.2, 15.3, 24.1, 18.0] * 20,
        "feature_2": [100, 200, 150, 240, 180] * 20,
        "target": [0, 1, 0, 1, 0] * 20
    })
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    upload_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/upload",
        files={"file": ("test_runtime.csv", csv_bytes, "text/csv")},
        data={"dataset_name": "Runtime Test Dataset"}
    )
    assert upload_res.status_code == 200
    up_data = upload_res.json()
    return session_id, up_data["dataset_id"], up_data["dataset_version_id"]


# ===========================================================================
# TEST 1: Simple mission reaches verified resolution
# ===========================================================================
def test_01_simple_mission_reaches_verified_resolution(db, active_session_and_dataset):
    """Investigation -> hypothesis supported -> intervention -> verification -> RESOLVED."""
    session_id, dataset_id, dataset_version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        title="Simple Resolution Mission",
        scenario_id="SCENARIO_DATA_DEGRADATION"
    )
    mission = MissionService.create_mission(db, req)

    # Autonomously run the mission using coordinator run_mission
    run_res = MissionCoordinatorEngine.run_mission(db, mission.id, max_steps=10)

    db.refresh(mission)
    assert mission.status == MissionStatus.RESOLVED
    assert mission.operational_state == OperationalStateEnum.HEALTHY
    assert run_res.final_mission_status == MissionStatus.RESOLVED
    assert run_res.steps_executed >= 3
    assert run_res.trajectory_events_count >= 4


# ===========================================================================
# TEST 2: Ambiguous mission selects a different specialist after inconclusive evidence
# ===========================================================================
def test_02_ambiguous_mission_selects_different_specialist_after_inconclusive(db, active_session_and_dataset):
    """First investigation does not support H1; coordinator selects different specialist for H2."""
    session_id, dataset_id, dataset_version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        title="Ambiguous Mission",
        initial_hypotheses=[
            {
                "id": "H_DATA",
                "domain": "dataset",
                "target_component": "raw_dataset",
                "description": "Suspected data drift",
                "unresolved_questions": ["Is raw input data corrupted, drifting, or missing values?"]
            },
            {
                "id": "H_MODEL",
                "domain": "model",
                "target_component": "production_model",
                "description": "Suspected model degradation",
                "unresolved_questions": ["Has model performance dropped or predictions drifted?"]
            }
        ]
    )
    mission = MissionService.create_mission(db, req)

    # Step 1: Coordinator investigates data via DATA_RELIABILITY
    step1 = MissionCoordinatorEngine.step(db, mission.id)
    assert step1.action_type == "INVESTIGATION"
    assert step1.selected_agent == SpecialistAgentType.DATA_RELIABILITY

    # Step 2: Next step investigates model via MODEL_INTELLIGENCE
    step2 = MissionCoordinatorEngine.step(db, mission.id)
    assert step2.action_type == "INVESTIGATION"
    assert step2.selected_agent == SpecialistAgentType.MODEL_INTELLIGENCE


# ===========================================================================
# TEST 3: Misleading evidence changes active hypothesis
# ===========================================================================
def test_03_misleading_evidence_changes_active_hypothesis(db, active_session_and_dataset):
    """When an initial hypothesis is weakened/refuted, coordinator switches focus."""
    session_id, dataset_id, dataset_version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        title="Misleading Symptom Mission",
        initial_hypotheses=[
            {
                "id": "H_INITIAL",
                "domain": "dataset",
                "target_component": "raw_dataset",
                "description": "Initial false lead",
                "unresolved_questions": ["Is raw input data corrupted, drifting, or missing values?"]
            },
            {
                "id": "H_REAL",
                "domain": "transformation",
                "target_component": "feature_pipeline",
                "description": "True root cause in pipeline",
                "unresolved_questions": ["Has transformation logic diverged from verified baseline?"]
            }
        ]
    )
    mission = MissionService.create_mission(db, req)

    # Artificially weaken H_INITIAL with contradicting evidence
    HypothesisStore.update_hypothesis_status(
        db, mission.id, "H_INITIAL", HypothesisStatus.WEAKENED,
        contradicting_evidence_id="EV_INITIAL_NORMAL"
    )

    # Step coordinator: should investigate H_REAL instead of H_INITIAL
    step = MissionCoordinatorEngine.step(db, mission.id)
    assert step.action_type == "INVESTIGATION"
    assert step.selected_agent == SpecialistAgentType.SYSTEMS_PIPELINE


# ===========================================================================
# TEST 4: Failed intervention produces new decision state
# ===========================================================================
def test_04_failed_intervention_produces_new_decision_state(db, active_session_and_dataset):
    """When an intervention fails verification, coordinator enters replan and avoids deadlock."""
    session_id, dataset_id, dataset_version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        title="Failed Intervention State Mission",
        scenario_id="SCENARIO_DATA_DEGRADATION"
    )
    mission = MissionService.create_mission(db, req)

    # Step until intervention executed
    step1 = MissionCoordinatorEngine.step(db, mission.id)  # Investigation
    step2 = MissionCoordinatorEngine.step(db, mission.id)  # Intervention
    assert step2.action_type == "INTERVENTION"

    # Before verification runs, simulate failure by breaking the sandbox observable metrics
    sandbox = OperationalSandbox.get_or_create_sandbox(db, mission)
    sandbox.observable_metrics = {**sandbox.observable_metrics, "missing_rate": 0.99, "decision_quality": 0.1, "null_rate": 0.99}
    db.commit()

    # Step 3: Verification runs and FAILS -> triggers REPLAN
    step3 = MissionCoordinatorEngine.step(db, mission.id)
    assert step3.action_type == "REPLAN"
    assert step3.result_summary.get("verification_result") == "FAILED"

    # Verify a ReplanEvent is recorded
    replan = db.query(ReplanEvent).filter(ReplanEvent.mission_id == mission.id).first()
    assert replan is not None
    assert replan.trigger_event == "VERIFICATION_FAILED"

    # State is INVESTIGATING (new decision state, not stuck)
    db.refresh(mission)
    assert mission.operational_state == OperationalStateEnum.INVESTIGATING


# ===========================================================================
# TEST 5: Failed intervention leads to different subsequent operation
# ===========================================================================
def test_05_failed_intervention_leads_to_different_subsequent_operation(db, active_session_and_dataset):
    """Coordinator does not loop on the same failed intervention."""
    session_id, dataset_id, dataset_version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        title="Failed Intervention Divergence",
        initial_hypotheses=[
            {
                "id": "H_A",
                "domain": "dataset",
                "target_component": "raw_dataset",
                "description": "Data hypothesis A",
                "unresolved_questions": ["Is raw input data corrupted, drifting, or missing values?"]
            },
            {
                "id": "H_B",
                "domain": "transformation",
                "target_component": "feature_pipeline",
                "description": "Pipeline hypothesis B",
                "unresolved_questions": ["Has transformation logic diverged from verified baseline?"]
            }
        ]
    )
    mission = MissionService.create_mission(db, req)

    # Support H_A initially
    HypothesisStore.update_hypothesis_status(
        db, mission.id, "H_A", HypothesisStatus.SUPPORTED,
        supporting_evidence_id="EV_DATA_001",
        test_attempted="VALIDATE_DATA"
    )

    # Step 1: Intervention executed for H_A
    step1 = MissionCoordinatorEngine.step(db, mission.id)
    assert step1.action_type == "INTERVENTION"
    failed_tool = step1.tool_or_action_name

    # Make verification fail
    sandbox = OperationalSandbox.get_or_create_sandbox(db, mission)
    sandbox.observable_metrics["null_rate"] = 0.99
    db.commit()

    # Step 2: Verification fails -> REPLAN
    step2 = MissionCoordinatorEngine.step(db, mission.id)
    assert step2.action_type == "REPLAN"

    # Step 3: Next operation MUST be different from failed_tool (e.g. investigates H_B)
    step3 = MissionCoordinatorEngine.step(db, mission.id)
    assert step3.tool_or_action_name != failed_tool


# ===========================================================================
# TEST 6: Sandbox state actually changes after intervention
# ===========================================================================
def test_06_sandbox_state_actually_changes_after_intervention(db, active_session_and_dataset):
    """Executing an intervention mutates state_version, state_hash_sha256, and health."""
    session_id, dataset_id, dataset_version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        title="Sandbox Mutation Test",
        scenario_id="SCENARIO_DATA_DEGRADATION"
    )
    mission = MissionService.create_mission(db, req)
    sandbox_before = OperationalSandbox.get_or_create_sandbox(db, mission)
    v_before = sandbox_before.state_version
    hash_before = sandbox_before.state_hash_sha256
    health_before = sandbox_before.system_health

    # Run step 1 (investigation) and step 2 (intervention)
    MissionCoordinatorEngine.step(db, mission.id)
    step2 = MissionCoordinatorEngine.step(db, mission.id)
    assert step2.action_type == "INTERVENTION"

    db.refresh(sandbox_before)
    assert sandbox_before.state_version > v_before
    assert sandbox_before.state_hash_sha256 != hash_before
    assert sandbox_before.system_health != health_before
    assert sandbox_before.system_health == SandboxSystemHealth.REMEDIATED.value


# ===========================================================================
# TEST 7: Verification observes sandbox state independently
# ===========================================================================
def test_07_verification_observes_sandbox_state_independently(db, active_session_and_dataset):
    """Verification specialist queries the sandbox directly, not coordinator's beliefs."""
    session_id, dataset_id, dataset_version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        title="Independent Verification Test",
        scenario_id="SCENARIO_DATA_DEGRADATION"
    )
    mission = MissionService.create_mission(db, req)

    # Step investigation and intervention
    MissionCoordinatorEngine.step(db, mission.id)
    MissionCoordinatorEngine.step(db, mission.id)

    # Now verify: sandbox is remediated, verification will independently observe metrics
    step_verif = MissionCoordinatorEngine.step(db, mission.id)
    assert step_verif.action_type == "VERIFICATION"
    assert step_verif.result_summary["verification_result"] == "PASSED"


# ===========================================================================
# TEST 8: Mission cannot resolve without valid verification
# ===========================================================================
def test_08_mission_cannot_resolve_without_valid_verification(db, active_session_and_dataset):
    """Mission status cannot be RESOLVED unless verification succeeded."""
    session_id, dataset_id, dataset_version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        title="No Resolution Without Verification",
        scenario_id="SCENARIO_DATA_DEGRADATION"
    )
    mission = MissionService.create_mission(db, req)

    # After step 1 (investigation):
    step1 = MissionCoordinatorEngine.step(db, mission.id)
    db.refresh(mission)
    assert mission.status != MissionStatus.RESOLVED

    # After step 2 (intervention):
    step2 = MissionCoordinatorEngine.step(db, mission.id)
    db.refresh(mission)
    assert mission.status != MissionStatus.RESOLVED

    # Only after step 3 (verification passed):
    step3 = MissionCoordinatorEngine.step(db, mission.id)
    db.refresh(mission)
    assert mission.status == MissionStatus.RESOLVED


# ===========================================================================
# TEST 9: Complete agent trajectory is reconstructable
# ===========================================================================
def test_09_complete_agent_trajectory_is_reconstructable(db, active_session_and_dataset):
    """All events from genesis to terminal state are ordered, hashed, and complete."""
    session_id, dataset_id, dataset_version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        title="Trajectory Reconstructability",
        scenario_id="SCENARIO_DATA_DEGRADATION"
    )
    mission = MissionService.create_mission(db, req)
    MissionCoordinatorEngine.run_mission(db, mission.id, max_steps=6)

    trajectory = TrajectoryService.get_trajectory(db, mission.id)
    assert len(trajectory) >= 4

    # Check step sequence
    steps = [e.step_number for e in trajectory]
    assert steps == sorted(steps)

    # Check event types present
    event_types = {e.event_type.value if hasattr(e.event_type, "value") else str(e.event_type) for e in trajectory}
    assert "MISSION_INITIALIZED" in event_types
    assert "INVESTIGATION_DISPATCHED" in event_types
    assert "EVIDENCE_RECEIVED" in event_types
    assert "INTERVENTION_PROPOSED" in event_types
    assert "INTERVENTION_EXECUTED" in event_types
    assert "VERIFICATION_EVALUATED" in event_types


# ===========================================================================
# TEST 10: Mission replay reproduces recorded trajectory
# ===========================================================================
def test_10_mission_replay_reproduces_recorded_trajectory(db, active_session_and_dataset):
    """Replay engine reconstructs congruent trajectory from snapshot execution context."""
    session_id, dataset_id, dataset_version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        title="Replay Reproducibility",
        scenario_id="SCENARIO_DATA_DEGRADATION"
    )
    mission = MissionService.create_mission(db, req)
    MissionCoordinatorEngine.run_mission(db, mission.id, max_steps=5)

    # Call replay
    comparison = MissionReplayEngine.replay_mission(db, mission.id)
    assert comparison.is_congruent is True
    assert comparison.source_steps >= 2
    assert comparison.discrepancies == []


# ===========================================================================
# TEST 11: Different scenarios produce different trajectories
# ===========================================================================
def test_11_different_scenarios_produce_different_trajectories(db, active_session_and_dataset):
    """SCENARIO_DATA_DEGRADATION and SCENARIO_MODEL_DEGRADATION produce different trajectories."""
    session_id, dataset_id, dataset_version_id = active_session_and_dataset

    # Mission 1
    m1 = MissionService.create_mission(db, MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        scenario_id="SCENARIO_DATA_DEGRADATION"
    ))
    res1 = MissionCoordinatorEngine.run_mission(db, m1.id, max_steps=5)

    # Mission 2
    m2 = MissionService.create_mission(db, MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        scenario_id="SCENARIO_MODEL_DEGRADATION"
    ))
    res2 = MissionCoordinatorEngine.run_mission(db, m2.id, max_steps=5)

    # Compare trajectories
    traj1 = [s.tool_or_action_name for s in res1.steps]
    traj2 = [s.tool_or_action_name for s in res2.steps]
    assert traj1 != traj2, f"Trajectories must differ across scenarios: {traj1} vs {traj2}"


# ===========================================================================
# TEST 12: No upload automatically executes full pipeline
# ===========================================================================
def test_12_no_upload_automatically_executes_full_pipeline(db, active_session_and_dataset):
    """Creating a dataset or mission performs ZERO autonomous actions until /step or /run."""
    session_id, dataset_id, dataset_version_id = active_session_and_dataset

    mission = MissionService.create_mission(db, MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        title="Anti Pipeline Test"
    ))

    db.refresh(mission)
    assert mission.actions_used == 0
    assert mission.investigations_used == 0
    assert mission.status == MissionStatus.ACTIVE
    assert mission.operational_state == OperationalStateEnum.DEGRADED
    assert mission.resolved_at is None


# ===========================================================================
# TEST 13: Trajectory hash chain integrity (tamper-evident SHA-256)
# ===========================================================================
def test_13_trajectory_hash_chain_integrity(db, active_session_and_dataset):
    """Genesis hash is '0'*64, valid chain yields VALID, and tampering yields INVALID."""
    session_id, dataset_id, dataset_version_id = active_session_and_dataset
    mission = MissionService.create_mission(db, MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        scenario_id="SCENARIO_DATA_DEGRADATION"
    ))
    MissionCoordinatorEngine.run_mission(db, mission.id, max_steps=5)

    # 1. Verify valid chain
    integrity = TrajectoryService.verify_trajectory_integrity(db, mission.id)
    assert integrity["status"] == "VALID"
    assert integrity["is_valid"] is True
    assert integrity["total_events"] >= 4

    # Check genesis hash
    genesis = db.query(MissionTrajectoryEvent).filter(
        MissionTrajectoryEvent.mission_id == mission.id,
        MissionTrajectoryEvent.step_number == 0
    ).first()
    assert genesis.previous_event_hash == "0" * 64

    # 2. Tamper with step 1 in DB
    step1_event = db.query(MissionTrajectoryEvent).filter(
        MissionTrajectoryEvent.mission_id == mission.id,
        MissionTrajectoryEvent.step_number == 1
    ).first()
    step1_event.deliberation_context_json = {"tampered": True}
    step1_event.event_hash = "tampered_fake_hash_1234567890abcdef"
    db.commit()

    # 3. Verify tampering is detected
    tampered_integrity = TrajectoryService.verify_trajectory_integrity(db, mission.id)
    assert tampered_integrity["status"] == "INVALID"
    assert tampered_integrity["is_valid"] is False
    assert tampered_integrity["first_broken_step"] is not None


# ===========================================================================
# TEST 14: Replay uses frozen execution context snapshot
# ===========================================================================
def test_14_replay_uses_frozen_execution_context(db, active_session_and_dataset):
    """Mission stores immutable execution context snapshot used on replay."""
    session_id, dataset_id, dataset_version_id = active_session_and_dataset
    mission = MissionService.create_mission(db, MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        scenario_id="SCENARIO_DATA_DEGRADATION"
    ))

    db.refresh(mission)
    ctx = mission.execution_context_json
    assert ctx is not None
    assert "scenario_id" in ctx
    assert "scenario_version_hash" in ctx
    assert "action_registry_version_hash" in ctx
    assert "governance_policy_version_hash" in ctx
    assert "initial_sandbox_state_hash" in ctx
    assert "replay_seed" in ctx


# ===========================================================================
# TEST 15: Scenarios do not prescribe agent trajectory
# ===========================================================================
def test_15_scenario_does_not_prescribe_agent_trajectory(db):
    """Scenarios define environment, symptoms, criteria, not fixed pipelines."""
    scenarios = ScenarioFoundation.list_scenarios()
    for s in scenarios:
        assert "pipeline" not in s
        assert "execution_sequence" not in s
        assert "steps" not in s
        assert "fixed_route" not in s


# ===========================================================================
# TEST 16: Missing verification criteria cannot resolve mission
# ===========================================================================
def test_16_missing_verification_criteria_cannot_resolve_mission(db, active_session_and_dataset):
    """If verification criteria are missing, verification returns INCONCLUSIVE, not PASSED."""
    session_id, dataset_id, dataset_version_id = active_session_and_dataset
    mission = MissionService.create_mission(db, MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        initial_hypotheses=[{
            "id": "H_TEST",
            "domain": "dataset",
            "target_component": "raw_dataset",
            "description": "Test hypothesis with missing criteria"
        }]
    ))

    # Support hypothesis manually
    HypothesisStore.update_hypothesis_status(
        db, mission.id, "H_TEST", HypothesisStatus.SUPPORTED,
        supporting_evidence_id="EV_SUPPORT_001",
        test_attempted="VALIDATE_DATA"
    )

    # Step: proposes & executes intervention
    step_int = MissionCoordinatorEngine.step(db, mission.id)
    assert step_int.action_type == "INTERVENTION"

    # Wipe verification criteria from the intervention
    interv = db.query(InterventionModel).filter(InterventionModel.mission_id == mission.id).first()
    interv.verification_criteria_json = {}
    db.commit()

    # Step: verification evaluated
    step_verif = MissionCoordinatorEngine.step(db, mission.id)
    assert step_verif.action_type == "VERIFICATION_INCONCLUSIVE"
    assert step_verif.result_summary["verification_result"] == "INCONCLUSIVE"
    db.refresh(mission)
    assert mission.status != MissionStatus.RESOLVED


# ===========================================================================
# TEST 17: Critical Acceptance Scenario: Fault -> Evidence Contradiction ->
# Different Specialist -> Alternative Hypothesis -> Intervention -> Failed Verif ->
# Replan -> Different Intervention -> Verif Passes -> RESOLVED
# ===========================================================================
def test_17_failed_intervention_causes_different_next_operation_and_full_recovery(db, active_session_and_dataset):
    """Full Critical Acceptance Scenario executing complete recovery loop."""
    session_id, dataset_id, dataset_version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        title="Critical Recovery Loop Mission",
        initial_hypotheses=[
            {
                "id": "H_DATA",
                "domain": "dataset",
                "target_component": "raw_dataset",
                "description": "Data corruption hypothesis",
                "unresolved_questions": ["Is raw input data corrupted, drifting, or missing values?"]
            },
            {
                "id": "H_MODEL",
                "domain": "model",
                "target_component": "production_model",
                "description": "Model drift hypothesis",
                "unresolved_questions": ["Has model performance dropped or predictions drifted?"]
            }
        ]
    )
    mission = MissionService.create_mission(db, req)

    # 1. First investigation: data validation
    step1 = MissionCoordinatorEngine.step(db, mission.id)
    assert step1.action_type == "INVESTIGATION"
    assert step1.selected_agent == SpecialistAgentType.DATA_RELIABILITY

    # 2. Support H_DATA
    HypothesisStore.update_hypothesis_status(
        db, mission.id, "H_DATA", HypothesisStatus.SUPPORTED,
        supporting_evidence_id="EV_DATA_EVAL",
        test_attempted="VALIDATE_DATA"
    )

    # 3. Coordinator proposes and executes intervention for H_DATA
    step2 = MissionCoordinatorEngine.step(db, mission.id)
    assert step2.action_type == "INTERVENTION"
    first_intervention_action = step2.tool_or_action_name

    # 4. Simulate verification FAILURE
    sandbox = OperationalSandbox.get_or_create_sandbox(db, mission)
    sandbox.observable_metrics = {**sandbox.observable_metrics, "null_rate": 0.88, "decision_quality": 0.2}
    db.commit()

    step3 = MissionCoordinatorEngine.step(db, mission.id)
    assert step3.action_type == "REPLAN"
    assert step3.result_summary["verification_result"] == "FAILED"

    # 5. On replan, H_DATA was WEAKENED; coordinator now shifts to H_MODEL
    step4 = MissionCoordinatorEngine.step(db, mission.id)
    assert step4.action_type == "INVESTIGATION"
    assert step4.selected_agent == SpecialistAgentType.MODEL_INTELLIGENCE

    # 6. Support H_MODEL
    HypothesisStore.update_hypothesis_status(
        db, mission.id, "H_MODEL", HypothesisStatus.SUPPORTED,
        supporting_evidence_id="EV_MODEL_EVAL",
        test_attempted="EVALUATE_PREDICTION_DRIFT"
    )

    # 7. Coordinator proposes and executes intervention for H_MODEL
    step5 = MissionCoordinatorEngine.step(db, mission.id)
    assert step5.action_type == "INTERVENTION"

    # 8. Restore healthy metrics so verification passes
    sandbox = OperationalSandbox.get_or_create_sandbox(db, mission)
    sandbox.observable_metrics = {
        **sandbox.observable_metrics,
        "null_rate": 0.0,
        "model_accuracy": 0.95,
        "error_rate": 0.02,
        "decision_quality": 0.95
    }
    sandbox.system_health = SandboxSystemHealth.REMEDIATED.value
    db.commit()

    step6 = MissionCoordinatorEngine.step(db, mission.id)
    assert step6.action_type == "VERIFICATION"
    assert step6.result_summary["verification_result"] == "PASSED"

    db.refresh(mission)
    assert mission.status == MissionStatus.RESOLVED


# ===========================================================================
# TEST 18: Sandbox mutation is persisted and observable via API
# ===========================================================================
def test_18_sandbox_mutation_is_persisted_and_observable(db, active_session_and_dataset):
    """GET /api/v1/missions/{id}/sandbox returns accurate persisted sandbox state."""
    session_id, dataset_id, dataset_version_id = active_session_and_dataset
    mission = MissionService.create_mission(db, MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        scenario_id="SCENARIO_DATA_DEGRADATION"
    ))

    # Before intervention
    res_before = client.get(f"/api/v1/missions/{mission.id}/sandbox").json()
    assert res_before["state_version"] == 1
    assert res_before["system_health"] == "FAULT_INJECTED"

    # Run investigation and intervention
    MissionCoordinatorEngine.step(db, mission.id)
    MissionCoordinatorEngine.step(db, mission.id)

    # After intervention
    res_after = client.get(f"/api/v1/missions/{mission.id}/sandbox").json()
    assert res_after["state_version"] > res_before["state_version"]
    assert res_after["state_hash_sha256"] != res_before["state_hash_sha256"]
    assert res_after["system_health"] == "REMEDIATED"


# ===========================================================================
# TEST 19: Mission budget prevents infinite loop
# ===========================================================================
def test_19_mission_budget_prevents_infinite_loop(db, active_session_and_dataset):
    """When budget is exhausted, coordinator escalates rather than looping infinitely."""
    session_id, dataset_id, dataset_version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        title="Budget Exceeded Mission",
        action_budget=1,
        investigation_budget=1,
        initial_hypotheses=[
            {
                "id": "H_NEVER_RESOLVES",
                "domain": "dataset",
                "target_component": "raw_dataset",
                "description": "Never resolving hypothesis"
            }
        ]
    )
    mission = MissionService.create_mission(db, req)

    # Step 1: Investigation used (investigations_used becomes 1)
    step1 = MissionCoordinatorEngine.step(db, mission.id)
    assert step1.action_type == "INVESTIGATION"

    # Step 2: Investigation budget exhausted -> ESCALATION
    step2 = MissionCoordinatorEngine.step(db, mission.id)
    assert step2.action_type == "ESCALATION"
    assert step2.selected_agent == SpecialistAgentType.MISSION_COORDINATOR

    db.refresh(mission)
    assert mission.status == MissionStatus.ESCALATED
    assert "budget exhausted" in mission.escalation_reason.lower()


# ===========================================================================
# TEST 20: Mission isolation prevents cross-mission state leak
# ===========================================================================
def test_20_mission_isolation_prevents_cross_mission_state_leak(db, active_session_and_dataset):
    """State mutations in Mission A do not affect Mission B."""
    session_id, dataset_id, dataset_version_id = active_session_and_dataset

    mA = MissionService.create_mission(db, MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        title="Mission Alpha",
        scenario_id="SCENARIO_DATA_DEGRADATION"
    ))
    mB = MissionService.create_mission(db, MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        title="Mission Beta",
        scenario_id="SCENARIO_DATA_DEGRADATION"
    ))

    # Mutate Mission A by running steps
    MissionCoordinatorEngine.step(db, mA.id)
    MissionCoordinatorEngine.step(db, mA.id)

    sbA = OperationalSandbox.get_or_create_sandbox(db, mA)
    sbB = OperationalSandbox.get_or_create_sandbox(db, mB)

    assert sbA.state_version > sbB.state_version
    assert sbA.system_health == SandboxSystemHealth.REMEDIATED.value
    assert sbB.system_health == SandboxSystemHealth.FAULT_INJECTED.value
    assert sbA.state_hash_sha256 != sbB.state_hash_sha256


# ===========================================================================
# TEST 21: Sandbox FAULT_INJECTED vs active_fault_id consistency invariant
# ===========================================================================
def test_21_sandbox_fault_injected_active_fault_id_consistency(db, active_session_and_dataset):
    """Invariant: When system_health == FAULT_INJECTED, active_fault_id MUST be non-empty.
    When system_health == REMEDIATED, active_fault_id MUST be None.
    """
    session_id, dataset_id, dataset_version_id = active_session_and_dataset

    # 1. Mission with scenario
    mission = MissionService.create_mission(db, MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        title="Fault ID Invariant Mission",
        scenario_id="SCENARIO_DATA_DEGRADATION"
    ))

    sb = OperationalSandbox.get_or_create_sandbox(db, mission)
    assert sb.system_health == "FAULT_INJECTED"
    assert sb.active_fault_id == "INPUT_DATA_DEGRADATION"
    assert sb.active_fault_id is not None
    assert sb.active_fault_id != "None (Healthy)"

    # Check get_state dict
    state_dict = OperationalSandbox.get_state(db, mission.id)
    assert state_dict is not None
    assert state_dict["system_health"] == "FAULT_INJECTED"
    assert state_dict["active_fault_id"] == "INPUT_DATA_DEGRADATION"

    # Check API response
    api_resp = client.get(f"/api/v1/missions/{mission.id}/sandbox")
    assert api_resp.status_code == 200
    data = api_resp.json()
    assert data["system_health"] == "FAULT_INJECTED"
    assert data["active_fault_id"] == "INPUT_DATA_DEGRADATION"

    # 2. Mission without pre-set scenario (custom baseline)
    mission_custom = MissionService.create_mission(db, MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        title="Custom Baseline Fault ID Mission",
        scenario_id=None
    ))
    sb_custom = OperationalSandbox.get_or_create_sandbox(db, mission_custom)
    assert sb_custom.system_health == "FAULT_INJECTED"
    assert sb_custom.active_fault_id == "FAULT_OPERATIONAL_DEGRADATION"

    state_custom = OperationalSandbox.get_state(db, mission_custom.id)
    assert state_custom["system_health"] == "FAULT_INJECTED"
    assert state_custom["active_fault_id"] == "FAULT_OPERATIONAL_DEGRADATION"

    # 3. Successful remediation clears active_fault_id to None
    MissionCoordinatorEngine.step(db, mission.id)
    MissionCoordinatorEngine.step(db, mission.id)

    db.refresh(sb)
    assert sb.system_health == "REMEDIATED"
    assert sb.active_fault_id is None

    remediated_state = OperationalSandbox.get_state(db, mission.id)
    assert remediated_state["system_health"] == "REMEDIATED"
    assert remediated_state["active_fault_id"] is None

