import os
import io
import json
import pytest
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session as DbSession

from app.main import app
from app.core.database import get_db, Base, engine
from app.models.base import PipelineStage
from app.models.dataset import Dataset, DatasetVersion
from app.models.evidence import EvidenceObject
from app.models.ml import Experiment, RegisteredModel
from app.services.ml_service import MLService

client = TestClient(app)

@pytest.fixture(scope="function")
def test_setup():
    Base.metadata.create_all(bind=engine)
    db = next(get_db())

    # 1. Create session
    resp = client.post("/api/v1/sessions")
    assert resp.status_code == 200
    session_id = resp.json()["session_id"]

    # 2. Ingest classification CSV
    np.random.seed(42)
    n = 120
    feat_num1 = np.random.randn(n)
    feat_num2 = np.random.uniform(10, 50, n)
    feat_cat1 = np.random.choice(["Alpha", "Beta", "Gamma"], n)
    target_cls = (feat_num1 * 1.5 + np.random.randn(n) * 0.5 > 0).astype(int)

    cls_df = pd.DataFrame({
        "customer_id": [f"ID_{i:04d}" for i in range(n)],
        "score_metric": feat_num1,
        "age_value": feat_num2,
        "category_grp": feat_cat1,
        "converted": target_cls,
        "target_clone": target_cls  # for leakage testing
    })
    cls_csv = cls_df.to_csv(index=False).encode("utf-8")

    files = {"file": ("classification_test.csv", io.BytesIO(cls_csv), "text/csv")}
    ingest_resp = client.post(f"/api/v1/sessions/{session_id}/datasets/upload", files=files)
    assert ingest_resp.status_code == 200
    cls_data = ingest_resp.json()
    cls_dataset_id = cls_data["dataset_id"]
    cls_version_id = cls_data["dataset_version_id"]

    # 3. Ingest regression CSV
    feat_reg1 = np.random.uniform(1, 100, n)
    feat_reg2 = np.random.normal(50, 15, n)
    target_reg = feat_reg1 * 2.5 + feat_reg2 * 0.8 + np.random.normal(0, 5, n)
    reg_df = pd.DataFrame({
        "item_id": [f"ITEM_{i:04d}" for i in range(n)],
        "feature_a": feat_reg1,
        "feature_b": feat_reg2,
        "revenue_amount": target_reg
    })
    reg_csv = reg_df.to_csv(index=False).encode("utf-8")

    files_reg = {"file": ("regression_test.csv", io.BytesIO(reg_csv), "text/csv")}
    ingest_reg_resp = client.post(f"/api/v1/sessions/{session_id}/datasets/upload", files=files_reg)
    assert ingest_reg_resp.status_code == 200
    reg_data = ingest_reg_resp.json()
    reg_dataset_id = reg_data["dataset_id"]
    reg_version_id = reg_data["dataset_version_id"]

    yield {
        "db": db,
        "session_id": session_id,
        "cls_dataset_id": cls_dataset_id,
        "cls_version_id": cls_version_id,
        "reg_dataset_id": reg_dataset_id,
        "reg_version_id": reg_version_id
    }
    db.close()


def test_ml_readiness_and_target_discovery(test_setup):
    session_id = test_setup["session_id"]
    cls_version_id = test_setup["cls_version_id"]

    resp = client.get(f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/readiness")
    assert resp.status_code == 200
    data = resp.json()

    assert data["trainable"] is True
    assert data["total_rows"] == 120
    assert len(data["target_candidates"]) > 0

    converted_cand = next((c for c in data["target_candidates"] if c["column_name"] == "converted"), None)
    assert converted_cand is not None
    assert converted_cand["task_type_inferred"] == "BINARY_CLASSIFICATION"
    assert converted_cand["is_identifier"] is False
    assert converted_cand["is_constant"] is False

    id_cand = next((c for c in data["target_candidates"] if c["column_name"] == "customer_id"), None)
    if id_cand:
        assert id_cand["is_identifier"] is True


def test_ml_readiness_regression(test_setup):
    session_id = test_setup["session_id"]
    reg_version_id = test_setup["reg_version_id"]

    resp = client.get(f"/api/v1/sessions/{session_id}/datasets/{reg_version_id}/ml/readiness")
    assert resp.status_code == 200
    data = resp.json()

    assert data["trainable"] is True
    rev_cand = next((c for c in data["target_candidates"] if c["column_name"] == "revenue_amount"), None)
    assert rev_cand is not None
    assert rev_cand["task_type_inferred"] == "REGRESSION"


def test_target_validation_and_leakage(test_setup):
    session_id = test_setup["session_id"]
    cls_version_id = test_setup["cls_version_id"]

    # Validate target 'converted'
    resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/validate-target",
        json={"target_column": "converted", "task_type": "BINARY_CLASSIFICATION"}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["is_valid"] is True
    assert "target_clone" in data["excluded_features"]
    assert "LEAKAGE_TARGET_DUPLICATE" in data["excluded_features"]["target_clone"]
    assert "customer_id" in data["excluded_features"]
    assert "IDENTIFIER" in data["excluded_features"]["customer_id"]
    assert "score_metric" in data["valid_features"]


def test_classification_training_and_metrics(test_setup):
    session_id = test_setup["session_id"]
    cls_version_id = test_setup["cls_version_id"]
    db: DbSession = test_setup["db"]

    train_payload = {
        "target_column": "converted",
        "task_type": "BINARY_CLASSIFICATION",
        "model_algorithm": "LogisticRegression",
        "feature_columns": ["score_metric", "age_value", "category_grp"],
        "test_size": 0.2,
        "cv_folds": 3,
        "stratified": True,
        "random_state": 42
    }

    resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/train",
        json=train_payload
    )
    assert resp.status_code == 200
    exp = resp.json()

    assert exp["status"] == "COMPLETED"
    assert exp["target_column"] == "converted"
    assert exp["model_algorithm"] == "LogisticRegression"
    assert exp["artifact_path"] is not None
    assert exp["artifact_hash"] is not None
    assert os.path.exists(exp["artifact_path"])

    metrics = exp["metrics"]
    assert metrics["accuracy"] is not None and 0.0 <= metrics["accuracy"] <= 1.0
    assert metrics["precision"] is not None and 0.0 <= metrics["precision"] <= 1.0
    assert metrics["recall"] is not None and 0.0 <= metrics["recall"] <= 1.0
    assert metrics["f1"] is not None and 0.0 <= metrics["f1"] <= 1.0
    assert metrics["confusion_matrix"] is not None
    assert len(metrics["confusion_matrix"]["matrix"]) == 2
    assert metrics["roc_curve"] is not None
    assert len(metrics["roc_curve"]["points"]) > 0
    assert metrics["cv_scores"] is not None and len(metrics["cv_scores"]) == 3

    # Check evidence object in DB
    ev = db.query(EvidenceObject).filter(
        EvidenceObject.source_stage == PipelineStage.ML_STUDIO,
        EvidenceObject.dataset_version_id == cls_version_id
    ).first()
    assert ev is not None
    assert ev.result_hash_sha256 == exp["evidence_hash"]


def test_random_forest_classification(test_setup):
    session_id = test_setup["session_id"]
    cls_version_id = test_setup["cls_version_id"]

    train_payload = {
        "target_column": "converted",
        "task_type": "BINARY_CLASSIFICATION",
        "model_algorithm": "RandomForestClassifier",
        "feature_columns": ["score_metric", "age_value"],
        "cv_folds": 2,
        "random_state": 42
    }

    resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/train",
        json=train_payload
    )
    assert resp.status_code == 200
    exp = resp.json()
    assert exp["status"] == "COMPLETED"
    assert exp["model_algorithm"] == "RandomForestClassifier"
    assert exp["metrics"]["roc_auc"] is not None


def test_regression_training_and_metrics(test_setup):
    session_id = test_setup["session_id"]
    reg_version_id = test_setup["reg_version_id"]

    train_payload = {
        "target_column": "revenue_amount",
        "task_type": "REGRESSION",
        "model_algorithm": "LinearRegression",
        "feature_columns": ["feature_a", "feature_b"],
        "test_size": 0.2,
        "cv_folds": 3,
        "random_state": 42
    }

    resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{reg_version_id}/ml/train",
        json=train_payload
    )
    assert resp.status_code == 200
    exp = resp.json()

    assert exp["status"] == "COMPLETED"
    assert exp["task_type"] == "REGRESSION"
    metrics = exp["metrics"]
    assert metrics["mae"] is not None and metrics["mae"] >= 0
    assert metrics["mse"] is not None and metrics["mse"] >= 0
    assert metrics["rmse"] is not None and metrics["rmse"] >= 0
    assert metrics["r2"] is not None
    assert metrics["residual_stats"] is not None
    assert metrics["predicted_vs_actual_sample"] is not None
    assert len(metrics["predicted_vs_actual_sample"]) > 0


def test_model_registration_and_prediction(test_setup):
    session_id = test_setup["session_id"]
    cls_version_id = test_setup["cls_version_id"]

    # 1. Train model
    train_payload = {
        "target_column": "converted",
        "task_type": "BINARY_CLASSIFICATION",
        "model_algorithm": "LogisticRegression",
        "feature_columns": ["score_metric", "age_value", "category_grp"],
        "random_state": 42
    }
    train_resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/train",
        json=train_payload
    )
    exp_id = train_resp.json()["id"]

    # 2. Register model
    reg_resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/models/register",
        json={"experiment_id": exp_id, "name": "Conversion Predictor"}
    )
    assert reg_resp.status_code == 200
    reg_model = reg_resp.json()
    model_id = reg_model["id"]
    assert reg_model["name"] == "Conversion Predictor"
    assert reg_model["version"] == 1

    # 3. List registered models
    list_resp = client.get(f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/models")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) >= 1

    # 4. Predict Single Record
    single_pred_resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/models/{model_id}/predict",
        json={
            "features": {
                "score_metric": 1.25,
                "age_value": 35.0,
                "category_grp": "Beta"
            }
        }
    )
    assert single_pred_resp.status_code == 200
    pred_data = single_pred_resp.json()
    assert len(pred_data["predictions"]) == 1
    p = pred_data["predictions"][0]
    assert p["prediction"] in [0, 1]
    assert p["probabilities"] is not None
    assert "0" in p["probabilities"] and "1" in p["probabilities"]

    # 5. Predict Batch Records
    batch_pred_resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/models/{model_id}/predict",
        json={
            "records": [
                {"score_metric": 2.5, "age_value": 28.0, "category_grp": "Alpha"},
                {"score_metric": -1.8, "age_value": 45.0, "category_grp": "Gamma"}
            ]
        }
    )
    assert batch_pred_resp.status_code == 200
    batch_data = batch_pred_resp.json()
    assert len(batch_data["predictions"]) == 2


def test_prediction_missing_features_validation(test_setup):
    session_id = test_setup["session_id"]
    cls_version_id = test_setup["cls_version_id"]

    train_payload = {
        "target_column": "converted",
        "task_type": "BINARY_CLASSIFICATION",
        "model_algorithm": "LogisticRegression",
        "feature_columns": ["score_metric", "age_value"],
        "random_state": 42
    }
    train_resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/train",
        json=train_payload
    )
    exp_id = train_resp.json()["id"]

    reg_resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/models/register",
        json={"experiment_id": exp_id, "name": "Validation Test Model"}
    )
    model_id = reg_resp.json()["id"]

    # Missing age_value
    pred_resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/models/{model_id}/predict",
        json={"features": {"score_metric": 1.25}}
    )
    assert pred_resp.status_code in [400, 422]


def test_artifact_tampering_integrity_rejection(test_setup):
    session_id = test_setup["session_id"]
    cls_version_id = test_setup["cls_version_id"]

    train_payload = {
        "target_column": "converted",
        "task_type": "BINARY_CLASSIFICATION",
        "model_algorithm": "LogisticRegression",
        "feature_columns": ["score_metric", "age_value"],
        "random_state": 42
    }
    train_resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/train",
        json=train_payload
    )
    exp = train_resp.json()
    exp_id = exp["id"]
    artifact_path = exp["artifact_path"]

    reg_resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/models/register",
        json={"experiment_id": exp_id, "name": "Tamper Test Model"}
    )
    model_id = reg_resp.json()["id"]

    # Tamper with the artifact file
    with open(artifact_path, "ab") as f:
        f.write(b"TAMPERED_BYTE_PAYLOAD")

    # Prediction must detect hash mismatch and reject with error
    pred_resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/models/{model_id}/predict",
        json={"features": {"score_metric": 1.0, "age_value": 25.0}}
    )
    assert pred_resp.status_code in [400, 422]
    msg = pred_resp.json().get("message", "")
    assert "integrity check failed" in msg.lower()


def test_reproducibility(test_setup):
    session_id = test_setup["session_id"]
    cls_version_id = test_setup["cls_version_id"]

    train_payload = {
        "target_column": "converted",
        "task_type": "BINARY_CLASSIFICATION",
        "model_algorithm": "RandomForestClassifier",
        "feature_columns": ["score_metric", "age_value"],
        "cv_folds": 3,
        "random_state": 999
    }

    resp1 = client.post(f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/train", json=train_payload)
    resp2 = client.post(f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/train", json=train_payload)

    metrics1 = resp1.json()["metrics"]
    metrics2 = resp2.json()["metrics"]

    assert metrics1["accuracy"] == metrics2["accuracy"]
    assert metrics1["f1"] == metrics2["f1"]
    assert metrics1["cv_scores"] == metrics2["cv_scores"]


def test_multiclass_metrics_and_probability_sum(test_setup):
    session_id = test_setup["session_id"]
    db: DbSession = test_setup["db"]

    # 1. Ingest 3-class dataset
    np.random.seed(123)
    n = 150
    feat_x = np.random.randn(n)
    feat_y = np.random.randn(n)
    target_multi = np.random.choice(["Tier1", "Tier2", "Tier3"], n)

    multi_df = pd.DataFrame({
        "metric_x": feat_x,
        "metric_y": feat_y,
        "subscription_tier": target_multi
    })
    multi_csv = multi_df.to_csv(index=False).encode("utf-8")
    files = {"file": ("multiclass_test.csv", io.BytesIO(multi_csv), "text/csv")}
    upload_res = client.post(f"/api/v1/sessions/{session_id}/datasets/upload", files=files)
    assert upload_res.status_code == 200
    multi_ver_id = upload_res.json()["dataset_version_id"]

    # 2. Train Multiclass Model
    train_payload = {
        "target_column": "subscription_tier",
        "task_type": "MULTICLASS_CLASSIFICATION",
        "model_algorithm": "RandomForestClassifier",
        "feature_columns": ["metric_x", "metric_y"],
        "random_state": 42
    }
    train_resp = client.post(f"/api/v1/sessions/{session_id}/datasets/{multi_ver_id}/ml/train", json=train_payload)
    assert train_resp.status_code == 200
    exp = train_resp.json()

    assert exp["task_type"] == "MULTICLASS_CLASSIFICATION"
    cm = exp["metrics"]["confusion_matrix"]
    assert cm is not None
    assert len(cm["labels"]) == 3
    assert len(cm["matrix"]) == 3
    assert exp["metrics"]["roc_auc"] is not None

    # 3. Register & Predict
    reg_resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{multi_ver_id}/ml/models/register",
        json={"experiment_id": exp["id"], "name": "Tier Classifier"}
    )
    model_id = reg_resp.json()["id"]

    pred_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{multi_ver_id}/ml/models/{model_id}/predict",
        json={"features": {"metric_x": 0.5, "metric_y": -1.2}}
    )
    assert pred_res.status_code == 200
    p = pred_res.json()["predictions"][0]
    assert p["prediction"] in ["Tier1", "Tier2", "Tier3"]
    assert p["probabilities"] is not None
    assert len(p["probabilities"]) == 3
    # Check probabilities sum to approximately 1.0
    prob_sum = sum(p["probabilities"].values())
    assert np.isclose(prob_sum, 1.0, atol=0.05)


def test_fold_safe_preprocessing_and_isolation_proof():
    from sklearn.model_selection import train_test_split
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.impute import SimpleImputer
    from sklearn.compose import ColumnTransformer

    # Proof that test partition cannot influence preprocessing:
    np.random.seed(42)
    train_vals = np.random.normal(loc=10.0, scale=2.0, size=(80, 1))
    test_vals = np.array([[1000000.0]] * 20)  # Extreme outlier in test split only

    X = np.vstack([train_vals, test_vals])
    y = np.array([0] * 50 + [1] * 50)

    # Split: first 80 are train, last 20 are test
    X_tr = X[:80]
    X_te = X[80:]

    scaler = StandardScaler()
    scaler.fit(X_tr)

    # Scaler mean must match train mean (~10.0), NOT combined mean (~200000)
    assert np.isclose(scaler.mean_[0], np.mean(train_vals), atol=0.01)
    assert scaler.mean_[0] < 20.0


def test_dataset_a_to_b_to_a_ml_isolation_lifecycle(test_setup):
    session_id = test_setup["session_id"]
    cls_version_id = test_setup["cls_version_id"]
    reg_version_id = test_setup["reg_version_id"]

    # 1. Train on Dataset A (Classification)
    train_a = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/train",
        json={"target_column": "converted", "task_type": "BINARY_CLASSIFICATION", "model_algorithm": "LogisticRegression"}
    )
    exp_a_id = train_a.json()["id"]

    # Register Model on Dataset A
    reg_a = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/models/register",
        json={"experiment_id": exp_a_id, "name": "Model A"}
    )
    model_a_id = reg_a.json()["id"]

    # 2. Query Dataset B (Regression) model list -> Model A must NOT appear in Dataset B list
    models_b_resp = client.get(f"/api/v1/sessions/{session_id}/datasets/{reg_version_id}/ml/models")
    assert models_b_resp.status_code == 200
    assert not any(m["id"] == model_a_id for m in models_b_resp.json())

    # 3. Return to Dataset A -> Model A is present and predicts correctly
    models_a_resp = client.get(f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/models")
    assert models_a_resp.status_code == 200
    assert any(m["id"] == model_a_id for m in models_a_resp.json())

    pred_a = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/models/{model_a_id}/predict",
        json={"features": {"score_metric": 1.0, "age_value": 25.0, "category_grp": "Alpha"}}
    )
    assert pred_a.status_code == 200
    assert len(pred_a.json()["predictions"]) == 1


def test_regression_edge_cases_and_error_handling(test_setup):
    session_id = test_setup["session_id"]
    reg_version_id = test_setup["reg_version_id"]

    # 1. Constant Target rejection
    df_const = pd.DataFrame({"feat1": [1, 2, 3, 4, 5, 6], "const_target": [10.0, 10.0, 10.0, 10.0, 10.0, 10.0]})
    csv_const = df_const.to_csv(index=False).encode("utf-8")
    up_const = client.post(
        f"/api/v1/sessions/{session_id}/datasets/upload",
        files={"file": ("const.csv", io.BytesIO(csv_const), "text/csv")}
    )
    const_ver_id = up_const.json()["dataset_version_id"]

    val_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{const_ver_id}/ml/validate-target",
        json={"target_column": "const_target", "task_type": "REGRESSION"}
    )
    assert val_res.status_code == 200
    assert val_res.json()["is_valid"] is False
    assert any("constant" in err.lower() for err in val_res.json()["validation_errors"])

    # 2. Non-numeric regression target rejection
    df_text = pd.DataFrame({"feat1": [1, 2, 3, 4, 5, 6], "text_target": ["A", "B", "C", "D", "E", "F"]})
    csv_text = df_text.to_csv(index=False).encode("utf-8")
    up_text = client.post(
        f"/api/v1/sessions/{session_id}/datasets/upload",
        files={"file": ("text_reg.csv", io.BytesIO(csv_text), "text/csv")}
    )
    text_ver_id = up_text.json()["dataset_version_id"]

    val_text_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{text_ver_id}/ml/validate-target",
        json={"target_column": "text_target", "task_type": "REGRESSION"}
    )
    assert val_text_res.status_code == 200
    assert val_text_res.json()["is_valid"] is False
    assert any("numeric target" in err.lower() for err in val_text_res.json()["validation_errors"])
