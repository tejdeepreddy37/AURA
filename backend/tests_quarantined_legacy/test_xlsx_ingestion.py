import io
import os
import pandas as pd
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_xlsx_full_pipeline_ingestion():
    # 1. Create Session
    session_resp = client.post("/api/v1/sessions").json()
    session_id = session_resp["session_id"]

    # 2. Generate Real Excel XLSX Binary Spreadsheet
    df = pd.DataFrame({
        "EmployeeID": [f"EMP_{i:04d}" for i in range(1, 61)],
        "Age": [28, 35, 42, 50, 23, 31] * 10,
        "Department": ["Sales", "Engineering", "Marketing", "HR", "Finance", "Legal"] * 10,
        "AnnualSalary": [65000.0, 115000.0, 78000.0, 58000.0, 92000.0, 105000.0] * 10,
        "PerformanceRating": [3.8, 4.5, 3.2, 4.1, 3.9, 4.8] * 10,
        "IsFullTime": [True, True, True, False, True, True] * 10,
        "HireDate": ["2021-06-15", "2019-03-20", "2020-11-01", "2022-01-10", "2018-08-25", "2017-04-12"] * 10
    })

    xlsx_buffer = io.BytesIO()
    df.to_excel(xlsx_buffer, engine="openpyxl", index=False)
    xlsx_bytes = xlsx_buffer.getvalue()

    # 3. Upload XLSX
    upload_resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/upload",
        files={"file": ("corporate_staff.xlsx", xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={"dataset_name": "Corporate Staff XLSX"}
    )
    assert upload_resp.status_code == 200
    profile = upload_resp.json()

    # 4. Verify Dataset & Version metadata
    dataset_id = profile["dataset_id"]
    version_id = profile["dataset_version_id"]
    assert profile["row_count"] == 60
    assert profile["col_count"] == 7
    assert profile["filename"] == "corporate_staff.xlsx"

    # 5. Verify Dynamic Type Classifications
    type_counts = profile["type_counts"]
    assert type_counts["IDENTIFIER"] >= 1
    assert type_counts["NUMERICAL"] >= 3
    assert type_counts["CATEGORICAL"] >= 1
    assert type_counts["BOOLEAN"] >= 1
    assert type_counts["DATETIME"] >= 1

    emp_col = next(c for c in profile["columns"] if c["name"] == "EmployeeID")
    assert emp_col["is_identifier"] is True

    # 6. Verify Target Candidate Discovery
    targets = profile["target_candidates"]
    assert len(targets) > 0

    # 7. Verify Quality Evaluation
    qual_resp = client.get(f"/api/v1/sessions/{session_id}/datasets/{version_id}/quality")
    assert qual_resp.status_code == 200
    quality = qual_resp.json()
    assert quality["health_score"] >= 90.0
    assert len(quality["rule_results"]) == 12

    # 8. Verify Pipeline Status
    pipe_resp = client.get(f"/api/v1/sessions/{session_id}/datasets/{version_id}/pipeline")
    assert pipe_resp.status_code == 200
    stages = pipe_resp.json()["stages"]
    assert stages["PROFILING"]["status"] == "COMPLETED"
    assert stages["QUALITY"]["status"] == "COMPLETED"
    assert stages["ML_STUDIO"]["status"] == "NOT_STARTED"

def test_fake_xlsx_content_rejection():
    session_resp = client.post("/api/v1/sessions").json()
    session_id = session_resp["session_id"]

    # Plain text disguised as .xlsx
    fake_xlsx_bytes = b"This is plain text and not a valid zip xlsx workbook."

    upload_resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/upload",
        files={"file": ("fake_spreadsheet.xlsx", fake_xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
    )
    assert upload_resp.status_code == 400
    err = upload_resp.json()
    assert err["error_code"] == "INVALID_FILE"
    assert "not a valid Excel" in err["message"]
