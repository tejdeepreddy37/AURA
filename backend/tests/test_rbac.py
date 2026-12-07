import uuid
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings
from app.services.auth_service import hash_password, verify_password, create_jwt_token, decode_jwt_token

client = TestClient(app)

def test_password_hashing_and_verification():
    raw = "SecurePassword2026!"
    hashed = hash_password(raw)
    assert hashed.startswith("pbkdf2_sha256$")
    assert verify_password(raw, hashed) is True
    assert verify_password("WrongPassword", hashed) is False

def test_jwt_generation_and_decoding():
    payload = {"sub": "user-123", "email": "test@aura.local", "roles": ["ANALYST"]}
    token = create_jwt_token(payload)
    decoded = decode_jwt_token(token)
    assert decoded["sub"] == "user-123"
    assert decoded["email"] == "test@aura.local"
    assert "exp" in decoded

def test_auth_login_superadmin():
    response = client.post("/api/v1/auth/login", json={
        "email": "admin@aura.local",
        "password": settings.DEFAULT_SUPERADMIN_PASSWORD
    })
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "SUPER_ADMIN" in data["roles"]
    assert "user:manage" in data["permissions"]

def test_auth_register_and_login_analyst():
    email = f"analyst_{uuid.uuid4().hex[:8]}@aura.local"
    resp = client.post("/api/v1/auth/register", json={
        "email": email,
        "password": "Password123!",
        "full_name": "Data Analyst One",
        "role": "ANALYST"
    })
    assert resp.status_code == 200
    user_data = resp.json()
    assert user_data["email"] == email
    assert "ANALYST" in user_data["roles"]
    
    # Login
    login_resp = client.post("/api/v1/auth/login", json={
        "email": email,
        "password": "Password123!"
    })
    assert login_resp.status_code == 200
    assert "access_token" in login_resp.json()

def test_rbac_permission_hierarchy():
    email = f"viewer_{uuid.uuid4().hex[:8]}@aura.local"
    viewer_resp = client.post("/api/v1/auth/register", json={
        "email": email,
        "password": "Password123!",
        "full_name": "Viewer One",
        "role": "VIEWER"
    })
    assert viewer_resp.status_code == 200
    viewer_token = client.post("/api/v1/auth/login", json={
        "email": email,
        "password": "Password123!"
    }).json()["access_token"]
    
    # Viewer trying to manage users should be rejected with 403
    gov_resp = client.get("/api/v1/governance/users", headers={
        "Authorization": f"Bearer {viewer_token}"
    })
    assert gov_resp.status_code == 403

def test_auth_security_edge_cases():
    # 1. Wrong password -> 401
    resp = client.post("/api/v1/auth/login", json={
        "email": "admin@aura.local",
        "password": "WrongPassword123!"
    })
    assert resp.status_code == 401
    
    # 2. Malformed token -> 401
    resp = client.get("/api/v1/governance/users", headers={
        "Authorization": "Bearer not.a.valid.jwt.token"
    })
    assert resp.status_code == 401
    
    # 3. Invalid signature -> 401
    valid_token = create_jwt_token({"sub": "some_user", "email": "fake@aura.local"})
    parts = valid_token.split('.')
    fake_token = f"{parts[0]}.{parts[1]}.invalidsignaturehash123"
    resp = client.get("/api/v1/governance/users", headers={
        "Authorization": f"Bearer {fake_token}"
    })
    assert resp.status_code == 401
    
    # 4. Expired token -> 401
    from datetime import timedelta
    expired_token = create_jwt_token({"sub": "admin_id", "email": "admin@aura.local"}, expires_delta=timedelta(seconds=-3600))
    resp = client.get("/api/v1/governance/users", headers={
        "Authorization": f"Bearer {expired_token}"
    })
    assert resp.status_code == 401

def test_role_tampering_rejected():
    email = f"tamper_viewer_{uuid.uuid4().hex[:8]}@aura.local"
    reg_res = client.post("/api/v1/auth/register", json={
        "email": email,
        "password": "Password123!",
        "full_name": "Viewer Tamper",
        "role": "VIEWER"
    })
    user_id = reg_res.json()["id"]
    
    # Token with valid signature but claims roles=["SUPER_ADMIN"]
    forged_token = create_jwt_token({"sub": user_id, "email": email, "roles": ["SUPER_ADMIN"]})
    
    # System must check DB roles, rejecting user management
    resp = client.get("/api/v1/governance/users", headers={
        "Authorization": f"Bearer {forged_token}"
    })
    assert resp.status_code == 403

def test_four_standard_roles_matrix():
    roles_res = client.get("/api/v1/governance/roles")
    assert roles_res.status_code == 200
    role_names = {r["name"] for r in roles_res.json()}
    expected_roles = {"SUPER_ADMIN", "OPERATOR", "ANALYST", "DECISION_MAKER", "VIEWER"}
    assert expected_roles.issubset(role_names)

def test_registration_governance_and_role_escalation():
    from app.core.config import settings
    # 1. Attempting to self-register as SUPER_ADMIN must be rejected with 403
    resp_super = client.post("/api/v1/auth/register", json={
        "email": f"hacker_{uuid.uuid4().hex[:6]}@aura.local",
        "password": "Password123!",
        "full_name": "Privilege Escalation Attempt",
        "role": "SUPER_ADMIN"
    })
    assert resp_super.status_code == 403
    assert "SUPER_ADMIN role cannot be self-assigned" in resp_super.json()["detail"]

    # 2. When public registration is disabled, any registration attempt is rejected with 403
    orig_setting = settings.ALLOW_PUBLIC_REGISTRATION
    try:
        settings.ALLOW_PUBLIC_REGISTRATION = False
        resp_disabled = client.post("/api/v1/auth/register", json={
            "email": f"user_{uuid.uuid4().hex[:6]}@aura.local",
            "password": "Password123!",
            "full_name": "Standard User",
            "role": "ANALYST"
        })
        assert resp_disabled.status_code == 403
        assert "Public registration is disabled" in resp_disabled.json()["detail"]
    finally:
        settings.ALLOW_PUBLIC_REGISTRATION = orig_setting

def test_cross_user_direct_session_hijacking_and_idor_protection():
    # 1. Register User A and User B
    email_a = f"usera_sess_{uuid.uuid4().hex[:6]}@aura.local"
    email_b = f"userb_sess_{uuid.uuid4().hex[:6]}@aura.local"
    
    client.post("/api/v1/auth/register", json={"email": email_a, "password": "Password123!", "full_name": "User A", "role": "ANALYST"})
    client.post("/api/v1/auth/register", json={"email": email_b, "password": "Password123!", "full_name": "User B", "role": "ANALYST"})
    
    token_a = client.post("/api/v1/auth/login", json={"email": email_a, "password": "Password123!"}).json()["access_token"]
    token_b = client.post("/api/v1/auth/login", json={"email": email_b, "password": "Password123!"}).json()["access_token"]
    
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}
    
    # 2. User A creates Session A
    sess_a = client.post("/api/v1/sessions", headers=headers_a).json()["session_id"]
    
    # 3. User B attempts direct session hijacking on Session A:
    idor_sess = client.get(f"/api/v1/sessions/{sess_a}", headers=headers_b)
    assert idor_sess.status_code == 403
    assert idor_sess.json()["error_code"] == "FORBIDDEN"
    
    # 4. User A can access Session A
    assert client.get(f"/api/v1/sessions/{sess_a}", headers=headers_a).status_code == 200
    
    # 5. Unauthenticated request to User A Session is rejected
    assert client.get(f"/api/v1/sessions/{sess_a}").status_code == 401

def test_unauthenticated_request_cannot_bypass_auth_or_gain_superadmin():
    from app.core.config import settings
    
    # Explicitly ensure ALLOW_ANONYMOUS_ACCESS is True
    orig_anon = settings.ALLOW_ANONYMOUS_ACCESS
    try:
        settings.ALLOW_ANONYMOUS_ACCESS = True

        # 1. Unauthenticated request to user list MUST return 401 (never 200 or superadmin)
        res_users = client.get("/api/v1/governance/users")
        assert res_users.status_code == 401, f"Expected 401, got {res_users.status_code}: {res_users.text}"
        assert "Authentication credentials were not provided" in res_users.json()["detail"]

        # 2. Unauthenticated request to role assignment MUST return 401
        res_role = client.post("/api/v1/governance/users/any-user-id/role", json={"role_name": "SUPER_ADMIN"})
        assert res_role.status_code == 401, f"Expected 401, got {res_role.status_code}: {res_role.text}"
        assert "Authentication credentials were not provided" in res_role.json()["detail"]

        # 3. Unauthenticated request to audit logs MUST return 401
        res_audit = client.get("/api/v1/governance/audit-logs")
        assert res_audit.status_code == 401, f"Expected 401, got {res_audit.status_code}: {res_audit.text}"

        # 4. Unauthenticated request to /auth/me MUST return 401
        res_me = client.get("/api/v1/auth/me")
        assert res_me.status_code == 401, f"Expected 401, got {res_me.status_code}: {res_me.text}"

        # 5. Intended public session endpoint STILL permits unauthenticated creation
        res_session = client.post("/api/v1/sessions")
        assert res_session.status_code == 200
        assert res_session.json()["user_id"] is None
    finally:
        settings.ALLOW_ANONYMOUS_ACCESS = orig_anon

def test_login_cannot_create_or_promote_another_superadmin():
    from app.core.database import SessionLocal
    from app.models.auth import User, Role, UserRole, RoleName
    from sqlalchemy import select

    with SessionLocal() as db:
        admin_role = db.execute(select(Role).where(Role.name == RoleName.SUPER_ADMIN.value)).scalar_one()
        initial_sa_count = db.execute(
            select(User).join(UserRole, User.id == UserRole.user_id).where(UserRole.role_id == admin_role.id)
        ).scalars().all()
        assert len(initial_sa_count) >= 1, "Expected at least 1 existing SUPER_ADMIN fixture"

    # 1. Register a new user as ANALYST
    analyst_email = f"standard_{uuid.uuid4().hex[:6]}@aura.local"
    reg_resp = client.post("/api/v1/auth/register", json={
        "email": analyst_email,
        "password": "Password123!",
        "full_name": "Standard Analyst",
        "role": "ANALYST"
    })
    assert reg_resp.status_code == 200

    # 2. Log in with the newly registered analyst
    login_resp = client.post("/api/v1/auth/login", json={
        "email": analyst_email,
        "password": "Password123!"
    })
    assert login_resp.status_code == 200
    login_data = login_resp.json()
    
    # 3. Assert login did NOT promote this user to SUPER_ADMIN
    assert login_data["roles"] == ["ANALYST"]
    assert "SUPER_ADMIN" not in login_data["roles"]
    assert "user:manage" not in login_data["permissions"]

    # 4. Check DB directly: SUPER_ADMIN count must NOT have increased
    with SessionLocal() as db:
        sa_users_after = db.execute(
            select(User).join(UserRole, User.id == UserRole.user_id).where(UserRole.role_id == admin_role.id)
        ).scalars().all()
        assert len(sa_users_after) == len(initial_sa_count)

def test_login_in_zero_superadmin_database_never_creates_or_promotes_superadmin():
    """Verify that when the database has zero SUPER_ADMIN accounts, login never creates or promotes any SUPER_ADMIN."""
    from app.core.database import SessionLocal
    from app.models.auth import User, Role, UserRole, RoleName
    from sqlalchemy import select

    # 1. Register a test user
    test_email = f"zero_sa_user_{uuid.uuid4().hex[:6]}@aura.local"
    reg_res = client.post("/api/v1/auth/register", json={
        "email": test_email,
        "password": "Password123!",
        "full_name": "Zero SA User",
        "role": "ANALYST"
    })
    assert reg_res.status_code == 200

    # 2. In isolated test DB, temporarily remove all SUPER_ADMIN assignments
    with SessionLocal() as db:
        admin_role = db.execute(select(Role).where(Role.name == RoleName.SUPER_ADMIN.value)).scalar_one()
        saved_sa_assignments = db.execute(
            select(UserRole.id, UserRole.user_id, UserRole.role_id, UserRole.created_at)
            .where(UserRole.role_id == admin_role.id)
        ).all()
        db.execute(UserRole.__table__.delete().where(UserRole.role_id == admin_role.id))
        db.commit()

        # Confirm zero SUPER_ADMIN assignments exist
        zero_count = db.execute(
            select(UserRole).where(UserRole.role_id == admin_role.id)
        ).scalars().all()
        assert len(zero_count) == 0

    try:
        # 3. Exercise normal login
        login_res = client.post("/api/v1/auth/login", json={
            "email": test_email,
            "password": "Password123!"
        })
        assert login_res.status_code == 200
        login_data = login_res.json()

        # 4. Verify login payload did NOT receive SUPER_ADMIN or user:manage
        assert login_data["roles"] == ["ANALYST"]
        assert "SUPER_ADMIN" not in login_data["roles"]
        assert "user:manage" not in login_data["permissions"]

        # 5. Direct database verification
        with SessionLocal() as db:
            # Confirm count remains exactly ZERO
            sa_count_after = db.execute(
                select(UserRole).where(UserRole.role_id == admin_role.id)
            ).scalars().all()
            assert len(sa_count_after) == 0, f"Expected 0 SUPER_ADMIN, found {len(sa_count_after)}"

            # Confirm admin@aura.local does NOT have SUPER_ADMIN
            admin_user = db.execute(select(User).where(User.email == "admin@aura.local")).scalar_one_or_none()
            if admin_user:
                admin_roles = db.execute(
                    select(Role.name).join(UserRole, UserRole.role_id == Role.id).where(UserRole.user_id == admin_user.id)
                ).scalars().all()
                assert "SUPER_ADMIN" not in admin_roles
    finally:
        # Restore saved fixtures for subsequent tests
        with SessionLocal() as db:
            for sa_id, u_id, r_id, c_at in saved_sa_assignments:
                db.add(UserRole(id=sa_id, user_id=u_id, role_id=r_id, created_at=c_at))
            db.commit()


def test_end_to_end_login_me_and_audit_view_authorization_chain():
    """Verify end-to-end runtime authorization chain: login -> /me -> frontend permissions -> audit:view authorization."""
    import uuid
    from app.core.database import SessionLocal
    from app.models.auth import User, UserRole
    from app.services.auth_service import hash_password

    # 1. Register an OPERATOR role account
    op_email = f"op_chain_{uuid.uuid4().hex[:6]}@aura.local"
    reg_resp = client.post("/api/v1/auth/register", json={
        "email": op_email,
        "password": "Password123!",
        "full_name": "Chain Operator",
        "role": "OPERATOR"
    })
    assert reg_resp.status_code == 200, f"Registration failed: {reg_resp.text}"

    # 2. Login to get token and login payload
    login_resp = client.post("/api/v1/auth/login", json={
        "username_or_email": op_email,
        "password": "Password123!"
    })
    assert login_resp.status_code == 200
    login_data = login_resp.json()
    token = login_data["access_token"]
    assert "OPERATOR" in login_data["roles"]
    assert "audit:view" in login_data["permissions"]

    # 3. Call /me endpoint with token (simulating frontend getCurrentUser)
    me_resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    me_data = me_resp.json()
    assert "OPERATOR" in me_data["roles"]
    assert "audit:view" in me_data["permissions"]

    # 4. Verify backend endpoint requiring audit:view permits access (200 OK)
    audit_resp = client.get("/api/v1/governance/audit-logs", headers={"Authorization": f"Bearer {token}"})
    assert audit_resp.status_code == 200, f"Operator must be granted audit:view: {audit_resp.text}"

    # 5. Create an unassigned user directly in DB (simulating legacy/unassigned state)
    unassigned_email = f"unassigned_{uuid.uuid4().hex[:6]}@aura.local"
    with SessionLocal() as db:
        u_unassigned = User(
            id=f"usr_{uuid.uuid4().hex[:12]}",
            email=unassigned_email,
            username=f"unassigned_{uuid.uuid4().hex[:6]}",
            password_hash=hash_password("Password123!"),
            full_name="Unassigned User",
            is_active=True,
            is_verified=True
        )
        db.add(u_unassigned)
        db.commit()

    # Login with previously unassigned user -> verify auto-healing assigns ANALYST role and audit:view permission
    login_unassigned = client.post("/api/v1/auth/login", json={
        "username_or_email": unassigned_email,
        "password": "Password123!"
    })
    assert login_unassigned.status_code == 200
    unassigned_token = login_unassigned.json()["access_token"]

    me_unassigned = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {unassigned_token}"})
    assert me_unassigned.status_code == 200
    assert "audit:view" in me_unassigned.json()["permissions"]

    audit_unassigned = client.get("/api/v1/governance/audit-logs", headers={"Authorization": f"Bearer {unassigned_token}"})
    assert audit_unassigned.status_code == 200

    # 6. Verify VIEWER role receives system:access ONLY and is denied audit:view (403 Forbidden)
    viewer_email = f"viewer_chain_{uuid.uuid4().hex[:6]}@aura.local"
    client.post("/api/v1/auth/register", json={
        "email": viewer_email,
        "password": "Password123!",
        "full_name": "Chain Viewer",
        "role": "VIEWER"
    })
    login_viewer = client.post("/api/v1/auth/login", json={
        "username_or_email": viewer_email,
        "password": "Password123!"
    })
    viewer_token = login_viewer.json()["access_token"]

    me_viewer = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {viewer_token}"})
    assert "audit:view" not in me_viewer.json()["permissions"]

    audit_viewer = client.get("/api/v1/governance/audit-logs", headers={"Authorization": f"Bearer {viewer_token}"})
    assert audit_viewer.status_code == 403




