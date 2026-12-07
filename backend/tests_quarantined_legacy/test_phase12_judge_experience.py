import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.core.database import SessionLocal
from app.models.auth import User, Role, UserRole, RoleName
from app.models.session import Session as SessionModel
from app.models.dataset import Dataset, DatasetVersion
from app.models.evidence import EvidenceObject
from app.models.quality import QualityResult
from app.models.agent import AgentExecution, AgentRun, AgentRunStatus
from app.models.base import PipelineStage, ReliabilityTier
from app.services.auth_service import AuthService
from app.services.evidence_service import EvidenceService

client = TestClient(app)

@pytest.fixture
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@pytest.fixture
def test_users(db_session: Session):
    """Create two distinct users with analyst roles for IDOR testing."""
    import uuid
    email_alice = f"alice_{uuid.uuid4().hex[:6]}@aura.local"
    email_bob = f"bob_{uuid.uuid4().hex[:6]}@aura.local"

    # Register Alice
    r_alice = client.post("/api/v1/auth/register", json={
        "email": email_alice,
        "password": "Password123!",
        "full_name": "Analyst Alice",
        "role": "ANALYST"
    })
    user_alice_data = r_alice.json()
    u1 = db_session.query(User).filter(User.id == user_alice_data["id"]).first()

    l_alice = client.post("/api/v1/auth/login", json={
        "email": email_alice,
        "password": "Password123!"
    })
    token_alice = l_alice.json()["access_token"]

    # Register Bob
    r_bob = client.post("/api/v1/auth/register", json={
        "email": email_bob,
        "password": "Password123!",
        "full_name": "Analyst Bob",
        "role": "ANALYST"
    })
    user_bob_data = r_bob.json()
    u2 = db_session.query(User).filter(User.id == user_bob_data["id"]).first()

    l_bob = client.post("/api/v1/auth/login", json={
        "email": email_bob,
        "password": "Password123!"
    })
    token_bob = l_bob.json()["access_token"]

    return {
        "alice": {"user": u1, "token": token_alice, "headers": {"Authorization": f"Bearer {token_alice}"}},
        "bob": {"user": u2, "token": token_bob, "headers": {"Authorization": f"Bearer {token_bob}"}}
    }

def _create_version(db: Session, dataset_id: str, row_count: int = 100, col_count: int = 4, ver_num: int = 1):
    ver = DatasetVersion(
        dataset_id=dataset_id,
        version_number=ver_num,
        original_filename="test_dataset.csv",
        storage_path="mock/storage/path.parquet",
        file_hash_sha256="0" * 64,
        row_count=row_count,
        col_count=col_count,
        file_size_bytes=4096
    )
    db.add(ver)
    db.commit()
    return ver

def _record_test_ev(db, dataset_id, dataset_version_id, source_stage, operation, source_columns, computation_method, parameters, sample_size, result, population_size=None, reliability_tier=ReliabilityTier.STRONG, limitations=None):
    return EvidenceService.record_evidence(
        db=db,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        source_stage=source_stage,
        operation=operation,
        source_columns=source_columns,
        computation_method=computation_method,
        parameters=parameters,
        sample_size=sample_size,
        population_size=population_size or sample_size,
        result=result,
        reliability_tier=reliability_tier,
        limitations=limitations or []
    )

def test_session_overview_truthful_empty_state(db_session: Session, test_users):
    """Verify newly created session returns truthful lifecycle states (NOT_EVALUATED) and no fake zeros."""
    alice = test_users["alice"]
    session_obj = SessionModel(user_id=alice["user"].id)
    db_session.add(session_obj)
    db_session.commit()

    res = client.get(f"/api/v1/sessions/{session_obj.id}/overview", headers=alice["headers"])
    assert res.status_code == 200, res.text
    data = res.json()

    assert data["session_id"] == session_obj.id
    assert data["active_dataset_id"] is None
    assert data["quality_state"] == "NOT_EVALUATED"
    assert data["health_score"] is None
    assert data["health_rating"] is None
    assert data["features_state"] == "NOT_EVALUATED"
    assert data["features_count"] is None
    assert data["ml_state"] == "NOT_EVALUATED"
    assert data["models_trained_count"] is None
    assert data["decision_state"] == "NOT_EVALUATED"
    assert data["decisions_count"] is None
    assert data["report_state"] == "NOT_EVALUATED"
    assert data["reports_count"] is None
    assert data["agents_executed_count"] == 0
    assert data["evidence_verified_count"] == 0
    assert len(data["key_findings"]) == 0
    assert data["last_investigation"] is None

def test_session_overview_populated_state(db_session: Session, test_users):
    """Verify session with real computations reports exact database counts and structured findings without confidence."""
    alice = test_users["alice"]
    session_obj = SessionModel(user_id=alice["user"].id)
    db_session.add(session_obj)
    db_session.commit()

    ds = Dataset(name="Test Judge Dataset", session_id=session_obj.id)
    db_session.add(ds)
    db_session.commit()

    ver = _create_version(db_session, ds.id, row_count=1000, col_count=8, ver_num=1)

    session_obj.active_dataset_id = ds.id
    session_obj.active_dataset_version_id = ver.id
    db_session.commit()

    # Record Quality Result
    q_res = QualityResult(
        dataset_version_id=ver.id,
        health_score=88.5,
        rule_scores_json=[{"rule": "missing_values", "score": 100}],
        issues_json=[],
        summary_metrics_json={"completeness": 1.0}
    )
    db_session.add(q_res)

    # Record Evidence
    ev1 = _record_test_ev(
        db=db_session,
        dataset_id=ds.id,
        dataset_version_id=ver.id,
        source_stage=PipelineStage.QUALITY,
        operation="QUALITY_AUDIT",
        source_columns=["col_a", "col_b"],
        computation_method="deterministic_rule_audit",
        parameters={"threshold": 0.05},
        sample_size=1000,
        result={"health_score": 88.5, "passed": True},
        reliability_tier=ReliabilityTier.STRONG,
        limitations=["Evaluated on offline batch; dynamic updates pending."]
    )

    ev2 = _record_test_ev(
        db=db_session,
        dataset_id=ds.id,
        dataset_version_id=ver.id,
        source_stage=PipelineStage.ANALYTICS,
        operation="CORRELATION_MATRIX",
        source_columns=["col_a", "col_b"],
        computation_method="pearson_correlation",
        parameters={"method": "pearson"},
        sample_size=1000,
        result={"correlations": {"col_a": {"col_b": 0.842}, "col_b": {"col_a": 0.842}}},
        reliability_tier=ReliabilityTier.STRONG,
        limitations=["Linear association only; does not imply causal link."]
    )

    # Record Agent Execution & Run
    execution = AgentExecution(
        session_id=session_obj.id,
        dataset_id=ds.id,
        dataset_version_id=ver.id,
        user_id=alice["user"].id,
        intent="AUTONOMOUS_INVESTIGATION",
        goal_description="Investigate dataset quality and strong linear drivers.",
        overall_status="COMPLETED",
        plan_json={
            "is_adaptive": True,
            "final_stop_condition": "OBJECTIVE_RESOLVED",
            "decisions_log": [
                {"decision_type": "EXECUTE_STEP", "next_agent_type": "quality"},
                {"decision_type": "EXECUTE_STEP", "next_agent_type": "analytics"},
                {"decision_type": "SKIP_STEP", "next_agent_type": "ml", "rationale": "ML not requested in goal."}
            ]
        }
    )
    db_session.add(execution)
    db_session.commit()

    run1 = AgentRun(
        execution_id=execution.id,
        step_id="step_1_quality",
        agent_type="quality",
        tool_name="audit_data_quality",
        rationale="Audit data quality integrity.",
        status=AgentRunStatus.COMPLETED.value,
        duration_ms=45.2,
        produced_evidence_ids_json=[ev1.id],
        produced_evidence_hashes_json=[ev1.result_hash_sha256],
        output_summary_json={"score": 88.5},
        limitations_json=[]
    )
    run2 = AgentRun(
        execution_id=execution.id,
        step_id="step_2_analytics",
        agent_type="analytics",
        tool_name="compute_correlation_matrix",
        rationale="Compute linear correlation coefficients.",
        status=AgentRunStatus.COMPLETED.value,
        duration_ms=62.8,
        produced_evidence_ids_json=[ev2.id],
        produced_evidence_hashes_json=[ev2.result_hash_sha256],
        output_summary_json={"r": 0.842},
        limitations_json=[]
    )
    db_session.add_all([run1, run2])
    db_session.commit()

    res = client.get(f"/api/v1/sessions/{session_obj.id}/overview", headers=alice["headers"])
    assert res.status_code == 200, res.text
    data = res.json()

    assert data["dataset_name"] == "Test Judge Dataset"
    assert data["version_number"] == 1
    assert data["row_count"] == 1000
    assert data["col_count"] == 8

    # Quality lifecycle state
    assert data["quality_state"] == "EVALUATED_PRESENT"
    assert data["health_score"] == 88.5
    assert data["health_rating"] == "EXCELLENT"

    # Agent runs & evidence count
    assert data["agents_executed_count"] == 2
    assert data["evidence_verified_count"] == 2

    # Key findings verification: Check NO numeric confidence score exists
    findings = data["key_findings"]
    assert len(findings) >= 2
    for f in findings:
        assert "confidence" not in f or f.get("confidence") is None
        assert f["category"] in ["DATA_QUALITY", "ANALYTICS", "PREDICTIVE_ML", "FEATURE_INTELLIGENCE", "DECISION_SUPPORT"]
        assert f["severity"] in ["INFO", "WARNING", "CRITICAL"]

    # Investigation summary
    inv = data["last_investigation"]
    assert inv is not None
    assert inv["execution_id"] == execution.id
    assert inv["overall_status"] == "COMPLETED"
    assert inv["total_steps"] == 2
    assert "quality" in inv["agents_executed"]
    assert "analytics" in inv["agents_executed"]
    assert "ml" in inv["agents_skipped"]
    assert inv["stop_condition"] == "OBJECTIVE_RESOLVED"

def test_evidence_explorer_single_lookup(db_session: Session, test_users):
    """Verify GET /evidence/{id} returns raw EvidenceObject with sha256 hash."""
    alice = test_users["alice"]
    session_obj = SessionModel(user_id=alice["user"].id)
    db_session.add(session_obj)
    db_session.commit()

    ds = Dataset(name="Evidence Test DS", session_id=session_obj.id)
    db_session.add(ds)
    db_session.commit()

    ver = _create_version(db_session, ds.id, row_count=50, col_count=2, ver_num=1)

    ev = _record_test_ev(
        db=db_session,
        dataset_id=ds.id,
        dataset_version_id=ver.id,
        source_stage=PipelineStage.ANALYTICS,
        operation="TEST_OP",
        source_columns=["col_a"],
        computation_method="exact_count",
        parameters={"param1": "val1"},
        sample_size=50,
        result={"count": 50},
        reliability_tier=ReliabilityTier.STRONG,
        limitations=["Test limitation"]
    )

    res = client.get(f"/api/v1/evidence/{ev.id}", headers=alice["headers"])
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["id"] == ev.id
    assert body["dataset_id"] == ds.id
    assert body["dataset_version_id"] == ver.id
    assert body["operation"] == "TEST_OP"
    assert body["result_hash_sha256"] == ev.result_hash_sha256
    assert len(body["result_hash_sha256"]) == 64
    assert body["sample_size"] == 50
    assert body["limitations_json"] == ["Test limitation"]

def test_evidence_explorer_idor_isolation(db_session: Session, test_users):
    """Verify that User B cannot access EvidenceObject or Evidence list from User A's session."""
    alice = test_users["alice"]
    bob = test_users["bob"]

    session_alice = SessionModel(user_id=alice["user"].id)
    db_session.add(session_alice)
    db_session.commit()

    ds = Dataset(name="Alice Private DS", session_id=session_alice.id)
    db_session.add(ds)
    db_session.commit()

    ver = _create_version(db_session, ds.id, row_count=100, col_count=3, ver_num=1)

    ev = _record_test_ev(
        db=db_session,
        dataset_id=ds.id,
        dataset_version_id=ver.id,
        source_stage=PipelineStage.QUALITY,
        operation="AUDIT",
        source_columns=["col_1"],
        computation_method="test",
        parameters={},
        sample_size=100,
        result={"secret": "confidential_finding"},
        reliability_tier=ReliabilityTier.STRONG
    )

    # Bob attempts to fetch Alice's evidence by ID -> HTTP 403 Forbidden
    res = client.get(f"/api/v1/evidence/{ev.id}", headers=bob["headers"])
    assert res.status_code == 403, f"Expected 403, got {res.status_code}: {res.text}"

    # Bob attempts to list evidence for Alice's session -> HTTP 403 Forbidden
    res_list = client.get(f"/api/v1/evidence?session_id={session_alice.id}", headers=bob["headers"])
    assert res_list.status_code == 403, f"Expected 403, got {res_list.status_code}: {res_list.text}"

    # Bob attempts to view Alice's session overview -> HTTP 403 Forbidden
    res_ov = client.get(f"/api/v1/sessions/{session_alice.id}/overview", headers=bob["headers"])
    assert res_ov.status_code == 403, f"Expected 403, got {res_ov.status_code}: {res_ov.text}"

def test_evidence_explorer_list_and_filter(db_session: Session, test_users):
    """Verify evidence listing and stage filtering."""
    alice = test_users["alice"]
    session_obj = SessionModel(user_id=alice["user"].id)
    db_session.add(session_obj)
    db_session.commit()

    ds = Dataset(name="Filter DS", session_id=session_obj.id)
    db_session.add(ds)
    db_session.commit()

    ver = _create_version(db_session, ds.id, row_count=10, col_count=1, ver_num=1)

    _record_test_ev(
        db=db_session,
        dataset_id=ds.id,
        dataset_version_id=ver.id,
        source_stage=PipelineStage.QUALITY,
        operation="QUAL_1",
        source_columns=["x"],
        computation_method="m",
        parameters={},
        sample_size=10,
        result={"a": 1}
    )

    _record_test_ev(
        db=db_session,
        dataset_id=ds.id,
        dataset_version_id=ver.id,
        source_stage=PipelineStage.ANALYTICS,
        operation="ANA_1",
        source_columns=["x"],
        computation_method="m",
        parameters={},
        sample_size=10,
        result={"b": 2}
    )

    # List all for session
    res = client.get(f"/api/v1/evidence?session_id={session_obj.id}", headers=alice["headers"])
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 2

    # Filter by source_stage
    res_filtered = client.get(f"/api/v1/evidence?session_id={session_obj.id}&source_stage=ANALYTICS", headers=alice["headers"])
    assert res_filtered.status_code == 200
    data_filtered = res_filtered.json()
    assert data_filtered["total"] == 1
    assert data_filtered["items"][0]["operation"] == "ANA_1"

def test_replay_preserves_execution_state_and_read_only_invariant(db_session: Session, test_users):
    """Verify Replay Reconstructs Persisted State Without Re-Executing Computation or Mutating Evidence."""
    alice = test_users["alice"]
    session_obj = SessionModel(user_id=alice["user"].id)
    db_session.add(session_obj)
    db_session.commit()

    ds = Dataset(name="Replay Invariant DS", session_id=session_obj.id)
    db_session.add(ds)
    db_session.commit()

    ver = _create_version(db_session, ds.id, row_count=200, col_count=4, ver_num=1)

    ev = _record_test_ev(
        db=db_session,
        dataset_id=ds.id,
        dataset_version_id=ver.id,
        source_stage=PipelineStage.ANALYTICS,
        operation="REPLAY_EVIDENCE_PROBE",
        source_columns=["c1"],
        computation_method="test_method",
        parameters={"seed": 42},
        sample_size=200,
        result={"probe_metric": 99.4},
        reliability_tier=ReliabilityTier.STRONG
    )
    initial_ev_hash = ev.result_hash_sha256

    execution = AgentExecution(
        session_id=session_obj.id,
        dataset_id=ds.id,
        dataset_version_id=ver.id,
        user_id=alice["user"].id,
        intent="AUTONOMOUS_INVESTIGATION",
        goal_description="Replay invariant probe test.",
        overall_status="COMPLETED",
        plan_json={
            "is_adaptive": True,
            "final_stop_condition": "OBJECTIVE_RESOLVED",
            "active_hypotheses": [
                {
                    "hypothesis_id": "hyp_probe",
                    "statement": "Probe statement for trajectory.",
                    "status": "SUPPORTED",
                    "target_columns": ["c1"],
                    "supporting_evidence_ids": [ev.id],
                    "refuting_evidence_ids": []
                }
            ],
            "decisions_log": [
                {
                    "decision_type": "EXECUTE_STEP",
                    "next_agent_type": "analytics",
                    "decision_basis": {"reason": "Verify metric probe."}
                }
            ]
        }
    )
    db_session.add(execution)
    db_session.commit()

    run = AgentRun(
        execution_id=execution.id,
        step_id="step_replay_1",
        agent_type="analytics",
        tool_name="test_tool",
        rationale="Initial execution rationale.",
        status=AgentRunStatus.COMPLETED.value,
        duration_ms=50.0,
        produced_evidence_ids_json=[ev.id],
        produced_evidence_hashes_json=[initial_ev_hash],
        output_summary_json={"result": "valid"}
    )
    db_session.add(run)
    db_session.commit()

    # Capture initial database state
    ev_count_before = db_session.query(EvidenceObject).count()
    run_count_before = db_session.query(AgentRun).count()
    exec_count_before = db_session.query(AgentExecution).count()

    # Call Replay Endpoint
    res = client.get(f"/api/v1/agents/executions/{execution.id}/replay", headers=alice["headers"])
    assert res.status_code == 200, res.text
    replay_data = res.json()

    # Verify trajectory reconstruction
    assert replay_data["execution_id"] == execution.id
    assert replay_data["total_steps"] == 1
    assert replay_data["is_adaptive"] is True
    assert replay_data["stop_condition"] == "OBJECTIVE_RESOLVED"
    assert len(replay_data["hypotheses"]) == 1
    assert replay_data["hypotheses"][0]["statement"] == "Probe statement for trajectory."
    assert len(replay_data["steps"]) == 1
    assert replay_data["steps"][0]["produced_evidence_hashes"] == [initial_ev_hash]
    assert replay_data["steps"][0]["decision_basis"] == {"reason": "Verify metric probe."}

    # Verify READ-ONLY INVARIANT: Replay must NOT create evidence, runs, or executions
    ev_count_after = db_session.query(EvidenceObject).count()
    run_count_after = db_session.query(AgentRun).count()
    exec_count_after = db_session.query(AgentExecution).count()

    assert ev_count_after == ev_count_before, "Replay mutated EvidenceObjects count!"
    assert run_count_after == run_count_before, "Replay mutated AgentRun count!"
    assert exec_count_after == exec_count_before, "Replay mutated AgentExecution count!"

    # Verify evidence hash is strictly unchanged
    refreshed_ev = db_session.query(EvidenceObject).filter(EvidenceObject.id == ev.id).first()
    assert refreshed_ev.result_hash_sha256 == initial_ev_hash

def test_technical_audit_no_secrets(db_session: Session, test_users):
    """Verify overview technical audit does not expose passwords, API keys, or tokens."""
    alice = test_users["alice"]
    session_obj = SessionModel(user_id=alice["user"].id)
    db_session.add(session_obj)
    db_session.commit()

    res = client.get(f"/api/v1/sessions/{session_obj.id}/overview", headers=alice["headers"])
    assert res.status_code == 200
    data = res.json()

    audit = data["technical_audit"]
    assert audit["runtime_agents_count"] == 11
    assert len(audit["core_principles"]) == 5
    assert "AGENTS COORDINATE." in audit["core_principles"]
    assert "ENGINES COMPUTE." in audit["core_principles"]
    assert "EVIDENCE PROVES." in audit["core_principles"]
    assert "LLM EXPLAINS." in audit["core_principles"]
    assert "HUMANS DECIDE." in audit["core_principles"]

    raw_text = res.text.lower()
    for forbidden in ["password", "secret_key", "jwt_secret", "gemini_api_key", "bearer"]:
        assert f'"{forbidden}"' not in raw_text, f"Potential secret exposure in overview: {forbidden}"
