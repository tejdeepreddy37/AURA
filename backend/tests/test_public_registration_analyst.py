"""
Comprehensive tests for open public self-registration with mandatory backend ANALYST role assignment.
Covers all 18 required functional, RBAC, concurrency, rate-limiting, audit, and config scenarios.
"""
import uuid
from concurrent.futures import ThreadPoolExecutor
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, func, delete

from app.main import app
from app.core.config import settings, Settings
from app.core.database import SessionLocal
from app.models.auth import User, UserRole, AuthRateLimit, RoleName
from app.models.audit import AuditEvent
from app.services.auth_service import AuthService

client = TestClient(app)


@pytest.fixture(autouse=True)
def _reset_register_rate_limits(monkeypatch):
    monkeypatch.setattr(settings, "ALLOW_PUBLIC_REGISTRATION", True)
    with SessionLocal() as db:
        db.execute(delete(AuthRateLimit).where(AuthRateLimit.action == "REGISTER_IP"))
        db.commit()
    yield
    with SessionLocal() as db:
        db.execute(delete(AuthRateLimit).where(AuthRateLimit.action == "REGISTER_IP"))
        db.commit()


def test_1_2_18_registration_status_and_production_setting_not_overridden(monkeypatch):
    # Settings.__init__ in production must honor ALLOW_PUBLIC_REGISTRATION=true
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "prod-jwt-secret-key-at-least-32-chars-long-2026")
    monkeypatch.setenv("OTP_HMAC_SECRET", "prod-otp-hmac-secret-at-least-32-chars-long-2026")
    monkeypatch.setenv("ALLOW_PUBLIC_REGISTRATION", "true")
    prod_settings = Settings()
    assert prod_settings.ALLOW_PUBLIC_REGISTRATION is True
    assert prod_settings.ALLOW_ANONYMOUS_ACCESS is False

    # Enabled endpoint check
    monkeypatch.setattr(settings, "ALLOW_PUBLIC_REGISTRATION", True)
    st_on = client.get("/api/v1/auth/registration-status")
    assert st_on.status_code == 200
    assert st_on.json() == {"allow_public_registration": True}

    # Disabled endpoint check
    monkeypatch.setattr(settings, "ALLOW_PUBLIC_REGISTRATION", False)
    st_off = client.get("/api/v1/auth/registration-status")
    assert st_off.status_code == 200
    assert st_off.json() == {"allow_public_registration": False}
    reg_off = client.post("/api/v1/auth/register", json={
        "full_name": "Blocked User",
        "username": f"blk_{uuid.uuid4().hex[:6]}",
        "email": f"blk_{uuid.uuid4().hex[:6]}@aura.local",
        "password": "Password123!",
    })
    assert reg_off.status_code == 403


def test_3_4_5_6_14_15_registration_assigns_analyst_audit_login_and_rbac():
    uid_hex = uuid.uuid4().hex[:8]
    email = f"Public_Analyst_{uid_hex}@aura.local"
    username = f"analyst_{uid_hex}"
    pwd = "StrongPassword123!"

    reg = client.post("/api/v1/auth/register", json={
        "full_name": "Public Beta Analyst",
        "username": username,
        "email": email,
        "password": pwd,
        "confirm_password": pwd,
    })
    assert reg.status_code == 200
    body = reg.json()
    assert body["email"] == email.lower()
    assert body["roles"] == ["ANALYST"]
    assert body["primary_role"] == "USER"
    assert "system:access" in body["permissions"]
    assert "user:manage" not in body["permissions"]

    # Audit event recorded without password
    with SessionLocal() as db:
        ev = db.execute(
            select(AuditEvent).where(AuditEvent.user_id == body["user_id"], AuditEvent.event_type == "AUTH_REGISTER_SUCCESS")
        ).scalars().first()
        assert ev is not None
        assert ev.details_json.get("assigned_role") == "ANALYST"
        assert pwd not in str(ev.details_json)

    # Login with newly registered account
    login_res = client.post("/api/v1/auth/login", json={"username_or_email": email.lower(), "password": pwd})
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    hdr = {"Authorization": f"Bearer {token}"}

    # Authorized analytical endpoints
    assert client.get("/api/v1/analytics/datasets", headers=hdr).status_code == 200
    assert client.get("/api/v1/agents", headers=hdr).status_code == 200
    assert client.get("/api/v1/investigations/", headers=hdr).status_code == 200

    # Forbidden SUPER_ADMIN governance endpoints
    assert client.get("/api/v1/governance/users", headers=hdr).status_code == 403
    assert client.post("/api/v1/governance/users", headers=hdr, json={
        "email": "esc@aura.local", "password": "Password123!", "full_name": "Esc"
    }).status_code == 403


def test_7_production_ignores_crafted_role_and_blocks_super_admin(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "ALLOW_PUBLIC_REGISTRATION", True)

    for crafted_role in ("VIEWER", "OPERATOR", "DECISION_MAKER"):
        res = client.post("/api/v1/auth/register", json={
            "full_name": "Crafted Role",
            "username": f"craft_{uuid.uuid4().hex[:8]}",
            "email": f"craft_{uuid.uuid4().hex[:8]}@aura.local",
            "password": "Password123!",
            "role": crafted_role,
        })
        assert res.status_code == 200
        assert res.json()["roles"] == ["ANALYST"]

    sa = client.post("/api/v1/auth/register", json={
        "full_name": "Admin Escalation",
        "username": f"sa_{uuid.uuid4().hex[:8]}",
        "email": f"sa_{uuid.uuid4().hex[:8]}@aura.local",
        "password": "Password123!",
        "role": "SUPER_ADMIN",
    })
    assert sa.status_code == 403

    arb = client.post("/api/v1/auth/register", json={
        "full_name": "Arbitrary Role",
        "username": f"arb_{uuid.uuid4().hex[:8]}",
        "email": f"arb_{uuid.uuid4().hex[:8]}@aura.local",
        "password": "Password123!",
        "role": "ROOT_GOD_MODE",
    })
    assert arb.status_code == 422


def test_8_9_10_duplicates_and_input_validation():
    u_hex = uuid.uuid4().hex[:8]
    email = f"dup_{u_hex}@aura.local"
    username = f"DupUser_{u_hex}"
    assert client.post("/api/v1/auth/register", json={
        "full_name": "First User", "username": username, "email": email, "password": "Password123!"
    }).status_code == 200

    # Case-insensitive duplicate email
    assert client.post("/api/v1/auth/register", json={
        "full_name": "Dup Email", "username": f"other_{u_hex}", "email": email.upper(), "password": "Password123!"
    }).status_code == 400

    # Case-insensitive duplicate username
    assert client.post("/api/v1/auth/register", json={
        "full_name": "Dup User", "username": username.lower(), "email": f"other_{u_hex}@aura.local", "password": "Password123!"
    }).status_code == 400

    # Invalid email & weak password
    assert client.post("/api/v1/auth/register", json={
        "full_name": "Bad", "username": f"bad_{u_hex}", "email": "not-an-email", "password": "Password123!"
    }).status_code == 400
    assert client.post("/api/v1/auth/register", json={
        "full_name": "WeakShort", "username": f"wks_{u_hex}", "email": f"wks_{u_hex}@aura.local", "password": "weak"
    }).status_code == 422
    assert client.post("/api/v1/auth/register", json={
        "full_name": "WeakPolicy", "username": f"wkp_{u_hex}", "email": f"wkp_{u_hex}@aura.local", "password": "weakpassword"
    }).status_code == 400


def test_11_concurrent_registration_atomic_duplicate_prevention():
    u_hex = uuid.uuid4().hex[:8]
    payload = {
        "full_name": "Concurrent User",
        "username": f"conc_{u_hex}",
        "email": f"conc_{u_hex}@aura.local",
        "password": "Password123!",
    }

    def attempt(_):
        return TestClient(app).post("/api/v1/auth/register", json=payload).status_code

    with ThreadPoolExecutor(max_workers=3) as pool:
        codes = list(pool.map(attempt, range(3)))

    assert codes.count(200) == 1
    assert codes.count(400) == 2


def test_12_registration_rate_limit_enforced_and_ignores_spoofed_xff(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "ALLOW_PUBLIC_REGISTRATION", True)
    monkeypatch.setattr(settings, "TRUSTED_PROXY_IPS", [])
    for i in range(10):
        r = client.post("/api/v1/auth/register", json={
            "full_name": f"RL {i}",
            "username": f"rl_{i}_{uuid.uuid4().hex[:6]}",
            "email": f"rl_{i}_{uuid.uuid4().hex[:6]}@aura.local",
            "password": "Password123!",
        }, headers={"X-Forwarded-For": f"198.51.100.{i + 1}"})
        assert r.status_code == 200

    blocked = client.post("/api/v1/auth/register", json={
        "full_name": "RL 11",
        "username": f"rl_11_{uuid.uuid4().hex[:6]}",
        "email": f"rl_11_{uuid.uuid4().hex[:6]}@aura.local",
        "password": "Password123!",
    }, headers={"X-Forwarded-For": "203.0.113.55"})
    assert blocked.status_code == 429


def test_13_database_rollback_leaves_no_partial_user(monkeypatch):
    u_hex = uuid.uuid4().hex[:8]
    email = f"rb_{u_hex}@aura.local"
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.orm import Session as SASession

    orig_commit = SASession.commit
    call_count = {"n": 0}

    def fail_on_user_commit(self):
        # Fail on final user+role commit (User is already flushed into identity_map)
        if any(isinstance(obj, User) and obj.email == email for obj in self.identity_map.values()):
            raise IntegrityError("forced", {}, Exception("forced"))
        return orig_commit(self)

    monkeypatch.setattr(SASession, "commit", fail_on_user_commit)
    res = client.post("/api/v1/auth/register", json={
        "full_name": "Rollback User",
        "username": f"rb_{u_hex}",
        "email": email,
        "password": "Password123!",
    })
    assert res.status_code == 400
    monkeypatch.undo()

    with SessionLocal() as db:
        assert db.execute(select(User).where(User.email == email)).scalar_one_or_none() is None


def test_16_17_existing_superadmin_login_and_governance_preserved():
    login_res = client.post("/api/v1/auth/login", json={
        "username_or_email": settings.DEFAULT_SUPERADMIN_EMAIL,
        "password": settings.DEFAULT_SUPERADMIN_PASSWORD,
    })
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    assert "SUPER_ADMIN" in login_res.json()["roles"]
    assert client.get("/api/v1/governance/users", headers={"Authorization": f"Bearer {token}"}).status_code == 200
