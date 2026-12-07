"""
AURA M13 — Final Data Persistence & Deployment Safety Gate Tests
Verifies:
1. Legacy partial dataset completeness detection & analytical caveats (no row fabrication).
2. Normal complete dataset preservation.
3. Investigation PostgreSQL/SQLite persistence across simulated restarts & empty ephemeral filesystem.
4. Zero-cost ($0/mo) Render & Vercel deployment configuration safety.
"""
import os
import tempfile
import uuid
import numpy as np
import pandas as pd
import pytest

from app.core.database import SessionLocal, Base, engine
from app.models.dataset import Dataset, DatasetVersion
from app.models.investigation import AnalyticalInvestigationRecord
from app.schemas.investigation import InvestigationRequest, InvestigationStatus
from app.services.dataset_service import DatasetService
from app.services.investigation_service import InvestigationService


@pytest.fixture
def partial_dataset_in_db():
    """Creates a synthetic partial dataset (expected 354 rows, available 100 rows, no Parquet)."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    ds_id = f"ds_partial_{uuid.uuid4().hex[:8]}"
    ver_id = f"dsv_partial_{uuid.uuid4().hex[:8]}"
    try:
        np.random.seed(42)
        n_avail = 100
        df_avail = pd.DataFrame({
            "customer_id": [f"c_{i}" for i in range(n_avail)],
            "tenure_months": np.random.randint(1, 60, n_avail),
            "monthly_spend": np.random.normal(120, 30, n_avail).round(2),
            "churned": np.random.choice([0, 1], size=n_avail, p=[0.7, 0.3]),
        })
        ds = Dataset(
            id=ds_id,
            name="Partial Ecommerce Sales",
            filename="ecommerce_customer_sales.csv",
            file_type="CSV",
            file_size_bytes=12345,
            current_version_id=ver_id,
        )
        ver = DatasetVersion(
            id=ver_id,
            dataset_id=ds_id,
            version_number=1,
            derivation_type="RAW",
            row_count=354,  # Original metadata row count
            column_count=4,
            columns_json=[{"name": c, "dtype": str(df_avail[c].dtype)} for c in df_avail.columns],
            data_json=df_avail.to_dict(orient="records"),  # Only 100 rows available
            lineage_metadata_json={"source": "upload", "filename": "ecommerce_customer_sales.csv"},
        )
        db.add(ds)
        db.add(ver)
        db.commit()
        yield ds_id, ver_id, db
    finally:
        # Clean up test records
        db.query(AnalyticalInvestigationRecord).filter(AnalyticalInvestigationRecord.dataset_id == ds_id).delete()
        db.query(DatasetVersion).filter(DatasetVersion.id == ver_id).delete()
        db.query(Dataset).filter(Dataset.id == ds_id).delete()
        db.commit()
        db.close()


def test_a_partial_dataset_completeness_indicator(partial_dataset_in_db):
    ds_id, ver_id, db = partial_dataset_in_db
    ver = db.query(DatasetVersion).filter(DatasetVersion.id == ver_id).first()
    df = DatasetService.get_dataframe(ds_id, version_id=ver_id, db=db)

    # Never fabricate missing rows
    assert len(df) == 100

    comp = DatasetService.get_version_completeness(ver, df=df)
    assert comp["expected_row_count"] == 354
    assert comp["available_row_count"] == 100
    assert comp["missing_row_count"] == 254
    assert comp["is_partial_dataset"] is True
    assert comp["completeness_status"] == "PARTIAL"
    assert comp["completeness_ratio"] == round(100 / 354, 4)
    assert "100 of 354" in comp["completeness_warning"]


def test_b_complete_dataset_preserved():
    df = pd.DataFrame({"a": [1, 2, 3, 4], "b": [10, 20, 30, 40]})
    ver = DatasetVersion(
        id="dsv_comp_test",
        dataset_id="ds_comp_test",
        version_number=1,
        row_count=4,
        column_count=2,
        columns_json=[],
        data_json=df.to_dict(orient="records"),
        lineage_metadata_json={},
    )
    comp = DatasetService.get_version_completeness(ver, df=df)
    assert comp["is_partial_dataset"] is False
    assert comp["completeness_status"] == "COMPLETE"
    assert comp["missing_row_count"] == 0
    assert comp["completeness_warning"] is None


def test_c_investigation_discloses_partial_dataset(partial_dataset_in_db):
    ds_id, ver_id, db = partial_dataset_in_db
    req = InvestigationRequest(
        dataset_id=ds_id,
        dataset_version_id=ver_id,
        objective="Analyze relationship between tenure_months and monthly_spend",
    )
    resp = InvestigationService.execute_investigation(req, db=db, user_id="usr_test_m13")

    assert resp.status == InvestigationStatus.COMPLETED
    assert "PARTIAL: 100 of 354" in resp.decision_brief.dataset_population
    assert any("100 of 354" in r for r in resp.decision_brief.risks_and_limitations)
    assert any("Full-dataset coverage cannot be claimed" in c for c in resp.decision_brief.what_cannot_be_concluded)
    assert resp.statistical_summary["dataset_completeness"]["is_partial_dataset"] is True
    assert all(
        any("Partial dataset" in lim for lim in ev.limitations)
        for ev in resp.evidence_items
    )


def test_d_investigation_survives_restart_with_empty_temp_filesystem(partial_dataset_in_db):
    ds_id, ver_id, db = partial_dataset_in_db
    req = InvestigationRequest(
        dataset_id=ds_id,
        dataset_version_id=ver_id,
        objective="Evaluate monthly_spend drivers across tenure_months",
    )
    resp = InvestigationService.execute_investigation(req, db=db, user_id="usr_owner_m13")
    inv_id = resp.investigation_id

    # Verify DB record exists
    db_rec = db.query(AnalyticalInvestigationRecord).filter(AnalyticalInvestigationRecord.id == inv_id).first()
    assert db_rec is not None
    assert db_rec.user_id == "usr_owner_m13"
    assert db_rec.dataset_id == ds_id

    # Simulate container restart + ephemeral /tmp wipe:
    # 1. Clear in-memory cache
    # 2. Point PERSISTENCE_DIR to a brand new empty temp directory
    orig_dir = InvestigationService.PERSISTENCE_DIR
    with tempfile.TemporaryDirectory() as empty_tmp_dir:
        try:
            InvestigationService._ACTIVE_INVESTIGATIONS.clear()
            InvestigationService.PERSISTENCE_DIR = empty_tmp_dir

            restored = InvestigationService.get_investigation(inv_id)
            assert restored is not None
            assert restored.investigation_id == inv_id
            assert restored.user_id == "usr_owner_m13"
            assert restored.status == InvestigationStatus.COMPLETED
            assert len(restored.steps) == len(resp.steps)
            assert len(restored.evidence_items) == len(resp.evidence_items)
            assert restored.decision_brief is not None

            all_invs = InvestigationService.list_investigations()
            assert any(i.investigation_id == inv_id for i in all_invs)
        finally:
            InvestigationService.PERSISTENCE_DIR = orig_dir


def test_e_zero_cost_deployment_configs():
    root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    render_path = os.path.join(root_dir, "render.yaml")
    vercel_path = os.path.join(root_dir, "frontend", "vercel.json")

    with open(render_path, "r", encoding="utf-8") as f:
        render_cfg = f.read()
    assert "plan: free" in render_cfg
    assert "plan: starter" not in render_cfg
    assert "disk:" not in render_cfg
    assert 'ALLOW_ANONYMOUS_ACCESS\n        value: "false"' in render_cfg or 'value: "false"' in render_cfg
    assert "--workers 1" in render_cfg

    with open(vercel_path, "r", encoding="utf-8") as f:
        vercel_cfg = f.read()
    assert '"destination": "/index.html"' in vercel_cfg
    assert '"outputDirectory": "dist"' in vercel_cfg
