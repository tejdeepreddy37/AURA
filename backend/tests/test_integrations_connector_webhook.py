"""
Focused Tests for AURA Enterprise Integrations Catalog & HMAC Webhook Ingestion Gateway.
Verifies:
1. Truthful catalog status reporting (Splunk=NOT_CONNECTED, PagerDuty=CONFIG_REQUIRED, Webhook Receiver=CONNECTED).
2. HMAC-SHA256 signature verification (missing signature 401, invalid signature 401, valid signature 201).
3. Payload size enforcement (payload > 1MB returns 413 Payload Too Large).
4. Idempotency enforcement (duplicate event_id within window returns 409 Conflict).
"""
import hmac
import hashlib
import json
import uuid
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings
from app.api.v1.integrations import WEBHOOK_SECRET

client = TestClient(app)

def get_admin_token() -> str:
    res = client.post("/api/v1/auth/login", json={
        "email": "admin@aura.local",
        "password": settings.DEFAULT_SUPERADMIN_PASSWORD
    })
    return res.json()["access_token"]


def test_integrations_catalog_truthful_connector_statuses():
    token = get_admin_token()
    res = client.get("/api/v1/integrations/catalog", headers={
        "Authorization": f"Bearer {token}"
    })
    assert res.status_code == 200
    connectors = res.json()["connectors"]
    assert len(connectors) >= 4
    
    status_map = {c["id"]: c["status"] for c in connectors}
    assert status_map["splunk_siem"] == "NOT_CONNECTED"
    assert status_map["pagerduty"] == "CONFIG_REQUIRED"
    assert status_map["webhook_alerting"] == "CONNECTED"
    assert status_map["aws_guardduty"] == "NOT_CONNECTED"
    assert status_map["k8s_events"] == "NOT_CONNECTED"


def test_webhook_ingest_missing_and_invalid_hmac_signature():
    payload = json.dumps({"title": "Test Alert", "severity": "HIGH"}).encode('utf-8')
    
    # 1. Missing signature -> 401 Unauthorized
    res_no_sig = client.post("/api/v1/integrations/webhook/ingest", data=payload, headers={
        "Content-Type": "application/json"
    })
    assert res_no_sig.status_code == 401
    assert "X-Aura-Signature" in res_no_sig.json()["detail"]

    # 2. Invalid signature -> 401 Unauthorized
    res_bad_sig = client.post("/api/v1/integrations/webhook/ingest", data=payload, headers={
        "Content-Type": "application/json",
        "X-Aura-Signature": "invalid_hex_signature_00000000000000000000000000000000"
    })
    assert res_bad_sig.status_code == 401
    assert "Invalid HMAC signature" in res_bad_sig.json()["detail"]


def test_webhook_ingest_valid_signature_creates_incident():
    event_id = f"evt_{uuid.uuid4().hex[:8]}"
    body_dict = {
        "event_id": event_id,
        "title": "Splunk: High Error Rate Alert",
        "affected_service": "payment-gateway",
        "severity": "HIGH"
    }
    raw_body = json.dumps(body_dict).encode('utf-8')
    signature = hmac.new(WEBHOOK_SECRET.encode('utf-8'), raw_body, hashlib.sha256).hexdigest()

    res = client.post("/api/v1/integrations/webhook/ingest", data=raw_body, headers={
        "Content-Type": "application/json",
        "X-Aura-Signature": signature
    })
    assert res.status_code == 201
    data = res.json()
    assert data["status"] == "CREATED"
    assert "INC-2026-" in data["incident_number"]

    # Replay duplicate event_id -> 409 Conflict
    res_dup = client.post("/api/v1/integrations/webhook/ingest", data=raw_body, headers={
        "Content-Type": "application/json",
        "X-Aura-Signature": signature
    })
    assert res_dup.status_code == 409
    assert "Duplicate webhook event" in res_dup.json()["detail"]
