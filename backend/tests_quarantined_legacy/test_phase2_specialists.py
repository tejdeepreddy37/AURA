import pytest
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
    EvidenceReportModel,
    InterventionModel,
    VerificationModel,
    ReplanEvent
)
from app.schemas.mission import (
    MissionCreateRequest,
    InvestigationRequest,
    EvidenceReport,
    HypothesisUpdate,
    InterventionProposal
)
from app.services.mission.mission_service import MissionService
from app.services.mission.coordinator_engine import MissionCoordinatorEngine
from app.services.mission.action_registry import ActionRegistry
from app.services.mission.governance_service import GovernancePolicyEngine
from app.services.mission.scenario_foundation import ScenarioFoundation
from app.services.mission.operational_sandbox import OperationalSandbox
from app.services.mission.agent_traceability import AgentTraceabilityService
from app.services.mission.specialist_registry import (
    get_specialist,
    get_specialist_instance,
    dispatch_investigation,
    SPECIALIST_REGISTRY
)
from app.services.mission.specialists import (
    DataReliabilitySpecialist,
    ModelIntelligenceSpecialist,
    SystemsPipelineSpecialist,
    InterventionVerificationSpecialist
)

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
        files={"file": ("test_data.csv", csv_bytes, "text/csv")},
        data={"dataset_name": "Test Dataset"}
    )
    assert upload_res.status_code == 200
    up_data = upload_res.json()
    return session_id, up_data["dataset_id"], up_data["dataset_version_id"]


# ---------------------------------------------------------------------------
# Requirement 1: Specialists register and execute only approved tools
# ---------------------------------------------------------------------------
def test_01_specialist_tools_approved_only():
    for agent_type in (
        SpecialistAgentType.DATA_RELIABILITY,
        SpecialistAgentType.MODEL_INTELLIGENCE,
        SpecialistAgentType.SYSTEMS_PIPELINE,
        SpecialistAgentType.INTERVENTION_VERIFICATION
    ):
        spec = get_specialist(agent_type)
        assert len(spec.supported_tools) > 0
        for tool in spec.supported_tools:
            if tool != "VERIFY_RECOVERY_CRITERIA":
                assert ActionRegistry.is_action_registered(tool)


# ---------------------------------------------------------------------------
# Requirement 2: Unapproved tool rejected immediately
# ---------------------------------------------------------------------------
def test_02_unapproved_tool_rejected(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_DATA_DEGRADATION"
    )
    mission = MissionService.create_mission(db, req)

    with pytest.raises(PermissionError, match="NOT in the approved Action Registry"):
        ActionRegistry.execute_investigation(
            db=db,
            mission=mission,
            target_agent=SpecialistAgentType.DATA_RELIABILITY,
            tool_name="DROP_DATABASE_TABLES",
            parameters={}
        )


# ---------------------------------------------------------------------------
# Requirement 3 & 4: Investigation produces valid, typed EvidenceReport matching agent
# ---------------------------------------------------------------------------
def test_03_and_04_evidence_report_schema_and_agent_match(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_DATA_DEGRADATION"
    )
    mission = MissionService.create_mission(db, req)

    inv_req = InvestigationRequest(
        mission_id=mission.id,
        requester_agent=SpecialistAgentType.MISSION_COORDINATOR,
        target_agent=SpecialistAgentType.DATA_RELIABILITY,
        hypothesis_id="H1",
        objective="Validate data quality",
        tool_name=ActionType.VALIDATE_DATA.value,
        parameters={},
        rationale="Testing data degradation",
        expected_evidence_type="DATA_QUALITY_EVALUATION"
    )

    report, hyp_update = dispatch_investigation(db=db, mission=mission, request=inv_req)
    assert isinstance(report, EvidenceReport)
    assert report.producing_agent == SpecialistAgentType.DATA_RELIABILITY
    assert report.tool_name == ActionType.VALIDATE_DATA.value
    assert len(report.evidence_ids) > 0
    assert report.status == "SUCCESS"


# ---------------------------------------------------------------------------
# Requirement 5: Every EvidenceReport includes limitations
# ---------------------------------------------------------------------------
def test_05_limitations_present_in_reports(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_PIPELINE_REGRESSION"
    )
    mission = MissionService.create_mission(db, req)

    inv_req = InvestigationRequest(
        mission_id=mission.id,
        requester_agent=SpecialistAgentType.MISSION_COORDINATOR,
        target_agent=SpecialistAgentType.SYSTEMS_PIPELINE,
        hypothesis_id="H3",
        objective="Compare pipeline versions",
        tool_name=ActionType.COMPARE_PIPELINE_VERSIONS.value,
        parameters={},
        rationale="Testing pipeline regression",
        expected_evidence_type="PIPELINE_DIFF"
    )
    report, _ = dispatch_investigation(db=db, mission=mission, request=inv_req)
    assert isinstance(report.limitations, list)
    assert len(report.limitations) > 0


# ---------------------------------------------------------------------------
# Requirement 6: Causal disclaimer present whenever feature attribution is evaluated
# ---------------------------------------------------------------------------
def test_06_causal_disclaimer_for_feature_attribution(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_MODEL_DEGRADATION"
    )
    mission = MissionService.create_mission(db, req)

    inv_req = InvestigationRequest(
        mission_id=mission.id,
        requester_agent=SpecialistAgentType.MISSION_COORDINATOR,
        target_agent=SpecialistAgentType.MODEL_INTELLIGENCE,
        hypothesis_id="H2",
        objective="Compute TreeSHAP attribution",
        tool_name=ActionType.COMPUTE_FEATURE_ATTRIBUTION.value,
        parameters={},
        rationale="Attribution analysis",
        expected_evidence_type="FEATURE_ATTRIBUTION"
    )
    report, _ = dispatch_investigation(db=db, mission=mission, request=inv_req)
    
    expected_clause = "Feature attribution explains predictive reliance, not causal proof."
    has_clause_in_limitations = any(expected_clause in lim for lim in report.limitations)
    has_clause_in_findings = expected_clause in report.findings
    assert has_clause_in_limitations or has_clause_in_findings


# ---------------------------------------------------------------------------
# Requirement 7: Data Reliability Agent tools
# ---------------------------------------------------------------------------
def test_07_data_reliability_specialist(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_DATA_DEGRADATION"
    )
    mission = MissionService.create_mission(db, req)
    specialist = get_specialist_instance(SpecialistAgentType.DATA_RELIABILITY)

    # Tool 1: VALIDATE_DATA
    inv1 = InvestigationRequest(
        mission_id=mission.id,
        target_agent=SpecialistAgentType.DATA_RELIABILITY,
        objective="Validate raw data",
        tool_name=ActionType.VALIDATE_DATA.value,
        rationale="Validate",
        expected_evidence_type="QUALITY"
    )
    r1, h1 = specialist.handle_investigation(db, mission, inv1)
    assert r1.summary["missing_rate"] == 0.28
    assert h1 is not None
    assert h1.new_status == HypothesisStatus.SUPPORTED

    # Tool 2: COMPARE_DATA_VERSIONS
    inv2 = InvestigationRequest(
        mission_id=mission.id,
        target_agent=SpecialistAgentType.DATA_RELIABILITY,
        objective="Compare data versions",
        tool_name=ActionType.COMPARE_DATA_VERSIONS.value,
        parameters={"baseline_version": "v1"},
        rationale="Compare",
        expected_evidence_type="DIFF"
    )
    r2, h2 = specialist.handle_investigation(db, mission, inv2)
    assert r2.summary["divergence_detected"] is True


# ---------------------------------------------------------------------------
# Requirement 8: Model Intelligence Agent tools
# ---------------------------------------------------------------------------
def test_08_model_intelligence_specialist(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_MODEL_DEGRADATION"
    )
    mission = MissionService.create_mission(db, req)
    specialist = get_specialist_instance(SpecialistAgentType.MODEL_INTELLIGENCE)

    # Tool 1: COMPARE_MODEL_VERSIONS
    inv1 = InvestigationRequest(
        mission_id=mission.id,
        target_agent=SpecialistAgentType.MODEL_INTELLIGENCE,
        objective="Compare model metrics",
        tool_name=ActionType.COMPARE_MODEL_VERSIONS.value,
        rationale="Evaluate accuracy",
        expected_evidence_type="METRICS"
    )
    r1, h1 = specialist.handle_investigation(db, mission, inv1)
    assert r1.summary["accuracy_drop"] >= 0.30
    assert h1.new_status == HypothesisStatus.SUPPORTED

    # Tool 2: EVALUATE_PREDICTION_DRIFT
    inv2 = InvestigationRequest(
        mission_id=mission.id,
        target_agent=SpecialistAgentType.MODEL_INTELLIGENCE,
        objective="Evaluate prediction drift",
        tool_name=ActionType.EVALUATE_PREDICTION_DRIFT.value,
        rationale="Check PSI",
        expected_evidence_type="DRIFT"
    )
    r2, h2 = specialist.handle_investigation(db, mission, inv2)
    assert r2.summary["population_stability_index"] > 0.25


# ---------------------------------------------------------------------------
# Requirement 9: Systems & Pipeline Agent tools
# ---------------------------------------------------------------------------
def test_09_systems_pipeline_specialist(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_PIPELINE_REGRESSION"
    )
    mission = MissionService.create_mission(db, req)
    specialist = get_specialist_instance(SpecialistAgentType.SYSTEMS_PIPELINE)

    # Tool 1: COMPARE_PIPELINE_VERSIONS
    inv1 = InvestigationRequest(
        mission_id=mission.id,
        target_agent=SpecialistAgentType.SYSTEMS_PIPELINE,
        objective="Compare pipeline versions",
        tool_name=ActionType.COMPARE_PIPELINE_VERSIONS.value,
        rationale="Check transform code",
        expected_evidence_type="DIFF"
    )
    r1, h1 = specialist.handle_investigation(db, mission, inv1)
    assert r1.summary["mismatch_detected"] is True
    assert h1.new_status == HypothesisStatus.SUPPORTED

    # Tool 2: INSPECT_EXECUTION_LOGS
    inv2 = InvestigationRequest(
        mission_id=mission.id,
        target_agent=SpecialistAgentType.SYSTEMS_PIPELINE,
        objective="Inspect logs",
        tool_name=ActionType.INSPECT_EXECUTION_LOGS.value,
        rationale="Check runtime traces",
        expected_evidence_type="LOGS"
    )
    r2, h2 = specialist.handle_investigation(db, mission, inv2)
    assert r2.summary["error_count"] > 0


# ---------------------------------------------------------------------------
# Requirement 10: Intervention & Verification proposal structure
# ---------------------------------------------------------------------------
def test_10_intervention_proposal_structure(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id
    )
    mission = MissionService.create_mission(db, req)
    iv_specialist = get_specialist_instance(SpecialistAgentType.INTERVENTION_VERIFICATION)

    proposal = iv_specialist.propose_intervention(
        db=db,
        mission=mission,
        objective="Rollback degraded transformation",
        target="transformation",
        action_type=ActionType.SIMULATE_ROLLBACK,
        parameters={"target_component": "transformation", "target_version": "v1"}
    )
    assert isinstance(proposal, InterventionProposal)
    assert proposal.information_value in ("LOW", "MEDIUM", "HIGH")
    assert proposal.risk in ("LOW", "MEDIUM", "HIGH", "CRITICAL")
    assert proposal.cost in ("LOW", "MEDIUM", "HIGH")
    assert proposal.reversibility is True
    assert proposal.authorization_level == GovernanceLevel.LEVEL_2_SAFE_INTERVENTION
    assert proposal.target == "transformation"


# ---------------------------------------------------------------------------
# Requirement 11 & 12: Intervention execution and verification
# ---------------------------------------------------------------------------
def test_11_and_12_intervention_execution_and_verification(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_PIPELINE_REGRESSION"
    )
    mission = MissionService.create_mission(db, req)
    iv_specialist = get_specialist_instance(SpecialistAgentType.INTERVENTION_VERIFICATION)

    proposal = iv_specialist.propose_intervention(
        db=db,
        mission=mission,
        objective="Rollback transformation",
        target="transformation",
        action_type=ActionType.SIMULATE_ROLLBACK,
        parameters={"target_component": "transformation", "target_version": "v1"}
    )

    exec_result = iv_specialist.execute_authorized_intervention(
        db=db,
        mission=mission,
        intervention_id=proposal.intervention_id,
        user_role="ADMIN"
    )
    assert exec_result.execution_status == InterventionLifecycle.EXECUTED
    assert exec_result.sandbox_state_after["transformation_version"] == "v1"

    verification = iv_specialist.run_verification(
        db=db,
        mission=mission,
        intervention_id=proposal.intervention_id
    )
    assert verification.result.value == "PASSED"
    assert len(verification.evidence_ids) > 0


# ---------------------------------------------------------------------------
# Requirement 13: Verification failure triggers ReplanEvent
# ---------------------------------------------------------------------------
def test_13_verification_failure_triggers_replan(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_PIPELINE_REGRESSION"
    )
    mission = MissionService.create_mission(db, req)
    iv_specialist = get_specialist_instance(SpecialistAgentType.INTERVENTION_VERIFICATION)

    # Ineffective intervention: Replaying pipeline does NOT fix the transformation code regression
    proposal = iv_specialist.propose_intervention(
        db=db,
        mission=mission,
        objective="Replay pipeline",
        target="pipeline",
        action_type=ActionType.REPLAY_PIPELINE,
        parameters={"pipeline_version": "v2"}
    )
    iv_specialist.execute_authorized_intervention(db, mission, proposal.intervention_id)

    # Coordinator step executes independent verification and detects criteria failure -> REPLAN
    step_res = MissionCoordinatorEngine.step(db, mission.id)
    assert step_res.action_type == "REPLAN"
    assert step_res.tool_or_action_name == "TRIGGER_REPLAN"

    # Verify replan event in DB
    replan = db.query(ReplanEvent).filter(ReplanEvent.mission_id == mission.id).first()
    assert replan is not None
    assert replan.trigger_event == "VERIFICATION_FAILED"


# ---------------------------------------------------------------------------
# Requirement 14: CRITICAL TEST
# SAME INITIAL ENTRY POINT + DIFFERENT EVIDENCE = DIFFERENT NEXT DECISION
# (No hardcoded predetermined actions or fixed sequences)
# ---------------------------------------------------------------------------
def test_14_critical_same_entry_different_evidence_different_decision(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset

    # CASE A: Mission with DATA DEGRADATION
    req_a = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_DATA_DEGRADATION"
    )
    mission_a = MissionService.create_mission(db, req_a)

    # Entry point for both: First investigation is VALIDATE_DATA on H1
    step_a1 = MissionCoordinatorEngine.step(db, mission_a.id)
    assert step_a1.action_type == "INVESTIGATION"
    assert step_a1.selected_agent == SpecialistAgentType.DATA_RELIABILITY
    assert step_a1.tool_or_action_name == ActionType.VALIDATE_DATA.value
    # In Case A, evidence confirmed severe data degradation (H1 SUPPORTED)
    assert "H1" in step_a1.hypotheses_updated

    # Next step in Case A: Coordinator acts on supported H1 -> INTERVENTION on dataset
    step_a2 = MissionCoordinatorEngine.step(db, mission_a.id)
    assert step_a2.action_type == "INTERVENTION"
    assert step_a2.selected_agent == SpecialistAgentType.INTERVENTION_VERIFICATION
    assert step_a2.result_summary.get("dataset_version") == "v1"

    # CASE B: Mission with PIPELINE REGRESSION (Identical entry point!)
    req_b = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_PIPELINE_REGRESSION"
    )
    mission_b = MissionService.create_mission(db, req_b)

    # Entry point is IDENTICAL: First investigation is VALIDATE_DATA on H1
    step_b1 = MissionCoordinatorEngine.step(db, mission_b.id)
    assert step_b1.action_type == "INVESTIGATION"
    assert step_b1.selected_agent == SpecialistAgentType.DATA_RELIABILITY
    assert step_b1.tool_or_action_name == ActionType.VALIDATE_DATA.value
    # In Case B, evidence showed data is normal (score 89.5, 0.8% missingness -> H1 WEAKENED)
    assert "H1" in step_b1.hypotheses_updated

    # Next step in Case B: Coordinator does NOT intervene on data!
    # Instead, Coordinator branches to an ALTERNATIVE INVESTIGATION (Systems Pipeline)
    step_b2 = MissionCoordinatorEngine.step(db, mission_b.id)
    assert step_b2.action_type == "INVESTIGATION"
    assert step_b2.selected_agent == SpecialistAgentType.SYSTEMS_PIPELINE
    assert step_b2.tool_or_action_name == ActionType.COMPARE_PIPELINE_VERSIONS.value

    # PROOF: Identical entry point + Different evidence = Different next decision!
    assert step_a2.action_type != step_b2.action_type
    assert step_a2.selected_agent != step_b2.selected_agent


# ---------------------------------------------------------------------------
# Requirement 15 & 16: Specialists with clean results do not trigger premature intervention
# ---------------------------------------------------------------------------
def test_15_and_16_clean_results_do_not_trigger_intervention(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_PIPELINE_REGRESSION"
    )
    mission = MissionService.create_mission(db, req)

    # Step 1: Data check -> clean -> no data intervention
    s1 = MissionCoordinatorEngine.step(db, mission.id)
    assert s1.action_type == "INVESTIGATION"

    # Step 2: Pipeline check -> detects fault
    s2 = MissionCoordinatorEngine.step(db, mission.id)
    assert s2.action_type == "INVESTIGATION"
    assert s2.selected_agent == SpecialistAgentType.SYSTEMS_PIPELINE

    # Step 3: Only now is intervention executed
    s3 = MissionCoordinatorEngine.step(db, mission.id)
    assert s3.action_type == "INTERVENTION"


# ---------------------------------------------------------------------------
# Requirement 17: Systems pipeline fault handled correctly
# ---------------------------------------------------------------------------
def test_17_systems_pipeline_fault_restores_health(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_PIPELINE_REGRESSION"
    )
    mission = MissionService.create_mission(db, req)

    # Step through until resolution
    steps = []
    for _ in range(5):
        st = MissionCoordinatorEngine.step(db, mission.id)
        steps.append(st)
        if st.mission_status == MissionStatus.RESOLVED:
            break

    assert mission.status == MissionStatus.RESOLVED
    assert mission.operational_state == OperationalStateEnum.HEALTHY


# ---------------------------------------------------------------------------
# Requirement 18: Inconclusive investigation triggers secondary investigation
# ---------------------------------------------------------------------------
def test_18_inconclusive_investigation_triggers_secondary_test(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_AMBIGUOUS"
    )
    mission = MissionService.create_mission(db, req)

    # Step 1: Ambiguous data check -> returns borderline score 74 -> INCONCLUSIVE
    s1 = MissionCoordinatorEngine.step(db, mission.id)
    assert s1.action_type == "INVESTIGATION"
    assert s1.selected_agent == SpecialistAgentType.DATA_RELIABILITY

    m_info = client.get(f"/api/v1/missions/{mission.id}").json()
    h1 = next(h for h in m_info["hypotheses"] if h["id"] == "H1")
    assert h1["status"] == HypothesisStatus.INCONCLUSIVE.value

    # Step 2: Coordinator sees H1 is inconclusive and triggers secondary cross-version comparison
    s2 = MissionCoordinatorEngine.step(db, mission.id)
    assert s2.action_type == "INVESTIGATION"
    assert s2.tool_or_action_name == ActionType.COMPARE_DATA_VERSIONS.value


# ---------------------------------------------------------------------------
# Requirement 19: All 6 scenarios execute without errors and produce distinct trajectories
# ---------------------------------------------------------------------------
def test_19_all_six_scenarios_produce_distinct_trajectories(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset
    scenarios = [
        "SCENARIO_DATA_DEGRADATION",
        "SCENARIO_MODEL_DEGRADATION",
        "SCENARIO_PIPELINE_REGRESSION",
        "SCENARIO_AMBIGUOUS",
        "SCENARIO_MISLEADING_EVIDENCE",
        "SCENARIO_FAILED_INTERVENTION"
    ]

    scenario_trajectories = {}

    for sc_id in scenarios:
        req = MissionCreateRequest(
            session_id=session_id,
            dataset_id=dataset_id,
            dataset_version_id=version_id,
            scenario_id=sc_id
        )
        mission = MissionService.create_mission(db, req)
        
        trajectory = []
        for _ in range(4):
            st = MissionCoordinatorEngine.step(db, mission.id)
            trajectory.append(f"{st.action_type}:{st.selected_agent.value}:{st.tool_or_action_name}")
            if st.mission_status in (MissionStatus.RESOLVED, MissionStatus.ESCALATED):
                break

        scenario_trajectories[sc_id] = trajectory
        assert len(trajectory) > 0

    # Ensure trajectories are distinct across different root-cause scenario classes
    assert scenario_trajectories["SCENARIO_DATA_DEGRADATION"] != scenario_trajectories["SCENARIO_PIPELINE_REGRESSION"]
    assert scenario_trajectories["SCENARIO_DATA_DEGRADATION"] != scenario_trajectories["SCENARIO_MODEL_DEGRADATION"]


# ---------------------------------------------------------------------------
# Requirement 20: GET /api/v1/missions/{mission_id}/utilization endpoint
# ---------------------------------------------------------------------------
def test_20_utilization_endpoint_reporting(active_session_and_dataset, db):
    session_id, dataset_id, version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_DATA_DEGRADATION"
    )
    mission = MissionService.create_mission(db, req)

    # Step 1: Investigation
    MissionCoordinatorEngine.step(db, mission.id)
    # Step 2: Intervention
    MissionCoordinatorEngine.step(db, mission.id)
    # Step 3: Verification & Resolution
    MissionCoordinatorEngine.step(db, mission.id)

    res = client.get(f"/api/v1/missions/{mission.id}/utilization")
    assert res.status_code == 200
    util = res.json()

    assert util["mission_id"] == mission.id
    assert util["total_steps"] >= 2
    assert util["actions_used"] >= 1
    assert util["investigations_used"] >= 1

    breakdown = util["agent_breakdown"]
    assert "MISSION_COORDINATOR" in breakdown
    assert "DATA_RELIABILITY" in breakdown
    assert "INTERVENTION_VERIFICATION" in breakdown

    assert breakdown["DATA_RELIABILITY"]["investigations_executed"] >= 1
    assert breakdown["INTERVENTION_VERIFICATION"]["interventions_executed"] >= 1
    assert breakdown["INTERVENTION_VERIFICATION"]["verifications_executed"] >= 1
    assert breakdown["DATA_RELIABILITY"]["evidence_produced_count"] >= 1
