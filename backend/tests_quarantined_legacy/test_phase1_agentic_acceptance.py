import pytest
import pandas as pd
from fastapi.testclient import TestClient
from app.main import app
from app.core.database import SessionLocal
from app.models.mission import (
    MissionStatus,
    OperationalStateEnum,
    HypothesisStatus,
    SpecialistAgentType,
    ActionType
)
from app.services.mission.mission_service import MissionService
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
def active_session_and_dataset():
    res = client.post("/api/v1/sessions").json()
    session_id = res["session_id"]

    df = pd.DataFrame({
        "feat_a": [1.1, 2.2, 3.3, 4.4, 5.5] * 20,
        "feat_b": [10, 20, 30, 40, 50] * 20,
        "decision_label": [0, 1, 0, 1, 0] * 20
    })
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    upload_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/upload",
        files={"file": ("operational_feed.csv", csv_bytes, "text/csv")},
        data={"dataset_name": "Operational Ingest Feed"}
    )
    assert upload_res.status_code == 200
    info = upload_res.json()
    return session_id, info["dataset_id"], info["dataset_version_id"]


def test_agentic_acceptance_scenario_1_transformation_regression(active_session_and_dataset, db):
    """E2E Acceptance Test for Scenario 1: Pipeline Transformation Logic Defect.
    
    Proves state-dependent progression:
    Event -> Observe -> H1 Tested (Weakened) -> H3 Tested (Supported) -> 
    Intervention (Rollback V2->V1) -> Verification (Passed) -> Mission RESOLVED.
    """
    session_id, dataset_id, version_id = active_session_and_dataset

    # 1. Mission Creation (Degraded operational state, hypotheses H1, H2, H3 initialized)
    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        title="Acceptance Scenario 1: Transformation Regression",
        scenario_id="SCENARIO_TRANSFORMATION_REGRESSION"
    )
    mission = MissionService.create_mission(db, req)
    assert mission.status == MissionStatus.ACTIVE
    assert mission.operational_state == OperationalStateEnum.DEGRADED

    # STEP 1: Coordinator chooses Data Reliability investigation to test H1
    step1 = client.post(f"/api/v1/missions/{mission.id}/step").json()
    assert step1["action_type"] == "INVESTIGATION"
    assert step1["selected_agent"] == SpecialistAgentType.DATA_RELIABILITY.value
    assert step1["tool_or_action_name"] == ActionType.VALIDATE_DATA.value
    assert len(step1["evidence_ids_produced"]) == 1
    # Evidence shows data is normal -> H1 is weakened
    assert "H1" in step1["hypotheses_updated"]

    # STEP 2: Coordinator shifts to Systems Pipeline to test H3 (because H1 was weakened)
    step2 = client.post(f"/api/v1/missions/{mission.id}/step").json()
    assert step2["action_type"] == "INVESTIGATION"
    assert step2["selected_agent"] == SpecialistAgentType.SYSTEMS_PIPELINE.value
    assert step2["tool_or_action_name"] == ActionType.COMPARE_PIPELINE_VERSIONS.value
    assert len(step2["evidence_ids_produced"]) == 1
    # Evidence shows mismatch in V2 normalization -> H3 is supported
    assert "H3" in step2["hypotheses_updated"]

    # STEP 3: With H3 supported, Coordinator determines intervention is justified!
    step3 = client.post(f"/api/v1/missions/{mission.id}/step").json()
    assert step3["action_type"] == "INTERVENTION"
    assert step3["selected_agent"] == SpecialistAgentType.INTERVENTION_VERIFICATION.value
    assert step3["tool_or_action_name"] == ActionType.SIMULATE_ROLLBACK.value
    assert step3["operational_state"] == OperationalStateEnum.INTERVENING.value

    # STEP 4: Independent verification evaluates recovery criteria
    step4 = client.post(f"/api/v1/missions/{mission.id}/step").json()
    assert step4["action_type"] == "VERIFICATION"
    assert step4["selected_agent"] == SpecialistAgentType.INTERVENTION_VERIFICATION.value
    assert step4["result_summary"]["verification_result"] == "PASSED"
    assert step4["mission_status"] == MissionStatus.RESOLVED.value
    assert step4["operational_state"] == OperationalStateEnum.HEALTHY.value

    # Verify audit trail contains complete structured chain
    audit_resp = client.get(f"/api/v1/missions/{mission.id}/audit-trail").json()
    event_types = [e["event_type"] for e in audit_resp]
    assert "MISSION_CREATED" in event_types
    assert "INVESTIGATION_REQUESTED" in event_types
    assert "INVESTIGATION_COMPLETED" in event_types
    assert "HYPOTHESIS_UPDATED" in event_types
    assert "INTERVENTION_PROPOSED" in event_types
    assert "INTERVENTION_EXECUTED" in event_types
    assert "VERIFICATION_STARTED" in event_types
    assert "VERIFICATION_COMPLETED" in event_types
    assert "MISSION_RESOLVED" in event_types


def test_agentic_acceptance_scenario_2_input_data_corruption(active_session_and_dataset, db):
    """E2E Acceptance Test for Scenario 2: Upstream Sensor Data Corruption.
    
    Proves trajectory BIFURCATION:
    Because data is corrupted, H1 is SUPPORTED on Step 1.
    Systems & Model agents are completely skipped.
    Coordinator immediately intervenes on data, restores health, and verifies recovery.
    """
    session_id, dataset_id, version_id = active_session_and_dataset

    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        title="Acceptance Scenario 2: Input Data Corruption",
        scenario_id="SCENARIO_INPUT_DATA_CORRUPTION"
    )
    mission = MissionService.create_mission(db, req)

    # STEP 1: Coordinator investigates data quality
    step1 = client.post(f"/api/v1/missions/{mission.id}/step").json()
    assert step1["action_type"] == "INVESTIGATION"
    assert step1["selected_agent"] == SpecialistAgentType.DATA_RELIABILITY.value
    # In Scenario 2, severe data corruption is detected! H1 becomes SUPPORTED!
    assert "H1" in step1["hypotheses_updated"]

    m_info = client.get(f"/api/v1/missions/{mission.id}").json()
    h1 = next(h for h in m_info["hypotheses"] if h["id"] == "H1")
    assert h1["status"] == HypothesisStatus.SUPPORTED.value

    # STEP 2: Coordinator immediately proposes intervention on data!
    # Systems Agent was SKIPPED!
    step2 = client.post(f"/api/v1/missions/{mission.id}/step").json()
    assert step2["action_type"] == "INTERVENTION"
    assert step2["selected_agent"] == SpecialistAgentType.INTERVENTION_VERIFICATION.value

    # STEP 3: Verification
    step3 = client.post(f"/api/v1/missions/{mission.id}/step").json()
    assert step3["action_type"] == "VERIFICATION"
    assert step3["mission_status"] == MissionStatus.RESOLVED.value


def test_agentic_acceptance_scenario_3_failed_intervention_triggers_replan(active_session_and_dataset, db):
    """E2E Acceptance Test for Verification Failure & Replanning Loop.
    
    Proves that when an intervention fails verification, the system does NOT blindly repeat:
    1. Verification fails.
    2. REPLAN is triggered.
    3. Audit event emitted.
    4. Mission returns to INVESTIGATING.
    """
    session_id, dataset_id, version_id = active_session_and_dataset

    req = MissionCreateRequest(
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_version_id=version_id,
        scenario_id="SCENARIO_TRANSFORMATION_REGRESSION"
    )
    mission = MissionService.create_mission(db, req)

    # Step 1: Tests data -> weakens H1
    client.post(f"/api/v1/missions/{mission.id}/step")

    # Manually inject an unsuccessful intervention with strict impossible criteria
    unsuccessful_int = client.post(
        f"/api/v1/missions/{mission.id}/interventions",
        json={
            "action_type": ActionType.SIMULATE_ROLLBACK.value,
            "target": "model",
            "parameters": {"target_component": "model", "target_version": "v99"},
            "preconditions": {"target_version_exists": True}
        }
    ).json()

    # Verify criteria will fail because decision_quality is still degraded
    step_ver = client.post(f"/api/v1/missions/{mission.id}/step").json()
    assert step_ver["action_type"] == "REPLAN"
    assert step_ver["result_summary"]["verification_result"] == "FAILED"
    assert step_ver["operational_state"] == OperationalStateEnum.INVESTIGATING.value

    # Check that REPLAN_TRIGGERED audit event is present
    audit_resp = client.get(f"/api/v1/missions/{mission.id}/audit-trail").json()
    replan_events = [e for e in audit_resp if e["event_type"] == "REPLAN_TRIGGERED"]
    assert len(replan_events) >= 1
