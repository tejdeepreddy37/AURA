import uuid
import hmac
import hashlib
import logging
from datetime import datetime, timedelta
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings
from app.core.database import SessionLocal
from app.models.auth import OTPRecord, AuthRateLimit, User
from app.services.email_service import EmailService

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

def create_test_user(email: str, username: str, full_name: str = "Test User") -> str:
    """Helper to register an active test user."""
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

def test_otp_format_and_cryptographic_generation():
    """Verify generated OTP is exactly 6 numeric digits and transmitted in transactional email."""
    uid = uuid.uuid4().hex[:8]
    email = f"otp_fmt_{uid}@aura.local"
    username = f"otp_fmt_{uid}"
    create_test_user(email, username, full_name="OTP Format User")

    resp = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email})
    assert resp.status_code == 200
    data = resp.json()
    assert "If an account exists" in data["message"]
    assert data["status"] == "success"

    # Verify captured email
    assert len(EmailService.captured_emails) >= 1
    otp_email = next((e for e in EmailService.captured_emails if e["to_email"] == email and "Verification Code" in e["subject"]), None)
    assert otp_email is not None

    # Extract 6-digit OTP from text content
    text = otp_email["text_content"]
    assert "Your 6-digit verification code is: " in text
    prefix = "Your 6-digit verification code is: "
    start_idx = text.index(prefix) + len(prefix)
    extracted_otp = text[start_idx:start_idx + 6].strip()

    assert len(extracted_otp) == 6
    assert extracted_otp.isdigit()
    assert 100000 <= int(extracted_otp) <= 999999

def test_otp_hmac_storage_never_plaintext():
    """Verify OTP is stored strictly as HMAC-SHA256 and never in plaintext."""
    uid = uuid.uuid4().hex[:8]
    email = f"otp_hmac_{uid}@aura.local"
    username = f"otp_hmac_{uid}"
    create_test_user(email, username, full_name="HMAC Storage User")

    resp = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email})
    assert resp.status_code == 200

    # Get the generated OTP from email sink
    otp_email = next(e for e in EmailService.captured_emails if e["to_email"] == email and "Verification Code" in e["subject"])
    prefix = "Your 6-digit verification code is: "
    extracted_otp = otp_email["text_content"].split(prefix)[1][:6].strip()

    # Query DB directly to inspect stored record
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        assert user is not None

        otp_record = db.query(OTPRecord).filter(
            OTPRecord.email == email,
            OTPRecord.is_used == False
        ).first()

        assert otp_record is not None
        assert otp_record.user_id == user.id

        # Compute expected HMAC using configured OTP_HMAC_SECRET
        expected_hmac = hmac.new(
            settings.OTP_HMAC_SECRET.encode("utf-8"),
            extracted_otp.encode("utf-8"),
            hashlib.sha256
        ).hexdigest()

        # 1. Stored HMAC must match expected HMAC
        assert otp_record.otp_hmac == expected_hmac
        assert len(otp_record.otp_hmac) == 64

        # 2. Plaintext OTP must NOT appear anywhere in the database record attributes
        for col in OTPRecord.__table__.columns:
            val = getattr(otp_record, col.name)
            assert str(extracted_otp) != str(val), f"Plaintext OTP leaked in column {col.name}!"

        # 3. Expiry and defaults
        assert otp_record.purpose == "PASSWORD_RESET"
        assert otp_record.attempts == 0
        assert otp_record.max_attempts == settings.OTP_MAX_ATTEMPTS
        assert otp_record.is_used is False
        assert otp_record.expires_at > otp_record.created_at
        
        # Check expiry is roughly 10 minutes from creation
        delta = (otp_record.expires_at - otp_record.created_at).total_seconds()
        assert abs(delta - settings.OTP_EXPIRE_MINUTES * 60) < 5
    finally:
        db.close()

def test_resend_cooldown_enforcement():
    """Verify 45-second resend cooldown returns HTTP 429 on subsequent immediate attempts."""
    uid = uuid.uuid4().hex[:8]
    email = f"cooldown_{uid}@aura.local"
    username = f"cooldown_{uid}"
    create_test_user(email, username)

    # First request: succeeds
    resp1 = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email})
    assert resp1.status_code == 200

    # Immediate second request within 45s: must fail with HTTP 429
    resp2 = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email})
    assert resp2.status_code == 429
    err = resp2.json()["detail"]
    assert "Please wait" in err
    assert "seconds before requesting another verification code" in err

    # Verify no second OTPRecord was created
    db = SessionLocal()
    try:
        count = db.query(OTPRecord).filter(OTPRecord.email == email).count()
        assert count == 1

        # Simulate the passage of 46 seconds by modifying the AuthRateLimit record
        rate_key = f"resend_otp:email:{email.lower()}"
        rl = db.query(AuthRateLimit).filter(AuthRateLimit.key == rate_key).first()
        assert rl is not None
        rl.last_attempt_at = datetime.utcnow() - timedelta(seconds=46)
        db.commit()
    finally:
        db.close()

    # Now request again after cooldown: should succeed
    resp3 = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email})
    assert resp3.status_code == 200

    # Verify a new OTPRecord was created
    db = SessionLocal()
    try:
        otps = db.query(OTPRecord).filter(OTPRecord.email == email).order_by(OTPRecord.created_at.asc()).all()
        assert len(otps) == 2
        # Previous OTP record must be invalidated (is_used=True)
        assert otps[0].is_used is True
        # New OTP record must be active (is_used=False)
        assert otps[1].is_used is False
    finally:
        db.close()

def test_generic_response_and_non_existent_account_rate_limiting():
    """Verify non-existent emails return identical response and enforce identical rate limiting."""
    fake_email = f"ghost_{uuid.uuid4().hex[:8]}@nonexistent.domain"

    # 1. Non-existent account receives identical 200 generic message
    resp1 = client.post("/api/v1/auth/forgot-password", json={"username_or_email": fake_email})
    assert resp1.status_code == 200
    assert resp1.json()["message"] == "If an account exists for the provided information, password reset instructions have been sent."

    # 2. No OTPRecord should be created in the DB
    db = SessionLocal()
    try:
        count = db.query(OTPRecord).filter(OTPRecord.email == fake_email).count()
        assert count == 0
    finally:
        db.close()

    # 3. Rate limiting STILL applies to non-existent account to prevent enumeration via response timing / behavior
    resp2 = client.post("/api/v1/auth/forgot-password", json={"username_or_email": fake_email})
    assert resp2.status_code == 429
    assert "Please wait" in resp2.json()["detail"]

def test_no_plaintext_otp_leaked_in_logs(caplog):
    """Verify plaintext OTP is never logged during forgot-password request."""
    uid = uuid.uuid4().hex[:8]
    email = f"log_leak_{uid}@aura.local"
    username = f"log_leak_{uid}"
    create_test_user(email, username)

    with caplog.at_level(logging.DEBUG):
        resp = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email})
        assert resp.status_code == 200

    # Extract OTP from email sink
    otp_email = next(e for e in EmailService.captured_emails if e["to_email"] == email and "Verification Code" in e["subject"])
    prefix = "Your 6-digit verification code is: "
    extracted_otp = otp_email["text_content"].split(prefix)[1][:6].strip()

    # Verify that the plaintext 6-digit code does NOT appear in captured log output
    for record in caplog.records:
        assert extracted_otp not in record.message, f"Plaintext OTP found in log message: {record.message}"
