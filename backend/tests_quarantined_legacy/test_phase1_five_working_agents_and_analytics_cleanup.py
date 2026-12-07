import os
import io
import uuid
import pytest
import pandas as pd
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import get_db, Base, engine
from app.models.auth import User, Role, RoleName, UserRole
from app.models.evidence import EvidenceObject
from app.schemas.agent import (
    AgentType, ToolName, AgentExecutionIntent, AgentExecutionStatus, ExecutionStepPlan
)
from app.services.auth_service import AuthService
from app.services.analytics_service import AnalyticsService
from app.services.ml_service import MLService
from app.services.explainability_service import ExplainabilityService
from app.services.agents.core_agents import (
    ReasoningDecisionAgent
)
from app.services.agents.orchestrator_agent import OrchestratorAgent
from app.services.agents.tool_registry import execute_tool
from app.models.dataset import DatasetVersion

client = TestClient(app)

@pytest.fixture(scope="module")
def setup_data():
    Base.metadata.create_all(bind=engine)
    db = next(get_db())
    AuthService.seed_default_roles_and_permissions(db)

    admin = db.query(User).filter(User.email == "admin@aura.local").first()
    if not admin:
        now = pd.Timestamp.utcnow().to_pydatetime()
        admin = User(
            id=str(uuid.uuid4()),
            email="admin@aura.local",
            username="admin",
            password_hash=AuthService.get_password_hash(os.getenv("AURA_SUPERADMIN_PASSWORD", "AuraAdminDev2026!")),
            full_name="System Administrator",
            is_active=True,
            is_verified=True,
            created_at=now,
            updated_at=now
        )
        db.add(admin)
        db.flush()
        sa_role = db.query(Role).filter(Role.name == RoleName.SUPER_ADMIN.value).first()
        ur = UserRole(id=str(uuid.uuid4()), user_id=admin.id, role_id=sa_role.id, created_at=now)
        db.add(ur)
        db.commit()

    sess_res = client.post("/api/v1/sessions", json={"name": "Phase1 Verification Session"})
    assert sess_res.status_code == 200
    session_id = sess_res.json()["session_id"]

    df = pd.DataFrame({
        "customer_id": [101, 102, 103, 104, 105, 106, 107, 108, 109, 110],
        "monthly_charge": [45.5, 60.0, 75.2, 80.0, 95.5, 50.0, 65.0, 70.0, 85.0, 90.0],
        "tenure_months": [12, 24, 6, 36, 48, 18, 30, 10, 40, 52],
        "churn": [0, 0, 1, 0, 1, 0, 0, 1, 0, 1]
    })
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    up_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/upload",
        files={"file": ("customers.csv", io.BytesIO(csv_bytes), "text/csv")}
    )
    assert up_res.status_code == 200
    version_id = up_res.json()["dataset_version_id"]

    db.close()
    return {
        "session_id": session_id,
        "version_id": version_id,
        "admin_id": admin.id
    }

def test_01_registry_has_exact_five_agents_and_no_legacy():
    from app.services.mission.specialist_registry import SPECIALIST_REGISTRY
    from app.models.mission import SpecialistAgentType

    expected = {
        SpecialistAgentType.MISSION_COORDINATOR,
        SpecialistAgentType.DATA_RELIABILITY,
        SpecialistAgentType.MODEL_INTELLIGENCE,
        SpecialistAgentType.SYSTEMS_PIPELINE,
        SpecialistAgentType.INTERVENTION_VERIFICATION
    }
    assert set(SPECIALIST_REGISTRY.keys()) == expected

    legacy_names = {
        "ORCHESTRATOR", "REASONING_DECISION",
        "DATA_INTELLIGENCE", "ANALYSIS_MODEL_INTELLIGENCE", "EVIDENCE_OUTCOME",
        "UNDERSTANDING", "QUALITY", "FEATURE", "ANALYTICS",
        "ML", "EXPLAINABILITY", "DECISION", "EVIDENCE_VALIDATION",
        "REASONING", "REPORT"
    }
    specialist_names = {s.value for s in SPECIALIST_REGISTRY.keys()}
    assert not (specialist_names & legacy_names), "No decommissioned/legacy agents permitted in active specialist registry"

    resp = client.get("/api/v1/agents/registry")
    assert resp.status_code == 200
    assert resp.json() == []

def test_02_orchestrator_agent_routes_and_records_trace(setup_data):
    session_id = setup_data["session_id"]
    version_id = setup_data["version_id"]

    res = client.post(
        f"/api/v1/agents/execute?session_id={session_id}&version_id={version_id}",
        json={
            "intent": AgentExecutionIntent.ANALYTICS_QUERY.value,
            "goal_description": "Analyze monthly charge distribution and statistical moments"
        }
    )
    assert res.status_code == 200
    data = res.json()
    assert data["overall_status"] == "COMPLETED"
    assert "id" in data
    assert len(data["runs"]) >= 2

    step_agents = [r["agent_type"] for r in data["runs"]]
    for agent_str in step_agents:
        assert agent_str in ["ORCHESTRATOR", "REASONING_DECISION"]

    for r in data["runs"]:
        assert r["status"] == "COMPLETED"
        assert r["duration_ms"] >= 0
        assert len(r["rationale"]) > 0

def test_03_data_intelligence_agent_real_execution(setup_data):
    db = next(get_db())
    version = db.query(DatasetVersion).filter(DatasetVersion.id == setup_data["version_id"]).first()
    agent = OrchestratorAgent()

    # Tool 1: PROFILE_DATASET
    step_profile = ExecutionStepPlan(
        step_id="step_prof",
        agent_type=AgentType.ORCHESTRATOR,
        tool_name=ToolName.PROFILE_DATASET,
        rationale="Profile column types and dimensions",
        parameters={},
        dependencies=[]
    )
    res_prof = agent._dispatch_step(db, setup_data["session_id"], version, step_profile)
    assert res_prof.status == "SUCCESS"
    assert res_prof.output_summary["total_rows"] == 10
    assert res_prof.output_summary["total_columns"] == 4
    assert "monthly_charge" in res_prof.output_summary["numeric_columns"]
    assert len(res_prof.output_summary["target_candidates"]) > 0

    # Tool 2: RUN_QUALITY_AUDIT
    step_qa = ExecutionStepPlan(
        step_id="step_qa",
        agent_type=AgentType.ORCHESTRATOR,
        tool_name=ToolName.RUN_QUALITY_AUDIT,
        rationale="Audit completeness and consistency rules",
        parameters={},
        dependencies=[]
    )
    res_qa = agent._dispatch_step(db, setup_data["session_id"], version, step_qa)
    assert res_qa.status == "SUCCESS"
    assert "overall_health_score" in res_qa.output_summary
    assert res_qa.output_summary["rules_evaluated"] > 0
    assert len(res_qa.produced_evidence_ids) > 0

    # Tool 3: ANALYZE_FEATURE_CANDIDATES
    step_feat = ExecutionStepPlan(
        step_id="step_feat",
        agent_type=AgentType.ORCHESTRATOR,
        tool_name=ToolName.ANALYZE_FEATURE_CANDIDATES,
        rationale="Assess feature candidate transforms",
        parameters={},
        dependencies=[]
    )
    res_feat = agent._dispatch_step(db, setup_data["session_id"], version, step_feat)
    assert res_feat.status == "SUCCESS"
    assert "numeric_features" in res_feat.output_summary
    assert "target_column" in res_feat.output_summary

    db.close()

def test_04_analysis_model_intelligence_agent_real_execution(setup_data):
    db = next(get_db())
    version = db.query(DatasetVersion).filter(DatasetVersion.id == setup_data["version_id"]).first()
    agent = OrchestratorAgent()

    # Tool 1: COMPUTE_DESCRIPTIVE_STATS
    step_stats = ExecutionStepPlan(
        step_id="step_stats",
        agent_type=AgentType.ORCHESTRATOR,
        tool_name=ToolName.COMPUTE_DESCRIPTIVE_STATS,
        rationale="Compute deterministic statistics",
        parameters={"columns": ["monthly_charge", "tenure_months"]},
        dependencies=[]
    )
    res_stats = agent._dispatch_step(db, setup_data["session_id"], version, step_stats)
    assert res_stats.status == "SUCCESS"
    assert "numeric_stats" in res_stats.output_summary
    mc_stats = res_stats.output_summary["numeric_stats"]["monthly_charge"]
    assert "mean" in mc_stats
    assert "median" in mc_stats
    assert mc_stats["mean"] == 71.62

    # Tool 2: COMPUTE_CORRELATIONS
    step_corr = ExecutionStepPlan(
        step_id="step_corr",
        agent_type=AgentType.ORCHESTRATOR,
        tool_name=ToolName.COMPUTE_CORRELATIONS,
        rationale="Compute Pearson correlations",
        parameters={"columns": ["monthly_charge", "tenure_months"]},
        dependencies=[]
    )
    res_corr = agent._dispatch_step(db, setup_data["session_id"], version, step_corr)
    assert res_corr.status == "SUCCESS"
    assert "matrix" in res_corr.output_summary or "pairs" in res_corr.output_summary or "columns" in res_corr.output_summary

    # Tool 3: TRAIN_BASELINE_MODELS
    step_train = ExecutionStepPlan(
        step_id="step_train",
        agent_type=AgentType.ORCHESTRATOR,
        tool_name=ToolName.TRAIN_BASELINE_MODELS,
        rationale="Train baseline model on target churn",
        parameters={
            "target_column": "churn",
            "feature_columns": ["monthly_charge", "tenure_months"]
        },
        dependencies=[]
    )
    res_train = agent._dispatch_step(db, setup_data["session_id"], version, step_train)
    assert res_train.status == "SUCCESS"
    assert "experiment_id" in res_train.output_summary
    assert res_train.output_summary["task_type"] == "BINARY_CLASSIFICATION"
    assert res_train.output_summary["model_algorithm"] == "RandomForestClassifier"
    assert len(res_train.produced_evidence_ids) > 0

    # Tool 4: COMPUTE_GLOBAL_SHAP
    step_shap = ExecutionStepPlan(
        step_id="step_shap",
        agent_type=AgentType.ORCHESTRATOR,
        tool_name=ToolName.COMPUTE_GLOBAL_SHAP,
        rationale="Compute SHAP feature importance",
        parameters={},
        dependencies=[]
    )
    res_shap = agent._dispatch_step(db, setup_data["session_id"], version, step_shap)
    assert res_shap.status == "SUCCESS"
    assert "feature_importances" in res_shap.output_summary

    db.close()

def test_05_reasoning_decision_agent_real_execution(setup_data):
    db = next(get_db())
    version = db.query(DatasetVersion).filter(DatasetVersion.id == setup_data["version_id"]).first()
    agent = ReasoningDecisionAgent()

    # Tool 1: GENERATE_GROUNDED_REASONING
    step_reason = ExecutionStepPlan(
        step_id="step_reason",
        agent_type=AgentType.REASONING_DECISION,
        tool_name=ToolName.GENERATE_GROUNDED_REASONING,
        rationale="Synthesize grounded reasoning strictly derived from evidence",
        parameters={"query": "Summarize customer tenure and charge patterns"},
        dependencies=[]
    )
    res_reason = agent.execute_step(db, setup_data["session_id"], version, step_reason)
    assert res_reason.status == "SUCCESS"
    assert "reasoning_output" in res_reason.output_summary
    assert res_reason.output_summary["grounded"] is True

    # Tool 2: EVALUATE_DECISION_FRAMEWORK
    step_decision = ExecutionStepPlan(
        step_id="step_decision",
        agent_type=AgentType.REASONING_DECISION,
        tool_name=ToolName.EVALUATE_DECISION_FRAMEWORK,
        rationale="Evaluate strategic decision options",
        parameters={
            "criteria": [
                {"name": "CostReduction", "weight": 0.6, "direction": "MINIMIZE"},
                {"name": "CustomerSatisfaction", "weight": 0.4, "direction": "MAXIMIZE"}
            ],
            "options": [
                {"name": "Option_A", "metrics": {"CostReduction": 40.0, "CustomerSatisfaction": 75.0}},
                {"name": "Option_B", "metrics": {"CostReduction": 70.0, "CustomerSatisfaction": 60.0}}
            ]
        },
        dependencies=[]
    )
    res_decision = agent.execute_step(db, setup_data["session_id"], version, step_decision)
    assert res_decision.status == "SUCCESS"
    assert "decision_id" in res_decision.output_summary
    assert "pareto_summary" in res_decision.output_summary
    assert "risk_summary" in res_decision.output_summary

    db.close()

def test_06_evidence_outcome_agent_real_execution(setup_data):
    db = next(get_db())
    version = db.query(DatasetVersion).filter(DatasetVersion.id == setup_data["version_id"]).first()
    agent = OrchestratorAgent()

    # Tool 1: VALIDATE_EVIDENCE_INTEGRITY
    step_val = ExecutionStepPlan(
        step_id="step_val",
        agent_type=AgentType.ORCHESTRATOR,
        tool_name=ToolName.VALIDATE_EVIDENCE_INTEGRITY,
        rationale="Validate cryptographic hashes of evidence objects",
        parameters={},
        dependencies=[]
    )
    res_val = agent._dispatch_step(db, setup_data["session_id"], version, step_val)
    assert res_val.status == "SUCCESS"
    assert res_val.output_summary["total_evidence_checked"] > 0
    assert res_val.output_summary["all_valid"] is True
    for h in res_val.produced_evidence_hashes:
        assert len(h) == 64

    # Tool 2: COMPILE_EXECUTIVE_REPORT
    step_rep = ExecutionStepPlan(
        step_id="step_rep",
        agent_type=AgentType.ORCHESTRATOR,
        tool_name=ToolName.COMPILE_EXECUTIVE_REPORT,
        rationale="Compile evidence-backed executive report",
        parameters={"title": "Phase 1 Final Executive Report"},
        dependencies=[]
    )
    res_rep = agent._dispatch_step(db, setup_data["session_id"], version, step_rep)
    assert res_rep.status == "SUCCESS"
    assert "report_id" in res_rep.output_summary
    assert res_rep.output_summary["total_claims"] > 0

    db.close()

def test_07_analytics_backend_services_and_endpoints_preserved(setup_data):
    session_id = setup_data["session_id"]
    version_id = setup_data["version_id"]

    # Verify overview endpoint
    r_ov = client.get(f"/api/v1/sessions/{session_id}/datasets/{version_id}/analytics/overview")
    assert r_ov.status_code == 200
    ov_data = r_ov.json()
    assert ov_data["row_count"] == 10
    assert ov_data["col_count"] == 4
    assert ov_data["evidence_hash"] is not None

    # Verify descriptive statistics endpoint
    r_desc = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{version_id}/analytics/descriptive",
        json={"columns": ["monthly_charge", "tenure_months"]}
    )
    assert r_desc.status_code == 200
    desc_data = r_desc.json()
    assert "numeric_stats" in desc_data
    assert len(desc_data["numeric_stats"]) == 2
    assert desc_data["evidence_hash"] is not None

    # Verify correlations endpoint
    r_corr = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{version_id}/analytics/correlation",
        json={"columns": ["monthly_charge", "tenure_months"]}
    )
    assert r_corr.status_code == 200
    corr_data = r_corr.json()
    assert "matrix" in corr_data
    assert "top_pairs" in corr_data
    assert corr_data["evidence_hash"] is not None
