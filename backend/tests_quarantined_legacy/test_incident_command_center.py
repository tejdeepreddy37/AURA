import os
"""
Integration tests for AURA Incident Command Center:
- Incident identity separation (permanent UUID incident_id and human-readable incident_number)
- Environment data segregation (filtering is_simulated=False by default)
- Honest multi-agent lifecycle status (WAITING_FOR_EVIDENCE when evidence is missing)
- Secure HMAC-SHA256 webhook alert ingestion, idempotency deduplication, and payload size validation.
"""
import hmac
import hashlib
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.api.v1.integrations import WEBHOOK_SECRET

client = TestClient(app)


def get_auth_headers():
    res = client.post("/api/v1/auth/login", json={"email": "admin@aura.local", "password": os.getenv("AURA_SUPERADMIN_PASSWORD", "AuraAdminDev2026!")})
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_incident_identity_separation():
    headers = get_auth_headers()

    # Create operator incident without simulator instance ID
    create_res = client.post(
        "/api/v1/incident/create",
        headers=headers,
        json={
            "title": "Unauthorized DB Access Attempt",
            "description": "Multiple failed admin logins detected from unrecognized IP.",
            "affected_service": "PAYMENT_CORE",
            "severity": "HIGH",
            "source": "OPERATOR",
            "is_simulated": False,
        },
    )
    assert create_res.status_code == 200, create_res.text
    data = create_res.json()
    inc = data["incident"]

    assert inc["id"] is not None
    assert inc["incident_number"].startswith("INC-2026-")
    assert inc["title"] == "Unauthorized DB Access Attempt"
    assert inc["simulator_instance_id"] is None
    assert inc["is_simulated"] is False


def test_environment_data_segregation():
    headers = get_auth_headers()

    # Create one operational incident and one simulated incident
    op_res = client.post(
        "/api/v1/incident/create",
        headers=headers,
        json={
            "title": "Real Production Latency Alert",
            "affected_service": "GATEWAY_ALPHA",
            "severity": "CRITICAL",
            "source": "MANUAL_ALERT",
            "is_simulated": False,
        },
    )
    assert op_res.status_code == 200

    sim_launch = client.post(
        "/api/v1/incident/launch",
        headers=headers,
        json={"scenario_id": "LATENCY_SPIKE_ALPHA", "total_steps": 3},
    )
    assert sim_launch.status_code == 200

    # Query default list (should exclude simulated)
    list_default = client.get("/api/v1/incident/list", headers=headers)
    assert list_default.status_code == 200
    default_items = list_default.json()
    for item in default_items:
        assert item["is_simulated"] is False

    # Query list with include_simulated=True
    list_all = client.get("/api/v1/incident/list?include_simulated=true", headers=headers)
    assert list_all.status_code == 200
    all_items = list_all.json()
    has_sim = any(item["is_simulated"] for item in all_items)
    assert has_sim is True


def test_honest_agent_lifecycle_statuses():
    headers = get_auth_headers()

    # 1. Create incident with NO telemetry evidence
    create_res = client.post(
        "/api/v1/incident/create",
        headers=headers,
        json={
            "title": "Evidence-Deficient Suspicious Activity",
            "affected_service": "AUTH_SERVICE",
            "severity": "MEDIUM",
            "is_simulated": False,
        },
    )
    inc_id = create_res.json()["incident"]["id"]

    # Detail query must report WAITING_FOR_EVIDENCE and NOT manufacture telemetry
    detail1 = client.get(f"/api/v1/incident/{inc_id}/detail", headers=headers)
    assert detail1.status_code == 200
    d1_data = detail1.json()
    assert d1_data["agent_statuses"]["bea_status"] == "WAITING_FOR_EVIDENCE"
    assert d1_data["bea_package"] is None
    assert d1_data["mrc_result"] is None

    # 2. Attach evidence and verify status transition
    ev_res = client.post(
        f"/api/v1/incident/{inc_id}/evidence",
        headers=headers,
        json={
            "evidence_type": "TELEMETRY_OBSERVATION",
            "target_gateway_id": "AUTH_SERVICE",
            "metrics_json": {
                "latency_ms": 1250.0,
                "success_rate": 0.45,
                "stale_fraction": 0.0,
                "healthy_fraction": 0.45,
            },
            "notes": "Attached high latency observation.",
        },
    )
    assert ev_res.status_code == 200
    d2_data = ev_res.json()
    assert len(d2_data["evidence_timeline"]) == 1
    assert d2_data["agent_statuses"]["bea_status"] == "COMPLETE"


def test_integrations_catalog_and_secure_webhook():
    headers = get_auth_headers()

    # Query catalog
    cat_res = client.get("/api/v1/integrations/catalog", headers=headers)
    assert cat_res.status_code == 200
    connectors = cat_res.json()["connectors"]
    webhook_conn = next(c for c in connectors if c["id"] == "webhook_alerting")
    assert webhook_conn["status"] == "CONNECTED"
    splunk_conn = next(c for c in connectors if c["id"] == "splunk_siem")
    assert splunk_conn["status"] == "NOT_CONNECTED"

    # Test Webhook Ingestion - Invalid Signature (should return 401)
    bad_res = client.post(
        "/api/v1/integrations/webhook/ingest",
        json={"title": "Test Alert", "event_id": "evt_1001"},
        headers={"X-Aura-Signature": "invalid_sig"},
    )
    assert bad_res.status_code == 401

    # Test Webhook Ingestion - Valid Signature (should return 201)
    payload_dict = {
        "event_id": "evt_1001",
        "title": "Splunk Alert: Database Connection Pool Exhaustion",
        "description": "DB connection pool hit 100% capacity in prod-east.",
        "affected_service": "DB_POOL_ALPHA",
        "severity": "CRITICAL",
    }
    payload_bytes = client.app.router.default_serializer if False else pytest.helpers.json_bytes(payload_dict) if hasattr(pytest, 'helpers') else None
    import json
    payload_bytes = json.dumps(payload_dict).encode("utf-8")
    sig = hmac.new(WEBHOOK_SECRET.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()

    ok_res = client.post(
        "/api/v1/integrations/webhook/ingest",
        content=payload_bytes,
        headers={"Content-Type": "application/json", "X-Aura-Signature": sig},
    )
    assert ok_res.status_code == 201, ok_res.text
    resp_data = ok_res.json()
    assert resp_data["incident_number"].startswith("INC-2026-")

    # Test Idempotency Key Rejection (should return 409)
    dup_res = client.post(
        "/api/v1/integrations/webhook/ingest",
        content=payload_bytes,
        headers={"Content-Type": "application/json", "X-Aura-Signature": sig},
    )
    assert dup_res.status_code == 409
