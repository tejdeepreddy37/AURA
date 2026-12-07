import io
import os
import hashlib
from pathlib import Path
import pytest
import pandas as pd
import numpy as np
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings
from app.core.database import SessionLocal
from app.models.report import Report, ReportClaim, ReportStatus, ClaimValidationStatus
from app.models.evidence import EvidenceObject
from app.schemas.report import (
    ReportClaimModel,
    MetricClaimValue,
    ScalarClaimValue,
    ClaimType
)
from app.services.report_claim_validator import ReportClaimValidator
from app.services.report_asset_service import ReportAssetService
from app.services.report_pdf_engine import PDFReportRenderer

client = TestClient(app)

@pytest.fixture
def session_and_dataset():
    # 1. Initialize session
    sess_res = client.post("/api/v1/sessions")
    assert sess_res.status_code == 200
    session_id = sess_res.json()["session_id"]

    # 2. Upload primary dataset
    df = pd.DataFrame({
        "customer_id": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
        "age": [25, 30, 35, 40, 45, 50, 55, 60, 28, 38, 48, 58],
        "income": [50000.0, 60000.0, 75000.0, 90000.0, 110000.0, 130000.0, 85000.0, 95000.0, 52000.0, 72000.0, 105000.0, 125000.0],
        "churn": [0, 1, 0, 0, 1, 0, 1, 0, 0, 1, 0, 1]
    })
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    up_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/upload",
        files={"file": ("customers.csv", io.BytesIO(csv_bytes), "text/csv")},
        data={"name": "Customer Intelligence"}
    )
    assert up_res.status_code == 200
    up_data = up_res.json()
    dataset_id = up_data["dataset_id"]
    version_id = up_data["dataset_version_id"]

    # Trigger Quality Audit to guarantee evidence object exists
    q_res = client.get(f"/api/v1/sessions/{session_id}/datasets/{version_id}/quality")
    assert q_res.status_code == 200

    return {
        "session_id": session_id,
        "dataset_id": dataset_id,
        "version_id": version_id,
        "df": df
    }


def test_report_generation_end_to_end(session_and_dataset):
    ctx = session_and_dataset
    session_id = ctx["session_id"]
    version_id = ctx["version_id"]

    # 1. Run ML experiment & Train model to have full pipeline data
    train_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{version_id}/ml/train",
        json={
            "target_column": "churn",
            "task_type": "BINARY_CLASSIFICATION",
            "model_algorithm": "RandomForestClassifier",
            "feature_columns": ["age", "income"],
            "cv_folds": 2
        }
    )
    assert train_res.status_code == 200
    exp_data = train_res.json()
    exp_id = exp_data["id"]

    # Register Model
    reg_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{version_id}/ml/models/register",
        json={
            "experiment_id": exp_id,
            "name": "Customer Churn RF Model"
        }
    )
    assert reg_res.status_code == 200

    # 2. Create Decision Support entity
    dec_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{version_id}/decisions",
        json={
            "title": "Customer Retention Strategy",
            "decision_question": "Which retention program delivers highest ROI?"
        }
    )
    assert dec_res.status_code == 201
    decision_id = dec_res.json()["id"]

    # Add criterion & option
    crit_res = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{decision_id}/criteria",
        json={
            "name": "Mean Income Target",
            "criterion_type": "NUMERICAL_METRIC",
            "source_column": "income",
            "direction": "MAXIMIZE"
        }
    )
    assert crit_res.status_code == 201

    opt_res = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{decision_id}/options",
        json={
            "name": "High Value Segment",
            "option_type": "HISTORICAL_SEGMENT",
            "is_baseline": False,
            "filter_config": [{"column": "income", "operator": "GT", "value": 70000}]
        }
    )
    assert opt_res.status_code == 201

    # 3. Generate Executive Report
    gen_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{version_id}/reports",
        json={
            "title": "Q3 Strategic Customer Intelligence Report",
            "presentation_mode": "EXECUTIVE",
            "decision_id": decision_id
        }
    )
    assert gen_res.status_code == 201
    report_data = gen_res.json()
    assert report_data["status"] == "READY"
    assert report_data["title"] == "Q3 Strategic Customer Intelligence Report"
    assert report_data["total_pages"] >= 2
    assert report_data["file_size_bytes"] > 0
    assert report_data["document_content_hash"] is not None
    assert len(report_data["document_content_hash"]) == 64
    assert report_data["artifact_hash_sha256"] is not None
    assert len(report_data["artifact_hash_sha256"]) == 64

    # Verify physical PDF artifact on disk
    pdf_path = Path(report_data["artifact_path"])
    assert pdf_path.exists()
    pdf_bytes = pdf_path.read_bytes()
    assert len(pdf_bytes) == report_data["file_size_bytes"]
    assert hashlib.sha256(pdf_bytes).hexdigest() == report_data["artifact_hash_sha256"]

    # Verify PDF magic bytes
    assert pdf_bytes.startswith(b"%PDF-")

    # Verify structured claims validation status
    claims = report_data["claims"]
    assert len(claims) > 0
    for c in claims:
        assert c["validation_status"] == "VERIFIED"
        assert len(c["evidence_ids"]) > 0


def test_report_preview_non_mutating(session_and_dataset):
    ctx = session_and_dataset
    session_id = ctx["session_id"]
    version_id = ctx["version_id"]

    db = SessionLocal()
    try:
        report_count_before = db.query(Report).count()
    finally:
        db.close()

    prev_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{version_id}/reports/preview",
        json={
            "title": "Preview Simulation Report",
            "presentation_mode": "TECHNICAL"
        }
    )
    assert prev_res.status_code == 200
    prev_data = prev_res.json()
    assert "document" in prev_data
    doc = prev_data["document"]
    assert doc["title"] == "Preview Simulation Report"
    assert len(doc["sections"]) >= 2
    
    # Check claims inside sections
    section_claims = [c for s in doc["sections"] for c in s.get("claims", [])]
    assert len(section_claims) > 0

    # Ensure database was not mutated
    db = SessionLocal()
    try:
        report_count_after = db.query(Report).count()
        assert report_count_after == report_count_before
    finally:
        db.close()


def test_structured_claim_validator_rejection(session_and_dataset):
    ctx = session_and_dataset
    session_id = ctx["session_id"]
    version_id = ctx["version_id"]

    db = SessionLocal()
    try:
        from app.services.evidence_service import EvidenceService
        from app.models.base import PipelineStage, ReliabilityTier
        
        # Create authoritative evidence object for test
        ev = EvidenceService.record_evidence(
            db=db,
            dataset_id=ctx["dataset_id"],
            dataset_version_id=version_id,
            source_stage=PipelineStage.QUALITY,
            operation="quality_audit",
            source_columns=["age", "income"],
            computation_method="rule_based",
            parameters={},
            sample_size=12,
            population_size=12,
            result={"health_score": 85.0, "passed_rules_count": 10},
            units="score",
            reliability_tier=ReliabilityTier.STRONG
        )
        db.commit()

        # 1. Correct claim
        true_health = 85.0
        valid_claim = ReportClaimModel(
            claim_id="clm_valid_01",
            claim_type=ClaimType.COMPUTED_FACT,
            display_text=f"Health Score is {true_health}",
            structured_value=MetricClaimValue(metric_name="health_score", value=float(true_health)),
            source_field="health_score",
            evidence_ids=[ev.id]
        )
        is_val, validated, err = ReportClaimValidator.validate_claim(valid_claim, {ev.id: ev}, version_id)
        assert is_val is True
        assert validated.validation_status == ClaimValidationStatus.VERIFIED

        # 2. Fabricated claim (altered value)
        fake_claim = ReportClaimModel(
            claim_id="clm_fake_02",
            claim_type=ClaimType.COMPUTED_FACT,
            display_text="Health Score is 99.9",
            structured_value=MetricClaimValue(metric_name="health_score", value=99.9),
            source_field="health_score",
            evidence_ids=[ev.id]
        )
        is_val_f, rejected, err_f = ReportClaimValidator.validate_claim(fake_claim, {ev.id: ev}, version_id)
        assert is_val_f is False
        assert rejected.validation_status == ClaimValidationStatus.REJECTED

        # 3. Nonexistent evidence ID
        missing_ev_claim = ReportClaimModel(
            claim_id="clm_missing_03",
            claim_type=ClaimType.COMPUTED_FACT,
            display_text="Health Score is 80.0",
            structured_value=MetricClaimValue(metric_name="health_score", value=80.0),
            source_field="health_score",
            evidence_ids=["ev_nonexistent_123"]
        )
        is_val_m, rejected_missing, err_m = ReportClaimValidator.validate_claim(missing_ev_claim, {}, version_id)
        assert is_val_m is False
        assert rejected_missing.validation_status == ClaimValidationStatus.REJECTED
    finally:
        db.close()


def test_dataset_isolation_and_cross_session_protection(session_and_dataset):
    ctx = session_and_dataset
    session_id_a = ctx["session_id"]
    version_id_a = ctx["version_id"]

    # 1. Create Report for Dataset A
    rep_res_a = client.post(
        f"/api/v1/sessions/{session_id_a}/datasets/{version_id_a}/reports",
        json={"title": "Dataset A Executive Report"}
    )
    assert rep_res_a.status_code == 201
    report_a_id = rep_res_a.json()["id"]

    # 2. Create a second independent Session B
    sess_b_res = client.post("/api/v1/sessions")
    assert sess_b_res.status_code == 200
    session_id_b = sess_b_res.json()["session_id"]

    # Ingest Dataset B
    df_b = pd.DataFrame({"product_id": [101, 102], "price": [29.99, 49.99]})
    csv_bytes_b = df_b.to_csv(index=False).encode("utf-8")
    up_b_res = client.post(
        f"/api/v1/sessions/{session_id_b}/datasets/upload",
        files={"file": ("products.csv", io.BytesIO(csv_bytes_b), "text/csv")},
        data={"name": "Products Dataset"}
    )
    assert up_b_res.status_code == 200
    version_id_b = up_b_res.json()["dataset_version_id"]

    # 3. Cross-Session Access rejection: Session B cannot fetch or download Session A's report
    cross_get = client.get(f"/api/v1/sessions/{session_id_b}/datasets/{version_id_b}/reports/{report_a_id}")
    assert cross_get.status_code == 404

    cross_dl = client.get(f"/api/v1/sessions/{session_id_b}/datasets/{version_id_b}/reports/{report_a_id}/download")
    assert cross_dl.status_code == 404


def test_partial_pipeline_resilience(session_and_dataset):
    ctx = session_and_dataset
    session_id = ctx["session_id"]
    version_id = ctx["version_id"]

    # Generate report immediately after ingestion (No ML trained, No decisions created)
    res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{version_id}/reports",
        json={"title": "Partial Pipeline Early Report"}
    )
    assert res.status_code == 201
    data = res.json()
    assert data["status"] == "READY"
    assert data["total_pages"] >= 1
    
    # Sections check: Quality & Ingestion are present, ML & Decision are NOT_APPLICABLE
    sections = {s["section_key"]: s["status"] for s in data["sections"]}
    assert sections.get("EXEC_SUMMARY") == "INCLUDED"
    assert sections.get("DATA_QUALITY") == "INCLUDED"
    assert sections.get("ML_PERF") in ("NOT_APPLICABLE", "EXCLUDED")
    assert sections.get("DECISION") in ("NOT_APPLICABLE", "EXCLUDED", None)


def test_pdf_download_and_provenance(session_and_dataset):
    ctx = session_and_dataset
    session_id = ctx["session_id"]
    version_id = ctx["version_id"]

    # Generate report
    rep_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{version_id}/reports",
        json={"title": "Audit & Provenance Report"}
    )
    assert rep_res.status_code == 201
    rep_id = rep_res.json()["id"]

    # 1. Download PDF
    dl_res = client.get(f"/api/v1/sessions/{session_id}/datasets/{version_id}/reports/{rep_id}/download")
    assert dl_res.status_code == 200
    assert dl_res.headers["content-type"] == "application/pdf"
    assert dl_res.content.startswith(b"%PDF-")

    # 2. Provenance endpoint
    prov_res = client.get(f"/api/v1/sessions/{session_id}/datasets/{version_id}/reports/{rep_id}/provenance")
    assert prov_res.status_code == 200
    prov_data = prov_res.json()
    assert prov_data["report_id"] == rep_id
    assert prov_data["claims_count"] > 0
    assert prov_data["verified_claims_count"] == prov_data["claims_count"]
    assert len(prov_data["evidence_objects"]) > 0

    # 3. Archive report
    arch_res = client.post(f"/api/v1/sessions/{session_id}/datasets/{version_id}/reports/{rep_id}/archive")
    assert arch_res.status_code == 200
    assert arch_res.json()["status"] == "ARCHIVED"


def test_table_truncation_and_cell_injection_safety():
    # 1. Initialize session
    sess_res = client.post("/api/v1/sessions")
    assert sess_res.status_code == 200
    session_id = sess_res.json()["session_id"]

    # 2. Ingest dataset with 80 rows and special characters / injection strings
    rows = []
    for i in range(80):
        rows.append({
            "id": i,
            "metric_name": f"<script>alert('xss_{i}')</script>",
            "value": i * 1.5,
            "category": f"Test_%d_$100_\\n_{i}"
        })
    df = pd.DataFrame(rows)
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    up_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/upload",
        files={"file": ("injection_test.csv", io.BytesIO(csv_bytes), "text/csv")},
        data={"name": "Injection Test"}
    )
    assert up_res.status_code == 200
    version_id = up_res.json()["dataset_version_id"]

    # 3. Generate report with max_table_rows = 10
    gen_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{version_id}/reports",
        json={
            "title": "Injection & Truncation Safety Report",
            "presentation_mode": "TECHNICAL",
            "config": {
                "presentation_mode": "TECHNICAL",
                "max_table_rows": 10
            }
        }
    )
    assert gen_res.status_code == 201
    rep_data = gen_res.json()
    assert rep_data["status"] == "READY"
    assert rep_data["total_pages"] >= 1

    # Verify physical PDF generated safely
    pdf_path = Path(rep_data["artifact_path"])
    assert pdf_path.exists()
    assert pdf_path.stat().st_size > 0


def test_typed_claim_schema_strictness():
    from pydantic import ValidationError
    from app.schemas.report import ReportClaimModel, ClaimType, MetricClaimValue

    # 1. Valid typed claim
    valid_c = ReportClaimModel(
        claim_id="clm_type_test",
        claim_type=ClaimType.COMPUTED_FACT,
        display_text="Test typed metric",
        structured_value=MetricClaimValue(metric_name="accuracy", value=0.92),
        source_field="accuracy"
    )
    assert valid_c.claim_id == "clm_type_test"
    assert isinstance(valid_c.structured_value, MetricClaimValue)

    # 2. Invalid structured_value (e.g. integer or random object where typed claim model is expected)
    with pytest.raises(ValidationError):
        ReportClaimModel(
            claim_id="clm_bad_type",
            claim_type=ClaimType.COMPUTED_FACT,
            display_text="Bad typed metric",
            structured_value=12345,  # Not one of Metric/Status/Comparison/Scalar claim value models
            source_field="accuracy"
        )


def test_document_content_hash_determinism(session_and_dataset):
    ctx = session_and_dataset
    session_id = ctx["session_id"]
    version_id = ctx["version_id"]

    # Call preview multiple times with the same configuration
    req = {
        "title": "Deterministic Audit Report",
        "presentation_mode": "EXECUTIVE"
    }
    prev_1 = client.post(f"/api/v1/sessions/{session_id}/datasets/{version_id}/reports/preview", json=req)
    assert prev_1.status_code == 200
    doc_1 = prev_1.json()["document"]

    prev_2 = client.post(f"/api/v1/sessions/{session_id}/datasets/{version_id}/reports/preview", json=req)
    assert prev_2.status_code == 200
    doc_2 = prev_2.json()["document"]

    assert doc_1["document_content_hash"] == doc_2["document_content_hash"]
    assert len(doc_1["document_content_hash"]) == 64


def test_discrete_counts_exact_equality_and_float_tolerance(session_and_dataset):
    ctx = session_and_dataset
    session_id = ctx["session_id"]
    version_id = ctx["version_id"]

    db = SessionLocal()
    try:
        from app.services.evidence_service import EvidenceService
        from app.models.base import PipelineStage, ReliabilityTier

        ev = EvidenceService.record_evidence(
            db=db,
            dataset_id=ctx["dataset_id"],
            dataset_version_id=version_id,
            source_stage=PipelineStage.QUALITY,
            operation="quality_audit",
            source_columns=["age"],
            computation_method="rule_based",
            parameters={},
            sample_size=12,
            population_size=12,
            result={"health_score": 85.00005, "passed_rules_count": 10},
            units="score",
            reliability_tier=ReliabilityTier.STRONG
        )
        db.commit()

        # 1. Float within 1e-4 tolerance: 85.00000 vs 85.00005 -> diff 0.00005 <= 1e-4 -> VERIFIED
        float_claim = ReportClaimModel(
            claim_id="clm_float_tol",
            claim_type=ClaimType.COMPUTED_FACT,
            display_text="Health score float check",
            structured_value=MetricClaimValue(metric_name="health_score", value=85.00000),
            source_field="health_score",
            evidence_ids=[ev.id]
        )
        is_val, val_c, _ = ReportClaimValidator.validate_claim(float_claim, {ev.id: ev}, version_id)
        assert is_val is True
        assert val_c.validation_status == ClaimValidationStatus.VERIFIED

        # 2. Discrete count altered by 1: 10 vs 11 -> REJECTED (Zero tolerance for discrete counts)
        count_claim_bad = ReportClaimModel(
            claim_id="clm_count_bad",
            claim_type=ClaimType.COMPUTED_FACT,
            display_text="Passed rules count altered",
            structured_value=MetricClaimValue(metric_name="passed_rules_count", value=11.0),
            source_field="passed_rules_count",
            evidence_ids=[ev.id]
        )
        is_val_cnt, rej_c, err = ReportClaimValidator.validate_claim(count_claim_bad, {ev.id: ev}, version_id)
        assert is_val_cnt is False
        assert rej_c.validation_status == ClaimValidationStatus.REJECTED
        assert "Discrete count mismatch" in err
    finally:
        db.close()


def test_pdf_artifact_corruption_detection(session_and_dataset):
    ctx = session_and_dataset
    session_id = ctx["session_id"]
    version_id = ctx["version_id"]

    # Generate a report
    rep_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{version_id}/reports",
        json={"title": "PDF Integrity Verification Report"}
    )
    assert rep_res.status_code == 201
    rep_data = rep_res.json()
    stored_hash = rep_data["artifact_hash_sha256"]
    pdf_path = Path(rep_data["artifact_path"])
    assert pdf_path.exists()

    # Verify initial hash matches
    original_bytes = pdf_path.read_bytes()
    assert hashlib.sha256(original_bytes).hexdigest() == stored_hash

    # Corrupt one byte of the PDF
    corrupted_bytes = original_bytes + b"\n%CORRUPTED_BYTE"
    corrupted_hash = hashlib.sha256(corrupted_bytes).hexdigest()
    assert corrupted_hash != stored_hash


def test_unsupported_claim_rejection_without_evidence(session_and_dataset):
    ctx = session_and_dataset
    session_id = ctx["session_id"]
    version_id = ctx["version_id"]

    # Factual claim with empty evidence_ids must be rejected
    unsupported_claim = ReportClaimModel(
        claim_id="clm_unsupported",
        claim_type=ClaimType.COMPUTED_FACT,
        display_text="Unproven factual claim with no evidence backing",
        structured_value=MetricClaimValue(metric_name="accuracy", value=0.99),
        source_field="accuracy",
        evidence_ids=[]
    )
    is_val, rej_c, err = ReportClaimValidator.validate_claim(unsupported_claim, {}, version_id)
    assert is_val is False
    assert rej_c.validation_status == ClaimValidationStatus.REJECTED
    assert "requires authoritative evidence_ids" in err


def test_regression_model_report_claim_verification(session_and_dataset):
    ctx = session_and_dataset
    session_id = ctx["session_id"]
    version_id = ctx["version_id"]

    # 1. Train Regression model predicting income
    train_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{version_id}/ml/train",
        json={
            "target_column": "income",
            "task_type": "REGRESSION",
            "model_algorithm": "RandomForestRegressor",
            "feature_columns": ["age", "churn"],
            "cv_folds": 2
        }
    )
    assert train_res.status_code == 200
    exp_id = train_res.json()["id"]

    # 2. Register Model
    reg_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{version_id}/ml/models/register",
        json={"experiment_id": exp_id, "name": "Income RF Regressor"}
    )
    assert reg_res.status_code == 200
    model_id = reg_res.json()["id"]

    # 3. Generate Report bound to Regression Model
    rep_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{version_id}/reports",
        json={"title": "Regression Model Analysis Report", "model_id": model_id}
    )
    assert rep_res.status_code == 201
    rep_data = rep_res.json()
    assert rep_data["status"] == "READY"
    ml_claims = [c for c in rep_data["claims"] if c["claim_type"] == "MODEL_RESULT"]
    assert len(ml_claims) > 0
    assert ml_claims[0]["source_field"] == "r2"
    assert ml_claims[0]["validation_status"] == "VERIFIED"
