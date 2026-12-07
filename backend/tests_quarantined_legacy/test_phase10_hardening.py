import io
import uuid
from unittest.mock import patch, MagicMock
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.core.config import settings

client = TestClient(app, raise_server_exceptions=False)

def test_request_id_propagation_and_error_envelope():
    # 1. Health check attaches X-Request-ID automatically
    resp = client.get("/health")
    assert resp.status_code == 200
    assert "X-Request-ID" in resp.headers
    auto_req_id = resp.headers["X-Request-ID"]
    assert len(auto_req_id) > 0

    # 2. Custom incoming X-Request-ID is preserved and echoed back
    custom_id = f"trace-{uuid.uuid4().hex}"
    resp_custom = client.get("/health", headers={"X-Request-ID": custom_id})
    assert resp_custom.status_code == 200
    assert resp_custom.headers["X-Request-ID"] == custom_id

    # 3. 404 Resource Not Found returns canonical error envelope
    resp_404 = client.get("/api/v1/sessions/sess_nonexistent_9999", headers={"X-Request-ID": custom_id})
    assert resp_404.status_code == 404
    err_body = resp_404.json()
    assert err_body["error_code"] == "SESSION_NOT_FOUND"
    assert "message" in err_body
    assert "details" in err_body
    assert err_body["request_id"] == custom_id
    assert "timestamp" in err_body

    # 4. 422 Validation Error returns canonical error envelope with details
    resp_422 = client.post("/api/v1/auth/register", json={"invalid_field": "data"}, headers={"X-Request-ID": custom_id})
    assert resp_422.status_code == 422
    val_body = resp_422.json()
    assert val_body["error_code"] == "VALIDATION_ERROR"
    assert "details" in val_body
    assert val_body["request_id"] == custom_id
    assert "timestamp" in val_body

def test_readiness_probe_success_and_failure():
    # 1. Successful readiness probe
    resp_ready = client.get("/ready")
    assert resp_ready.status_code == 200
    ready_data = resp_ready.json()
    assert ready_data["status"] == "ready"
    assert ready_data["database"] == "connected"

    # 2. Broken database triggers 503 Service Unavailable
    with patch("app.main.engine.connect", side_effect=Exception("Database connection timeout")):
        resp_down = client.get("/ready")
        assert resp_down.status_code == 503
        down_data = resp_down.json()
        assert down_data["error_code"] == "SERVICE_UNAVAILABLE"
        assert down_data["status"] == "unavailable"
        assert "request_id" in down_data
        assert "timestamp" in down_data

def test_strict_401_vs_403_semantics():
    orig_anon = settings.ALLOW_ANONYMOUS_ACCESS
    try:
        settings.ALLOW_ANONYMOUS_ACCESS = False
        # 1. 401 Unauthorized when accessing authenticated endpoint without token
        resp_unauth = client.get("/api/v1/auth/me")
        assert resp_unauth.status_code == 401
        unauth_body = resp_unauth.json()
        assert unauth_body["error_code"] == "UNAUTHENTICATED"
        assert "request_id" in unauth_body

        # 2. 403 Forbidden when standard user attempts forbidden action (e.g. self-assigning SUPER_ADMIN)
        user_email = f"analyst_{uuid.uuid4().hex[:6]}@aura.local"
        client.post("/api/v1/auth/register", json={
            "email": user_email,
            "password": "Password123!",
            "full_name": "Standard Analyst",
            "role": "ANALYST"
        })
        token = client.post("/api/v1/auth/login", json={"email": user_email, "password": "Password123!"}).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        resp_escalate = client.post("/api/v1/auth/register", json={
            "email": f"super_{uuid.uuid4().hex[:6]}@aura.local",
            "password": "Password123!",
            "full_name": "Admin Escalation",
            "role": "SUPER_ADMIN"
        }, headers=headers)
        assert resp_escalate.status_code == 403
        escalate_body = resp_escalate.json()
        assert escalate_body["error_code"] == "FORBIDDEN"
    finally:
        settings.ALLOW_ANONYMOUS_ACCESS = orig_anon

def test_dataset_a_b_a_switching_and_isolation():
    # 1. Create session
    sess_resp = client.post("/api/v1/sessions", json={"name": "Dataset Isolation Session"})
    assert sess_resp.status_code == 200
    session_id = sess_resp.json()["session_id"]

    # 2. Upload Dataset A
    csv_a = "sales_id,revenue,region\nS1,100.0,North\nS2,250.0,South\nS3,300.0,North\n"
    up_a = client.post(
        f"/api/v1/sessions/{session_id}/datasets/upload",
        files={"file": ("sales_dataset.csv", io.BytesIO(csv_a.encode("utf-8")), "text/csv")},
        data={"dataset_name": "Sales Dataset A"}
    )
    assert up_a.status_code == 200
    dataset_a_id = up_a.json()["dataset_id"]
    version_a_id = up_a.json()["dataset_version_id"]

    # Verify active dataset is Dataset A
    sess_state_1 = client.get(f"/api/v1/sessions/{session_id}").json()
    assert sess_state_1["active_dataset_id"] == dataset_a_id
    assert sess_state_1["active_dataset_version_id"] == version_a_id

    # 3. Upload Dataset B
    csv_b = "employee_id,salary,department\nE1,85000,Engineering\nE2,92000,Marketing\n"
    up_b = client.post(
        f"/api/v1/sessions/{session_id}/datasets/upload",
        files={"file": ("hr_dataset.csv", io.BytesIO(csv_b.encode("utf-8")), "text/csv")},
        data={"dataset_name": "HR Dataset B"}
    )
    assert up_b.status_code == 200
    dataset_b_id = up_b.json()["dataset_id"]
    version_b_id = up_b.json()["dataset_version_id"]

    # Verify active dataset switched to Dataset B
    sess_state_2 = client.get(f"/api/v1/sessions/{session_id}").json()
    assert sess_state_2["active_dataset_id"] == dataset_b_id
    assert sess_state_2["active_dataset_version_id"] == version_b_id

    # Check Dataset B profile
    prof_b = client.get(f"/api/v1/sessions/{session_id}/datasets/{version_b_id}/profile").json()
    assert "salary" in [c["name"] for c in prof_b["columns"]]
    assert "revenue" not in [c["name"] for c in prof_b["columns"]]

    # 4. Switch back to Dataset A (Version A)
    switch_resp = client.post(
        f"/api/v1/sessions/{session_id}/switch",
        json={"dataset_id": dataset_a_id, "dataset_version_id": version_a_id}
    )
    assert switch_resp.status_code == 200
    sess_state_3 = switch_resp.json()
    assert sess_state_3["active_dataset_id"] == dataset_a_id
    assert sess_state_3["active_dataset_version_id"] == version_a_id

    # Check Dataset A profile again to verify complete isolation
    prof_a = client.get(f"/api/v1/sessions/{session_id}/datasets/{version_a_id}/profile").json()
    assert "revenue" in [c["name"] for c in prof_a["columns"]]
    assert "salary" not in [c["name"] for c in prof_a["columns"]]

def test_ai_failure_truthful_abstention():
    # Verify that when AI provider produces hallucinatory numbers or fails, AURA abstains or rejects hallucination
    sess_resp = client.post("/api/v1/sessions", json={"name": "AI Grounding Test Session"})
    session_id = sess_resp.json()["session_id"]
    csv_data = "x,y\n1,10\n2,20\n"
    up_resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/upload",
        files={"file": ("grounding_test.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        data={"dataset_name": "Grounding Test"}
    )
    version_id = up_resp.json()["dataset_version_id"]

    # 1. Hallucination attempt: mock LLM returning numbers completely absent from evidence (e.g. 999999.88)
    mock_hallucinating_provider = MagicMock()
    mock_hallucinating_provider.generate.return_value = "The projected total revenue will be 999999.88 dollars with 777.5 percent profit."
    
    with patch("app.services.chat.chat_service.get_llm_provider", return_value=mock_hallucinating_provider):
        resp = client.post(
            f"/api/v1/sessions/{session_id}/datasets/{version_id}/chat",
            json={"message": "What is the mean of y?"}
        )
        assert resp.status_code == 200
        data = resp.json()
        # The hallucinated numbers were rejected by grounding validator; fallback was re-evaluated or refusal rendered
        assert "999999.88" not in data["answer"]
        assert "777.5" not in data["answer"]

    # 2. Provider unhandled exception returns structured error
    with patch("app.services.chat.chat_service.ChatService.process_message", side_effect=Exception("Critical provider crash")):
        resp_err = client.post(
            f"/api/v1/sessions/{session_id}/datasets/{version_id}/chat",
            json={"message": "What is the summary?"}
        )
        assert resp_err.status_code == 500
        err_data = resp_err.json()
        assert err_data["error_code"] == "INTERNAL_SERVER_ERROR"
        assert "request_id" in err_data

def test_upload_security_and_malformed_input():
    sess_resp = client.post("/api/v1/sessions", json={"name": "Security Test"})
    session_id = sess_resp.json()["session_id"]

    # 1. Empty file upload rejected
    empty_file = io.BytesIO(b"")
    resp_empty = client.post(
        f"/api/v1/sessions/{session_id}/datasets/upload",
        files={"file": ("empty.csv", empty_file, "text/csv")},
        data={"dataset_name": "Empty"}
    )
    assert resp_empty.status_code in (400, 422)
    assert "error_code" in resp_empty.json()

    # 2. Corrupt / invalid non-CSV binary payload rejected cleanly
    corrupt_file = io.BytesIO(b"\x00\x01\x02\x03\x04\xff\xfe\x00")
    resp_corrupt = client.post(
        f"/api/v1/sessions/{session_id}/datasets/upload",
        files={"file": ("corrupt.csv", corrupt_file, "text/csv")},
        data={"dataset_name": "Corrupt"}
    )
    assert resp_corrupt.status_code in (400, 422)
    assert "error_code" in resp_corrupt.json()
