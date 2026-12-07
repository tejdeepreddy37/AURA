import pytest
import io
import pandas as pd
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_cleaning_and_feature_api_lifecycle():
    # 1. Create Session
    sess_res = client.post("/api/v1/sessions")
    assert sess_res.status_code == 200
    session_id = sess_res.json()["session_id"]

    # 2. Upload CSV with missing values and messy data
    csv_content = (
        "id,user_name,salary,department,join_date\n"
        "1, Alice ,50000,Sales,2022-01-10\n"
        "2, Bob ,60000,Engineering,2021-05-12\n"
        "3,,75000,Engineering,2020-03-01\n"
        "4, Charlie ,80000,,2019-11-20\n"
        "5, David ,55000,Sales,2023-08-15\n"
    )
    files = {"file": ("staff.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    upload_res = client.post(f"/api/v1/sessions/{session_id}/datasets/upload", files=files)
    assert upload_res.status_code == 200
    v1_id = upload_res.json()["dataset_version_id"]

    # 3. Preview Cleaning Recipe
    cleaning_recipe = {
        "recipe": {
            "operations": [
                {
                    "operation_type": "NORMALIZE_WHITESPACE",
                    "columns": ["user_name"],
                    "parameters": {"strip": True}
                },
                {
                    "operation_type": "IMPUTE_MISSING",
                    "columns": ["user_name"],
                    "parameters": {"strategy": "constant", "fill_value": "Anonymous"}
                },
                {
                    "operation_type": "IMPUTE_MISSING",
                    "columns": ["department"],
                    "parameters": {"strategy": "mode"}
                }
            ]
        }
    }
    prev_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v1_id}/cleaning/preview",
        json=cleaning_recipe
    )
    assert prev_res.status_code == 200
    preview_data = prev_res.json()
    assert preview_data["original_null_count"] == 2
    assert preview_data["cleaned_null_count"] == 0

    # 4. Apply Cleaning Recipe -> produces V2
    apply_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v1_id}/cleaning/apply",
        json=cleaning_recipe
    )
    assert apply_res.status_code == 200
    apply_data = apply_res.json()
    v2_id = apply_data["dataset_version"]["dataset_version_id"]
    assert apply_data["dataset_version"]["version_number"] == 2
    assert apply_data["dataset_version"]["derivation_type"] == "CLEANED"
    assert len(apply_data["evidence_hashes"]) > 0

    # 5. Preview Feature Pipeline on V2
    feature_pipeline = {
        "pipeline": {
            "transformations": [
                {
                    "transform_type": "STANDARD_SCALER",
                    "columns": ["salary"]
                },
                {
                    "transform_type": "DATETIME_DECOMPOSITION",
                    "columns": ["join_date"]
                },
                {
                    "transform_type": "ONE_HOT_ENCODING",
                    "columns": ["department"]
                }
            ]
        }
    }
    feat_prev_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v2_id}/features/preview",
        json=feature_pipeline
    )
    assert feat_prev_res.status_code == 200
    feat_prev_data = feat_prev_res.json()
    assert "salary_std_scaled" in feat_prev_data["generated_columns"]
    assert "join_date_year" in feat_prev_data["generated_columns"]

    # 6. Apply Feature Pipeline -> produces V3
    feat_apply_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v2_id}/features/apply",
        json=feature_pipeline
    )
    assert feat_apply_res.status_code == 200
    feat_apply_data = feat_apply_res.json()
    v3_id = feat_apply_data["dataset_version"]["dataset_version_id"]
    assert feat_apply_data["dataset_version"]["version_number"] == 3
    assert feat_apply_data["dataset_version"]["derivation_type"] == "FEATURE_ENGINEERED"

    # 7. Get Lineage for V3
    lineage_res = client.get(f"/api/v1/sessions/{session_id}/datasets/{v3_id}/features/lineage")
    assert lineage_res.status_code == 200
    lineage_data = lineage_res.json()
    assert len(lineage_data) > 0
    assert any(item["derived_column"] == "salary_std_scaled" for item in lineage_data)
