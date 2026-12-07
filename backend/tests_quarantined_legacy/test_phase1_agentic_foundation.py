import pytest
import uuid
from app.core.database import SessionLocal
from app.models.session import Session
from app.models.dataset import Dataset, DatasetVersion
from app.models.mission import (
    Mission,
    Hypothesis,
    MissionStatus,
    OperationalStateEnum,
    HypothesisStatus,
    SpecialistAgentType,
    ActionType,
    GovernanceLevel,
    InterventionLifecycle,
    VerificationResultStatus,
    InvestigationRequestModel,
    EvidenceReportModel,
    InterventionModel,
    VerificationModel,
    ReplanEvent,
    SandboxStateModel
)
from app.services.mission.mission_service import MissionService
from app.services.mission.hypothesis_store import HypothesisStore
from app.services.mission.evidence_store import EvidenceStoreService
from app.services.mission.action_registry import ActionRegistry
from app.services.mission.governance_service import GovernancePolicyEngine
from app.services.mission.verification_engine import VerificationEngine
from app.services.mission.operational_sandbox import OperationalSandbox
from app.services.mission.audit_trail_service import MissionAuditTrail
from app.schemas.mission import (
    MissionCreateRequest,
    InvestigationRequest,
    EvidenceReport,
    InterventionProposal,
    VerificationResult
)

@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()

@pytest.fixture
def test_mission(db):
    sess = Session(id=f"sess_{uuid.uuid4().hex[:12]}")
    db.add(sess)
    db.flush()

    ds = Dataset(id=f"ds_{uuid.uuid4().hex[:12]}", session_id=sess.id, name="Test DS")
    db.add(ds)
    db.flush()

    ver = DatasetVersion(
        id=f"ver_{uuid.uuid4().hex[:12]}",
        dataset_id=ds.id,
        version_number=1,
        original_filename="test.csv",
        storage_path="/tmp/test.csv",
        file_hash_sha256="a" * 64,
        row_count=100,
        col_count=5,
        file_size_bytes=1024
    )
    db.add(ver)
    db.commit()

    req = MissionCreateRequest(
        session_id=sess.id,
        dataset_id=ds.id,
        dataset_version_id=ver.id,
        title="Foundation Unit Test Mission"
    )
    mission = MissionService.create_mission(db, req)
    return mission


# 1. Mission creation
def test_mission_creation(test_mission, db):
    assert test_mission.id.startswith("mis_")
    assert test_mission.status == MissionStatus.ACTIVE
    assert test_mission.operational_state == OperationalStateEnum.DEGRADED
    assert test_mission.action_budget == 10
    assert test_mission.actions_used == 0


# 2. Hypothesis creation & update
def test_hypothesis_creation_and_update(test_mission, db):
    hyps = HypothesisStore.get_hypotheses_for_mission(db, test_mission.id)
    assert len(hyps) == 3

    updated = HypothesisStore.update_hypothesis_status(
        db=db,
        mission_id=test_mission.id,
        hypothesis_id="H1",
        new_status=HypothesisStatus.SUPPORTED,
        supporting_evidence_id="ev_test_123"
    )
    assert updated.status == HypothesisStatus.SUPPORTED
    assert "ev_test_123" in updated.supporting_evidence


# 3. Evidence creation and cryptographic hash
def test_evidence_creation(test_mission, db):
    evidence = EvidenceStoreService.record_investigation_evidence(
        db=db,
        dataset_id=test_mission.dataset_id,
        dataset_version_id=test_mission.dataset_version_id,
        operation="TEST_DETERMINISTIC_OP",
        source_agent=SpecialistAgentType.DATA_RELIABILITY.value,
        source_tool="VALIDATE_DATA",
        computation_method="UnitTest.deterministic_math",
        parameters={"metric": "test"},
        result={"value": 42.0},
        sample_size=100
    )
    assert evidence.id.startswith("ev_")
    assert len(evidence.result_hash_sha256) == 64  # Valid SHA-256
    assert evidence.provenance_json["deterministic_execution"] is True


# 4. Investigation request validation (Pydantic contracts)
def test_investigation_request_contract():
    req = InvestigationRequest(
        mission_id="mis_123",
        target_agent=SpecialistAgentType.DATA_RELIABILITY,
        hypothesis_id="H1",
        objective="Validate missingness",
        tool_name="VALIDATE_DATA",
        rationale="Testing H1",
        expected_evidence_type="QUALITY_METRICS"
    )
    assert req.requester_agent == SpecialistAgentType.MISSION_COORDINATOR
    assert req.target_agent == SpecialistAgentType.DATA_RELIABILITY


# 5. Intervention lifecycle
def test_intervention_lifecycle(test_mission, db):
    int_model = InterventionModel(
        mission_id=test_mission.id,
        proposing_agent=SpecialistAgentType.INTERVENTION_VERIFICATION,
        objective="Replay pipeline transformation",
        target="transformation",
        action_type=ActionType.REPLAY_PIPELINE,
        parameters_json={"version": "v1"},
        preconditions_json={"pipeline_exists": True},
        expected_effect="Test",
        authorization_level=GovernanceLevel.LEVEL_2_SAFE_INTERVENTION,
        execution_status=InterventionLifecycle.PROPOSED,
        actual_outcome_json={}
    )
    db.add(int_model)
    db.commit()
    assert int_model.execution_status == InterventionLifecycle.PROPOSED

    int_model.execution_status = InterventionLifecycle.EXECUTED
    db.commit()
    assert int_model.execution_status == InterventionLifecycle.EXECUTED


# 6. Policy enforcement & authorization
def test_policy_enforcement(test_mission, db):
    decision = GovernancePolicyEngine.evaluate_intervention(
        mission=test_mission,
        intervention_id="int_policy_test",
        action_type=ActionType.SIMULATE_ROLLBACK,
        parameters={},
        preconditions={"target_exists": True}
    )
    assert decision.authorized is True
    assert decision.governance_level == GovernanceLevel.LEVEL_2_SAFE_INTERVENTION


# 7. Unauthorized action rejection
def test_unauthorized_action_rejection(test_mission, db):
    # Precondition failure
    decision = GovernancePolicyEngine.evaluate_intervention(
        mission=test_mission,
        intervention_id="int_policy_reject",
        action_type=ActionType.SIMULATE_ROLLBACK,
        parameters={},
        preconditions={"target_exists": False}
    )
    assert decision.authorized is False
    assert "Precondition failed" in decision.reason


# 8. Verification lifecycle
def test_verification_lifecycle(test_mission, db):
    int_model = InterventionModel(
        id=f"int_ver_{uuid.uuid4().hex[:8]}",
        mission_id=test_mission.id,
        proposing_agent=SpecialistAgentType.INTERVENTION_VERIFICATION,
        objective="Test intervention",
        target="transformation",
        action_type=ActionType.REPLAY_PIPELINE,
        parameters_json={},
        preconditions_json={},
        expected_effect="Test",
        authorization_level=GovernanceLevel.LEVEL_2_SAFE_INTERVENTION,
        execution_status=InterventionLifecycle.EXECUTED,
        actual_outcome_json={}
    )
    db.add(int_model)
    db.commit()

    ver = VerificationEngine.verify_intervention(
        db=db,
        mission=test_mission,
        intervention_id=int_model.id,
        criteria={"error_rate": {"op": "<=", "value": 0.50}}
    )
    assert ver.result in (VerificationResultStatus.PASSED, VerificationResultStatus.FAILED)
    assert len(ver.evidence_ids_json) > 0


# 9. Replan events
def test_replan_event_creation(test_mission, db):
    replan = ReplanEvent(
        mission_id=test_mission.id,
        trigger_event="VERIFICATION_FAILED",
        reason="Target threshold not achieved",
        failed_intervention_id="int_123",
        recommended_focus="MODEL"
    )
    db.add(replan)
    db.commit()
    assert replan.id.startswith("rep_")
    assert replan.trigger_event == "VERIFICATION_FAILED"


# 10. Audit events
def test_audit_events_trail(test_mission, db):
    MissionAuditTrail.record_event(
        db=db,
        mission_id=test_mission.id,
        event_type="POLICY_CHECKED",
        session_id=test_mission.session_id,
        action_status="SUCCESS",
        agent_type=SpecialistAgentType.MISSION_COORDINATOR.value,
        details={"check": "passed"}
    )
    events = MissionAuditTrail.get_events_for_mission(db, test_mission.id)
    assert any(e.event_type == "POLICY_CHECKED" for e in events)


# 11. Mission state transitions
def test_mission_state_transitions(test_mission, db):
    test_mission.operational_state = OperationalStateEnum.INVESTIGATING
    db.commit()
    assert test_mission.operational_state == OperationalStateEnum.INVESTIGATING

    test_mission.operational_state = OperationalStateEnum.INTERVENING
    db.commit()
    assert test_mission.operational_state == OperationalStateEnum.INTERVENING


# 12. Mission isolation
def test_mission_isolation_check(db):
    s_a = Session(id=f"sess_a_{uuid.uuid4().hex[:8]}")
    s_b = Session(id=f"sess_b_{uuid.uuid4().hex[:8]}")
    db.add(s_a)
    db.add(s_b)
    db.commit()

    m_a = MissionService.create_mission(db, MissionCreateRequest(
        session_id=s_a.id, dataset_id="ds_a", dataset_version_id="ver_a"
    ))
    m_b = MissionService.create_mission(db, MissionCreateRequest(
        session_id=s_b.id, dataset_id="ds_b", dataset_version_id="ver_b"
    ))

    HypothesisStore.update_hypothesis_status(db, m_a.id, "H1", HypothesisStatus.SUPPORTED)
    m_b_h1 = HypothesisStore.get_hypothesis(db, m_b.id, "H1")
    assert m_b_h1.status == HypothesisStatus.ACTIVE, "Mission B hypothesis must remain ACTIVE regardless of Mission A."


# 13. Persistence & reload
def test_persistence_and_reload(test_mission, db):
    mission_id = test_mission.id
    # Re-fetch from fresh query
    reloaded = db.query(Mission).filter(Mission.id == mission_id).first()
    assert reloaded is not None
    assert reloaded.id == mission_id
    assert len(reloaded.hypotheses) == 3


# 14. Action registry enforcement
def test_action_registry_enforcement(test_mission, db):
    assert ActionRegistry.is_action_registered(ActionType.VALIDATE_DATA.value) is True
    assert ActionRegistry.is_action_registered(ActionType.SIMULATE_ROLLBACK.value) is True
    assert ActionRegistry.is_action_registered("UNREGISTERED_DANGEROUS_ACTION") is False


# 15. Sandbox state changes
def test_sandbox_state_changes(test_mission, db):
    sandbox = OperationalSandbox.get_or_create_sandbox(db, test_mission)
    before, after, changes = OperationalSandbox.apply_intervention(
        db=db,
        mission_id=test_mission.id,
        action_type=ActionType.REPLAY_PIPELINE,
        parameters={"pipeline_version": "v1"}
    )
    assert changes["pipeline_replayed"] == "v1"
    assert len(sandbox.execution_history) >= 2
