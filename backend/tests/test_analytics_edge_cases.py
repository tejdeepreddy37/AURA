"""
Edge Case & Error Handling Verification Suite for AURA Analytics
Tests boundary conditions: empty datasets, zero rows, missing target columns,
single-class targets, and invalid query payloads.
"""
import io
import pytest
import pandas as pd
from fastapi.testclient import TestClient
from app.main import app
from app.services.profiler_service import ProfilerService
from app.services.analytics_service import AnalyticsService
from app.services.ml_service import MLService
from app.services.dataset_service import DatasetService


@pytest.fixture
def client():
    return TestClient(app)


def test_empty_dataframe_profiling():
    """Profiler must handle empty DataFrame gracefully without division-by-zero."""
    empty_df = pd.DataFrame()
    profile = ProfilerService.profile_dataframe(empty_df)
    assert profile["total_rows"] == 0
    assert profile["total_columns"] == 0
    assert profile["columns"] == []
    assert profile["quality_score_pct"] == 100.0


def test_zero_rows_with_columns_profiling():
    """Profiler must handle DataFrame with schema but zero rows."""
    df_zero = pd.DataFrame({"id": pd.Series(dtype="int64"), "category": pd.Series(dtype="str"), "revenue": pd.Series(dtype="float64")})
    profile = ProfilerService.profile_dataframe(df_zero)
    assert profile["total_rows"] == 0
    assert profile["total_columns"] == 3
    assert len(profile["columns"]) == 3
    for col in profile["columns"]:
        assert col["missing_count"] == 0
        assert col["unique_count"] == 0


def test_empty_csv_upload_rejection(client):
    """Uploading an empty 0-byte file must return HTTP 400 Bad Request."""
    response = client.post(
        "/api/v1/analytics/upload",
        files={"file": ("empty.csv", b"", "text/csv")},
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_model_training_missing_target_rejection(client):
    """Training a model without specifying target_column must return HTTP 400."""
    # First upload a valid small dataset
    csv_data = "col_a,col_b,label\n" + "\n".join([f"{i},{i*2},{i%2}" for i in range(20)])
    up_res = client.post(
        "/api/v1/analytics/upload",
        files={"file": ("test_data.csv", csv_data.encode("utf-8"), "text/csv")},
    )
    assert up_res.status_code == 200
    ds_id = up_res.json()["dataset_id"]

    # Call train without target_column
    train_res = client.post(
        f"/api/v1/analytics/datasets/{ds_id}/train-model",
        json={"algorithm": "auto"},
    )
    assert train_res.status_code == 400
    assert "target_column" in train_res.json()["detail"].lower()


def test_model_training_nonexistent_target_rejection(client):
    """Training a model on a non-existent target column must return HTTP 422."""
    csv_data = "col_a,col_b,label\n" + "\n".join([f"{i},{i*2},{i%2}" for i in range(20)])
    up_res = client.post(
        "/api/v1/analytics/upload",
        files={"file": ("test_data.csv", csv_data.encode("utf-8"), "text/csv")},
    )
    assert up_res.status_code == 200
    ds_id = up_res.json()["dataset_id"]

    train_res = client.post(
        f"/api/v1/analytics/datasets/{ds_id}/train-model",
        json={"target_column": "non_existent_column_123"},
    )
    assert train_res.status_code == 422
    assert "not found" in train_res.json()["detail"].lower()


def test_model_training_single_class_target_handled():
    """MLService must handle single-class target with informative error message."""
    n = 20
    df_single = pd.DataFrame({
        "feature_1": list(range(n)),
        "feature_2": [x * 10 for x in range(n)],
        "constant_target": [1] * n
    })
    with pytest.raises(ValueError) as excinfo:
        MLService.train_and_evaluate(df_single, "constant_target")
    assert "single unique class" in str(excinfo.value).lower() or "cannot train" in str(excinfo.value).lower()


def test_aggregation_missing_x_column_rejection(client):
    """Aggregation endpoint must reject requests missing required x_column with HTTP 400."""
    csv_data = "region,amount\nNorth,100\nSouth,200\n"
    up_res = client.post(
        "/api/v1/analytics/upload",
        files={"file": ("agg_test.csv", csv_data.encode("utf-8"), "text/csv")},
    )
    assert up_res.status_code == 200
    ds_id = up_res.json()["dataset_id"]

    res = client.post(
        f"/api/v1/analytics/datasets/{ds_id}/aggregate",
        json={"y_column": "amount", "aggregation": "sum"},
    )
    assert res.status_code == 400
    assert "x_column" in res.json()["detail"].lower()
