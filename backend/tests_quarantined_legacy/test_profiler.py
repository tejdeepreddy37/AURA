import pandas as pd
from datetime import datetime, UTC
from app.models.dataset import DatasetVersion
from app.services.profiler_service import ProfilerService

def test_dynamic_schema_profiling():
    df = pd.DataFrame({
        "EmpID": [f"EMP_{i:04d}" for i in range(1, 51)],
        "Age": [25, 30, 45, 22, 50] * 10,
        "Department": ["Sales", "Engineering", "HR", "Sales", "Marketing"] * 10,
        "IsActive": [True, True, False, True, True] * 10,
        "JoinDate": ["2021-01-15", "2020-03-20", "2019-07-11", "2022-11-05", "2018-05-30"] * 10,
        "PerformanceScore": [3.5, 4.2, 2.8, 4.9, 3.1] * 10
    })

    version = DatasetVersion(
        id="ver_test_01",
        dataset_id="ds_test_01",
        version_number=1,
        original_filename="employees.csv",
        storage_path="/tmp/fake.parquet",
        file_hash_sha256="fakehash",
        row_count=len(df),
        col_count=len(df.columns),
        file_size_bytes=1024,
        created_at=datetime.now(UTC)
    )

    profile = ProfilerService.profile_dataframe(df, version, "Employee Dataset")

    assert profile.row_count == 50
    assert profile.col_count == 6
    assert profile.type_counts["IDENTIFIER"] >= 1
    assert profile.type_counts["NUMERICAL"] >= 2
    assert profile.type_counts["CATEGORICAL"] >= 1
    assert profile.type_counts["DATETIME"] >= 1
    assert profile.type_counts["BOOLEAN"] >= 1

    emp_col = next(c for c in profile.columns if c.name == "EmpID")
    assert emp_col.is_identifier is True
    assert emp_col.detected_type == "IDENTIFIER"

    age_col = next(c for c in profile.columns if c.name == "Age")
    assert age_col.detected_type == "NUMERICAL"
    assert age_col.summary_stats["min"] == 22.0
    assert age_col.summary_stats["max"] == 50.0
