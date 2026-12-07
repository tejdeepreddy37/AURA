import os
import tempfile
from pathlib import Path
import pytest
from app.core.config import Settings, DEFAULT_DEV_JWT_SECRET, DEFAULT_DEV_OTP_HMAC_SECRET

VALID_JWT = "test-jwt-secret-min-32-characters-long-key-1"
VALID_OTP = "test-otp-secret-min-32-characters-long-key-2"
SHORT_KEY = "too-short-key-12345"

def test_development_fallback():
    """Verify development fallback sets independent OTP secret in dev mode."""
    s = Settings(ENVIRONMENT="development", OTP_HMAC_SECRET="")
    assert s.ENVIRONMENT == "development"
    assert s.OTP_HMAC_SECRET == DEFAULT_DEV_OTP_HMAC_SECRET
    assert s.OTP_HMAC_SECRET != s.JWT_SECRET_KEY

def test_staging_without_secret_fails():
    """Verify staging environment rejects default dev secrets and empty secrets."""
    with pytest.raises(RuntimeError) as exc_info:
        Settings(
            ENVIRONMENT="staging",
            JWT_SECRET_KEY=VALID_JWT,
            OTP_HMAC_SECRET=""
        )
    assert "OTP_HMAC_SECRET must be an explicit, secure key" in str(exc_info.value)
    assert "staging" in str(exc_info.value)

def test_production_without_secret_fails():
    """Verify production environment rejects missing secrets."""
    with pytest.raises(RuntimeError) as exc_info:
        Settings(
            ENVIRONMENT="production",
            JWT_SECRET_KEY=VALID_JWT,
            OTP_HMAC_SECRET=""
        )
    assert "OTP_HMAC_SECRET must be an explicit, secure key" in str(exc_info.value)
    assert "production" in str(exc_info.value)

def test_short_secrets_fail():
    """Verify non-development environments reject keys shorter than 32 characters."""
    # Short JWT secret
    with pytest.raises(RuntimeError) as exc_info:
        Settings(
            ENVIRONMENT="production",
            JWT_SECRET_KEY=SHORT_KEY,
            OTP_HMAC_SECRET=VALID_OTP
        )
    assert "JWT_SECRET_KEY must be an explicit, secure key" in str(exc_info.value)

    # Short OTP secret
    with pytest.raises(RuntimeError) as exc_info:
        Settings(
            ENVIRONMENT="production",
            JWT_SECRET_KEY=VALID_JWT,
            OTP_HMAC_SECRET=SHORT_KEY
        )
    assert "OTP_HMAC_SECRET must be an explicit, secure key" in str(exc_info.value)

def test_identical_jwt_and_otp_secrets_fail():
    """Verify non-development environments reject identical JWT and OTP secrets."""
    identical_secret = "identically-shared-secret-that-is-at-least-32-chars-long"
    with pytest.raises(RuntimeError) as exc_info:
        Settings(
            ENVIRONMENT="production",
            JWT_SECRET_KEY=identical_secret,
            OTP_HMAC_SECRET=identical_secret
        )
    assert "OTP_HMAC_SECRET must NEVER be identical to JWT_SECRET_KEY" in str(exc_info.value)

def test_uppercase_and_mixed_case_environment_values():
    """Verify environment normalization prevents case-based validation bypasses."""
    # ' PRODUCTION ' must trigger strict validation
    with pytest.raises(RuntimeError) as exc_info:
        Settings(
            ENVIRONMENT=" PRODUCTION ",
            JWT_SECRET_KEY=VALID_JWT,
            OTP_HMAC_SECRET=""
        )
    assert "production" in str(exc_info.value)

    # ' StAgInG ' must trigger strict validation
    with pytest.raises(RuntimeError) as exc_info:
        Settings(
            ENVIRONMENT=" StAgInG ",
            JWT_SECRET_KEY=VALID_JWT,
            OTP_HMAC_SECRET=""
        )
    assert "staging" in str(exc_info.value)

    # ' LOCAL ' should be recognized as permitted development environment
    s_local = Settings(ENVIRONMENT=" LOCAL ", OTP_HMAC_SECRET="")
    assert s_local.ENVIRONMENT == "local"
    assert s_local.OTP_HMAC_SECRET == DEFAULT_DEV_OTP_HMAC_SECRET

def test_valid_production_configuration():
    """Verify valid independent secrets succeed in production."""
    s = Settings(
        ENVIRONMENT="production",
        JWT_SECRET_KEY=VALID_JWT,
        OTP_HMAC_SECRET=VALID_OTP
    )
    assert s.ENVIRONMENT == "production"
    assert s.JWT_SECRET_KEY == VALID_JWT
    assert s.OTP_HMAC_SECRET == VALID_OTP

def test_dotenv_loading_and_precedence():
    """Verify deterministic .env loading and precedence order."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        root_env = tmp_path / "root.env"
        backend_env = tmp_path / "backend.env"

        root_env.write_text("PROJECT_NAME=AURA Root\nDEFAULT_SUPERADMIN_NAME=From Root\n")
        backend_env.write_text("PROJECT_NAME=AURA Backend Overridden\n")

        # Custom subclass targeting temp files to verify precedence
        class TempSettings(Settings):
            model_config = {
                "case_sensitive": True,
                "env_file": (root_env, backend_env),
                "extra": "ignore"
            }

        ts = TempSettings()
        # backend.env overrides root.env
        assert ts.PROJECT_NAME == "AURA Backend Overridden"
        # root.env fallback for non-overridden fields
        assert ts.DEFAULT_SUPERADMIN_NAME == "From Root"

def test_secrets_never_printed_in_error_messages():
    """Verify error messages never expose secret values."""
    sensitive_jwt = "super-secret-customer-jwt-token-1234567890"
    sensitive_otp = "super-secret-customer-otp-token-1234567890"

    with pytest.raises(RuntimeError) as exc_info:
        Settings(
            ENVIRONMENT="production",
            JWT_SECRET_KEY=sensitive_jwt,
            OTP_HMAC_SECRET=sensitive_jwt  # identical
        )
    err_str = str(exc_info.value)
    assert sensitive_jwt not in err_str
    assert sensitive_otp not in err_str
