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

client = TestClient(app)

@pytest.fixture(scope="function")
def test_setup():
    Base.metadata.create_all(bind=engine)
    db = next(get_db())

    # 1. Create session
    resp = client.post("/api/v1/sessions")
    assert resp.status_code == 200
    session_id = resp.json()["session_id"]

    # 2. Ingest binary classification CSV
    np.random.seed(42)
    n = 120
    f1 = np.random.randn(n)
    f2 = np.random.uniform(10, 50, n)
    cat_vals = np.random.choice(["Alpha", "Beta", "Gamma"], n)
    target_cls = (f1 * 2.0 + (f2 > 30).astype(float) * 1.5 + np.random.randn(n) * 0.3 > 1.0).astype(int)

    cls_df = pd.DataFrame({
        "score_val": f1,
        "age_val": f2,
        "group_code": cat_vals,
        "converted": target_cls
    })
    cls_csv = cls_df.to_csv(index=False).encode("utf-8")
    up_cls = client.post(
        f"/api/v1/sessions/{session_id}/datasets/upload",
        files={"file": ("cls_explain.csv", io.BytesIO(cls_csv), "text/csv")}
    )
    cls_ver_id = up_cls.json()["dataset_version_id"]

    # Train and register classification model
    train_cls = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_ver_id}/ml/train",
        json={
            "target_column": "converted",
            "task_type": "BINARY_CLASSIFICATION",
            "model_algorithm": "RandomForestClassifier",
            "feature_columns": ["score_val", "age_val", "group_code"],
            "random_state": 42
        }
    )
    exp_cls_id = train_cls.json()["id"]
    reg_cls = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_ver_id}/ml/models/register",
        json={"experiment_id": exp_cls_id, "name": "RF Classifier Model"}
    )
    cls_model_id = reg_cls.json()["id"]

    # 3. Ingest regression CSV
    f_reg1 = np.random.uniform(1, 100, n)
    f_reg2 = np.random.normal(50, 15, n)
    target_reg = f_reg1 * 3.0 + f_reg2 * 1.5 + 25.0 + np.random.normal(0, 2, n)
    reg_df = pd.DataFrame({
        "unit_count": f_reg1,
        "cost_basis": f_reg2,
        "profit_margin": target_reg
    })
    reg_csv = reg_df.to_csv(index=False).encode("utf-8")
    up_reg = client.post(
        f"/api/v1/sessions/{session_id}/datasets/upload",
        files={"file": ("reg_explain.csv", io.BytesIO(reg_csv), "text/csv")}
    )
    reg_ver_id = up_reg.json()["dataset_version_id"]

    train_reg = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{reg_ver_id}/ml/train",
        json={
            "target_column": "profit_margin",
            "task_type": "REGRESSION",
            "model_algorithm": "LinearRegression",
            "feature_columns": ["unit_count", "cost_basis"],
            "random_state": 42
        }
    )
    exp_reg_id = train_reg.json()["id"]
    reg_reg = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{reg_ver_id}/ml/models/register",
        json={"experiment_id": exp_reg_id, "name": "Linear Profit Model"}
    )
    reg_model_id = reg_reg.json()["id"]

    yield {
        "db": db,
        "session_id": session_id,
        "cls_version_id": cls_ver_id,
        "cls_model_id": cls_model_id,
        "reg_version_id": reg_ver_id,
        "reg_model_id": reg_model_id
    }
    db.close()


def test_explainability_readiness_and_support_matrix(test_setup):
    session_id = test_setup["session_id"]
    cls_version_id = test_setup["cls_version_id"]
    cls_model_id = test_setup["cls_model_id"]

    resp = client.get(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/models/{cls_model_id}/explainability/readiness"
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["model_id"] == cls_model_id
    assert data["is_explainable"] is True
    assert "SHAP" in data["supported_methods"]
    assert "LIME" in data["supported_methods"]
    assert data["recommended_method"] == "SHAP"


def test_shap_global_classification_explanation(test_setup):
    session_id = test_setup["session_id"]
    cls_version_id = test_setup["cls_version_id"]
    cls_model_id = test_setup["cls_model_id"]
    db: DbSession = test_setup["db"]

    resp = client.get(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/models/{cls_model_id}/explainability/global?max_samples=100&random_seed=42"
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["model_id"] == cls_model_id
    assert data["explanation_method"] in ["SHAP_TREE", "SHAP_LINEAR", "SHAP_EXACT"]
    assert len(data["feature_importances"]) > 0
    assert data["artifact_hash"] is not None
    assert data["evidence_hash"] is not None

    # Check that feature importances are ranked in descending order
    ranks = [f["importance_rank"] for f in data["feature_importances"]]
    assert ranks == list(range(1, len(ranks) + 1))
    shap_vals = [f["mean_abs_shap"] for f in data["feature_importances"]]
    assert shap_vals == sorted(shap_vals, reverse=True)

    # Check evidence logged in DB
    ev = db.query(EvidenceObject).filter(
        EvidenceObject.source_stage == PipelineStage.EXPLAINABILITY,
        EvidenceObject.operation == "GLOBAL_SHAP_EXPLANATION",
        EvidenceObject.result_hash_sha256 == data["evidence_hash"]
    ).first()
    assert ev is not None
    assert ev.result_hash_sha256 == data["evidence_hash"]


def test_shap_local_classification_explanation(test_setup):
    session_id = test_setup["session_id"]
    cls_version_id = test_setup["cls_version_id"]
    cls_model_id = test_setup["cls_model_id"]
    db: DbSession = test_setup["db"]

    local_req = {
        "features": {
            "score_val": 2.5,
            "age_val": 45.0,
            "group_code": "Alpha"
        },
        "method": "SHAP",
        "random_seed": 42
    }

    resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/models/{cls_model_id}/explainability/local",
        json=local_req
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["model_id"] == cls_model_id
    assert data["predicted_output"] in [0, 1, "0", "1"]
    assert data["predicted_probabilities"] is not None
    assert len(data["contributions"]) > 0
    assert data["baseline_expected_value"] is not None

    # Check direction consistency
    for c in data["contributions"]:
        if c["contribution"] >= 0:
            assert c["direction"] == "POSITIVE"
        else:
            assert c["direction"] == "NEGATIVE"
        assert c["absolute_contribution"] == round(abs(c["contribution"]), 4)

    # Check evidence object in DB
    ev = db.query(EvidenceObject).filter(
        EvidenceObject.source_stage == PipelineStage.EXPLAINABILITY,
        EvidenceObject.operation == "LOCAL_SHAP_EXPLANATION",
        EvidenceObject.result_hash_sha256 == data["evidence_hash"]
    ).first()
    assert ev is not None
    assert ev.result_hash_sha256 == data["evidence_hash"]


def test_shap_multiclass_explanation(test_setup):
    session_id = test_setup["session_id"]

    # 1. Ingest 3-class dataset
    np.random.seed(99)
    n = 150
    mx = np.random.randn(n)
    my = np.random.randn(n)
    m_target = np.random.choice(["Tier1", "Tier2", "Tier3"], n)

    m_df = pd.DataFrame({"feat_x": mx, "feat_y": my, "target_tier": m_target})
    m_csv = m_df.to_csv(index=False).encode("utf-8")
    up_m = client.post(
        f"/api/v1/sessions/{session_id}/datasets/upload",
        files={"file": ("multi_explain.csv", io.BytesIO(m_csv), "text/csv")}
    )
    m_ver_id = up_m.json()["dataset_version_id"]

    # 2. Train and Register Multiclass Model
    t_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{m_ver_id}/ml/train",
        json={
            "target_column": "target_tier",
            "task_type": "MULTICLASS_CLASSIFICATION",
            "model_algorithm": "RandomForestClassifier",
            "feature_columns": ["feat_x", "feat_y"],
            "random_state": 42
        }
    )
    exp_id = t_res.json()["id"]
    reg_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{m_ver_id}/ml/models/register",
        json={"experiment_id": exp_id, "name": "Tier Multiclass"}
    )
    m_model_id = reg_res.json()["id"]

    # 3. Global Multiclass Explanation
    g_res = client.get(
        f"/api/v1/sessions/{session_id}/datasets/{m_ver_id}/models/{m_model_id}/explainability/global"
    )
    assert g_res.status_code == 200
    g_data = g_res.json()
    assert g_data["task_type"] == "MULTICLASS_CLASSIFICATION"
    assert g_data["classes"] is not None and len(g_data["classes"]) == 3
    assert g_data["multiclass_importances"] is not None
    assert "Tier1" in g_data["multiclass_importances"]

    # 4. Local Multiclass Explanation for specific class
    l_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{m_ver_id}/models/{m_model_id}/explainability/local",
        json={"features": {"feat_x": 1.2, "feat_y": -0.8}, "method": "SHAP", "target_class": "Tier2"}
    )
    assert l_res.status_code == 200
    l_data = l_res.json()
    assert l_data["explained_class"] == "Tier2"
    assert len(l_data["contributions"]) == 2


def test_shap_regression_and_additive_decomposition(test_setup):
    session_id = test_setup["session_id"]
    reg_version_id = test_setup["reg_version_id"]
    reg_model_id = test_setup["reg_model_id"]

    local_req = {
        "features": {
            "unit_count": 50.0,
            "cost_basis": 40.0
        },
        "method": "SHAP",
        "random_seed": 42
    }

    resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{reg_version_id}/models/{reg_model_id}/explainability/local",
        json=local_req
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["task_type"] == "REGRESSION"
    assert data["is_additive"] is True
    assert data["baseline_expected_value"] is not None

    # Prove Additive Property: baseline + sum(contributions) ≈ prediction
    baseline = data["baseline_expected_value"]
    cont_sum = sum(c["contribution"] for c in data["contributions"])
    pred_val = float(data["predicted_output"])

    assert np.isclose(baseline + cont_sum, pred_val, atol=0.1)
    if data["additive_error"] is not None:
        assert data["additive_error"] < 0.1


def test_lime_local_explanation(test_setup):
    session_id = test_setup["session_id"]
    cls_version_id = test_setup["cls_version_id"]
    cls_model_id = test_setup["cls_model_id"]

    local_req = {
        "features": {
            "score_val": 1.5,
            "age_val": 32.0,
            "group_code": "Beta"
        },
        "method": "LIME",
        "num_features": 5,
        "random_seed": 42
    }

    resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/models/{cls_model_id}/explainability/local",
        json=local_req
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["explanation_method"] == "LIME_TABULAR"
    assert len(data["contributions"]) > 0
    # LIME does not guarantee strict additive decomposition
    assert data["is_additive"] is False


def test_explainability_determinism(test_setup):
    session_id = test_setup["session_id"]
    cls_version_id = test_setup["cls_version_id"]
    cls_model_id = test_setup["cls_model_id"]

    local_req = {
        "features": {"score_val": 1.0, "age_val": 30.0, "group_code": "Alpha"},
        "method": "SHAP",
        "random_seed": 42
    }

    resp1 = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/models/{cls_model_id}/explainability/local",
        json=local_req
    )
    resp2 = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/models/{cls_model_id}/explainability/local",
        json=local_req
    )

    data1 = resp1.json()
    data2 = resp2.json()

    assert data1["predicted_output"] == data2["predicted_output"]
    assert data1["baseline_expected_value"] == data2["baseline_expected_value"]
    for c1, c2 in zip(data1["contributions"], data2["contributions"]):
        assert c1["feature_name"] == c2["feature_name"]
        assert c1["contribution"] == c2["contribution"]


def test_artifact_tampering_explainability_rejection(test_setup):
    session_id = test_setup["session_id"]
    cls_version_id = test_setup["cls_version_id"]
    cls_model_id = test_setup["cls_model_id"]
    db: DbSession = test_setup["db"]

    model = db.query(RegisteredModel).filter(RegisteredModel.id == cls_model_id).first()
    assert model is not None

    # Tamper with the artifact file
    with open(model.artifact_path, "ab") as f:
        f.write(b"TAMPERED_EXPLAINABILITY_PAYLOAD")

    # Local explanation request must fail integrity check
    resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/models/{cls_model_id}/explainability/local",
        json={"features": {"score_val": 1.0, "age_val": 30.0, "group_code": "Alpha"}}
    )
    assert resp.status_code in [400, 422]
    msg = resp.json().get("message", "")
    assert "integrity check failed" in msg.lower()


def test_explainability_model_and_dataset_isolation(test_setup):
    session_id = test_setup["session_id"]
    cls_version_id = test_setup["cls_version_id"]
    reg_version_id = test_setup["reg_version_id"]
    cls_model_id = test_setup["cls_model_id"]

    # Attempt to explain Dataset A model using Dataset B version ID
    resp = client.get(
        f"/api/v1/sessions/{session_id}/datasets/{reg_version_id}/models/{cls_model_id}/explainability/global"
    )
    assert resp.status_code in [404, 400]


def test_local_explanation_missing_features_validation(test_setup):
    session_id = test_setup["session_id"]
    cls_version_id = test_setup["cls_version_id"]
    cls_model_id = test_setup["cls_model_id"]

    # Missing age_val and group_code
    resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/models/{cls_model_id}/explainability/local",
        json={"features": {"score_val": 1.0}}
    )
    assert resp.status_code in [400, 422]
    msg = resp.json().get("message", "")
    assert "missing required feature columns" in msg.lower()


def test_feature_lineage_and_transformed_mapping(test_setup):
    session_id = test_setup["session_id"]
    cls_version_id = test_setup["cls_version_id"]
    cls_model_id = test_setup["cls_model_id"]

    local_req = {
        "features": {
            "score_val": -1.2,
            "age_val": 22.0,
            "group_code": "Gamma"
        },
        "method": "SHAP",
        "random_seed": 42
    }

    resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/models/{cls_model_id}/explainability/local",
        json=local_req
    )
    assert resp.status_code == 200
    data = resp.json()

    # Verify that transformed features identify source columns
    source_cols = {c["source_column"] for c in data["contributions"]}
    assert "score_val" in source_cols
    assert "age_val" in source_cols
    assert "group_code" in source_cols

    for c in data["contributions"]:
        assert c["transformation_type"] is not None


def test_prediction_explanation_identity(test_setup):
    session_id = test_setup["session_id"]
    cls_version_id = test_setup["cls_version_id"]
    cls_model_id = test_setup["cls_model_id"]

    input_payload = {
        "score_val": 1.45,
        "age_val": 35.0,
        "group_code": "Beta"
    }

    # 1. Phase 4 Predict endpoint
    pred_resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/models/{cls_model_id}/predict",
        json={"features": input_payload}
    )
    assert pred_resp.status_code == 200
    pred_data = pred_resp.json()
    phase4_pred = pred_data["predictions"][0]["prediction"]
    phase4_probs = pred_data["predictions"][0].get("probabilities")

    # 2. Phase 5 Local Explainability endpoint
    expl_resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/models/{cls_model_id}/explainability/local",
        json={"features": input_payload, "method": "SHAP", "random_seed": 42}
    )
    assert expl_resp.status_code == 200
    expl_data = expl_resp.json()
    phase5_pred = expl_data["predicted_output"]
    phase5_probs = expl_data.get("predicted_probabilities")

    # DIRECT PROOF OF PREDICTION ↔ EXPLANATION IDENTITY
    assert str(phase4_pred) == str(phase5_pred)
    if phase4_probs and phase5_probs:
        for k in phase4_probs:
            assert np.isclose(phase4_probs[k], phase5_probs[k], atol=1e-3)


def test_model_version_scoping_v1_vs_v2(test_setup):
    session_id = test_setup["session_id"]
    cls_version_id = test_setup["cls_version_id"]
    db: DbSession = test_setup["db"]

    # 1. Train Model v2 with different parameters
    train_v2 = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/train",
        json={
            "target_column": "converted",
            "task_type": "BINARY_CLASSIFICATION",
            "model_algorithm": "LogisticRegression",
            "feature_columns": ["score_val", "age_val", "group_code"],
            "random_state": 99
        }
    )
    assert train_v2.status_code == 200
    exp_v2_id = train_v2.json()["id"]

    reg_v2 = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/ml/models/register",
        json={"experiment_id": exp_v2_id, "name": "RF Classifier Model"}  # Same name -> should create version 2
    )
    assert reg_v2.status_code == 200
    m2_id = reg_v2.json()["id"]
    m2_version = reg_v2.json()["version"]
    m1_id = test_setup["cls_model_id"]

    assert m2_id != m1_id
    assert m2_version == 2

    # Request explanations for Model v1
    resp_v1 = client.get(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/models/{m1_id}/explainability/global"
    )
    assert resp_v1.status_code == 200
    data_v1 = resp_v1.json()
    assert data_v1["model_id"] == m1_id
    assert data_v1["model_version"] == 1
    assert data_v1["explanation_method"] == "SHAP_TREE"

    # Request explanations for Model v2
    resp_v2 = client.get(
        f"/api/v1/sessions/{session_id}/datasets/{cls_version_id}/models/{m2_id}/explainability/global"
    )
    assert resp_v2.status_code == 200
    data_v2 = resp_v2.json()
    assert data_v2["model_id"] == m2_id
    assert data_v2["model_version"] == 2
    assert data_v2["explanation_method"] == "SHAP_LINEAR"
    assert data_v1["artifact_hash"] != data_v2["artifact_hash"]


def test_dataset_version_isolation_aba_lifecycle(test_setup):
    session_id = test_setup["session_id"]
    cls_ver_id = test_setup["cls_version_id"]
    reg_ver_id = test_setup["reg_version_id"]
    cls_model_id = test_setup["cls_model_id"]
    reg_model_id = test_setup["reg_model_id"]

    # Step A: Request explanation for Dataset A Model M1
    resp_a1 = client.get(
        f"/api/v1/sessions/{session_id}/datasets/{cls_ver_id}/models/{cls_model_id}/explainability/global"
    )
    assert resp_a1.status_code == 200
    assert resp_a1.json()["model_id"] == cls_model_id

    # Step B: Request explanation for Dataset B Model M2
    resp_b = client.get(
        f"/api/v1/sessions/{session_id}/datasets/{reg_ver_id}/models/{reg_model_id}/explainability/global"
    )
    assert resp_b.status_code == 200
    assert resp_b.json()["model_id"] == reg_model_id

    # Cross-Resolution Rejection: Dataset B version cannot explain Dataset A Model
    resp_cross = client.get(
        f"/api/v1/sessions/{session_id}/datasets/{reg_ver_id}/models/{cls_model_id}/explainability/global"
    )
    assert resp_cross.status_code in [404, 400]

    # Step A (Re-visit): Dataset A Model M1 remains consistent and intact
    resp_a2 = client.get(
        f"/api/v1/sessions/{session_id}/datasets/{cls_ver_id}/models/{cls_model_id}/explainability/global"
    )
    assert resp_a2.status_code == 200
    assert resp_a2.json()["model_id"] == cls_model_id
    assert resp_a2.json()["artifact_hash"] == resp_a1.json()["artifact_hash"]


def test_global_shap_mean_abs_numerical_correspondence(test_setup):
    session_id = test_setup["session_id"]
    reg_version_id = test_setup["reg_version_id"]
    reg_model_id = test_setup["reg_model_id"]

    # Request global explanation with known seed and small sample
    g_resp = client.get(
        f"/api/v1/sessions/{session_id}/datasets/{reg_version_id}/models/{reg_model_id}/explainability/global?max_samples=50&random_seed=42"
    )
    assert g_resp.status_code == 200
    g_data = g_resp.json()
    importances = {f["feature_name"]: f["mean_abs_shap"] for f in g_data["feature_importances"]}

    assert "unit_count" in importances
    assert "cost_basis" in importances
    # unit_count coefficient is ~3.0, cost_basis is ~1.5 -> unit_count should have higher mean_abs_shap
    assert importances["unit_count"] > importances["cost_basis"]
    assert importances["unit_count"] > 0
    assert importances["cost_basis"] > 0


def test_unsupported_model_explainability_rejection(test_setup):
    session_id = test_setup["session_id"]
    cls_ver_id = test_setup["cls_version_id"]

    # Train a DummyClassifier baseline model
    train_dummy = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_ver_id}/ml/train",
        json={
            "target_column": "converted",
            "task_type": "BINARY_CLASSIFICATION",
            "model_algorithm": "DummyClassifier",
            "feature_columns": ["score_val", "age_val", "group_code"],
            "random_state": 42
        }
    )
    assert train_dummy.status_code == 200
    dummy_exp_id = train_dummy.json()["id"]

    reg_dummy = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_ver_id}/ml/models/register",
        json={"experiment_id": dummy_exp_id, "name": "Dummy Baseline"}
    )
    assert reg_dummy.status_code == 200
    dummy_model_id = reg_dummy.json()["id"]

    # Readiness check
    r_resp = client.get(
        f"/api/v1/sessions/{session_id}/datasets/{cls_ver_id}/models/{dummy_model_id}/explainability/readiness"
    )
    assert r_resp.status_code == 200
    assert r_resp.json()["is_explainable"] is False

    # Global explanation rejection
    g_resp = client.get(
        f"/api/v1/sessions/{session_id}/datasets/{cls_ver_id}/models/{dummy_model_id}/explainability/global"
    )
    assert g_resp.status_code in [400, 422]
    assert "unsupported for baseline" in g_resp.json()["message"].lower()

    # Local explanation rejection
    l_resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{cls_ver_id}/models/{dummy_model_id}/explainability/local",
        json={"features": {"score_val": 1.0, "age_val": 25.0, "group_code": "Alpha"}}
    )
    assert l_resp.status_code in [400, 422]
    assert "unsupported for baseline" in l_resp.json()["message"].lower()

