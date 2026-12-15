"""
Regression tests for P0 dataset ingestion JSON normalization, XLSX/CSV Timestamp handling,
strict JSON serialization, and transaction rollback integrity.
"""
import io
import json
from datetime import date, datetime, timezone
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.core.database import SessionLocal, Base, engine
from app.core.json_utils import normalize_for_json, strict_json_dumps
from app.main import app
from app.models.dataset import Dataset, DatasetVersion
from app.services.dataset_service import DatasetService


class _UnsupportedCustomObject:
    pass


def test_normalize_for_json_handles_all_scientific_and_missing_types():
    payload = {
        "ts": pd.Timestamp("2025-03-15 14:30:00"),
        "ts_tz": pd.Timestamp("2025-03-15 14:30:00", tz="UTC"),
        "td": pd.Timedelta("2 days 03:00:00"),
        "na": pd.NA,
        "nat": pd.NaT,
        "dt": datetime(2025, 1, 2, 3, 4, 5, tzinfo=timezone.utc),
        "d": date(2025, 1, 2),
        "np_int": np.int64(42),
        "np_float": np.float64(3.14),
        "np_nan": np.float64("nan"),
        "py_inf": float("inf"),
        "py_ninf": float("-inf"),
        "np_bool": np.bool_(True),
        "dec": Decimal("99.95"),
        "dec_nan": Decimal("NaN"),
        "nested": [{"x": np.int32(7), "y": pd.NaT}],
    }
    normalized = normalize_for_json(payload)
    assert normalized["ts"] == "2025-03-15T14:30:00"
    assert normalized["ts_tz"] == "2025-03-15T14:30:00+00:00"
    assert normalized["td"].startswith("P2DT")
    assert normalized["na"] is None
    assert normalized["nat"] is None
    assert normalized["dt"] == "2025-01-02T03:04:05+00:00"
    assert normalized["d"] == "2025-01-02"
    assert normalized["np_int"] == 42 and type(normalized["np_int"]) is int
    assert normalized["np_float"] == 3.14 and type(normalized["np_float"]) is float
    assert normalized["np_nan"] is None
    assert normalized["py_inf"] is None
    assert normalized["py_ninf"] is None
    assert normalized["np_bool"] is True and type(normalized["np_bool"]) is bool
    assert normalized["dec"] == 99.95
    assert normalized["dec_nan"] is None
    assert normalized["nested"] == [{"x": 7, "y": None}]

    # Must produce strict JSON with allow_nan=False
    dumped = strict_json_dumps(payload)
    assert "NaN" not in dumped
    assert "Infinity" not in dumped
    parsed = json.loads(dumped)
    assert parsed["ts"] == "2025-03-15T14:30:00"


def test_normalize_for_json_rejects_unsupported_objects():
    with pytest.raises(TypeError, match="not JSON serializable"):
        normalize_for_json({"bad": _UnsupportedCustomObject()})


def _build_employee_xlsx_bytes() -> bytes:
    df = pd.DataFrame({
        "employee_id": [101, 102, 103],
        "name": ["Alice", "Bob", "Charlie"],
        "hire_date": [
            pd.Timestamp("2022-01-15"),
            pd.Timestamp("2023-06-01"),
            pd.NaT,
        ],
        "salary": [95000.50, np.nan, 110000.0],
        "active": [True, False, True],
    })
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False)
    return buf.getvalue()


def test_xlsx_upload_with_timestamps_persists_cleanly_and_preserves_lineage():
    Base.metadata.create_all(bind=engine)
    xlsx_bytes = _build_employee_xlsx_bytes()
    db = SessionLocal()
    ds_id = None
    try:
        ds, ver, df = DatasetService.register_dataset(
            db, xlsx_bytes, "employee.xlsx", dataset_name="Employee Test"
        )
        ds_id = ds.id
        assert ds.file_type == "EXCEL"
        assert ver.version_number == 1
        assert ver.row_count == 3
        assert ver.data_json[0]["hire_date"].startswith("2022-01-15")
        assert ver.data_json[2]["hire_date"] is None
        assert ver.data_json[1]["salary"] is None
        assert ver.data_json[0]["active"] is True
        assert ver.sha256_hash == DatasetService.compute_sha256(xlsx_bytes)

        # Derived version with Timestamp column also succeeds
        derived = DatasetService.save_derived_version(
            db,
            ds.id,
            ver.id,
            df.dropna(subset=["salary"]),
            derivation_type="CLEANED",
            transformation_summary={"dropped_null_salary": True, "processed_at": pd.Timestamp("2026-01-01")},
        )
        assert derived.version_number == 2
        assert derived.parent_version_id == ver.id
        assert derived.lineage_metadata_json["processed_at"] == "2026-01-01T00:00:00"
    finally:
        if ds_id:
            db.query(DatasetVersion).filter(DatasetVersion.dataset_id == ds_id).delete()
            db.query(Dataset).filter(Dataset.id == ds_id).delete()
            db.commit()
        db.close()


def test_analytics_upload_endpoint_xlsx_and_csv_mixed_types():
    Base.metadata.create_all(bind=engine)
    client = TestClient(app)
    xlsx_bytes = _build_employee_xlsx_bytes()

    resp = client.post(
        "/api/v1/analytics/upload",
        files={"file": ("employee.xlsx", xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    ds_id = body["dataset_id"]
    try:
        assert body["file_type"] == "EXCEL"
        assert len(body["preview"]) == 3
        assert body["preview"][0]["hire_date"].startswith("2022-01-15")
        assert body["preview"][2]["hire_date"] is None
        assert body["preview"][1]["salary"] is None
    finally:
        db = SessionLocal()
        try:
            db.query(DatasetVersion).filter(DatasetVersion.dataset_id == ds_id).delete()
            db.query(Dataset).filter(Dataset.id == ds_id).delete()
            db.commit()
        finally:
            db.close()

    csv_bytes = b"id,joined_at,score,flag\n1,2024-05-01T10:00:00,88.5,true\n2,,NaN,false\n"
    resp_csv = client.post(
        "/api/v1/analytics/upload",
        files={"file": ("mixed.csv", csv_bytes, "text/csv")},
    )
    assert resp_csv.status_code == 200, resp_csv.text
    csv_id = resp_csv.json()["dataset_id"]
    try:
        assert resp_csv.json()["preview"][1]["score"] is None
    finally:
        db = SessionLocal()
        try:
            db.query(DatasetVersion).filter(DatasetVersion.dataset_id == csv_id).delete()
            db.query(Dataset).filter(Dataset.id == csv_id).delete()
            db.commit()
        finally:
            db.close()


def test_register_dataset_rollback_leaves_no_partial_records_on_failure(monkeypatch):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    before_ds = db.query(Dataset).count()
    before_ver = db.query(DatasetVersion).count()

    def _boom(*args, **kwargs):
        raise TypeError("Simulated JSON serialization failure")

    monkeypatch.setattr("app.services.dataset_service.strict_json_dumps", _boom)

    try:
        with pytest.raises(TypeError, match="Simulated JSON serialization failure"):
            DatasetService.register_dataset(db, b"a,b\n1,2\n", "rollback_test.csv")
        assert db.query(Dataset).count() == before_ds
        assert db.query(DatasetVersion).count() == before_ver
    finally:
        db.close()
