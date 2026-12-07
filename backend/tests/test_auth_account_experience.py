import uuid
import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings
from app.services.auth_service import AuthService
from app.services.email_service import EmailService

client = TestClient(app)

@pytest.fixture(autouse=True)
def mock_email_sender_for_auth_experience(request):
    """Ensure email sink is cleaned, and inject successful mock sender except for unconfigured-mode tests."""
    EmailService.clear_captured_emails()
    if request.node.name == "test_email_service_unconfigured_safe_mode":
        EmailService.reset_sender()
        yield
        EmailService.clear_captured_emails()
        EmailService.reset_sender()
        return

    EmailService.set_sender(lambda to_email, subject, text_content, html_content: {
        "sent": True,
        "status": "EMAIL_SENT",
        "reason": "DELIVERED",
        "message": f"Test delivery to {to_email}"
    })
    yield
    EmailService.clear_captured_emails()
    EmailService.reset_sender()


def test_registration_success_and_defaults_to_user():
    unique_id = uuid.uuid4().hex[:8]
    email = f"user_{unique_id}@aura.local"
    username = f"user_{unique_id}"
    full_name = "Jane Doe"
    password = "SecureUser2026!"

    resp = client.post("/api/v1/auth/register", json={
        "full_name": full_name,
        "username": username,
        "email": email,
        "password": password,
        "confirm_password": password
    })
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["email"] == email
    assert data["username"] == username
    assert data["full_name"] == full_name
    assert data["account_type"] == "User"
    assert "ANALYST" in data["roles"]
    assert data["primary_role"] == "USER"
    assert data["next_step"] == "Proceed to Sign In"
    assert "email_sent" in data
    assert "email_message" in data

def test_registration_validation_rules():
    # 1. Invalid email
    resp = client.post("/api/v1/auth/register", json={
        "full_name": "Bad Email",
        "username": "bad_email_user",
        "email": "not-an-email",
        "password": "Password123!",
        "confirm_password": "Password123!"
    })
    assert resp.status_code == 400
    assert "Invalid email format" in resp.json()["detail"]

    # 2. Invalid username (too short or special chars)
    resp = client.post("/api/v1/auth/register", json={
        "full_name": "Bad User",
        "username": "a!",
        "email": f"valid_{uuid.uuid4().hex[:6]}@aura.local",
        "password": "Password123!",
        "confirm_password": "Password123!"
    })
    assert resp.status_code == 400
    assert "Username must be 3-50 characters" in resp.json()["detail"]

    # 3. Password mismatch
    resp = client.post("/api/v1/auth/register", json={
        "full_name": "Mismatch User",
        "username": f"user_{uuid.uuid4().hex[:6]}",
        "email": f"valid_{uuid.uuid4().hex[:6]}@aura.local",
        "password": "Password123!",
        "confirm_password": "DifferentPassword123!"
    })
    assert resp.status_code == 400
    assert "do not match" in resp.json()["detail"]

def test_registration_duplicate_username_and_email():
    unique_id = uuid.uuid4().hex[:8]
    email = f"dup_{unique_id}@aura.local"
    username = f"dup_{unique_id}"
    password = "Password123!"

    resp1 = client.post("/api/v1/auth/register", json={
        "full_name": "Original User",
        "username": username,
        "email": email,
        "password": password
    })
    assert resp1.status_code == 200

    # Duplicate email
    resp_dup_email = client.post("/api/v1/auth/register", json={
        "full_name": "Another User",
        "username": f"other_{uuid.uuid4().hex[:6]}",
        "email": email,
        "password": password
    })
    assert resp_dup_email.status_code == 400
    assert "Email is already registered" in resp_dup_email.json()["detail"]

    # Duplicate username
    resp_dup_user = client.post("/api/v1/auth/register", json={
        "full_name": "Another User",
        "username": username,
        "email": f"other_{uuid.uuid4().hex[:6]}@aura.local",
        "password": password
    })
    assert resp_dup_user.status_code == 400
    assert "Username is already taken" in resp_dup_user.json()["detail"]

def test_login_with_email_and_username():
    unique_id = uuid.uuid4().hex[:8]
    email = f"login_{unique_id}@aura.local"
    username = f"login_{unique_id}"
    password = "LoginPassword2026!"

    client.post("/api/v1/auth/register", json={
        "full_name": "Login Tester",
        "username": username,
        "email": email,
        "password": password
    })

    # 1. Login with email
    resp_email = client.post("/api/v1/auth/login", json={
        "username_or_email": email,
        "password": password
    })
    assert resp_email.status_code == 200
    assert resp_email.json()["email"] == email
    assert resp_email.json()["username"] == username
    assert resp_email.json()["primary_role"] == "USER"

    # 2. Login with username
    resp_username = client.post("/api/v1/auth/login", json={
        "username_or_email": username,
        "password": password
    })
    assert resp_username.status_code == 200
    assert resp_username.json()["email"] == email
    assert resp_username.json()["username"] == username
    assert resp_username.json()["primary_role"] == "USER"

    # 3. Superadmin login has primary_role ADMIN
    resp_admin = client.post("/api/v1/auth/login", json={
        "username_or_email": settings.DEFAULT_SUPERADMIN_EMAIL,
        "password": settings.DEFAULT_SUPERADMIN_PASSWORD
    })
    assert resp_admin.status_code == 200
    assert resp_admin.json()["primary_role"] == "ADMIN"
    assert "SUPER_ADMIN" in resp_admin.json()["roles"]

def test_forgot_password_generic_response_no_enumeration():
    # 1. Existing user
    resp_existing = client.post("/api/v1/auth/forgot-password", json={
        "username_or_email": settings.DEFAULT_SUPERADMIN_EMAIL
    })
    assert resp_existing.status_code == 200
    assert "If an account exists for the provided information" in resp_existing.json()["message"]

    # 2. Non-existent user returns the EXACT same message (zero account enumeration)
    resp_nonexistent = client.post("/api/v1/auth/forgot-password", json={
        "username_or_email": f"nobody_{uuid.uuid4().hex[:8]}@nonexistent.domain"
    })
    assert resp_nonexistent.status_code == 200
    assert resp_nonexistent.json()["message"] == resp_existing.json()["message"]

def test_reset_password_token_lifecycle_and_single_use():
    unique_id = uuid.uuid4().hex[:8]
    email = f"reset_{unique_id}@aura.local"
    username = f"reset_{unique_id}"
    old_password = "OldPassword2026!"
    new_password = "NewPassword2026!"

    client.post("/api/v1/auth/register", json={
        "full_name": "Reset Tester",
        "username": username,
        "email": email,
        "password": old_password
    })

    # Trigger forgot-password to issue OTP
    client.post("/api/v1/auth/forgot-password", json={"username_or_email": username})

    # Retrieve OTP code from captured email sink
    otp_email = next(e for e in reversed(EmailService.captured_emails) if e["to_email"] == email and "Verification Code" in e["subject"])
    prefix = "Your 6-digit verification code is: "
    otp = otp_email["text_content"].split(prefix)[1][:6].strip()

    # Verify OTP to get HttpOnly aura_reset_token cookie
    verify_resp = client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": otp})
    assert verify_resp.status_code == 200
    cookie = verify_resp.cookies.get("aura_reset_token")
    assert cookie is not None
    client.cookies.clear()

    # Missing cookie test (even with body token) -> must be rejected
    resp_no_cookie = client.post("/api/v1/auth/reset-password", json={
        "token": cookie,
        "new_password": new_password,
        "confirm_password": new_password
    })
    assert resp_no_cookie.status_code == 400
    assert "Reset authorization token is missing or invalid" in resp_no_cookie.json()["detail"]

    # Valid cookie reset -> must succeed
    resp_reset = client.post(
        "/api/v1/auth/reset-password",
        json={"new_password": new_password, "confirm_password": new_password},
        cookies={"aura_reset_token": cookie}
    )
    assert resp_reset.status_code == 200
    assert "Your password has been reset successfully" in resp_reset.json()["message"]
    assert "aura_reset_token" in resp_reset.headers.get("set-cookie", "")

    # Single-use test: replaying the same cookie again must fail
    resp_reuse = client.post(
        "/api/v1/auth/reset-password",
        json={"new_password": "ThirdPassword2026!", "confirm_password": "ThirdPassword2026!"},
        cookies={"aura_reset_token": cookie}
    )
    assert resp_reuse.status_code == 400
    assert "Invalid, expired, or already-used reset authorization token" in resp_reuse.json()["detail"]

    # Old password no longer works
    resp_old = client.post("/api/v1/auth/login", json={
        "username_or_email": username,
        "password": old_password
    })
    assert resp_old.status_code == 401

    # New password works
    resp_new = client.post("/api/v1/auth/login", json={
        "username_or_email": username,
        "password": new_password
    })
    assert resp_new.status_code == 200

def test_change_password_authenticated():
    unique_id = uuid.uuid4().hex[:8]
    email = f"chg_{unique_id}@aura.local"
    username = f"chg_{unique_id}"
    old_pw = "InitialPassword2026!"
    new_pw = "UpdatedPassword2026!"

    client.post("/api/v1/auth/register", json={
        "full_name": "Change PW Tester",
        "username": username,
        "email": email,
        "password": old_pw
    })

    token = client.post("/api/v1/auth/login", json={
        "username_or_email": username,
        "password": old_pw
    }).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Wrong current password -> 400
    resp_wrong = client.post("/api/v1/auth/change-password", headers=headers, json={
        "current_password": "WrongOldPassword!",
        "new_password": new_pw,
        "confirm_password": new_pw
    })
    assert resp_wrong.status_code == 400
    assert "Current password is incorrect" in resp_wrong.json()["detail"]

    # 2. Same password -> 400
    resp_same = client.post("/api/v1/auth/change-password", headers=headers, json={
        "current_password": old_pw,
        "new_password": old_pw,
        "confirm_password": old_pw
    })
    assert resp_same.status_code == 400
    assert "New password must be different" in resp_same.json()["detail"]

    # 3. Successful change
    resp_ok = client.post("/api/v1/auth/change-password", headers=headers, json={
        "current_password": old_pw,
        "new_password": new_pw,
        "confirm_password": new_pw
    })
    assert resp_ok.status_code == 200

    # 4. Old password rejected, new password accepted
    assert client.post("/api/v1/auth/login", json={"username_or_email": username, "password": old_pw}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"username_or_email": username, "password": new_pw}).status_code == 200

def test_email_service_unconfigured_safe_mode():
    orig_host = settings.SMTP_HOST
    try:
        settings.SMTP_HOST = ""
        res = EmailService.send_welcome_email("Test User", "test@aura.local", "testuser", "User")
        assert res["sent"] is False
        assert res["reason"] == "EMAIL_NOT_CONFIGURED"
        assert "not configured" in res["message"].lower()
    finally:
        settings.SMTP_HOST = orig_host

def test_profile_me_and_logout_endpoints():
    token = client.post("/api/v1/auth/login", json={
        "username_or_email": settings.DEFAULT_SUPERADMIN_EMAIL,
        "password": settings.DEFAULT_SUPERADMIN_PASSWORD
    }).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # /me endpoint
    resp_me = client.get("/api/v1/auth/me", headers=headers)
    assert resp_me.status_code == 200
    data = resp_me.json()
    assert data["email"] == settings.DEFAULT_SUPERADMIN_EMAIL
    assert data["username"] == settings.DEFAULT_SUPERADMIN_USERNAME
    assert data["primary_role"] == "ADMIN"
    assert data["is_verified"] is True

    # /logout endpoint
    resp_logout = client.post("/api/v1/auth/logout", headers=headers)
    assert resp_logout.status_code == 200
    assert resp_logout.json()["status"] == "success"
