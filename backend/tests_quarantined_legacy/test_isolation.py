import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.core.database import Base, engine, SessionLocal
from app.models.session import Session
from app.models.dataset import Dataset, DatasetVersion

client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield

def test_session_and_dataset_isolation():
    # 1. Create Session A
    resp_a = client.post("/api/v1/sessions")
    assert resp_a.status_code == 200
    session_a_id = resp_a.json()["session_id"]

    # 2. Create Session B
    resp_b = client.post("/api/v1/sessions")
    assert resp_b.status_code == 200
    session_b_id = resp_b.json()["session_id"]
    assert session_a_id != session_b_id

    # 3. Upload Dataset A to Session A
    csv_a = b"EmployeeID,Department,Salary\n101,Sales,50000\n102,HR,60000\n103,Eng,85000\n"
    resp_upload_a = client.post(
        f"/api/v1/sessions/{session_a_id}/datasets/upload",
        files={"file": ("dataset_a.csv", csv_a, "text/csv")},
        data={"dataset_name": "Employees A"}
    )
    assert resp_upload_a.status_code == 200
    profile_a = resp_upload_a.json()
    ver_a_id = profile_a["dataset_version_id"]

    # 4. Upload Dataset B to Session B
    csv_b = b"HouseID,Bedrooms,Price\n1,3,350000\n2,4,450000\n3,2,250000\n"
    resp_upload_b = client.post(
        f"/api/v1/sessions/{session_b_id}/datasets/upload",
        files={"file": ("dataset_b.csv", csv_b, "text/csv")},
        data={"dataset_name": "Housing B"}
    )
    assert resp_upload_b.status_code == 200
    profile_b = resp_upload_b.json()
    ver_b_id = profile_b["dataset_version_id"]

    # 5. Verify Session A cannot access Version B (Security / Isolation check)
    resp_cross_access = client.get(f"/api/v1/sessions/{session_a_id}/datasets/{ver_b_id}/profile")
    assert resp_cross_access.status_code == 403
    assert resp_cross_access.json()["error_code"] == "SESSION_OWNERSHIP_MISMATCH"

    # 6. Verify Session B cannot access Version A
    resp_cross_access_b = client.get(f"/api/v1/sessions/{session_b_id}/datasets/{ver_a_id}/profile")
    assert resp_cross_access_b.status_code == 403
    assert resp_cross_access_b.json()["error_code"] == "SESSION_OWNERSHIP_MISMATCH"

    # 7. Verify Data Integrity: Session A profile contains Employee columns, Session B contains Housing columns
    profile_a_fetch = client.get(f"/api/v1/sessions/{session_a_id}/datasets/{ver_a_id}/profile").json()
    cols_a = [c["name"] for c in profile_a_fetch["columns"]]
    assert "EmployeeID" in cols_a
    assert "HouseID" not in cols_a

    profile_b_fetch = client.get(f"/api/v1/sessions/{session_b_id}/datasets/{ver_b_id}/profile").json()
    cols_b = [c["name"] for c in profile_b_fetch["columns"]]
    assert "HouseID" in cols_b
    assert "EmployeeID" not in cols_b
