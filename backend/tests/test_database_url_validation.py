"""
AURA Database URL Validation & Production Startup Safety Tests
Verifies that DATABASE_URL validation:
- Accepts valid PostgreSQL URLs and preserves SSL query parameters
- Normalizes postgres:// -> postgresql://
- Rejects missing, empty, or malformed URLs with credential-safe errors
- Rejects SQLite in production (never silently falling back to SQLite)
- Preserves SQLite local development compatibility
"""
import os
import subprocess
import sys
import pytest

from sqlalchemy.engine.url import make_url
from app.core.database import validate_and_normalize_database_url


def test_valid_postgresql_url_and_ssl_preserved():
    url = "postgresql://aura_user:secret_pass_123@ep-cool-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
    res = validate_and_normalize_database_url(url, environment="production")
    assert res is not None
    assert isinstance(res, str)
    assert res == "postgresql+psycopg2://aura_user:secret_pass_123@ep-cool-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require"


def test_psycopg3_scheme_normalized_to_psycopg2():
    url = "postgresql+psycopg://aura_user:secret_pass_123@ep-cool-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require"
    res = validate_and_normalize_database_url(url, environment="production")
    assert res == "postgresql+psycopg2://aura_user:secret_pass_123@ep-cool-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require"


def test_legacy_postgres_scheme_normalized():
    url = "postgres://aura_user:secret_pass_123@db.example.com:5432/auradb?sslmode=require"
    res = validate_and_normalize_database_url(url, environment="production")
    assert res == "postgresql+psycopg2://aura_user:secret_pass_123@db.example.com:5432/auradb?sslmode=require"


@pytest.mark.parametrize("scheme", ["postgres://", "postgresql://", "postgresql+psycopg://", "postgresql+psycopg2://"])
def test_all_schemes_normalize_identically_in_app_and_migration(scheme):
    scripts_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "scripts"))
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    from migrate_sqlite_to_postgres import normalize_url

    suffix = "aura_user:Pass_123%21@ep-cool-pooler.us-east-2.aws.neon.tech:5432/neondb?sslmode=require&channel_binding=require&connect_timeout=10&application_name=aura"
    raw = f"{scheme}{suffix}"
    expected = f"postgresql+psycopg2://{suffix}"

    normalized = validate_and_normalize_database_url(raw, environment="production")
    assert normalized == expected
    assert normalize_url(raw) == expected
    # Idempotency: normalizing an already-normalized URL leaves it unchanged
    assert validate_and_normalize_database_url(normalized, environment="production") == expected
    # SQLAlchemy dialect resolution selects psycopg2
    parsed = make_url(normalized)
    assert parsed.drivername == "postgresql+psycopg2"
    assert parsed.get_dialect().driver == "psycopg2"


def test_migration_normalize_url_rejects_sqlite():
    scripts_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "scripts"))
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    from migrate_sqlite_to_postgres import normalize_url

    with pytest.raises(RuntimeError, match="SQLite is not permitted in 'production'"):
        normalize_url("sqlite:///./aura.db")


def test_quoted_and_whitespace_url_trimmed():
    url = "  'postgresql://aura_user:secret_pass@host.neon.tech/auradb?sslmode=require'  "
    res = validate_and_normalize_database_url(url, environment="production")
    assert res == "postgresql+psycopg2://aura_user:secret_pass@host.neon.tech/auradb?sslmode=require"


@pytest.mark.parametrize("bad_url", [None, "", "   ", '""', "''"])
def test_empty_or_missing_url_rejected_in_all_envs(bad_url):
    for env in ("development", "production"):
        with pytest.raises(RuntimeError, match="CRITICAL DATABASE CONFIGURATION ERROR"):
            validate_and_normalize_database_url(bad_url, environment=env)


def test_psql_cli_paste_rejected_without_leaking_credentials():
    secret = "SuperSecretPassword999"
    bad_url = f"psql 'postgresql://user:{secret}@ep-host.neon.tech/neondb?sslmode=require'"
    with pytest.raises(RuntimeError) as exc_info:
        validate_and_normalize_database_url(bad_url, environment="production")
    assert "psql" in str(exc_info.value)
    assert secret not in str(exc_info.value)


def test_malformed_url_rejected_without_leaking_credentials():
    secret = "MySecretPwdXYZ"
    bad_url = f"postgresql://user:{secret}@:badport/db"
    with pytest.raises(RuntimeError) as exc_info:
        validate_and_normalize_database_url(bad_url, environment="production")
    assert "CRITICAL DATABASE CONFIGURATION ERROR" in str(exc_info.value)
    assert secret not in str(exc_info.value)


def test_sqlite_allowed_in_dev_but_blocked_in_production():
    dev_url = validate_and_normalize_database_url("sqlite:///./aura.db", environment="development")
    assert dev_url == "sqlite:///./aura.db"

    with pytest.raises(RuntimeError, match="SQLite is not permitted in 'production'"):
        validate_and_normalize_database_url("sqlite:///./aura.db", environment="production")


def test_production_startup_with_empty_database_url_fails_fast():
    backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    env = os.environ.copy()
    env["PYTHONPATH"] = backend_dir
    env["ENVIRONMENT"] = "production"
    env["DATABASE_URL"] = ""
    env["JWT_SECRET_KEY"] = "prod-jwt-secret-key-must-be-at-least-32-chars!"
    env["OTP_HMAC_SECRET"] = "prod-otp-hmac-secret-must-be-at-least-32-chars!"

    proc = subprocess.run(
        [sys.executable, "-c", "import app.core.database"],
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0
    assert "CRITICAL DATABASE CONFIGURATION ERROR" in proc.stderr
    assert "ArgumentError" not in proc.stderr
