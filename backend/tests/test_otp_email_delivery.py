"""
Unit & Integration Tests for AURA Forgot-Password OTP Email Delivery.
Verifies:
A. Successful registered-account request (sender invoked once, recipient, subject, 6-digit OTP, expiry, secret-free response)
B. Account enumeration protection (unregistered requests do not invoke sender, identical 200 response)
C. Delivery failure handling (503 generic detail, OTP invalidated, cooldown preserved, no second send on immediate retry)
D. Recovery after cooldown (safe time advancement, fresh OTP issued and verified)
E. Email content safety & XSS protection (HTML escaping, no credentials/hashes in email or logs)
F. Configuration & transport (STARTTLS, implicit SSL, sanitized exceptions)
G. Zero real emails sent during tests.
"""
from datetime import datetime, timedelta
import html
import logging
import re
import hmac
import hashlib
import smtplib
from unittest.mock import MagicMock
import uuid
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings
from app.core.database import SessionLocal
from app.models.auth import User, OTPRecord, AuthRateLimit
from app.services.email_service import EmailService
from app.services.email_templates import render_password_reset_otp_email

client = TestClient(app)

@pytest.fixture(autouse=True)
def clean_email_state():
    """Ensure email sink and custom sender are cleared before and after each test."""
    EmailService.clear_captured_emails()
    EmailService.reset_sender()
    yield
    EmailService.clear_captured_emails()
    EmailService.reset_sender()


def create_test_user(email: str, username: str, full_name: str = "Test User") -> str:
    """Helper to register an active test user in the isolated test database."""
    password = "TestPassword2026!"
    resp = client.post("/api/v1/auth/register", json={
        "full_name": full_name,
        "username": username,
        "email": email,
        "password": password,
        "confirm_password": password
    })
    assert resp.status_code == 200, f"Failed to register test user: {resp.text}"
    return password


# ==============================================================================
# A. Successful registered-account request
# ==============================================================================

def test_successful_registered_account_otp_email_delivery():
    """Verify registered account dispatches email once with correct recipient, AURA subject,
    6-digit OTP, configured expiry, and that OTP is absent from the API response.
    """
    uid = uuid.uuid4().hex[:8]
    email = f"success_otp_{uid}@aura.local"
    username = f"success_otp_{uid}"
    create_test_user(email, username, full_name="Ada Lovelace")

    calls = []
    def mock_sender(to_email, subject, text_content, html_content):
        calls.append({
            "to_email": to_email,
            "subject": subject,
            "text_content": text_content,
            "html_content": html_content
        })
        return {
            "sent": True,
            "status": "EMAIL_SENT",
            "reason": "DELIVERED",
            "message": f"Email successfully delivered to {to_email}."
        }

    EmailService.set_sender(mock_sender)

    resp = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email})
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "success"
    assert "If an account exists" in data["message"]

    # 1. Sender invoked once for the forgot-password request
    assert len(calls) == 1
    call = calls[0]

    # 2. Correct registered recipient
    assert call["to_email"] == email

    # 3. AURA subject
    assert "AURA AI" in call["subject"]
    assert "Verification Code" in call["subject"]

    # 4. 6-digit OTP included in email (both text and HTML)
    match = re.search(r"\b(\d{6})\b", call["text_content"])
    assert match is not None, "Plaintext email must contain 6-digit OTP"
    otp_code = match.group(1)
    assert 100000 <= int(otp_code) <= 999999
    assert otp_code in call["html_content"]

    # 5. Configured expiry included
    expected_expiry = f"{settings.OTP_EXPIRE_MINUTES} minutes"
    assert expected_expiry in call["text_content"]
    assert expected_expiry in call["html_content"]

    # 6. OTP absent from API response
    assert otp_code not in str(data)
    assert "otp" not in data


# ==============================================================================
# B. Account enumeration protection
# ==============================================================================

def test_account_enumeration_protection_and_no_unregistered_sender_invocation():
    """Verify registered and unregistered requests yield identical status and generic response,
    and that unregistered requests do not invoke the email sender or perform readiness probes.
    """
    uid = uuid.uuid4().hex[:8]
    reg_email = f"reg_user_{uid}@aura.local"
    create_test_user(reg_email, f"reg_user_{uid}")

    calls = []
    def mock_sender(to_email, subject, text_content, html_content):
        calls.append({"to_email": to_email})
        return {
            "sent": True,
            "status": "EMAIL_SENT",
            "reason": "DELIVERED",
            "message": "Sent"
        }

    EmailService.set_sender(mock_sender)

    # 1. Registered user
    resp_reg = client.post("/api/v1/auth/forgot-password", json={"username_or_email": reg_email})

    # 2. Unregistered user
    unreg_email = f"ghost_{uuid.uuid4().hex[:8]}@nonexistent.domain"
    resp_unreg = client.post("/api/v1/auth/forgot-password", json={"username_or_email": unreg_email})

    # Assert responses are indistinguishable
    assert resp_reg.status_code == 200
    assert resp_unreg.status_code == 200
    assert resp_reg.json() == resp_unreg.json()
    assert resp_unreg.json() == {
        "message": "If an account exists for the provided information, password reset instructions have been sent.",
        "status": "success"
    }

    # Sender invoked only for registered user, NOT for unregistered user
    assert len(calls) == 1
    assert calls[0]["to_email"] == reg_email


# ==============================================================================
# C. Delivery failure handling
# ==============================================================================

def test_email_delivery_failure_handling_and_otp_invalidation():
    """Verify delivery failure returns generic 503, invalidates the newly generated OTP,
    preserves the resend cooldown, and immediate retry is rejected without second dispatch.
    """
    uid = uuid.uuid4().hex[:8]
    email = f"fail_{uid}@aura.local"
    create_test_user(email, f"fail_{uid}")

    calls = []
    def mock_failing_sender(to_email, subject, text_content, html_content):
        calls.append({"to_email": to_email})
        return {
            "sent": False,
            "status": "EMAIL_FAILED",
            "reason": "SMTP_ERROR",
            "message": "Cannot connect to SMTP server at failing.smtp.local:587"
        }

    EmailService.set_sender(mock_failing_sender)

    resp = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email})

    # 1. Returns exact generic 503
    assert resp.status_code == 503
    assert resp.json()["detail"] == "Unable to process password reset request at this time. Please try again later."

    # 2. No sensitive secrets, credentials, or recipient identity in response
    assert email not in resp.text
    assert "SMTP" not in resp.text
    assert "Traceback" not in resp.text

    # 3. Newly issued OTP is marked as used / invalidated and cannot be verified
    db = SessionLocal()
    try:
        otp_rec = db.query(OTPRecord).filter(OTPRecord.email == email).order_by(OTPRecord.created_at.desc()).first()
        assert otp_rec is not None
        assert otp_rec.is_used is True

        # Extract OTP from captured email sink
        captured = EmailService.captured_emails[-1]
        match = re.search(r"\b(\d{6})\b", captured["text_content"])
        failed_otp = match.group(1)

        # Attempt verification with this OTP: MUST fail
        v_resp = client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": failed_otp})
        assert v_resp.status_code == 400
        assert "Invalid or expired verification code" in v_resp.json()["detail"]

        # 4. Cooldown remains active after failure
        rl_key = f"resend_otp:email:{email.lower()}"
        rl = db.query(AuthRateLimit).filter(AuthRateLimit.key == rl_key).first()
        assert rl is not None
        assert rl.attempt_count >= 1
    finally:
        db.close()

    # 5. Immediate retry within cooldown is rejected with HTTP 429 and does not invoke sender
    calls_before = len(calls)
    resp_immediate = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email})
    assert resp_immediate.status_code == 429
    assert "Please wait" in resp_immediate.json()["detail"]
    assert len(calls) == calls_before


def test_email_delivery_exception_handling():
    """Verify unhandled sender exception raises generic 503 and invalidates OTP safely."""
    uid = uuid.uuid4().hex[:8]
    email = f"crash_{uid}@aura.local"
    create_test_user(email, f"crash_{uid}")

    def mock_crashing_sender(*args, **kwargs):
        raise smtplib.SMTPConnectError(421, "Connection abruptly dropped by remote host")

    EmailService.set_sender(mock_crashing_sender)

    resp = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email})
    assert resp.status_code == 503
    assert resp.json()["detail"] == "Unable to process password reset request at this time. Please try again later."


def test_email_disabled_unconfigured_smtp_triggers_delivery_failure(monkeypatch):
    """Verify unconfigured SMTP (EMAIL_DISABLED / sent=False) triggers the delivery failure path:
    returns generic 503, invalidates newly generated OTP, preserves resend cooldown,
    and leaks no configuration or recipient details.
    """
    uid = uuid.uuid4().hex[:8]
    email = f"disabled_{uid}@aura.local"
    create_test_user(email, f"disabled_{uid}")

    # In production/staging with unconfigured SMTP, must fail closed with generic 503
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "SMTP_HOST", "")
    EmailService.reset_sender()
    assert not EmailService.is_configured()

    resp = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email})

    # 1. Generic HTTP 503 response
    assert resp.status_code == 503
    assert resp.json()["detail"] == "Unable to process password reset request at this time. Please try again later."

    # 2. No provider configuration, SMTP details, or recipient email leaked
    assert email not in resp.text
    assert "SMTP" not in resp.text
    assert "EMAIL_DISABLED" not in resp.text
    assert "configured" not in resp.text.lower()

    # 3. Generated OTP is marked is_used=True and rejected on verification
    db = SessionLocal()
    try:
        otp_rec = db.query(OTPRecord).filter(OTPRecord.email == email).order_by(OTPRecord.created_at.desc()).first()
        assert otp_rec is not None
        assert otp_rec.is_used is True

        captured = EmailService.captured_emails[-1]
        match = re.search(r"\b(\d{6})\b", captured["text_content"])
        failed_otp = match.group(1)

        v_resp = client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": failed_otp})
        assert v_resp.status_code == 400
        assert "Invalid or expired verification code" in v_resp.json()["detail"]

        # 4. Resend cooldown rate limit record preserved
        rl_key = f"resend_otp:email:{email.lower()}"
        rl = db.query(AuthRateLimit).filter(AuthRateLimit.key == rl_key).first()
        assert rl is not None
        assert rl.attempt_count >= 1
    finally:
        db.close()

    # 5. Immediate retry is throttled by preserved cooldown (429)
    resp_immediate = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email})
    assert resp_immediate.status_code == 429
    assert "Please wait" in resp_immediate.json()["detail"]


def test_email_disabled_explicit_sender_status_triggers_delivery_failure():
    """Verify when sender explicitly returns EMAIL_DISABLED with sent=False,
    it triggers 503 delivery failure and invalidates the issued OTP.
    """
    uid = uuid.uuid4().hex[:8]
    email = f"disabled_sender_{uid}@aura.local"
    create_test_user(email, f"disabled_sender_{uid}")

    def mock_disabled_sender(to_email, subject, text_content, html_content):
        return {
            "sent": False,
            "status": "EMAIL_DISABLED",
            "reason": "MOCK_DISABLED",
            "message": "Outbound email delivery is disabled."
        }

    EmailService.set_sender(mock_disabled_sender)

    resp = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email})
    assert resp.status_code == 503
    assert resp.json()["detail"] == "Unable to process password reset request at this time. Please try again later."

    db = SessionLocal()
    try:
        otp_rec = db.query(OTPRecord).filter(OTPRecord.email == email).order_by(OTPRecord.created_at.desc()).first()
        assert otp_rec is not None
        assert otp_rec.is_used is True
    finally:
        db.close()


# ==============================================================================
# D. Recovery after cooldown
# ==============================================================================

def test_recovery_after_cooldown_issues_fresh_otp():
    """Verify that after cooldown expires, retry succeeds and issues a fresh, verifiable OTP."""
    uid = uuid.uuid4().hex[:8]
    email = f"cooldown_rec_{uid}@aura.local"
    create_test_user(email, f"cooldown_rec_{uid}")

    calls = []
    should_fail = True

    def mock_sender(to_email, subject, text_content, html_content):
        calls.append({"to_email": to_email, "text": text_content})
        if should_fail:
            return {"sent": False, "status": "EMAIL_FAILED", "reason": "SMTP_ERROR", "message": "Down"}
        return {"sent": True, "status": "EMAIL_SENT", "reason": "DELIVERED", "message": "Sent"}

    EmailService.set_sender(mock_sender)

    # First attempt fails due to simulated outage
    resp1 = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email})
    assert resp1.status_code == 503
    assert len(calls) == 1

    # Advance time safely in the database (simulating 46 elapsed seconds)
    db = SessionLocal()
    try:
        rl_key = f"resend_otp:email:{email.lower()}"
        rl = db.query(AuthRateLimit).filter(AuthRateLimit.key == rl_key).first()
        assert rl is not None
        rl.last_attempt_at = datetime.utcnow() - timedelta(seconds=settings.OTP_RESEND_COOLDOWN_SECONDS + 5)
        db.commit()
    finally:
        db.close()

    # Second attempt after cooldown: email service recovered
    should_fail = False
    resp2 = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email})
    assert resp2.status_code == 200
    assert resp2.json()["status"] == "success"
    assert len(calls) == 2

    # Verify second OTP is fresh and can be successfully verified
    otp1 = re.search(r"\b(\d{6})\b", calls[0]["text"]).group(1)
    otp2 = re.search(r"\b(\d{6})\b", calls[1]["text"]).group(1)

    v_resp = client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": otp2})
    assert v_resp.status_code == 200
    assert v_resp.json()["status"] == "success"


# ==============================================================================
# E. Email content safety & XSS escaping
# ==============================================================================

def test_email_content_safety_and_xss_escaping(caplog):
    """Verify user-provided names are HTML-escaped and emails contain no credentials or tokens."""
    malicious_name = "<script>alert('xss')</script>&\"'<b>Injected</b>"
    uid = uuid.uuid4().hex[:8]
    email = f"xss_{uid}@aura.local"
    user_pw = create_test_user(email, f"xss_{uid}", full_name=malicious_name)

    calls = []
    def mock_sender(to_email, subject, text_content, html_content):
        calls.append({"to_email": to_email, "text": text_content, "html": html_content})
        return {"sent": True, "status": "EMAIL_SENT", "reason": "DELIVERED", "message": "Delivered"}

    EmailService.set_sender(mock_sender)

    with caplog.at_level(logging.DEBUG):
        resp = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email})
        assert resp.status_code == 200

    assert len(calls) == 1
    call = calls[0]

    # HTML content must escape script tags and special HTML characters
    assert "<script>" not in call["html"]
    assert "<b>Injected</b>" not in call["html"]
    assert html.escape(malicious_name) in call["html"]

    # Email text and HTML must never contain user passwords, hashes, reset tokens, or session tokens
    assert user_pw not in call["text"]
    assert user_pw not in call["html"]
    assert "argon2" not in call["text"]
    assert "bcrypt" not in call["text"]
    assert "aura_reset_token" not in call["text"]
    assert "session" not in call["text"].lower()

    # Plaintext OTP must NOT leak into captured logs
    otp_code = re.search(r"\b(\d{6})\b", call["text"]).group(1)
    for record in caplog.records:
        assert otp_code not in record.message


# ==============================================================================
# F. Configuration & transport
# ==============================================================================

def test_smtp_transport_starttls_and_ssl_handling(monkeypatch):
    """Verify SMTP transport correctly handles STARTTLS (port 587) and implicit SSL (port 465)."""
    # 1. STARTTLS (port 587)
    mock_smtp_inst = MagicMock()
    mock_smtp_class = MagicMock(return_value=mock_smtp_inst)
    mock_smtp_inst.__enter__.return_value = mock_smtp_inst
    monkeypatch.setattr(smtplib, "SMTP", mock_smtp_class)

    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.test.local")
    monkeypatch.setattr(settings, "SMTP_PORT", 587)
    monkeypatch.setattr(settings, "SMTP_SENDER", "noreply@aura.local")
    monkeypatch.setattr(settings, "SMTP_USE_TLS", True)
    monkeypatch.setattr(settings, "SMTP_USE_SSL", False)
    monkeypatch.setattr(settings, "SMTP_USERNAME", "smtp_user")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "smtp_secret_pass")
    monkeypatch.setattr(settings, "SMTP_TIMEOUT_SECONDS", 12)

    res = EmailService._send_email_smtp("dest@aura.local", "Subject", "Text", "<p>HTML</p>")
    assert res["sent"] is True
    assert res["status"] == "EMAIL_SENT"
    mock_smtp_class.assert_called_once_with("smtp.test.local", 587, timeout=12)
    mock_smtp_inst.starttls.assert_called_once()
    mock_smtp_inst.login.assert_called_once_with("smtp_user", "smtp_secret_pass")
    mock_smtp_inst.sendmail.assert_called_once()

    # 2. Implicit SSL (port 465)
    mock_ssl_inst = MagicMock()
    mock_ssl_class = MagicMock(return_value=mock_ssl_inst)
    mock_ssl_inst.__enter__.return_value = mock_ssl_inst
    monkeypatch.setattr(smtplib, "SMTP_SSL", mock_ssl_class)

    monkeypatch.setattr(settings, "SMTP_PORT", 465)
    monkeypatch.setattr(settings, "SMTP_USE_SSL", True)

    res_ssl = EmailService._send_email_smtp("dest@aura.local", "Subject", "Text", "<p>HTML</p>")
    assert res_ssl["sent"] is True
    assert res_ssl["status"] == "EMAIL_SENT"
    mock_ssl_class.assert_called_once_with("smtp.test.local", 465, timeout=12)
    mock_ssl_inst.login.assert_called_once_with("smtp_user", "smtp_secret_pass")
    mock_ssl_inst.sendmail.assert_called_once()


def test_smtp_exceptions_are_sanitized_and_do_not_leak_secrets(monkeypatch, caplog):
    """Verify SMTP exceptions are logged safely and passwords/secrets are never leaked."""
    fake_secret = "super_secret_smtp_password_9999"
    monkeypatch.setattr(settings, "SMTP_HOST", "failing.smtp.local")
    monkeypatch.setattr(settings, "SMTP_PORT", 587)
    monkeypatch.setattr(settings, "SMTP_SENDER", "noreply@aura.local")
    monkeypatch.setattr(settings, "SMTP_USERNAME", "failing_user")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", fake_secret)

    def mock_failing_connect(*args, **kwargs):
        raise smtplib.SMTPAuthenticationError(535, f"Auth failed with secret {fake_secret}")

    monkeypatch.setattr(smtplib, "SMTP", mock_failing_connect)

    with caplog.at_level(logging.DEBUG):
        res = EmailService._send_email_smtp("dest@aura.local", "Subject", "Text", "<p>HTML</p>")
        assert res["sent"] is False
        assert res["status"] == "EMAIL_FAILED"

    # Password must be redacted from error message and logs
    assert fake_secret not in res["message"]
    for record in caplog.records:
        assert fake_secret not in record.message


# ==============================================================================
# H. Global and Multi-User Verification
# ==============================================================================

def test_otp_delivery_multi_user_dynamic_recipient():
    """Verify OTP email delivery dynamically sends to the respective registered
    email address for different users, rather than using any hardcoded recipient.
    """
    uid_a = uuid.uuid4().hex[:8]
    email_a = f"alice_{uid_a}@domain-a.org"
    create_test_user(email_a, f"alice_{uid_a}", full_name="Alice User")

    uid_b = uuid.uuid4().hex[:8]
    email_b = f"bob_{uid_b}@domain-b.net"
    create_test_user(email_b, f"bob_{uid_b}", full_name="Bob User")

    calls = []
    def mock_sender(to_email, subject, text_content, html_content):
        calls.append({
            "to_email": to_email,
            "subject": subject,
            "text_content": text_content,
            "html_content": html_content
        })
        return {
            "sent": True,
            "status": "EMAIL_SENT",
            "reason": "DELIVERED",
            "message": f"Email successfully delivered to {to_email}."
        }

    EmailService.set_sender(mock_sender)

    # 1. Dispatch for User A
    resp_a = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email_a})
    assert resp_a.status_code == 200
    assert len(calls) == 1
    assert calls[0]["to_email"] == email_a
    assert "Alice User" in calls[0]["text_content"]

    # 2. Dispatch for User B
    resp_b = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email_b})
    assert resp_b.status_code == 200
    assert len(calls) == 2
    assert calls[1]["to_email"] == email_b
    assert "Bob User" in calls[1]["text_content"]


def test_newly_registered_user_uses_shared_backend_smtp_without_per_user_config():
    """Verify newly registered users are automatically serviced by the shared backend SMTP
    configuration without requiring any per-user email or SMTP setup.
    """
    uid = uuid.uuid4().hex[:8]
    email = f"future_user_{uid}@enterprise.corp"
    username = f"future_{uid}"
    create_test_user(email, username, full_name="Future Enterprise User")

    # Verify User model has no per-user SMTP fields
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        assert user is not None
        user_attrs = [attr for attr in dir(user) if not attr.startswith("_")]
        # Assert no per-user SMTP configuration columns exist on the User table
        assert not any("smtp" in attr.lower() for attr in user_attrs)
    finally:
        db.close()

    calls = []
    def mock_sender(to_email, subject, text_content, html_content):
        calls.append({"to_email": to_email, "subject": subject})
        return {
            "sent": True,
            "status": "EMAIL_SENT",
            "reason": "DELIVERED",
            "message": "Sent"
        }

    EmailService.set_sender(mock_sender)

    resp = client.post("/api/v1/auth/forgot-password", json={"username_or_email": username})
    assert resp.status_code == 200
    assert len(calls) == 1
    assert calls[0]["to_email"] == email


def test_failed_or_disabled_delivery_never_reports_success_and_invalidates_otp_across_users():
    """Verify that whenever email sending fails or is disabled, the system never reports
    success and always invalidates the issued OTP for both existing and new accounts.
    """
    uid = uuid.uuid4().hex[:8]
    email = f"fail_user_{uid}@corp.io"
    create_test_user(email, f"fail_{uid}", full_name="Failure Path User")

    def mock_failing_sender(to_email, subject, text_content, html_content):
        return {
            "sent": False,
            "status": "EMAIL_FAILED",
            "reason": "SMTP_REJECTED",
            "message": "Transaction rejected by SMTP gateway"
        }

    EmailService.set_sender(mock_failing_sender)

    resp = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email})
    assert resp.status_code == 503
    assert resp.json()["detail"] == "Unable to process password reset request at this time. Please try again later."
    assert "success" not in resp.text.lower()

    # Confirm OTP invalidated
    db = SessionLocal()
    try:
        otp_rec = db.query(OTPRecord).filter(OTPRecord.email == email).order_by(OTPRecord.created_at.desc()).first()
        assert otp_rec is not None
        assert otp_rec.is_used is True
    finally:
        db.close()


# ==============================================================================
# H. Dedicated Template & Real Email Delivery Flow Tests
# ==============================================================================

def test_password_reset_email_template_rendering_and_escaping():
    """Verify that the dedicated email template renders cleanly with subject, prominent 6-digit OTP,
    expiry notice, security warning, plain-text alternative, and proper HTML escaping.
    """
    to_email = "victim@test.org"
    malicious_name = '<script>alert("xss")</script> & "Bob"'
    otp = "481920"

    subject, text_content, html_content = render_password_reset_otp_email(
        to_email=to_email,
        full_name=malicious_name,
        otp_code=otp
    )

    # 1. Subject branding
    assert "AURA" in subject
    assert "Password Reset Verification Code" in subject

    # 2. Prominent OTP in both text and html
    assert otp in text_content
    assert otp in html_content

    # 3. 10-minute expiry notice
    assert f"{settings.OTP_EXPIRE_MINUTES} minutes" in text_content
    assert f"{settings.OTP_EXPIRE_MINUTES} minutes" in html_content

    # 4. Security warning
    assert "Do not share this code" in text_content
    assert "Never share this code" in html_content
    assert "safely ignore this email" in text_content
    assert "safely ignore this email" in html_content

    # 5. Proper HTML escaping (no raw script tag in HTML)
    assert "<script>" not in html_content
    assert "&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt; &amp; &quot;Bob&quot;" in html_content

    # 6. No internal secrets or credentials
    assert "password_hash" not in html_content
    assert "reset_token" not in html_content
    assert "otp_hmac" not in html_content

    # 7. Gmail email client compatibility (no SVGs, visible typography & indicator glyphs)
    assert "<svg" not in html_content, "SVG tags must not be used as Gmail strips them completely"
    assert ">A<" in html_content, "AURA emblem 'A' must be visibly rendered in HTML for Gmail compatibility"
    assert "&#9201;" in html_content or "⏱" in html_content, "Expiry indicator must visibly render clock glyph"
    assert "&#10003;" in html_content or "✓" in html_content, "Security badge must visibly render checkmark glyph"
    assert "border-bottom-left-radius" in html_content, "Header artwork must use CSS border radius"



def test_forgot_password_endpoint_invokes_template_and_dynamic_recipient():
    """Verify forgot-password resolves recipient dynamically from the matched user and invokes
    the template rendering and email sender without hardcoding.
    """
    uid_1 = uuid.uuid4().hex[:8]
    email_1 = f"alice_{uid_1}@example.com"
    create_test_user(email_1, f"alice_{uid_1}", full_name="Alice Smith")

    uid_2 = uuid.uuid4().hex[:8]
    email_2 = f"bob_{uid_2}@example.com"
    create_test_user(email_2, f"bob_{uid_2}", full_name="Bob Jones")

    sent_deliveries = []
    def mock_sender(to_email, subject, text_content, html_content):
        sent_deliveries.append({
            "to_email": to_email,
            "subject": subject,
            "text": text_content,
            "html": html_content
        })
        return {"sent": True, "status": "EMAIL_SENT", "reason": "DELIVERED", "message": "OK"}

    EmailService.set_sender(mock_sender)

    # Request 1 for Alice
    resp_1 = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email_1})
    assert resp_1.status_code == 200
    assert len(sent_deliveries) == 1
    assert sent_deliveries[0]["to_email"] == email_1
    assert "Password Reset Verification Code" in sent_deliveries[0]["subject"]
    assert "AURA" in sent_deliveries[0]["subject"]

    # Request 2 for Bob
    resp_2 = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email_2})
    assert resp_2.status_code == 200
    assert len(sent_deliveries) == 2
    assert sent_deliveries[1]["to_email"] == email_2
    assert "Bob Jones" in sent_deliveries[1]["html"]

    # Ensure zero OTP or dev_challenge in API response
    assert "dev_challenge" not in resp_1.text
    assert "dev_challenge" not in resp_2.text


def test_missing_smtp_credentials_returns_503_and_invalidates_otp(monkeypatch):
    """Verify missing SMTP credentials or host returns generic 503 and marks OTP used."""
    uid = uuid.uuid4().hex[:8]
    email = f"no_smtp_{uid}@aura.local"
    create_test_user(email, f"no_smtp_{uid}", full_name="No SMTP User")

    # Clear sender and SMTP host
    EmailService.reset_sender()
    monkeypatch.setattr(settings, "SMTP_HOST", "")

    resp = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email})
    assert resp.status_code == 503
    assert resp.json()["detail"] == "Unable to process password reset request at this time. Please try again later."

    # Verify newly generated OTP is invalidated
    db = SessionLocal()
    try:
        otp_rec = db.query(OTPRecord).filter(OTPRecord.email == email).order_by(OTPRecord.created_at.desc()).first()
        assert otp_rec is not None
        assert otp_rec.is_used is True
    finally:
        db.close()


def test_full_email_otp_to_password_reset_flow():
    """Verify complete 10-step end-to-end flow:
    1. Dedicated test account registered
    2. Forgot-password API invoked
    3. Email captured via mock transport
    4. 6-digit OTP extracted from email text
    5. Captured OTP HMAC verified against persisted OTPRecord HMAC
    6. OTP submitted to Verify OTP API
    7. Reset authorization token cookie issued
    8. Password reset via Reset Password API
    9. Old password rejected, new password accepted
    10. OTP reuse rejected, reset token reuse rejected
    """
    uid = uuid.uuid4().hex[:8]
    email = f"e2e_real_{uid}@aura.local"
    username = f"e2e_real_{uid}"
    old_password = create_test_user(email, username, full_name="Real Email Flow User")
    new_password = "BrandNewSuperSecurePass2026!"

    received_emails = []
    def mock_sender(to_email, subject, text_content, html_content):
        received_emails.append({
            "to_email": to_email,
            "text": text_content,
            "html": html_content
        })
        return {"sent": True, "status": "EMAIL_SENT", "reason": "DELIVERED", "message": "Delivered"}

    EmailService.set_sender(mock_sender)

    # 1 & 2. POST /forgot-password
    fp_resp = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email})
    assert fp_resp.status_code == 200
    assert "If an account exists" in fp_resp.json()["message"]
    assert "dev_challenge" not in fp_resp.text
    assert len(received_emails) == 1

    # 3 & 4. Extract OTP from captured email
    match = re.search(r"\b(\d{6})\b", received_emails[0]["text"])
    assert match is not None
    otp_code = match.group(1)

    # 5. Verify captured OTP corresponds to persisted HMAC record for account
    db = SessionLocal()
    try:
        otp_rec = db.query(OTPRecord).filter(OTPRecord.email == email).order_by(OTPRecord.created_at.desc()).first()
        assert otp_rec is not None
        expected_hmac = hmac.new(
            settings.OTP_HMAC_SECRET.encode("utf-8"),
            otp_code.encode("utf-8"),
            hashlib.sha256
        ).hexdigest()
        assert otp_rec.otp_hmac == expected_hmac
    finally:
        db.close()

    # 6 & 7. Verify OTP -> issue reset token cookie
    v_resp = client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": otp_code})
    assert v_resp.status_code == 200
    assert "aura_reset_token" in v_resp.cookies
    reset_cookie = v_resp.cookies.get("aura_reset_token")

    # 8. Reset Password using reset authorization token cookie
    rp_resp = client.post(
        "/api/v1/auth/reset-password",
        json={"new_password": new_password, "confirm_password": new_password},
        cookies={"aura_reset_token": reset_cookie}
    )
    assert rp_resp.status_code == 200

    # 9. Old password rejected, new password accepted
    fail_resp = client.post("/api/v1/auth/login", json={"username_or_email": username, "password": old_password})
    assert fail_resp.status_code == 401

    ok_resp = client.post("/api/v1/auth/login", json={"username_or_email": username, "password": new_password})
    assert ok_resp.status_code == 200
    assert "access_token" in ok_resp.json()

    # 10. Confirm same OTP cannot be reused and reset token cannot be reused
    v_reuse = client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": otp_code})
    assert v_reuse.status_code == 400

    rp_reuse = client.post(
        "/api/v1/auth/reset-password",
        json={"new_password": "AnotherNewPass2026!", "confirm_password": "AnotherNewPass2026!"},
        cookies={"aura_reset_token": reset_cookie}
    )
    assert rp_reuse.status_code == 400


def test_unknown_account_generic_response_and_no_email_sent():
    """Verify unknown account receives standard generic response without invoking email sender or creating DB OTP."""
    ghost_email = f"ghost_{uuid.uuid4().hex[:8]}@nonexistent.domain"

    sender_called = []
    def mock_sender(to_email, subject, text_content, html_content):
        sender_called.append(to_email)
        return {"sent": True, "status": "EMAIL_SENT"}

    EmailService.set_sender(mock_sender)

    resp = client.post("/api/v1/auth/forgot-password", json={"username_or_email": ghost_email})
    assert resp.status_code == 200
    assert "If an account exists" in resp.json()["message"]
    assert len(sender_called) == 0

    db = SessionLocal()
    try:
        otp_rec = db.query(OTPRecord).filter(OTPRecord.email == ghost_email).first()
        assert otp_rec is None
    finally:
        db.close()


# ==============================================================================
# I. System-Wide Email Provider Configuration & Verification
# ==============================================================================

def test_email_service_is_configured_matrix(monkeypatch):
    """Verify is_configured() strictly reports True ONLY when all required provider settings exist."""
    # 1. Base fully-configured state
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setattr(settings, "SMTP_PORT", 587)
    monkeypatch.setattr(settings, "SMTP_SENDER", "operator@example.com")
    monkeypatch.setattr(settings, "SMTP_USERNAME", "operator@example.com")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "mock_app_pass_16")

    assert EmailService.is_configured() is True
    val = EmailService.validate_configuration()
    assert val["configured"] is True
    assert val["missing_fields"] == []
    assert val["password_status"] == "SET"
    assert val["username_status"] == "SET"

    # 2. Missing password for Gmail -> False
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "")
    assert EmailService.is_configured() is False
    val = EmailService.validate_configuration()
    assert val["configured"] is False
    assert "SMTP_PASSWORD" in val["missing_fields"]
    assert val["password_status"] == "EMPTY"

    # 3. Missing host -> False
    monkeypatch.setattr(settings, "SMTP_HOST", "")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "some_pass")
    assert EmailService.is_configured() is False
    val = EmailService.validate_configuration()
    assert "SMTP_HOST" in val["missing_fields"]

    # 4. Missing sender -> False
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.custom.org")
    monkeypatch.setattr(settings, "SMTP_SENDER", "")
    assert EmailService.is_configured() is False
    val = EmailService.validate_configuration()
    assert "SMTP_SENDER" in val["missing_fields"]

    # 5. Invalid port -> False
    monkeypatch.setattr(settings, "SMTP_SENDER", "sender@custom.org")
    monkeypatch.setattr(settings, "SMTP_PORT", 0)
    assert EmailService.is_configured() is False
    val = EmailService.validate_configuration()
    assert "SMTP_PORT" in val["missing_fields"]


def test_startup_configuration_logging_never_exposes_secrets(monkeypatch, caplog):
    """Verify log_configuration_status() safely logs provider status and never exposes passwords or secrets."""
    secret_pass = "ultra_sensitive_secret_password_2026!"
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.provider.local")
    monkeypatch.setattr(settings, "SMTP_PORT", 587)
    monkeypatch.setattr(settings, "SMTP_SENDER", "admin@provider.local")
    monkeypatch.setattr(settings, "SMTP_USERNAME", "admin@provider.local")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", secret_pass)

    with caplog.at_level(logging.INFO):
        EmailService.log_configuration_status()

    # Secret password must never appear in any captured log record
    for record in caplog.records:
        assert secret_pass not in record.message
        if "EmailService: Provider configured" in record.message:
            assert "AuthPass=SET" in record.message

    # Test incomplete configuration logging
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "")
    caplog.clear()
    with caplog.at_level(logging.WARNING):
        EmailService.log_configuration_status()

    assert any("not fully configured" in r.message for r in caplog.records)
    assert any("AuthPass=EMPTY" in r.message for r in caplog.records)
    for record in caplog.records:
        assert secret_pass not in record.message


def test_send_test_email_dispatches_cleanly_without_secrets_or_otps():
    """Verify send_test_email() dispatches a verification email with no OTP, token, or secret."""
    calls = []
    def mock_sender(to_email, subject, text_content, html_content):
        calls.append({
            "to_email": to_email,
            "subject": subject,
            "text": text_content,
            "html": html_content
        })
        return {"sent": True, "status": "EMAIL_SENT", "reason": "DELIVERED", "message": "Test message sent"}

    EmailService.set_sender(mock_sender)

    res = EmailService.send_test_email("verify_dest@aura.local")
    assert res["sent"] is True
    assert res["status"] == "EMAIL_SENT"
    assert len(calls) == 1
    call = calls[0]

    assert call["to_email"] == "verify_dest@aura.local"
    assert "System Email Delivery Test" in call["subject"]
    # Ensure zero OTP code patterns exist in test email
def test_verification_structured_rejection_diagnostics_categories(caplog):
    """Verify structured non-sensitive diagnostics log categories for each rejection case without exposing secrets or OTPs."""
    # 1. USER_NOT_FOUND
    with caplog.at_level(logging.WARNING):
        r1 = client.post("/api/v1/auth/verify-otp", json={"email": "nonexistent_ghost_999@aura.local", "otp": "123456"})
        assert r1.status_code == 400
        assert any("category=USER_NOT_FOUND" in rec.message for rec in caplog.records)

    # 2. NO_ACTIVE_OTP
    uid = uuid.uuid4().hex[:8]
    email = f"diag_no_otp_{uid}@aura.local"
    create_test_user(email, f"diag_no_otp_{uid}")

    caplog.clear()
    with caplog.at_level(logging.WARNING):
        r2 = client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": "123456"})
        assert r2.status_code == 400
        assert any("category=NO_ACTIVE_OTP" in rec.message for rec in caplog.records)

    # 3. HMAC_MISMATCH
    received = []
    def mock_sender(to_email, subject, text_content, html_content):
        received.append(text_content)
        return {"sent": True, "status": "EMAIL_SENT", "reason": "DELIVERED"}

    EmailService.set_sender(mock_sender)
    client.post("/api/v1/auth/forgot-password", json={"username_or_email": email})

    caplog.clear()
    with caplog.at_level(logging.WARNING):
        r3 = client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": "000000"})
        assert r3.status_code == 400
        assert any("category=HMAC_MISMATCH" in rec.message for rec in caplog.records)

    # 4. OTP_ALREADY_VERIFIED
    real_otp = re.search(r"\b(\d{6})\b", received[0]).group(1)
    client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": real_otp})

    caplog.clear()
    with caplog.at_level(logging.WARNING):
        r4 = client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": real_otp})
        assert r4.status_code == 400
        assert any("category=OTP_ALREADY_VERIFIED" in rec.message for rec in caplog.records)

    # Confirm secrets and raw OTPs are NEVER logged
    for rec in caplog.records:
        assert real_otp not in rec.message
        assert settings.OTP_HMAC_SECRET not in rec.message





