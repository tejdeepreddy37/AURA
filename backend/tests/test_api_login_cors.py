"""
Regression tests verifying production login routing and CORS preflight
for the deployed Vercel frontend origin.
"""
from fastapi.testclient import TestClient
from app.main import app


def test_login_route_registered_at_api_v1_auth_login():
    openapi_paths = app.openapi()["paths"]
    assert "/api/v1/auth/login" in openapi_paths
    assert "post" in openapi_paths["/api/v1/auth/login"]


def test_login_rejects_missing_credentials_without_404():
    client = TestClient(app)
    res = client.post("/api/v1/auth/login", json={"username_or_email": "nonexistent@aura.local", "password": "wrong"})
    assert res.status_code != 404
    assert res.status_code == 401


def test_cors_preflight_allows_configured_origin():
    from app.core.config import settings
    orig = list(settings.CORS_ORIGINS)
    try:
        if "https://aura-iota-lemon-42.vercel.app" not in settings.CORS_ORIGINS:
            settings.CORS_ORIGINS.append("https://aura-iota-lemon-42.vercel.app")
        client = TestClient(app)
        res = client.options(
            "/api/v1/auth/login",
            headers={
                "Origin": "https://aura-iota-lemon-42.vercel.app",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        assert res.status_code in (200, 204)
    finally:
        settings.CORS_ORIGINS = orig


def test_email_service_rejects_placeholder_smtp_values():
    from app.core.config import settings
    from app.services.email_service import EmailService

    orig = (settings.SMTP_HOST, settings.SMTP_USERNAME, settings.SMTP_PASSWORD, settings.SMTP_SENDER)
    try:
        settings.SMTP_HOST = "\tYour email provider's SMTP hostname"
        settings.SMTP_USERNAME = "Your SMTP username"
        settings.SMTP_PASSWORD = "placeholder_password"
        settings.SMTP_SENDER = "noreply@aura.local"
        assert EmailService.is_configured() is False
        status = EmailService.validate_configuration()
        assert status["configured"] is False
        assert "SMTP_HOST" in status["missing_fields"]
    finally:
        settings.SMTP_HOST, settings.SMTP_USERNAME, settings.SMTP_PASSWORD, settings.SMTP_SENDER = orig


def test_settings_parses_plain_string_cors_origins(monkeypatch):
    from app.core.config import Settings
    monkeypatch.setenv("CORS_ORIGINS", "https://aura-iota-lemon-42.vercel.app, https://example.org")
    s = Settings()
    assert s.CORS_ORIGINS == ["https://aura-iota-lemon-42.vercel.app", "https://example.org"]


def test_registration_status_reflects_disabled_public_registration(monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "ALLOW_PUBLIC_REGISTRATION", False)
    client = TestClient(app)

    status_res = client.get("/api/v1/auth/registration-status")
    assert status_res.status_code == 200
    assert status_res.json() == {"allow_public_registration": False}

    reg_res = client.post("/api/v1/auth/register", json={
        "email": "blocked_ui_check@aura.local",
        "password": "Password123!",
        "full_name": "Blocked Check",
    })
    assert reg_res.status_code == 403
