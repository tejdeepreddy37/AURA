import pandas as pd
import numpy as np
from datetime import datetime, UTC
from app.models.dataset import DatasetVersion
from app.services.quality_service import QualityService

def test_12_rule_quality_engine_clean_data():
    df = pd.DataFrame({
        "ID": range(1, 101),
        "Age": np.random.randint(20, 60, 100),
        "Salary": np.random.uniform(40000, 120000, 100),
        "Department": np.random.choice(["HR", "Sales", "Dev"], 100)
    })

    version = DatasetVersion(
        id="ver_clean_01",
        dataset_id="ds_clean_01",
        version_number=1,
        original_filename="clean_data.csv",
        storage_path="/tmp/clean.parquet",
        file_hash_sha256="clean_hash",
        row_count=100,
        col_count=4,
        file_size_bytes=2048,
        created_at=datetime.now(UTC)
    )

    audit = QualityService.audit_dataset(df, version)
    assert len(audit.rule_results) == 12
    assert audit.health_score >= 85.0
    assert audit.health_rating in {"EXCELLENT", "GOOD"}
    assert audit.summary_metrics["duplicate_rows"] == 0

def test_quality_engine_degraded_dataset():
    # Construct dataset with severe missingness, duplicate rows, constant columns, and whitespace issues
    df = pd.DataFrame({
        "ID": [1, 2, 3, 3, 3, 6, 7, 8, 9, 10] * 5,
        "Age": [25, np.nan, np.nan, 28, 28, np.nan, np.nan, 40, np.nan, np.nan] * 5,
        "ConstantCol": ["Same"] * 50,
        "MessyString": [" apple ", "banana  ", " apple ", "orange", "grape", "orange", "apple", "grape", "pear", "banana"] * 5
    })

    version = DatasetVersion(
        id="ver_degraded_01",
        dataset_id="ds_degraded_01",
        version_number=1,
        original_filename="degraded.csv",
        storage_path="/tmp/degraded.parquet",
        file_hash_sha256="degraded_hash",
        row_count=len(df),
        col_count=len(df.columns),
        file_size_bytes=1024,
        created_at=datetime.now(UTC)
    )

    audit = QualityService.audit_dataset(df, version)
    assert audit.health_score < 80.0
    assert len(audit.issues) > 0

    r_missing = next(r for r in audit.rule_results if r.rule_id == 1)
    assert r_missing.score_deduction > 0

    r_dup = next(r for r in audit.rule_results if r.rule_id == 2)
    assert r_dup.score_deduction > 0

    r_const = next(r for r in audit.rule_results if r.rule_id == 3)
    assert r_const.score_deduction > 0
