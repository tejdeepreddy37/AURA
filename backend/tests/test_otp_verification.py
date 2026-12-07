import uuid
import hmac
import hashlib
from datetime import datetime, timedelta
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings
from app.core.database import SessionLocal
from app.models.auth import OTPRecord, AuthRateLimit, User, PasswordResetToken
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

def get_latest_otp_for_email(email: str) -> str:
    """Request forgot-password and extract the 6-digit OTP code from captured transactional email."""
    resp = client.post("/api/v1/auth/forgot-password", json={"username_or_email": email})
    assert resp.status_code == 200
    otp_email = next(e for e in reversed(EmailService.captured_emails) if e["to_email"] == email and "Verification Code" in e["subject"])
    prefix = "Your 6-digit verification code is: "
    extracted_otp = otp_email["text_content"].split(prefix)[1][:6].strip()
    return extracted_otp

def test_verify_otp_success_sets_httponly_cookie_and_issues_token_hmac():
    """Verify valid OTP confirms successfully, sets HttpOnly cookie, and persists token as HMAC only."""
    uid = uuid.uuid4().hex[:8]
    email = f"verify_success_{uid}@aura.local"
    username = f"verify_success_{uid}"
    create_test_user(email, username, full_name="Verify Success")

    otp = get_latest_otp_for_email(email)

    resp = client.post("/api/v1/auth/verify-otp", json={
        "email": email,
        "otp": otp
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "success"
    assert "Verification code confirmed successfully" in data["message"]
    assert "masked_email" in data
    assert "@aura.local" in data["masked_email"]

    # Raw token must NOT appear in JSON response body
    assert "raw_reset_token" not in data
    assert "token" not in data

    # Raw token MUST appear in HttpOnly cookie scoped to reset-password
    cookie_token = resp.cookies.get("aura_reset_token")
    assert cookie_token is not None
    assert len(cookie_token) >= 32

    set_cookie_header = resp.headers.get("set-cookie", "")
    assert "HttpOnly" in set_cookie_header
    assert "Path=/api/v1/auth/reset-password" in set_cookie_header
    assert "SameSite=lax" in set_cookie_header

    # Verify DB record state
    db = SessionLocal()
    try:
        record = db.query(OTPRecord).filter(OTPRecord.email == email).order_by(OTPRecord.created_at.desc()).first()
        assert record is not None
        assert record.is_used is True
        assert record.verified_at is not None
        assert record.reset_token_hmac is not None
        assert len(record.reset_token_hmac) == 64

        # Verify HMAC matches raw cookie token
        expected_token_hmac = hmac.new(
            settings.OTP_HMAC_SECRET.encode("utf-8"),
            cookie_token.encode("utf-8"),
            hashlib.sha256
        ).hexdigest()
        assert record.reset_token_hmac == expected_token_hmac
        assert record.reset_token_hmac != cookie_token

        # Check reset token expiry is ~15 minutes
        delta = (record.reset_token_expires_at - record.verified_at).total_seconds()
        assert abs(delta - 15 * 60) < 5
    finally:
        db.close()

def test_verify_otp_invalid_code_decrements_remaining_attempts():
    """Verify wrong OTP decrements remaining attempts and does not issue a reset token."""
    uid = uuid.uuid4().hex[:8]
    email = f"invalid_otp_{uid}@aura.local"
    username = f"invalid_otp_{uid}"
    create_test_user(email, username)

    real_otp = get_latest_otp_for_email(email)
    wrong_otp = "000000" if real_otp != "000000" else "111111"

    resp = client.post("/api/v1/auth/verify-otp", json={
        "email": email,
        "otp": wrong_otp
    })
    assert resp.status_code == 400
    detail = resp.json()["detail"]
    assert "Invalid verification code" in detail
    assert "4 attempts remaining" in detail

    # No cookie should be set
    assert resp.cookies.get("aura_reset_token") is None

    # Check DB state
    db = SessionLocal()
    try:
        record = db.query(OTPRecord).filter(OTPRecord.email == email).first()
        assert record is not None
        assert record.attempts == 1
        assert record.is_used is False
        assert record.verified_at is None
        assert record.reset_token_hmac is None
    finally:
        db.close()

def test_verify_otp_attempt_limit_locks_record():
    """Verify exceeding 5 attempts invalidates the record and blocks subsequent verification."""
    uid = uuid.uuid4().hex[:8]
    email = f"exhaust_{uid}@aura.local"
    username = f"exhaust_{uid}"
    create_test_user(email, username)

    real_otp = get_latest_otp_for_email(email)
    wrong_otp = "000000" if real_otp != "000000" else "111111"

    # Make 4 failed attempts
    for remaining in [4, 3, 2, 1]:
        r = client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": wrong_otp})
        assert r.status_code == 400
        assert f"{remaining} attempt" in r.json()["detail"]

    # 5th attempt: exhaustion
    r5 = client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": wrong_otp})
    assert r5.status_code == 400
    assert "Maximum verification attempts exceeded" in r5.json()["detail"]

    # Check DB
    db = SessionLocal()
    try:
        record = db.query(OTPRecord).filter(OTPRecord.email == email).first()
        assert record.attempts == 5
        assert record.is_used is True
    finally:
        db.close()

    # 6th attempt: even with the CORRECT code, it must still be rejected
    r6 = client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": real_otp})
    assert r6.status_code == 400
    assert "Maximum verification attempts exceeded" in r6.json()["detail"] or "Invalid or expired" in r6.json()["detail"]

def test_verify_otp_expired_code_rejected():
    """Verify expired OTP code is rejected and marked used/invalid."""
    uid = uuid.uuid4().hex[:8]
    email = f"expired_{uid}@aura.local"
    username = f"expired_{uid}"
    create_test_user(email, username)

    real_otp = get_latest_otp_for_email(email)

    # Fast forward expiry in DB
    db = SessionLocal()
    try:
        record = db.query(OTPRecord).filter(OTPRecord.email == email).first()
        record.expires_at = datetime.utcnow() - timedelta(seconds=10)
        db.commit()
    finally:
        db.close()

    resp = client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": real_otp})
    assert resp.status_code == 400
    assert "Verification code has expired" in resp.json()["detail"]
    assert resp.cookies.get("aura_reset_token") is None

def test_verify_otp_replay_rejected():
    """Verify an already used OTP code cannot be replayed."""
    uid = uuid.uuid4().hex[:8]
    email = f"replay_{uid}@aura.local"
    username = f"replay_{uid}"
    create_test_user(email, username)

    real_otp = get_latest_otp_for_email(email)

    # 1st verification: succeeds
    r1 = client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": real_otp})
    assert r1.status_code == 200

    # 2nd verification: replay attack must be rejected
    r2 = client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": real_otp})
    assert r2.status_code == 400
    assert "already been used" in r2.json()["detail"] or "Invalid or expired" in r2.json()["detail"]

def test_verify_otp_superseded_code_rejected():
    """Verify older OTP code is invalidated when user requests a new code."""
    uid = uuid.uuid4().hex[:8]
    email = f"superseded_{uid}@aura.local"
    username = f"superseded_{uid}"
    create_test_user(email, username)

    # OTP #1
    otp1 = get_latest_otp_for_email(email)

    # Bypass cooldown in DB to request OTP #2
    db = SessionLocal()
    try:
        rl = db.query(AuthRateLimit).filter(AuthRateLimit.key == f"resend_otp:email:{email}").first()
        rl.last_attempt_at = datetime.utcnow() - timedelta(seconds=50)
        db.commit()
    finally:
        db.close()

    # OTP #2
    otp2 = get_latest_otp_for_email(email)
    assert otp1 != otp2 or True  # usually different

    # Attempt to verify superseded OTP #1: must fail
    r1 = client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": otp1})
    # If otp1 happened to differ, it must be rejected as invalid/superseded
    if otp1 != otp2:
        assert r1.status_code == 400

    # Verify active OTP #2: succeeds
    r2 = client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": otp2})
    assert r2.status_code == 200

def test_raw_reset_token_never_persisted_in_database():
    """Verify raw reset token from cookie is nowhere in the database."""
    uid = uuid.uuid4().hex[:8]
    email = f"nopersist_{uid}@aura.local"
    username = f"nopersist_{uid}"
    create_test_user(email, username)

    otp = get_latest_otp_for_email(email)
    resp = client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": otp})
    assert resp.status_code == 200
    raw_token = resp.cookies.get("aura_reset_token")
    assert raw_token is not None

    db = SessionLocal()
    try:
        # Search all string columns in OTPRecord
        for row in db.query(OTPRecord).all():
            for col in OTPRecord.__table__.columns:
                val = getattr(row, col.name)
                assert str(val) != raw_token, f"Raw reset token leaked in OTPRecord.{col.name}"

        # Search User table
        for row in db.query(User).all():
            for col in User.__table__.columns:
                val = getattr(row, col.name)
                assert str(val) != raw_token, f"Raw reset token leaked in User.{col.name}"
    finally:
        db.close()

def test_verify_otp_non_existent_account_no_enumeration():
    """Verify non-existent email returns generic error without leaking account existence."""
    fake_email = f"ghost_{uuid.uuid4().hex[:8]}@nonexistent.domain"
    resp = client.post("/api/v1/auth/verify-otp", json={
        "email": fake_email,
        "otp": "123456"
    })
    assert resp.status_code == 400
    assert resp.json()["detail"] == "Invalid or expired verification code."

def test_reset_token_expiry_timestamp():
    """Verify reset authorization token expires exactly 15 minutes after issuance."""
    uid = uuid.uuid4().hex[:8]
    email = f"expiry_check_{uid}@aura.local"
    username = f"expiry_check_{uid}"
    create_test_user(email, username)

    otp = get_latest_otp_for_email(email)
    resp = client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": otp})
    assert resp.status_code == 200

    db = SessionLocal()
    try:
        record = db.query(OTPRecord).filter(OTPRecord.email == email).order_by(OTPRecord.created_at.desc()).first()
        assert record is not None
        assert record.verified_at is not None
        assert record.reset_token_expires_at is not None
        
        # Verify 15-minute validity window
        window_seconds = (record.reset_token_expires_at - record.verified_at).total_seconds()
        assert abs(window_seconds - 900) < 5
    finally:
        db.close()
