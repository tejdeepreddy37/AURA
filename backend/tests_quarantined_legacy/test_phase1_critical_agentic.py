import pytest
import io
import pandas as pd
from fastapi.testclient import TestClient
from app.main import app
from app.core.database import SessionLocal
from app.models.mission import (
    Mission,
    HypothesisStatus,
    MissionStatus,
    OperationalStateEnum,
    SpecialistAgentType,
    ActionType,
    GovernanceLevel,
    InterventionLifecycle,
    InvestigationRequestModel,
    InterventionModel,
    VerificationModel,
    ReplanEvent,
    SandboxStateModel
)
from app.models.ml import RegisteredModel
from app.models.report import Report
from app.models.audit import AuditEvent
from app.services.mission.mission_service import MissionService
from app.services.mission.coordinator_engine import MissionCoordinatorEngine
from app.services.mission.action_registry import ActionRegistry
from app.services.mission.governance_service import GovernancePolicyEngine
from app.services.mission.scenario_foundation import ScenarioFoundation
from app.services.mission.operational_sandbox import OperationalSandbox
from app.schemas.mission import MissionCreateRequest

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
    # Setup session
    res = client.post("/api/v1/sessions").json()
    session_id = res["session_id"]

    # Upload test CSV
    df = pd.DataFrame({
        "feature_1": [10.5, 20.2, 15.3, 24.1, 18.0] * 20,
        "feature_2": [100, 200, 150, 240, 180] * 20,
        "target": [0, 1, 0, 1, 0] * 20
    })
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    upload_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/upload",
        files={"file": ("test_data.csv", csv_bytes, "text/csv")},
        data={"dataset_name": "Test Dataset"}
    )
    assert upload_res.status_code == 200
    dataset_info = upload_res.json()
    return session_id, dataset_info["dataset_id"], dataset_info["dataset_version_id"]


# ---------------------------------------------------------------------------
# TEST A: Creating/uploading a dataset does NOT automatically execute all tools
# ---------------------------------------------------------------------------
def test_a_dataset_upload_does_not_execute_pipeline(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset

    # Verify that NO ML models were trained automatically
    models_count = db.query(RegisteredModel).filter(RegisteredModel.dataset_version_id == version_id).count()
    assert models_count == 0, "Upload should NOT automatically train ML models."

    # Verify that NO Reports were automatically compiled
    reports_count = db.query(Report).filter(Report.session_id == session_id).count()
    assert reports_count == 0, "Upload should NOT automatically compile executive reports."


# ---------------------------------------------------------------------------
# TEST B: Mission creation does NOT execute every tool
# ---------------------------------------------------------------------------
def test_b_mission_creation_does_not_execute_tools(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset

    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        title="Anti-Pipeline Test Mission",
        scenario_id="SCENARIO_TRANSFORMATION_REGRESSION"
    )
    mission = MissionService.create_mission(db, req)

    assert mission.actions_used == 0
    assert mission.investigations_used == 0
    assert mission.status == MissionStatus.ACTIVE

    # Verify zero investigations or interventions have been run yet
    invs = db.query(InvestigationRequestModel).filter(InvestigationRequestModel.mission_id == mission.id).count()
    assert invs == 0, "Mission creation must NOT automatically execute any investigations."

    ints = db.query(InterventionModel).filter(InterventionModel.mission_id == mission.id).count()
    assert ints == 0, "Mission creation must NOT automatically execute any interventions."


# ---------------------------------------------------------------------------
# TEST C: First /step chooses an operation based on mission state
# ---------------------------------------------------------------------------
def test_c_first_step_chooses_operation_based_on_state(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset

    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        title="Single Step Test",
        scenario_id="SCENARIO_TRANSFORMATION_REGRESSION"
    )
    mission = MissionService.create_mission(db, req)

    # Execute exactly ONE step
    step_resp = client.post(f"/api/v1/missions/{mission.id}/step")
    assert step_resp.status_code == 200
    data = step_resp.json()

    assert data["action_type"] == "INVESTIGATION"
    assert data["selected_agent"] == SpecialistAgentType.DATA_RELIABILITY.value
    assert data["tool_or_action_name"] == ActionType.VALIDATE_DATA.value
    assert data["investigations_used"] == 1
    assert data["actions_used"] == 0


# ---------------------------------------------------------------------------
# TEST D: Evidence can change hypothesis status
# ---------------------------------------------------------------------------
def test_d_evidence_changes_hypothesis_status(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset

    # In SCENARIO_TRANSFORMATION_REGRESSION, data is normal -> H1 is weakened
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_TRANSFORMATION_REGRESSION"
    )
    mission = MissionService.create_mission(db, req)
    client.post(f"/api/v1/missions/{mission.id}/step")

    # Inspect mission hypotheses
    m_info = client.get(f"/api/v1/missions/{mission.id}").json()
    h1 = next(h for h in m_info["hypotheses"] if h["id"] == "H1")
    assert h1["status"] == HypothesisStatus.WEAKENED.value
    assert len(h1["contradicting_evidence"]) > 0


# ---------------------------------------------------------------------------
# TEST E: Changed hypothesis can change specialist selection
# ---------------------------------------------------------------------------
def test_e_changed_hypothesis_changes_specialist_selection(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset

    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_TRANSFORMATION_REGRESSION"
    )
    mission = MissionService.create_mission(db, req)

    # Step 1: Tests data -> weakens H1
    step1 = client.post(f"/api/v1/missions/{mission.id}/step").json()
    assert step1["selected_agent"] == SpecialistAgentType.DATA_RELIABILITY.value

    # Step 2: Because H1 was weakened, Coordinator shifts to SYSTEMS_PIPELINE
    step2 = client.post(f"/api/v1/missions/{mission.id}/step").json()
    assert step2["selected_agent"] == SpecialistAgentType.SYSTEMS_PIPELINE.value
    assert step2["tool_or_action_name"] == ActionType.COMPARE_PIPELINE_VERSIONS.value


# ---------------------------------------------------------------------------
# TEST F: Different scenarios produce different trajectories
# ---------------------------------------------------------------------------
def test_f_different_scenarios_produce_different_trajectories(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset

    # Scenario 1: Transformation Regression (Fault in transformation v2)
    req1 = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_TRANSFORMATION_REGRESSION"
    )
    m1 = MissionService.create_mission(db, req1)
    s1_step1 = client.post(f"/api/v1/missions/{m1.id}/step").json()
    s1_step2 = client.post(f"/api/v1/missions/{m1.id}/step").json()

    # Scenario 2: Input Data Corruption (Fault in input dataset)
    req2 = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_INPUT_DATA_CORRUPTION"
    )
    m2 = MissionService.create_mission(db, req2)
    s2_step1 = client.post(f"/api/v1/missions/{m2.id}/step").json()
    s2_step2 = client.post(f"/api/v1/missions/{m2.id}/step").json()

    # Trajectory comparison:
    # In Scenario 1: Step 2 was an investigation with SYSTEMS_PIPELINE
    assert s1_step2["action_type"] == "INVESTIGATION"
    assert s1_step2["selected_agent"] == SpecialistAgentType.SYSTEMS_PIPELINE.value

    # In Scenario 2: Step 1 immediately supported H1, so Step 2 is an INTERVENTION directly!
    assert s2_step2["action_type"] == "INTERVENTION"
    assert s2_step2["selected_agent"] == SpecialistAgentType.INTERVENTION_VERIFICATION.value

    assert s1_step2["tool_or_action_name"] != s2_step2["tool_or_action_name"]


# ---------------------------------------------------------------------------
# TEST G: Irrelevant specialists/tools can be skipped
# ---------------------------------------------------------------------------
def test_g_irrelevant_specialists_skipped(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset

    # In SCENARIO_INPUT_DATA_CORRUPTION, data corruption is proven on Step 1.
    # Model Intelligence and Systems Pipeline agents are completely skipped!
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_INPUT_DATA_CORRUPTION"
    )
    mission = MissionService.create_mission(db, req)

    # Step 1: Data validation
    client.post(f"/api/v1/missions/{mission.id}/step")
    # Step 2: Intervention on data
    client.post(f"/api/v1/missions/{mission.id}/step")
    # Step 3: Verification
    step3 = client.post(f"/api/v1/missions/{mission.id}/step").json()

    assert step3["mission_status"] == MissionStatus.RESOLVED.value

    # Verify SYSTEMS_PIPELINE and MODEL_INTELLIGENCE were NEVER called
    invs = db.query(InvestigationRequestModel).filter(InvestigationRequestModel.mission_id == mission.id).all()
    agents_called = [inv.target_agent for inv in invs]
    assert SpecialistAgentType.SYSTEMS_PIPELINE not in agents_called
    assert SpecialistAgentType.MODEL_INTELLIGENCE not in agents_called


# ---------------------------------------------------------------------------
# TEST H: Failed intervention produces changed sandbox state/result
# ---------------------------------------------------------------------------
def test_h_failed_intervention_produces_changed_sandbox_state(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset

    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_TRANSFORMATION_REGRESSION"
    )
    mission = MissionService.create_mission(db, req)

    # Execute an ineffective intervention (rolling back model instead of transformation)
    res = ActionRegistry.execute_intervention(
        db=db,
        mission=mission,
        intervention_id="test_failed_int",
        action_type=ActionType.SIMULATE_ROLLBACK,
        parameters={"target_component": "model", "target_version": "v1"},
        preconditions={"target_version_exists": True}
    )

    assert res["authorized"] is True
    assert res["state_before"]["model_version"] == "v1"
    # Metrics show persistent degradation
    assert res["state_after"]["observable_metrics"]["decision_quality"] < 0.85


# ---------------------------------------------------------------------------
# TEST I: Failed verification triggers replanning
# ---------------------------------------------------------------------------
def test_i_failed_verification_triggers_replanning(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset

    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_TRANSFORMATION_REGRESSION"
    )
    mission = MissionService.create_mission(db, req)

    # Create an ineffective executed intervention record
    bad_int = InterventionModel(
        mission_id=mission.id,
        proposing_agent=SpecialistAgentType.INTERVENTION_VERIFICATION,
        objective="Rollback model",
        target="model",
        action_type=ActionType.SIMULATE_ROLLBACK,
        parameters_json={"target_component": "model"},
        preconditions_json={},
        expected_effect="Test",
        authorization_level=GovernanceLevel.LEVEL_2_SAFE_INTERVENTION,
        execution_status=InterventionLifecycle.EXECUTED,
        actual_outcome_json={"outcome": "Ineffective model rollback"},
        verification_criteria_json={"decision_quality": {"op": ">=", "value": 0.85}}
    )
    db.add(bad_int)
    db.commit()

    # Next /step evaluates verification of the executed intervention
    step_resp = client.post(f"/api/v1/missions/{mission.id}/step").json()

    assert step_resp["action_type"] == "REPLAN"
    assert step_resp["result_summary"]["verification_result"] == "FAILED"

    # Verify ReplanEvent created in DB
    replans = db.query(ReplanEvent).filter(ReplanEvent.mission_id == mission.id).all()
    assert len(replans) >= 1
    assert replans[0].trigger_event == "VERIFICATION_FAILED"


# ---------------------------------------------------------------------------
# TEST J: Replanning can select a different next operation
# ---------------------------------------------------------------------------
def test_j_replanning_can_select_different_operation(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset

    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_TRANSFORMATION_REGRESSION"
    )
    mission = MissionService.create_mission(db, req)

    # Step 1: Investigation 1
    client.post(f"/api/v1/missions/{mission.id}/step")
    # Trigger replan
    client.post(
        f"/api/v1/missions/{mission.id}/replan",
        json={
            "mission_id": mission.id,
            "trigger_event": "TEST_FAILURE",
            "reason": "Initial line of inquiry failed.",
            "recommended_focus": "PIPELINE_TRANSFORMATION"
        }
    )

    # Step after replan continues state-dependent exploration
    next_step = client.post(f"/api/v1/missions/{mission.id}/step").json()
    assert next_step["action_type"] == "INVESTIGATION"
    assert next_step["selected_agent"] == SpecialistAgentType.SYSTEMS_PIPELINE.value


# ---------------------------------------------------------------------------
# TEST K: Unregistered actions are rejected
# ---------------------------------------------------------------------------
def test_k_unregistered_actions_rejected(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset

    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id
    )
    mission = MissionService.create_mission(db, req)

    with pytest.raises(PermissionError) as exc_info:
        ActionRegistry.execute_investigation(
            db=db,
            mission=mission,
            target_agent=SpecialistAgentType.SYSTEMS_PIPELINE,
            tool_name="RUN_ARBITRARY_BASH_SCRIPT",
            parameters={"script": "rm -rf /"}
        )
    assert "NOT in the approved Action Registry" in str(exc_info.value)


# ---------------------------------------------------------------------------
# TEST L: Governance can reject an otherwise proposed action
# ---------------------------------------------------------------------------
def test_l_governance_rejects_unauthorized_action(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset

    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        action_budget=1  # Budget of only 1 action
    )
    mission = MissionService.create_mission(db, req)
    mission.actions_used = 1  # Budget now fully exhausted
    db.commit()

    decision = GovernancePolicyEngine.evaluate_intervention(
        mission=mission,
        intervention_id="test_over_budget",
        action_type=ActionType.SIMULATE_ROLLBACK,
        parameters={},
        preconditions={}
    )
    assert decision.authorized is False
    assert "budget exhausted" in decision.reason.lower()


# ---------------------------------------------------------------------------
# TEST M: Frontend cannot fabricate agent events without backend state transitions
# ---------------------------------------------------------------------------
def test_m_frontend_cannot_fabricate_events(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset

    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id
    )
    mission = MissionService.create_mission(db, req)

    # Attempting to POST arbitrary fabricated audit events fails (no such route exists)
    resp = client.post(
        f"/api/v1/missions/{mission.id}/audit-trail",
        json={"event_type": "FAKE_AGENT_EVENT", "status": "SUCCESS"}
    )
    assert resp.status_code in (404, 405), "Frontend cannot fabricate backend audit events."


# ---------------------------------------------------------------------------
# TEST N: Missions are completely isolated
# ---------------------------------------------------------------------------
def test_n_missions_are_isolated(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset

    m1 = MissionService.create_mission(db, MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        title="Mission Alpha",
        scenario_id="SCENARIO_TRANSFORMATION_REGRESSION"
    ))

    m2 = MissionService.create_mission(db, MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        title="Mission Beta",
        scenario_id="SCENARIO_INPUT_DATA_CORRUPTION"
    ))

    # Advance Mission Alpha
    client.post(f"/api/v1/missions/{m1.id}/step")

    # Verify Mission Beta remains completely untouched
    m2_info = client.get(f"/api/v1/missions/{m2.id}").json()
    assert m2_info["investigations_used"] == 0
    assert m2_info["actions_used"] == 0
    assert all(h["status"] == HypothesisStatus.ACTIVE.value for h in m2_info["hypotheses"])


# ---------------------------------------------------------------------------
# TEST O: Hidden scenario ground truth is NOT available to runtime agents
# ---------------------------------------------------------------------------
def test_o_hidden_ground_truth_not_in_runtime_state(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset

    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_TRANSFORMATION_REGRESSION"
    )
    mission = MissionService.create_mission(db, req)

    # 1. Check API mission response
    m_resp = client.get(f"/api/v1/missions/{mission.id}").json()
    assert "hidden_ground_truth" not in m_resp

    # 2. Check Sandbox response
    sbx_resp = client.get(f"/api/v1/missions/{mission.id}/sandbox").json()
    assert "hidden_ground_truth" not in sbx_resp

    # 3. Check public scenario spec
    pub_spec = ScenarioFoundation.get_public_scenario_spec("SCENARIO_TRANSFORMATION_REGRESSION")
    assert "hidden_ground_truth" not in pub_spec
