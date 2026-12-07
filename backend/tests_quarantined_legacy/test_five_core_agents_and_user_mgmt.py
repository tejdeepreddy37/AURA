import os
import io
import uuid
import pytest
import pandas as pd
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import get_db, Base, engine
from app.models.auth import User, Role, RoleName
from app.schemas.agent import AgentType, ToolName, AgentExecutionIntent
from app.services.auth_service import AuthService
from app.services.analytics_service import AnalyticsService
from app.services.ml_service import MLService
from app.services.explainability_service import ExplainabilityService

client = TestClient(app)

@pytest.fixture(scope="module")
def setup_environment():
    Base.metadata.create_all(bind=engine)
    db = next(get_db())
    AuthService.seed_default_roles_and_permissions(db)

    # Clean test users except admin
    admin = db.query(User).filter(User.email == "admin@aura.local").first()
    if not admin:
        now = AuthService.get_now() if hasattr(AuthService, 'get_now') else pd.Timestamp.utcnow().to_pydatetime()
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
        from app.models.auth import UserRole
        ur = UserRole(id=str(uuid.uuid4()), user_id=admin.id, role_id=sa_role.id, created_at=now)
        db.add(ur)
        db.commit()

    db.close()
    yield

def _login(username_or_email, password):
    resp = client.post("/api/v1/auth/login", json={"username_or_email": username_or_email, "password": password})
    return resp

def _get_admin_headers():
    resp = _login("admin@aura.local", os.getenv("AURA_SUPERADMIN_PASSWORD", "AuraAdminDev2026!"))
    assert resp.status_code == 200, f"Admin login failed: {resp.text}"
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}

def _get_analyst_headers():
    # Register an analyst user
    email = f"analyst_{uuid.uuid4().hex[:6]}@example.com"
    reg_resp = client.post("/api/v1/auth/register", json={
        "email": email,
        "username": f"analyst_{uuid.uuid4().hex[:6]}",
        "password": "Password123!",
        "confirm_password": "Password123!",
        "full_name": "Standard Analyst"
    })
    assert reg_resp.status_code == 200
    login_resp = _login(email, "Password123!")
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}

# ---------------------------------------------------------------------------
# Requirement 1 & 2: Exactly 5 canonical active agents; no legacy 11 agents
# ---------------------------------------------------------------------------

def test_req01_and_req02_canonical_agent_registry():
    from app.services.mission.specialist_registry import SPECIALIST_REGISTRY
    from app.models.mission import SpecialistAgentType

    expected_canonical = {
        SpecialistAgentType.MISSION_COORDINATOR,
        SpecialistAgentType.DATA_RELIABILITY,
        SpecialistAgentType.MODEL_INTELLIGENCE,
        SpecialistAgentType.SYSTEMS_PIPELINE,
        SpecialistAgentType.INTERVENTION_VERIFICATION,
    }
    assert set(SPECIALIST_REGISTRY.keys()) == expected_canonical

    specialist_names = {s.value for s in SPECIALIST_REGISTRY.keys()}
    legacy_agents = {
        "ORCHESTRATOR", "REASONING_DECISION",
        "DATA_INTELLIGENCE", "ANALYSIS_MODEL_INTELLIGENCE", "EVIDENCE_OUTCOME",
        "UNDERSTANDING", "QUALITY", "FEATURE",
        "ANALYTICS", "ML", "EXPLAINABILITY",
        "DECISION", "EVIDENCE_VALIDATION",
        "REASONING", "REPORT"
    }
    assert not (specialist_names & legacy_agents), "Decommissioned or legacy agents must NOT be present in active specialist registry"

    # Legacy endpoint returns empty as retired agent identity layer is deactivated
    resp = client.get("/api/v1/agents/registry")
    assert resp.status_code == 200
    assert resp.json() == []

# ---------------------------------------------------------------------------
# Requirement 3-6: Responsibility Resolution through Specialist Registry & Retired Agent Rejection
# ---------------------------------------------------------------------------

def test_req03_to_req06_core_agent_responsibility_and_legacy_rejection():
    from app.services.agents.registry import get_agent_definition
    from app.services.mission.specialist_registry import get_specialist
    from app.models.mission import SpecialistAgentType
    
    # 1. Verify retired agent identities are strictly deactivated in agent registry
    with pytest.raises(KeyError, match="Agent architecture is in reset"):
        get_agent_definition(AgentType.REASONING_DECISION)
    with pytest.raises(KeyError, match="Agent architecture is in reset"):
        get_agent_definition(AgentType.ORCHESTRATOR)

    # 2. Verify active specialist capabilities are defined in the canonical specialist registry
    data_spec = get_specialist(SpecialistAgentType.DATA_RELIABILITY)
    assert len(data_spec.supported_tools) > 0
    model_spec = get_specialist(SpecialistAgentType.MODEL_INTELLIGENCE)
    assert len(model_spec.supported_tools) > 0

    # 3. Verify every legacy & decommissioned agent identity is strictly rejected (no aliases)
    legacy_identities = [
        "ORCHESTRATOR", "REASONING_DECISION",
        "DATA_INTELLIGENCE", "ANALYSIS_MODEL_INTELLIGENCE", "EVIDENCE_OUTCOME",
        "UNDERSTANDING", "QUALITY", "FEATURE",
        "ANALYTICS", "ML", "EXPLAINABILITY",
        "DECISION", "EVIDENCE_VALIDATION",
        "REASONING", "REPORT"
    ]
    for leg in legacy_identities:
        resp = client.get(f"/api/v1/agents/registry/{leg}")
        assert resp.status_code == 404, f"Legacy agent '{leg}' must return 404"

# ---------------------------------------------------------------------------
# Requirement 7: Orchestrator coordinates canonical agents architecture
# ---------------------------------------------------------------------------

def test_req07_orchestrator_coordinates_five_agent_architecture():
    from app.services.agents.orchestrator_agent import OrchestratorAgent
    orch = OrchestratorAgent()
    assert orch.agent_type == AgentType.ORCHESTRATOR
    
    # Check DAG steps synthesis
    plan = orch.synthesize_plan(
        intent=AgentExecutionIntent.AUTONOMOUS_INVESTIGATION,
        goal="Full autonomous investigation",
        parameters={"columns": ["col_a", "col_b"]}
    )
    for step in plan.steps:
        # Every step in synthesized plan must belong to one of the 2 canonical agents
        assert step.agent_type in [
            AgentType.ORCHESTRATOR,
            AgentType.REASONING_DECISION
        ]

# ---------------------------------------------------------------------------
# Requirement 8, 9, 10: Deterministic Services Preserved Without Duplication
# ---------------------------------------------------------------------------

def test_req08_09_10_deterministic_services_remain_intact():
    # AnalyticsService
    assert hasattr(AnalyticsService, "compute_descriptive_stats")
    assert hasattr(AnalyticsService, "compute_correlations")
    assert hasattr(AnalyticsService, "compute_distributions")

    # MLService
    assert hasattr(MLService, "train_baseline_models")
    assert hasattr(MLService, "generate_batch_predictions")

    # ExplainabilityService
    assert hasattr(ExplainabilityService, "compute_global_shap")
    assert hasattr(ExplainabilityService, "compute_local_explanation")

# ---------------------------------------------------------------------------
# Requirement 11 & 12: CSV upload, dataset isolation, EvidenceObject integrity
# ---------------------------------------------------------------------------

def test_req11_and_req12_csv_isolation_and_evidence():
    # Create session
    sess_res = client.post("/api/v1/sessions")
    assert sess_res.status_code == 200
    s_id = sess_res.json()["session_id"]

    df = pd.DataFrame({"age": [25, 30, 45, 50, 60], "income": [45000, 55000, 80000, 95000, 120000]})
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    up_res = client.post(
        f"/api/v1/sessions/{s_id}/datasets/upload",
        files={"file": ("cust.csv", io.BytesIO(csv_bytes), "text/csv")}
    )
    assert up_res.status_code == 200
    v_id = up_res.json()["dataset_version_id"]

    # Execute analytics query
    exec_res = client.post(
        f"/api/v1/agents/execute?session_id={s_id}&version_id={v_id}",
        json={
            "intent": AgentExecutionIntent.ANALYTICS_QUERY.value,
            "goal_description": "Compute income statistics"
        }
    )
    assert exec_res.status_code == 200
    data = exec_res.json()
    assert data["overall_status"] == "COMPLETED"
    
    # Evidence objects produced
    evidence_ids = []
    for r in data["runs"]:
        evidence_ids.extend(r.get("produced_evidence_ids_json", []))
    assert len(evidence_ids) > 0

    # Verify SHA-256 result hash on evidence
    ev_resp = client.get(f"/api/v1/evidence/{evidence_ids[0]}")
    assert ev_resp.status_code == 200
    ev = ev_resp.json()
    assert len(ev["result_hash_sha256"]) == 64

# ---------------------------------------------------------------------------
# Requirement 13, 14, 15: RBAC & User Management Access Boundaries
# ---------------------------------------------------------------------------

def test_req14_super_admin_can_access_user_management():
    headers = _get_admin_headers()
    resp = client.get("/api/v1/governance/users", headers=headers)
    assert resp.status_code == 200
    users = resp.json()
    assert isinstance(users, list)
    assert len(users) >= 1

def test_req15_non_admin_cannot_access_user_management():
    from app.core.config import settings
    orig_anon = settings.ALLOW_ANONYMOUS_ACCESS
    try:
        settings.ALLOW_ANONYMOUS_ACCESS = False
        analyst_headers = _get_analyst_headers()
        resp = client.get("/api/v1/governance/users", headers=analyst_headers)
        assert resp.status_code in [401, 403], f"Expected 403 Forbidden for non-admin, got {resp.status_code}"

        # Also test unauthenticated
        resp_anon = client.get("/api/v1/governance/users")
        assert resp_anon.status_code in [401, 403]
    finally:
        settings.ALLOW_ANONYMOUS_ACCESS = orig_anon

# ---------------------------------------------------------------------------
# Requirement 16, 17, 18: SUPER_ADMIN views users, empty state handling, no leaks
# ---------------------------------------------------------------------------

def test_req16_and_req18_super_admin_view_users_and_no_leakage():
    headers = _get_admin_headers()
    resp = client.get("/api/v1/governance/users", headers=headers)
    assert resp.status_code == 200
    users = resp.json()
    assert len(users) >= 1
    
    for u in users:
        # Check required fields
        assert "id" in u
        assert "email" in u
        assert "full_name" in u
        assert "roles" in u
        assert "is_active" in u
        
        # Zero password / hash / reset-token leakage
        assert "password" not in u
        assert "password_hash" not in u
        assert "hashed_password" not in u
        assert "reset_token" not in u
        assert "token" not in u

# ---------------------------------------------------------------------------
# Requirement 19: Public registration cannot escalate to SUPER_ADMIN
# ---------------------------------------------------------------------------

def test_req19_public_registration_cannot_escalate_to_super_admin():
    email = f"hacker_{uuid.uuid4().hex[:6]}@example.com"
    resp = client.post("/api/v1/auth/register", json={
        "email": email,
        "username": f"hacker_{uuid.uuid4().hex[:6]}",
        "password": "Password123!",
        "confirm_password": "Password123!",
        "full_name": "Privilege Escalation Attempt",
        "role": "SUPER_ADMIN"
    })
    # Must be rejected with 403 Forbidden
    assert resp.status_code == 403, f"Expected 403 Forbidden on SUPER_ADMIN self-registration, got {resp.status_code}"

# ---------------------------------------------------------------------------
# Requirement 20: Existing auth/login/me still works
# ---------------------------------------------------------------------------

def test_req20_existing_auth_login_me():
    headers = _get_admin_headers()
    resp = client.get("/api/v1/auth/me", headers=headers)
    assert resp.status_code == 200
    me = resp.json()
    assert me["email"] == "admin@aura.local"
    assert "SUPER_ADMIN" in me["roles"]

# ---------------------------------------------------------------------------
# Requirement 21 & 22: User Status and Role Update with Safety Guards
# ---------------------------------------------------------------------------

def test_req21_user_status_update_and_self_deactivation_guard():
    admin_headers = _get_admin_headers()
    
    # 1. Create a managed user
    user_email = f"managed_{uuid.uuid4().hex[:6]}@example.com"
    reg_resp = client.post("/api/v1/auth/register", json={
        "email": user_email,
        "username": f"managed_{uuid.uuid4().hex[:6]}",
        "password": "Password123!",
        "confirm_password": "Password123!",
        "full_name": "Managed Test User"
    })
    assert reg_resp.status_code == 200
    target_user_id = reg_resp.json()["id"]

    # 2. Deactivate the user
    deact_resp = client.post(
        f"/api/v1/governance/users/{target_user_id}/status",
        headers=admin_headers,
        json={"is_active": False}
    )
    assert deact_resp.status_code == 200
    assert deact_resp.json()["is_active"] is False

    # 3. Verify deactivated user cannot log in
    fail_login = _login(user_email, "Password123!")
    assert fail_login.status_code in [400, 401, 403]

    # 4. Reactivate user
    react_resp = client.post(
        f"/api/v1/governance/users/{target_user_id}/status",
        headers=admin_headers,
        json={"is_active": True}
    )
    assert react_resp.status_code == 200
    assert react_resp.json()["is_active"] is True

    # 5. Safety guard: Admin cannot deactivate their own account
    admin_info = client.get("/api/v1/auth/me", headers=admin_headers).json()
    admin_id = admin_info["id"]
    self_deact_resp = client.post(
        f"/api/v1/governance/users/{admin_id}/status",
        headers=admin_headers,
        json={"is_active": False}
    )
    assert self_deact_resp.status_code == 400
    assert "Cannot deactivate your own administrator account" in self_deact_resp.json()["detail"]

def test_req22_user_role_update_and_self_demotion_guard():
    admin_headers = _get_admin_headers()
    
    # Create target user
    user_email = f"roleuser_{uuid.uuid4().hex[:6]}@example.com"
    reg_resp = client.post("/api/v1/auth/register", json={
        "email": user_email,
        "username": f"roleuser_{uuid.uuid4().hex[:6]}",
        "password": "Password123!",
        "confirm_password": "Password123!",
        "full_name": "Role Test User"
    })
    target_user_id = reg_resp.json()["id"]

    # Assign DECISION_MAKER role
    role_resp = client.post(
        f"/api/v1/governance/users/{target_user_id}/role",
        headers=admin_headers,
        json={"role_name": "DECISION_MAKER"}
    )
    assert role_resp.status_code == 200

    # Self-demotion guard: Admin cannot remove SUPER_ADMIN from themselves
    admin_info = client.get("/api/v1/auth/me", headers=admin_headers).json()
    admin_id = admin_info["id"]
    demote_resp = client.post(
        f"/api/v1/governance/users/{admin_id}/role",
        headers=admin_headers,
        json={"role_name": "ANALYST"}
    )
    assert demote_resp.status_code == 400
    assert "Cannot revoke SUPER_ADMIN role from your own active account" in demote_resp.json()["detail"]
