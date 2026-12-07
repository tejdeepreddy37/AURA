import uuid
import time
import threading
from datetime import datetime, timedelta
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings
from app.core.database import SessionLocal
from app.models.auth import User, OTPRecord, PasswordResetToken
from app.models.session import Session as UserSession
from app.services.email_service import EmailService
from app.services.auth_service import AuthService

client = TestClient(app)

@pytest.fixture(autouse=True)
def clean_email_sink():
    """Ensure email sink is clean before and after each test and mock sender is configured."""
    EmailService.clear_captured_emails()
    EmailService.set_sender(lambda to_email, subject, text_content, html_content: {
        "sent": True,
        "status": "EMAIL_SENT",
        "reason": "DELIVERED",
        "message": f"Test delivery to {to_email}"
    })
    yield
    EmailService.clear_captured_emails()
    EmailService.reset_sender()

def register_user_and_get_reset_cookie(email: str, username: str, password: str = "OldPassword2026!") -> str:
    """Helper to register user, issue OTP, verify OTP, and extract reset authorization cookie."""
    client.post("/api/v1/auth/register", json={
        "full_name": "Reset Execution User",
        "username": username,
        "email": email,
        "password": password,
        "confirm_password": password
    })
    
    # Issue OTP
    resp_fp = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email})
    assert resp_fp.status_code == 200
    otp_email = next(e for e in reversed(EmailService.captured_emails) if e["to_email"] == email and "Verification Code" in e["subject"])
    prefix = "Your 6-digit verification code is: "
    otp = otp_email["text_content"].split(prefix)[1][:6].strip()

    # Verify OTP
    resp_v = client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": otp})
    assert resp_v.status_code == 200
    cookie = resp_v.cookies.get("aura_reset_token")
    assert cookie is not None
    return cookie

def test_password_reset_success_and_cookie_cleared():
    """Verify password reset succeeds with cookie, old password stops working, new password works, and cookie is cleared."""
    uid = uuid.uuid4().hex[:8]
    email = f"reset_succ_{uid}@aura.local"
    username = f"reset_succ_{uid}"
    old_pwd = "OldPassword2026!"
    new_pwd = "BrandNewPassword2026!"

    cookie = register_user_and_get_reset_cookie(email, username, old_pwd)

    # Reset password using cookie
    resp = client.post(
        "/api/v1/auth/reset-password",
        json={"new_password": new_pwd, "confirm_password": new_pwd},
        cookies={"aura_reset_token": cookie}
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "success"
    assert "Your password has been reset successfully" in resp.json()["message"]

    # Cookie must be cleared via Set-Cookie Max-Age=0
    set_cookie = resp.headers.get("set-cookie", "")
    assert "aura_reset_token" in set_cookie
    assert "Max-Age=0" in set_cookie or 'aura_reset_token=""' in set_cookie

    # Old password fails
    resp_old = client.post("/api/v1/auth/login", json={"username_or_email": username, "password": old_pwd})
    assert resp_old.status_code == 401

    # New password succeeds
    resp_new = client.post("/api/v1/auth/login", json={"username_or_email": username, "password": new_pwd})
    assert resp_new.status_code == 200
    assert resp_new.json()["email"] == email

def test_missing_and_invalid_reset_token_rejected():
    """Verify missing, invalid, or fake cookies are rejected."""
    # 1. No cookie and no token
    r1 = client.post("/api/v1/auth/reset-password", json={
        "new_password": "ValidPassword2026!",
        "confirm_password": "ValidPassword2026!"
    })
    assert r1.status_code == 400
    assert "Reset authorization token is missing or invalid" in r1.json()["detail"]

    # 2. Fake / manipulated cookie
    r2 = client.post(
        "/api/v1/auth/reset-password",
        json={"new_password": "ValidPassword2026!", "confirm_password": "ValidPassword2026!"},
        cookies={"aura_reset_token": "totally_fake_reset_token_xyz"}
    )
    assert r2.status_code == 400
    assert "Invalid, expired, or already-used" in r2.json()["detail"]

def test_expired_reset_token_rejected():
    """Verify expired reset authorization token is rejected."""
    uid = uuid.uuid4().hex[:8]
    email = f"expired_token_{uid}@aura.local"
    username = f"expired_token_{uid}"
    cookie = register_user_and_get_reset_cookie(email, username)

    # Fast forward reset token expiry in DB
    db = SessionLocal()
    try:
        rec = db.query(OTPRecord).filter(OTPRecord.email == email).order_by(OTPRecord.created_at.desc()).first()
        rec.reset_token_expires_at = datetime.utcnow() - timedelta(seconds=10)
        db.commit()
    finally:
        db.close()

    resp = client.post(
        "/api/v1/auth/reset-password",
        json={"new_password": "ValidPassword2026!", "confirm_password": "ValidPassword2026!"},
        cookies={"aura_reset_token": cookie}
    )
    assert resp.status_code == 400
    assert "Invalid, expired, or already-used" in resp.json()["detail"]

def test_replayed_token_rejected_cannot_be_consumed_twice():
    """Verify a reset token cannot be consumed twice (replay protection)."""
    uid = uuid.uuid4().hex[:8]
    email = f"replay_token_{uid}@aura.local"
    username = f"replay_token_{uid}"
    cookie = register_user_and_get_reset_cookie(email, username)

    # 1st reset: succeeds
    r1 = client.post(
        "/api/v1/auth/reset-password",
        json={"new_password": "FirstNewPassword2026!", "confirm_password": "FirstNewPassword2026!"},
        cookies={"aura_reset_token": cookie}
    )
    assert r1.status_code == 200

    # 2nd reset with same cookie: must fail
    r2 = client.post(
        "/api/v1/auth/reset-password",
        json={"new_password": "SecondNewPassword2026!", "confirm_password": "SecondNewPassword2026!"},
        cookies={"aura_reset_token": cookie}
    )
    assert r2.status_code == 400
    assert "Invalid, expired, or already-used" in r2.json()["detail"]

def test_password_policy_enforcement():
    """Verify password policy rejects each non-compliant category."""
    uid = uuid.uuid4().hex[:8]
    email = f"policy_{uid}@aura.local"
    username = f"policy_{uid}"
    cookie = register_user_and_get_reset_cookie(email, username)

    # 1. Less than 8 chars (7 chars: Aa1!567)
    r1 = client.post(
        "/api/v1/auth/reset-password",
        json={"new_password": "Aa1!567", "confirm_password": "Aa1!567"},
        cookies={"aura_reset_token": cookie}
    )
    assert r1.status_code == 400
    assert "at least 8 characters long" in r1.json()["detail"]

    # 2. No letters
    r2 = client.post(
        "/api/v1/auth/reset-password",
        json={"new_password": "12345678!@#", "confirm_password": "12345678!@#"},
        cookies={"aura_reset_token": cookie}
    )
    assert r2.status_code == 400
    assert "at least one letter" in r2.json()["detail"]

    # 3. No numbers
    r3 = client.post(
        "/api/v1/auth/reset-password",
        json={"new_password": "PasswordWithoutNum!", "confirm_password": "PasswordWithoutNum!"},
        cookies={"aura_reset_token": cookie}
    )
    assert r3.status_code == 400
    assert "at least one number" in r3.json()["detail"]

    # 4. No special characters
    r4 = client.post(
        "/api/v1/auth/reset-password",
        json={"new_password": "Password1234", "confirm_password": "Password1234"},
        cookies={"aura_reset_token": cookie}
    )
    assert r4.status_code == 400
    assert "at least one special character" in r4.json()["detail"]

    # 5. Confirm password mismatch
    r5 = client.post(
        "/api/v1/auth/reset-password",
        json={"new_password": "ValidPassword2026!", "confirm_password": "DifferentPassword2026!"},
        cookies={"aura_reset_token": cookie}
    )
    assert r5.status_code == 400
    assert "do not match" in r5.json()["detail"]

    # After all validation failures, token must STILL be usable
    r_valid = client.post(
        "/api/v1/auth/reset-password",
        json={"new_password": "ValidPassword2026!", "confirm_password": "ValidPassword2026!"},
        cookies={"aura_reset_token": cookie}
    )
    assert r_valid.status_code == 200

def test_concurrent_reset_attempts_mutual_exclusion():
    """Verify concurrent attempts to consume the same token cannot both succeed."""
    uid = uuid.uuid4().hex[:8]
    email = f"concurr_{uid}@aura.local"
    username = f"concurr_{uid}"
    cookie = register_user_and_get_reset_cookie(email, username)

    results = []
    barrier = threading.Barrier(2)

    def make_attempt(pwd):
        # Create separate client per thread for isolated request lifecycle
        t_client = TestClient(app)
        # Synchronize both threads so post requests fire simultaneously
        barrier.wait()
        res = t_client.post(
            "/api/v1/auth/reset-password",
            json={"new_password": pwd, "confirm_password": pwd},
            cookies={"aura_reset_token": cookie}
        )
        results.append(res.status_code)

    t1 = threading.Thread(target=make_attempt, args=("NewPassThreadOne2026!",))
    t2 = threading.Thread(target=make_attempt, args=("NewPassThreadTwo2026!",))

    t1.start()
    t2.start()
    t1.join()
    t2.join()

    # Exactly one request must succeed (200), and the other must fail (400)
    assert results.count(200) == 1
    assert results.count(400) == 1

def test_existing_sessions_revoked_on_reset():
    """Verify all existing sessions are deleted/revoked upon password reset."""
    uid = uuid.uuid4().hex[:8]
    email = f"sess_rev_{uid}@aura.local"
    username = f"sess_rev_{uid}"
    cookie = register_user_and_get_reset_cookie(email, username)

    # Login to get valid auth header and create 2 user sessions
    login_resp = client.post("/api/v1/auth/login", json={"username_or_email": username, "password": "OldPassword2026!"})
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    s1 = client.post("/api/v1/sessions", headers=headers).json()["session_id"]
    s2 = client.post("/api/v1/sessions", headers=headers).json()["session_id"]

    # Verify sessions exist in DB
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        sess_count = db.query(UserSession).filter(UserSession.user_id == user.id).count()
        assert sess_count == 2
    finally:
        db.close()

    # Reset password
    resp = client.post(
        "/api/v1/auth/reset-password",
        json={"new_password": "NewSecurePassword2026!", "confirm_password": "NewSecurePassword2026!"},
        cookies={"aura_reset_token": cookie}
    )
    assert resp.status_code == 200

    # Sessions must be gone from DB
    db = SessionLocal()
    try:
        sess_count_after = db.query(UserSession).filter(UserSession.user_id == user.id).count()
        assert sess_count_after == 0
    finally:
        db.close()

def test_previously_issued_jwts_rejected_after_reset():
    """Verify previously issued JWTs are rejected (401) on authenticated endpoints after reset."""
    uid = uuid.uuid4().hex[:8]
    email = f"jwt_rev_{uid}@aura.local"
    username = f"jwt_rev_{uid}"
    cookie = register_user_and_get_reset_cookie(email, username)

    # Login to get JWT
    login_resp = client.post("/api/v1/auth/login", json={"username_or_email": username, "password": "OldPassword2026!"})
    old_jwt = login_resp.json()["access_token"]
    old_headers = {"Authorization": f"Bearer {old_jwt}"}

    # Verify old JWT works prior to reset
    r_before = client.get("/api/v1/auth/me", headers=old_headers)
    assert r_before.status_code == 200
    assert r_before.json()["email"] == email

    # Perform password reset
    r_reset = client.post(
        "/api/v1/auth/reset-password",
        json={"new_password": "NewSecurePassword2026!", "confirm_password": "NewSecurePassword2026!"},
        cookies={"aura_reset_token": cookie}
    )
    assert r_reset.status_code == 200

    # Attempt to use old JWT after reset: must be rejected with 401
    r_after = client.get("/api/v1/auth/me", headers=old_headers)
    assert r_after.status_code == 401
    assert "invalidated" in r_after.json()["detail"]

    # Login with new password gives a new working JWT
    login_new = client.post("/api/v1/auth/login", json={"username_or_email": username, "password": "NewSecurePassword2026!"})
    new_jwt = login_new.json()["access_token"]
    new_headers = {"Authorization": f"Bearer {new_jwt}"}

    r_new_me = client.get("/api/v1/auth/me", headers=new_headers)
    assert r_new_me.status_code == 200
    assert r_new_me.json()["email"] == email

def test_transaction_rollback_preserves_token_usability():
    """Verify that if password reset transaction fails, token consumption is rolled back."""
    uid = uuid.uuid4().hex[:8]
    email = f"rollback_{uid}@aura.local"
    username = f"rollback_{uid}"
    cookie = register_user_and_get_reset_cookie(email, username)

    # Trigger validation failure (confirm password mismatch)
    r_fail = client.post(
        "/api/v1/auth/reset-password",
        json={"new_password": "ValidPassword2026!", "confirm_password": "MismatchedPassword2026!"},
        cookies={"aura_reset_token": cookie}
    )
    assert r_fail.status_code == 400

    # Token must NOT have been consumed in DB
    db = SessionLocal()
    try:
        rec = db.query(OTPRecord).filter(OTPRecord.email == email).order_by(OTPRecord.created_at.desc()).first()
        assert rec.reset_token_hmac is not None
    finally:
        db.close()

    # Token can still be used successfully
    r_succ = client.post(
        "/api/v1/auth/reset-password",
        json={"new_password": "ValidPassword2026!", "confirm_password": "ValidPassword2026!"},
        cookies={"aura_reset_token": cookie}
    )
    assert r_succ.status_code == 200

def test_legacy_reset_paths_strictly_rejected_even_with_valid_token():
    """Verify legacy URL query and JSON body tokens are rejected when cookie is missing, even with genuinely valid tokens."""
    uid = uuid.uuid4().hex[:8]
    email = f"leg_reject_{uid}@aura.local"
    username = f"leg_reject_{uid}"
    old_pwd = "OldPassword2026!"
    new_pwd = "NewPassword2026!"

    # 1. Get a genuinely valid reset token from OTP verification
    valid_token = register_user_and_get_reset_cookie(email, username, old_pwd)
    client.cookies.clear()

    # 2. Attempt reset passing the genuinely valid token in JSON body WITHOUT cookie -> MUST FAIL
    r_body = client.post("/api/v1/auth/reset-password", json={
        "token": valid_token,
        "new_password": new_pwd,
        "confirm_password": new_pwd
    })
    assert r_body.status_code == 400
    assert "Reset authorization token is missing or invalid" in r_body.json()["detail"]

    # 3. Attempt reset passing the genuinely valid token in URL query string WITHOUT cookie -> MUST FAIL
    r_query = client.post(
        f"/api/v1/auth/reset-password?token={valid_token}",
        json={"new_password": new_pwd, "confirm_password": new_pwd}
    )
    assert r_query.status_code == 400
    assert "Reset authorization token is missing or invalid" in r_query.json()["detail"]

    # 4. Attempt reset with fake token in body -> MUST FAIL
    r_fake = client.post("/api/v1/auth/reset-password", json={
        "token": "fake_token_12345",
        "new_password": new_pwd,
        "confirm_password": new_pwd
    })
    assert r_fake.status_code == 400
    assert "Reset authorization token is missing or invalid" in r_fake.json()["detail"]

    # 5. Missing cookie and missing body -> MUST FAIL
    r_none = client.post("/api/v1/auth/reset-password", json={
        "new_password": new_pwd,
        "confirm_password": new_pwd
    })
    assert r_none.status_code == 400
    assert "Reset authorization token is missing or invalid" in r_none.json()["detail"]

def test_cookie_reset_succeeds_even_with_extraneous_body_or_query_token():
    """Verify reset endpoint authorizes strictly via cookie and ignores irrelevant tokens in body or query."""
    uid = uuid.uuid4().hex[:8]
    email = f"cookie_extra_{uid}@aura.local"
    username = f"cookie_extra_{uid}"
    old_pwd = "OldPassword2026!"
    new_pwd = "NewPassword2026!"

    cookie = register_user_and_get_reset_cookie(email, username, old_pwd)

    # Submit valid cookie along with irrelevant/extraneous body and query token
    resp = client.post(
        "/api/v1/auth/reset-password?token=irrelevant_query_token",
        json={
            "token": "irrelevant_body_token",
            "new_password": new_pwd,
            "confirm_password": new_pwd
        },
        cookies={"aura_reset_token": cookie}
    )
    assert resp.status_code == 200
    assert "Your password has been reset successfully" in resp.json()["message"]

    # Cookie must be cleared
    set_cookie = resp.headers.get("set-cookie", "")
    assert "aura_reset_token" in set_cookie

    # Old password fails, new password succeeds
    assert client.post("/api/v1/auth/login", json={"username_or_email": username, "password": old_pwd}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"username_or_email": username, "password": new_pwd}).status_code == 200

def test_replay_after_successful_reset_fails():
    """Verify replay after successful reset fails and Set-Cookie deletion header is returned."""
    uid = uuid.uuid4().hex[:8]
    email = f"replay_{uid}@aura.local"
    username = f"replay_{uid}"
    pwd = "BrandNewPassword2026!"

    cookie = register_user_and_get_reset_cookie(email, username)

    # First reset succeeds
    r1 = client.post(
        "/api/v1/auth/reset-password",
        json={"new_password": pwd, "confirm_password": pwd},
        cookies={"aura_reset_token": cookie}
    )
    assert r1.status_code == 200

    # Replay of the same cookie fails with 400
    r2 = client.post(
        "/api/v1/auth/reset-password",
        json={"new_password": "AnotherNewPassword2026!", "confirm_password": "AnotherNewPassword2026!"},
        cookies={"aura_reset_token": cookie}
    )
    assert r2.status_code == 400
    assert "Invalid, expired, or already-used reset authorization token" in r2.json()["detail"]
    assert "aura_reset_token" in r2.headers.get("set-cookie", "")

