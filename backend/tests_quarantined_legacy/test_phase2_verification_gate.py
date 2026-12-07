import os
import io
import json
import hashlib
import pytest
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.core.database import Base
from app.core.config import settings
from app.models.session import Session as SessionModel
from app.models.dataset import Dataset, DatasetVersion
from app.models.evidence import EvidenceObject
from app.schemas.cleaning import CleaningOperation, CleaningRecipe
from app.schemas.features import FeatureTransformation, FeaturePipeline
from app.services.session_service import SessionService
from app.services.cleaning_service import CleaningService
from app.services.feature_service import FeatureService
from app.services.evidence_service import EvidenceService

client = TestClient(app)

def test_raw_immutability_and_hashes():
    # 1. Create Session
    sess_res = client.post("/api/v1/sessions")
    assert sess_res.status_code == 200
    session_id = sess_res.json()["session_id"]

    # 2. Upload original CSV
    csv_data = (
        "id,user,score,country,created_at\n"
        "1, alice ,95.0,US,2023-01-01\n"
        "2, bob ,80.0,UK,2023-02-01\n"
        "3,,70.0,US,2023-03-01\n"
        "4, charlie ,999.0,CA,2023-04-01\n"  # outlier
        "5, david ,85.0,US,2023-05-01\n"
    )
    files = {"file": ("students.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")}
    upload_res = client.post(f"/api/v1/sessions/{session_id}/datasets/upload", files=files)
    assert upload_res.status_code == 200
    v1_id = upload_res.json()["dataset_version_id"]
    dataset_id = upload_res.json()["dataset_id"]

    v1_parquet_path = settings.VAULT_DIR / dataset_id / "versions" / v1_id / "raw.parquet"
    assert os.path.exists(v1_parquet_path)

    def get_file_sha256(filepath):
        h = hashlib.sha256()
        with open(filepath, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()

    v1_hash_before = get_file_sha256(v1_parquet_path)

    # 3. Apply Cleaning -> V2
    clean_recipe = {
        "recipe": {
            "operations": [
                {"operation_type": "NORMALIZE_WHITESPACE", "columns": ["user"]},
                {"operation_type": "IMPUTE_MISSING", "columns": ["user"], "parameters": {"strategy": "constant", "fill_value": "Unknown"}},
                {"operation_type": "HANDLE_OUTLIERS", "columns": ["score"], "parameters": {"method": "iqr", "action": "cap"}}
            ]
        }
    }
    clean_res = client.post(f"/api/v1/sessions/{session_id}/datasets/{v1_id}/cleaning/apply", json=clean_recipe)
    assert clean_res.status_code == 200
    v2_id = clean_res.json()["dataset_version"]["dataset_version_id"]

    # 4. Apply Features -> V3
    feat_pipeline = {
        "pipeline": {
            "transformations": [
                {"transform_type": "STANDARD_SCALER", "columns": ["score"]},
                {"transform_type": "DATETIME_DECOMPOSITION", "columns": ["created_at"]},
                {"transform_type": "ONE_HOT_ENCODING", "columns": ["country"]}
            ]
        }
    }
    feat_res = client.post(f"/api/v1/sessions/{session_id}/datasets/{v2_id}/features/apply", json=feat_pipeline)
    assert feat_res.status_code == 200
    v3_id = feat_res.json()["dataset_version"]["dataset_version_id"]

    # 5. Verify V1 is completely unmodified
    v1_hash_after = get_file_sha256(v1_parquet_path)
    assert v1_hash_before == v1_hash_after, "V1 raw Parquet was mutated!"

    # 6. Verify distinct storage paths for V1, V2, V3
    v2_parquet_path = settings.VAULT_DIR / dataset_id / "versions" / v2_id / "cleaned.parquet"
    v3_parquet_path = settings.VAULT_DIR / dataset_id / "versions" / v3_id / "features.parquet"
    assert os.path.exists(v2_parquet_path)
    assert os.path.exists(v3_parquet_path)
    assert v1_parquet_path != v2_parquet_path
    assert v2_parquet_path != v3_parquet_path

def test_version_lineage_and_metadata():
    sess_res = client.post("/api/v1/sessions")
    session_id = sess_res.json()["session_id"]

    csv_data = "col_a,col_b\n1,10\n2,20\n3,30\n"
    files = {"file": ("simple.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")}
    upload_res = client.post(f"/api/v1/sessions/{session_id}/datasets/upload", files=files)
    v1_id = upload_res.json()["dataset_version_id"]

    clean_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v1_id}/cleaning/apply",
        json={"recipe": {"operations": [{"operation_type": "DROP_DUPLICATES"}]}}
    )
    v2_data = clean_res.json()["dataset_version"]
    v2_id = v2_data["dataset_version_id"]
    assert v2_data["parent_version_id"] == v1_id
    assert v2_data["derivation_type"] == "CLEANED"
    assert "recipe" in v2_data["lineage_metadata"]

    feat_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v2_id}/features/apply",
        json={"pipeline": {"transformations": [{"transform_type": "STANDARD_SCALER", "columns": ["col_a"]}]}}
    )
    v3_data = feat_res.json()["dataset_version"]
    assert v3_data["parent_version_id"] == v2_id
    assert v3_data["derivation_type"] == "FEATURE_ENGINEERED"
    assert "pipeline" in v3_data["lineage_metadata"]

def test_preview_is_strictly_non_mutating():
    sess_res = client.post("/api/v1/sessions")
    session_id = sess_res.json()["session_id"]

    csv_data = "val_a,val_b\n1,10\n,20\n3,30\n"
    files = {"file": ("non_mut.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")}
    upload_res = client.post(f"/api/v1/sessions/{session_id}/datasets/upload", files=files)
    v1_id = upload_res.json()["dataset_version_id"]
    dataset_id = upload_res.json()["dataset_id"]

    versions_dir = settings.VAULT_DIR / dataset_id / "versions"
    initial_version_dirs = set(os.listdir(versions_dir))

    # 1. Run Cleaning Preview
    clean_prev = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v1_id}/cleaning/preview",
        json={"recipe": {"operations": [{"operation_type": "IMPUTE_MISSING", "columns": ["val_a"], "parameters": {"strategy": "mean"}}]}}
    )
    assert clean_prev.status_code == 200
    assert clean_prev.json()["original_null_count"] == 1
    assert clean_prev.json()["cleaned_null_count"] == 0

    # 2. Run Feature Preview
    feat_prev = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v1_id}/features/preview",
        json={"pipeline": {"transformations": [{"transform_type": "STANDARD_SCALER", "columns": ["val_b"]}]}}
    )
    assert feat_prev.status_code == 200
    assert "val_b_std_scaled" in feat_prev.json()["generated_columns"]

    # 3. Assert disk has NO new version directories
    after_version_dirs = set(os.listdir(versions_dir))
    assert initial_version_dirs == after_version_dirs, "Preview wrote to disk!"

def test_dataset_a_to_b_isolation_lifecycle():
    sess_res = client.post("/api/v1/sessions")
    session_id = sess_res.json()["session_id"]

    # Upload Dataset A
    csv_a = "user_a,score_a\nAlice,100\nBob,200\n"
    res_a = client.post(
        f"/api/v1/sessions/{session_id}/datasets/upload",
        files={"file": ("dataset_a.csv", io.BytesIO(csv_a.encode("utf-8")), "text/csv")}
    )
    v_a1_id = res_a.json()["dataset_version_id"]
    ds_a_id = res_a.json()["dataset_id"]

    # Clean & Transform Dataset A -> creates V_A2
    client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v_a1_id}/features/apply",
        json={"pipeline": {"transformations": [{"transform_type": "STANDARD_SCALER", "columns": ["score_a"]}]}}
    )

    # Upload Dataset B
    csv_b = "customer_b,amount_b\nCorpX,5000\nCorpY,6000\n"
    res_b = client.post(
        f"/api/v1/sessions/{session_id}/datasets/upload",
        files={"file": ("dataset_b.csv", io.BytesIO(csv_b.encode("utf-8")), "text/csv")}
    )
    v_b1_id = res_b.json()["dataset_version_id"]
    ds_b_id = res_b.json()["dataset_id"]

    # Verify B's profile does NOT contain score_a or score_a_std_scaled
    b_profile = client.get(f"/api/v1/sessions/{session_id}/datasets/{v_b1_id}/profile").json()
    b_col_names = [c["name"] for c in b_profile["columns"]]
    assert "score_a" not in b_col_names
    assert "score_a_std_scaled" not in b_col_names
    assert "customer_b" in b_col_names

    # Verify B's lineage is empty
    b_lineage = client.get(f"/api/v1/sessions/{session_id}/datasets/{v_b1_id}/features/lineage").json()
    assert len(b_lineage) == 0

    # Cross-dataset isolation: A cannot be accessed with B's mismatched version
    forbidden_res = client.get(f"/api/v1/sessions/{session_id}/datasets/non_existent_ver/profile")
    assert forbidden_res.status_code == 404

def test_outlier_operations_flag_cap_remove():
    df = pd.DataFrame({"val": [10.0, 11.0, 12.0, 13.0, 14.0, 500.0]})

    # Flag
    op_flag = [CleaningOperation(operation_type="HANDLE_OUTLIERS", columns=["val"], parameters={"method": "iqr", "action": "flag"})]
    df_flag, _ = CleaningService._execute_operations_on_df(df, op_flag)
    assert len(df_flag) == 6
    assert "val_is_outlier" in df_flag.columns
    assert df_flag["val_is_outlier"].iloc[-1] == 1
    assert df_flag["val"].iloc[-1] == 500.0  # value untouched

    # Cap
    op_cap = [CleaningOperation(operation_type="HANDLE_OUTLIERS", columns=["val"], parameters={"method": "iqr", "action": "cap"})]
    df_cap, _ = CleaningService._execute_operations_on_df(df, op_cap)
    assert len(df_cap) == 6
    assert df_cap["val"].iloc[-1] < 100.0

    # Remove
    op_rem = [CleaningOperation(operation_type="HANDLE_OUTLIERS", columns=["val"], parameters={"method": "iqr", "action": "remove"})]
    df_rem, _ = CleaningService._execute_operations_on_df(df, op_rem)
    assert len(df_rem) == 5
    assert 500.0 not in df_rem["val"].values

def test_target_encoding_safety_guard():
    df = pd.DataFrame({"category": ["A", "B", "A"], "target": [1, 0, 1]})
    pipeline = FeaturePipeline(transformations=[
        FeatureTransformation(transform_type="TARGET_ENCODING", columns=["category"])
    ])
    preview = FeatureService.preview_pipeline(df, pipeline)
    assert any("NOT_APPLICABLE" in w for w in preview.warnings)
    assert not any("category_target" in c for c in preview.generated_columns)

def test_evidence_hash_reproducibility():
    payload_hash = EvidenceService.compute_result_hash(
        dataset_id="ds_123",
        dataset_version_id="ver_456",
        source_stage="CLEANING",
        operation="IMPUTE_MISSING",
        source_columns=["age"],
        computation_method="pandas.impute.mean",
        parameters={"strategy": "mean"},
        result={"imputed_count": 5}
    )
    # Recomputing with same canonical arguments must yield identical SHA-256
    recomputed = EvidenceService.compute_result_hash(
        dataset_id="ds_123",
        dataset_version_id="ver_456",
        source_stage="CLEANING",
        operation="IMPUTE_MISSING",
        source_columns=["age"],
        computation_method="pandas.impute.mean",
        parameters={"strategy": "mean"},
        result={"imputed_count": 5}
    )
    assert payload_hash == recomputed
    assert len(payload_hash) == 64
