from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_system_health_and_readiness():
    # 1. Health check
    health = client.get("/health").json()
    assert health["status"] == "healthy"
    assert health["service"] == "AURA AI"

    # 2. Readiness check
    ready = client.get("/ready").json()
    assert ready["status"] == "ready"
    assert ready["database"] == "connected"

def test_session_lifecycle():
    # 1. Create session
    sess_res = client.post("/api/v1/sessions")
    assert sess_res.status_code == 200
    sess_data = sess_res.json()
    session_id = sess_data["session_id"]
    assert session_id.startswith("sess_")

    # 2. Fetch session
    get_res = client.get(f"/api/v1/sessions/{session_id}")
    assert get_res.status_code == 200
    assert get_res.json()["session_id"] == session_id
