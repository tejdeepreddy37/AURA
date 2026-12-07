import inspect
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
from app.services.mission.action_registry import ActionRegistry, ActionDefinition
from app.services.mission.specialist_registry import (
    SPECIALIST_REGISTRY,
    get_specialist,
    get_specialist_instance,
    dispatch_investigation,
    register_tool_capability,
    find_specialist_for_tool
)
from app.services.mission.hypothesis_store import HypothesisStore
from app.services.mission.operational_sandbox import OperationalSandbox
from app.services.mission.scenario_foundation import ScenarioFoundation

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
        files={"file": ("test_adaptivity.csv", csv_bytes, "text/csv")},
        data={"dataset_name": "Adaptivity Dataset"}
    )
    assert upload_res.status_code == 200
    up_data = upload_res.json()
    return session_id, up_data["dataset_id"], up_data["dataset_version_id"]


# ===========================================================================
# TEST 1: No Hardcoded Hypothesis IDs in Coordinator Source
# ===========================================================================
def test_01_no_hardcoded_hypothesis_ids_in_coordinator_source():
    """Verify that MissionCoordinatorEngine contains NO hardcoded hypothesis IDs ('H1', 'H2', 'H3')
    or hardcoded pipeline sequences like DATA -> SYSTEMS -> MODEL."""
    source_lines = inspect.getsource(MissionCoordinatorEngine)

    # Check for hardcoded hypothesis IDs in decision logic
    assert '"H1"' not in source_lines, "Coordinator source contains hardcoded 'H1'"
    assert "'H1'" not in source_lines, "Coordinator source contains hardcoded 'H1'"
    assert '"H2"' not in source_lines, "Coordinator source contains hardcoded 'H2'"
    assert "'H2'" not in source_lines, "Coordinator source contains hardcoded 'H2'"
    assert '"H3"' not in source_lines, "Coordinator source contains hardcoded 'H3'"
    assert "'H3'" not in source_lines, "Coordinator source contains hardcoded 'H3'"

    # Check for hardcoded equality checks
    assert 'hypothesis.id == "H' not in source_lines
    assert "DATA -> SYSTEMS -> MODEL" not in source_lines
    assert "DATA -> MODEL -> SYSTEMS" not in source_lines


# ===========================================================================
# TEST 2: Dynamic Synthetic Hypothesis and Capability Discovery (H_CACHE)
# ===========================================================================
def test_02_dynamic_synthetic_hypothesis_and_capability_discovery(active_session_and_dataset, db):
    """Verify that a brand-new domain ('cache') with synthetic capabilities
    (INSPECT_INFRA_CACHE and PURGE_INFRA_CACHE) is discovered and orchestrated dynamically
    without changing a single line of coordinator_engine.py."""
    session_id, dataset_id, version_id = active_session_and_dataset

    # 1. Register synthetic capabilities dynamically in ActionRegistry
    inspect_cache_def = ActionDefinition(
        action_name="INSPECT_INFRA_CACHE",
        category="INVESTIGATION",
        target_component="infrastructure_cache",
        domain="cache",
        applicable_questions=["Is the infrastructure cache stale or out of sync?"],
        risk="LOW",
        cost="LOW",
        reversibility=True,
        authorization_level=GovernanceLevel.LEVEL_1_INVESTIGATE,
        preconditions={"cache_accessible": True},
        expected_observable_effects="Inspects cache invalidation timestamps and stale key count.",
        default_verification_criteria={}
    )
    purge_cache_def = ActionDefinition(
        action_name="PURGE_INFRA_CACHE",
        category="CORRECTIVE",
        target_component="infrastructure_cache",
        domain="cache",
        applicable_questions=[],
        risk="LOW",
        cost="LOW",
        reversibility=True,
        authorization_level=GovernanceLevel.LEVEL_2_SAFE_INTERVENTION,
        preconditions={"cache_flushable": True},
        expected_observable_effects="Flushes stale cache entries and invalidates obsolete query keys.",
        default_verification_criteria={"decision_quality": {"op": ">=", "value": 0.90}}
    )
    ActionRegistry.register_action(inspect_cache_def)
    ActionRegistry.register_action(purge_cache_def)

    # 2. Register tool capabilities with specialist agent
    register_tool_capability(SpecialistAgentType.SYSTEMS_PIPELINE, "INSPECT_INFRA_CACHE")
    register_tool_capability(SpecialistAgentType.INTERVENTION_VERIFICATION, "PURGE_INFRA_CACHE")

    # 3. Create a mission with synthetic structured hypothesis H_CACHE
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id
    )
    mission = MissionService.create_mission(db, req)

    # Replace mission hypotheses with our dynamic H_CACHE hypothesis
    db.query(Hypothesis).filter(Hypothesis.mission_id == mission.id).delete()
    db.commit()

    cache_hyp = Hypothesis(
        id="H_CACHE",
        mission_id=mission.id,
        domain="cache",
        target_component="infrastructure_cache",
        description="Stale infrastructure cache causing data mismatch across operational queries.",
        status=HypothesisStatus.ACTIVE,
        supporting_evidence=[],
        contradicting_evidence=[],
        tests_attempted=[],
        unresolved_questions=["Is the infrastructure cache stale or out of sync?"]
    )
    db.add(cache_hyp)
    db.commit()

    # 4. Step the Coordinator: Coordinator MUST discover INSPECT_INFRA_CACHE dynamically!
    step_res = MissionCoordinatorEngine.step(db, mission.id)

    assert step_res.action_type == "INVESTIGATION"
    assert step_res.selected_agent == SpecialistAgentType.SYSTEMS_PIPELINE
    assert step_res.tool_or_action_name == "INSPECT_INFRA_CACHE"
    assert "H_CACHE" in step_res.rationale or step_res.selected_agent == SpecialistAgentType.SYSTEMS_PIPELINE

    # 5. Now simulate that H_CACHE is confirmed and SUPPORTED with evidence sufficiency
    HypothesisStore.update_hypothesis_status(
        db=db,
        mission_id=mission.id,
        hypothesis_id="H_CACHE",
        new_status=HypothesisStatus.SUPPORTED,
        supporting_evidence_id=step_res.evidence_ids_produced[0] if step_res.evidence_ids_produced else "ev_cache_proof_123"
    )

    # 6. Step the Coordinator: Coordinator MUST discover and propose PURGE_INFRA_CACHE as the corrective intervention!
    step_intervention = MissionCoordinatorEngine.step(db, mission.id)

    assert step_intervention.action_type == "INTERVENTION"
    assert step_intervention.selected_agent == SpecialistAgentType.INTERVENTION_VERIFICATION
    assert step_intervention.tool_or_action_name == "PURGE_INFRA_CACHE"


# ===========================================================================
# TEST 3: Same Initial Entry Point + Different Evidence = Different Next Decision
# ===========================================================================
def test_03_same_entry_different_evidence_different_evidence_gaps(active_session_and_dataset, db):
    """Verify that missions starting with the same initial entry point branch to different decisions
    based entirely on the evidence produced."""
    session_id, dataset_id, version_id = active_session_and_dataset

    # Mission Alpha: Data Degradation Scenario
    req_alpha = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_DATA_DEGRADATION"
    )
    mission_alpha = MissionService.create_mission(db, req_alpha)

    # Mission Beta: Pipeline Regression Scenario
    req_beta = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_PIPELINE_REGRESSION"
    )
    mission_beta = MissionService.create_mission(db, req_beta)

    # Step 1: Both begin by investigating the first active hypothesis with an evidence gap (dataset)
    step_a1 = MissionCoordinatorEngine.step(db, mission_alpha.id)
    step_b1 = MissionCoordinatorEngine.step(db, mission_beta.id)

    assert step_a1.action_type == "INVESTIGATION"
    assert step_b1.action_type == "INVESTIGATION"
    assert step_a1.tool_or_action_name == ActionType.VALIDATE_DATA.value
    assert step_b1.tool_or_action_name == ActionType.VALIDATE_DATA.value

    # In Mission Alpha, evidence supported data degradation
    # In Mission Beta, evidence showed normal data, weakening the dataset hypothesis
    step_a2 = MissionCoordinatorEngine.step(db, mission_alpha.id)
    step_b2 = MissionCoordinatorEngine.step(db, mission_beta.id)

    # Alpha branches to INTERVENTION (dataset rollback)
    # Beta branches to ALTERNATIVE INVESTIGATION (systems pipeline inspection)
    assert step_a2.action_type == "INTERVENTION"
    assert step_b2.action_type == "INVESTIGATION"
    assert step_a2.selected_agent != step_b2.selected_agent


# ===========================================================================
# TEST 4: Supported Hypothesis Requires Evidence Sufficiency Before Intervention
# ===========================================================================
def test_04_supported_hypothesis_requires_evidence_sufficiency(active_session_and_dataset, db):
    """Verify that a hypothesis marked SUPPORTED without sufficient supporting evidence
    (or with unaddressed contradictory evidence) does NOT immediately trigger an intervention."""
    session_id, dataset_id, version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id
    )
    mission = MissionService.create_mission(db, req)

    # Manually set a hypothesis to SUPPORTED, but with empty supporting evidence (insufficient)
    hyps = HypothesisStore.get_hypotheses_for_mission(db, mission.id)
    h_target = hyps[0]
    h_target.status = HypothesisStatus.SUPPORTED
    h_target.supporting_evidence = []  # No concrete evidence attached!
    h_target.contradicting_evidence = []
    db.commit()

    # Step: Coordinator MUST NOT intervene because evidence sufficiency is not met
    step_res = MissionCoordinatorEngine.step(db, mission.id)
    assert step_res.action_type == "INVESTIGATION"
    assert step_res.action_type != "INTERVENTION"

    # Now add valid supporting evidence
    h_target.supporting_evidence = ["ev_valid_supporting_proof_123"]
    db.commit()

    # Step: Now that evidence sufficiency is satisfied, Coordinator formulates intervention
    step_res_after = MissionCoordinatorEngine.step(db, mission.id)
    assert step_res_after.action_type == "INTERVENTION"


# ===========================================================================
# TEST 5: Intervention Metadata Sourced From Action Registry Definition
# ===========================================================================
def test_05_intervention_metadata_sourced_from_action_registry(active_session_and_dataset, db):
    """Verify that proposed interventions inherit their safety properties (risk, cost,
    reversibility, authorization_level, preconditions) from the registered ActionDefinition."""
    session_id, dataset_id, version_id = active_session_and_dataset

    # Register a unique custom corrective action
    custom_action = ActionDefinition(
        action_name="CUSTOM_HIGH_RISK_RECOVERY",
        category="CORRECTIVE",
        target_component="custom_core",
        domain="custom_domain",
        risk="HIGH",
        cost="HIGH",
        reversibility=False,
        authorization_level=GovernanceLevel.LEVEL_3_APPROVAL_REQUIRED,
        preconditions={"cluster_quarantine_active": True},
        expected_observable_effects="Replaces core cluster partitions permanently.",
        default_verification_criteria={"cluster_health": {"op": "==", "value": "ONLINE"}}
    )
    ActionRegistry.register_action(custom_action)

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
        objective="Quarantine and replace core partition",
        target="custom_core",
        action_type="CUSTOM_HIGH_RISK_RECOVERY",
        parameters={"partition": "p01"}
    )

    # Verify safety properties are sourced from ActionDefinition
    assert proposal.risk == "HIGH"
    assert proposal.cost == "HIGH"
    assert proposal.reversibility is False
    assert proposal.authorization_level == GovernanceLevel.LEVEL_3_APPROVAL_REQUIRED
    assert proposal.preconditions == {"cluster_quarantine_active": True}
    assert proposal.verification_criteria == {"cluster_health": {"op": "==", "value": "ONLINE"}}


# ===========================================================================
# TEST 6: Verification Criteria Precedence (Scenario -> Mission -> Action)
# ===========================================================================
def test_06_verification_criteria_sourced_from_scenario_and_action(active_session_and_dataset, db):
    """Verify verification criteria resolution precedence:
    1. Scenario recovery criteria take priority.
    2. If no scenario, ActionDefinition default verification criteria is used."""
    session_id, dataset_id, version_id = active_session_and_dataset

    # Case A: Mission with SCENARIO_DATA_DEGRADATION (defines recovery_criteria)
    req_scenario = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_DATA_DEGRADATION"
    )
    mission_a = MissionService.create_mission(db, req_scenario)
    
    crit_a = MissionCoordinatorEngine._resolve_verification_criteria(
        mission=mission_a,
        action_def=ActionRegistry.get_action_definition(ActionType.SIMULATE_ROLLBACK.value)
    )
    # Scenario criteria for SCENARIO_DATA_DEGRADATION has missing_rate <= 0.02
    assert "missing_rate" in crit_a
    assert crit_a["missing_rate"] == {"op": "<=", "value": 0.02}

    # Case B: Mission WITHOUT scenario, but using an ActionDefinition with default criteria
    req_bare = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id
    )
    mission_b = MissionService.create_mission(db, req_bare)
    action_def = ActionRegistry.get_action_definition(ActionType.REPLAY_PIPELINE.value)
    
    crit_b = MissionCoordinatorEngine._resolve_verification_criteria(
        mission=mission_b,
        action_def=action_def
    )
    # ActionDefinition default for REPLAY_PIPELINE is pipeline_execution_status == SUCCESS
    assert "pipeline_execution_status" in crit_b
    assert crit_b["pipeline_execution_status"] == {"op": "==", "value": "SUCCESS"}


# ===========================================================================
# TEST 7: Failed Intervention Alters Subsequent Decision Space
# ===========================================================================
def test_07_failed_intervention_alters_subsequent_decision_space(active_session_and_dataset, db):
    """Verify that when an intervention fails verification, the guiding hypothesis is weakened,
    replan is triggered, and the next step investigates an alternative hypothesis."""
    session_id, dataset_id, version_id = active_session_and_dataset
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_FAILED_INTERVENTION"
    )
    mission = MissionService.create_mission(db, req)

    # In SCENARIO_FAILED_INTERVENTION, transformation bug persists under REPLAY_PIPELINE
    iv_specialist = get_specialist_instance(SpecialistAgentType.INTERVENTION_VERIFICATION)
    proposal = iv_specialist.propose_intervention(
        db=db,
        mission=mission,
        objective="Replay pipeline execution",
        target="transformation",
        action_type=ActionType.REPLAY_PIPELINE,
        parameters={"pipeline_version": "v2"}
    )
    iv_specialist.execute_authorized_intervention(db, mission, proposal.intervention_id)

    # Step: Verification detects criteria failure -> REPLAN triggered
    replan_step = MissionCoordinatorEngine.step(db, mission.id)
    assert replan_step.action_type == "REPLAN"
    assert replan_step.tool_or_action_name == "TRIGGER_REPLAN"

    # Step: In subsequent step, the Coordinator adapts and chooses an alternative operation
    next_step = MissionCoordinatorEngine.step(db, mission.id)
    assert next_step.action_type in ("INVESTIGATION", "INTERVENTION")
    # Verify that the decision was not stuck in an infinite retry of the failed action
    assert next_step.tool_or_action_name != ActionType.REPLAY_PIPELINE.value


# ===========================================================================
# TEST 8: Investigation Capability Is Not Selected As Intervention (and vice versa)
# ===========================================================================
def test_08_investigation_capability_is_not_selected_as_intervention():
    """Verify strict category segregation:
    1. An investigation capability can NEVER be selected as an intervention.
    2. A corrective capability can NEVER be selected as an investigation to resolve an evidence gap."""
    # 1. ActionRegistry discovery enforcement
    dataset_investigations = ActionRegistry.find_investigations_for_domain("dataset")
    for action_def in dataset_investigations:
        assert action_def.category in ("INVESTIGATION", "HYBRID"), f"Action {action_def.action_name} has invalid category {action_def.category}"
        assert action_def.category != "CORRECTIVE"

    corrective_actions = ActionRegistry.find_corrective_actions(domain="dataset", component="dataset")
    for action_def in corrective_actions:
        assert action_def.category in ("CORRECTIVE", "HYBRID"), f"Action {action_def.action_name} has invalid category {action_def.category}"
        assert action_def.category != "INVESTIGATION"

    # 2. Specifically verify that SIMULATE_ROLLBACK is never returned for investigations
    investigation_names = [a.action_name for a in ActionRegistry.find_investigations_for_domain("dataset")]
    assert ActionType.SIMULATE_ROLLBACK.value not in investigation_names
    assert "PURGE_INFRA_CACHE" not in investigation_names

    # 3. Specifically verify that VALIDATE_DATA is never returned for corrective interventions
    corrective_names = [a.action_name for a in ActionRegistry.find_corrective_actions(domain="dataset")]
    assert ActionType.VALIDATE_DATA.value not in corrective_names
    assert "INSPECT_INFRA_CACHE" not in corrective_names


# ===========================================================================
# TEST 9: Missing Verification Criteria Results in INCONCLUSIVE (No Invented Thresholds)
# ===========================================================================
def test_09_missing_verification_criteria_results_in_inconclusive_state(active_session_and_dataset, db):
    """Verify that if scenario, mission, and registered action provide no verification criteria,
    the system safely transitions to INCONCLUSIVE / VERIFICATION_CRITERIA_UNAVAILABLE
    rather than fabricating an arbitrary recovery threshold."""
    session_id, dataset_id, version_id = active_session_and_dataset

    # 1. Register a corrective action with NO default verification criteria
    ActionRegistry.register_action(ActionDefinition(
        action_name="CUSTOM_UNMONITORED_ACTION",
        category="CORRECTIVE",
        target_component="legacy_subsystem",
        domain="legacy",
        risk="LOW",
        cost="LOW",
        reversibility=True,
        authorization_level=GovernanceLevel.LEVEL_2_SAFE_INTERVENTION,
        default_verification_criteria={}  # No criteria defined!
    ))

    # 2. Create mission with NO scenario
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id
    )
    mission = MissionService.create_mission(db, req)

    # Verify _resolve_verification_criteria returns empty dict, NOT arbitrary thresholds
    resolved = MissionCoordinatorEngine._resolve_verification_criteria(
        mission=mission,
        action_def=ActionRegistry.get_action_definition("CUSTOM_UNMONITORED_ACTION")
    )
    assert resolved == {}, "Fallback must be empty dict, not fabricated numerical thresholds!"

    # 3. Propose and execute the unmonitored intervention
    iv_specialist = get_specialist_instance(SpecialistAgentType.INTERVENTION_VERIFICATION)
    proposal = iv_specialist.propose_intervention(
        db=db,
        mission=mission,
        objective="Execute unmonitored action",
        target="legacy_subsystem",
        action_type="CUSTOM_UNMONITORED_ACTION",
        parameters={},
        verification_criteria={}
    )
    iv_specialist.execute_authorized_intervention(db, mission, proposal.intervention_id)

    # 4. Step Coordinator: Must evaluate to INCONCLUSIVE, NOT PASSED or FAILED
    step_res = MissionCoordinatorEngine.step(db, mission.id)

    assert step_res.action_type == "VERIFICATION_INCONCLUSIVE"
    assert step_res.result_summary["verification_result"] == "INCONCLUSIVE"
    assert "No measurable criteria" in step_res.result_summary["details"]
    # Mission must NOT be marked resolved without criteria
    assert mission.status != MissionStatus.RESOLVED

