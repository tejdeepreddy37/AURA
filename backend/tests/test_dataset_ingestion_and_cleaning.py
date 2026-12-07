"""
Test Suite: Dataset Ingestion (CSV + Excel), Profiling & Cleaning Versioning
"""
import io
import pytest
import pandas as pd
from app.core.database import SessionLocal
from app.services.dataset_service import DatasetService
from app.services.profiler_service import ProfilerService
from app.services.cleaning_service import CleaningService


@pytest.fixture
def db_session():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


def test_csv_upload_and_profiling(db_session):
    """Test CSV parsing, semantic type detection, and health score."""
    csv_content = (
        "customer_id,region,age,spending,is_active\n"
        "C001,North,25,120.50,True\n"
        "C002,South,34,450.00,False\n"
        "C003,East,45,,True\n"
        "C004,West,28,89.00,True\n"
        "C001,North,25,120.50,True\n"  # Duplicate row
    ).encode("utf-8")

    ds, version, df = DatasetService.register_dataset(
        db_session, csv_content, "customers.csv"
    )

    assert ds.id is not None
    assert ds.name == "Customers"
    assert ds.file_type == "CSV"
    assert version.version_number == 1
    assert version.derivation_type == "RAW"
    assert len(df) == 5

    # Run profiling
    profile = ProfilerService.profile_dataframe(df)
    assert profile["total_rows"] == 5
    assert profile["total_columns"] == 5
    assert profile["duplicate_rows"] == 1
    assert profile["quality_score_pct"] < 100.0  # Penalized for dups & nulls

    types_by_col = {c["name"]: c["semantic_type"] for c in profile["columns"]}
    assert types_by_col["age"] == "INTEGER"
    assert types_by_col["spending"] == "FLOAT"
    assert types_by_col["is_active"] == "BOOLEAN"
    assert types_by_col["region"] == "CATEGORICAL"


def test_excel_upload_and_parsing(db_session):
    """Test Excel (.xlsx) parsing using openpyxl."""
    df_sample = pd.DataFrame({
        "order_id": ["ORD_1", "ORD_2", "ORD_3"],
        "category": ["Office", "Tech", "Furniture"],
        "revenue": [45.0, 890.5, 340.0]
    })
    excel_buffer = io.BytesIO()
    df_sample.to_excel(excel_buffer, index=False, engine="openpyxl")
    excel_bytes = excel_buffer.getvalue()

    ds, version, df = DatasetService.register_dataset(
        db_session, excel_bytes, "quarterly_orders.xlsx"
    )

    assert ds.file_type == "EXCEL"
    assert version.row_count == 3
    assert version.column_count == 3
    assert "revenue" in df.columns


def test_cleaning_recommendations_and_version_creation(db_session):
    """Test non-destructive cleaning transformations and derived version commit."""
    csv_content = (
        "id,score,status\n"
        "1,10.0,Active\n"
        "2,,Pending\n"
        "1,10.0,Active\n"  # Duplicate
    ).encode("utf-8")

    ds, v1, df = DatasetService.register_dataset(db_session, csv_content, "scores.csv")
    profile = ProfilerService.profile_dataframe(df)

    recs = CleaningService.recommend_cleaning_operations(profile)
    assert len(recs) >= 2  # Deduplicate + impute score

    # Apply operations
    ops = [
        {"operation": "DROP_DUPLICATES"},
        {"operation": "IMPUTE_MEDIAN", "target_column": "score"},
    ]
    df_cleaned, summary = CleaningService.apply_operations(df, ops)
    assert len(df_cleaned) == 2
    assert df_cleaned["score"].isna().sum() == 0

    # Save as derived version 2
    v2 = DatasetService.save_derived_version(
        db_session, ds.id, v1.id, df_cleaned, derivation_type="CLEANED", transformation_summary=summary
    )

    assert v2.version_number == 2
    assert v2.parent_version_id == v1.id
    assert v2.derivation_type == "CLEANED"
    assert ds.current_version_id == v2.id


def test_reconciled_profiler_and_quality_health_score():
    """Verify that profiler provides reconciled top-level and stats outlier counts, explicit quality breakdown, and statistical metrics."""
    # Construct a dataset with known missing values, duplicates, and genuine outliers
    # 20 rows, 1 duplicate row, 2 missing values, 2 extreme outliers in 'tickets'
    data = {
        "id": list(range(1, 21)),
        "contract": ["Monthly"] * 10 + ["Annual"] * 10,
        "tickets": [1, 2, 3, 4, 0, 1, 2, 3, 4, 2, 1, 3, 2, 4, 0, 1, 2, 3, 25, 30], # 25 and 30 are IQR outliers
        "charges": [50.0, 60.0, None, 55.0, 70.0, 65.0, 80.0, None, 50.0, 60.0,
                    55.0, 75.0, 60.0, 65.0, 70.0, 80.0, 85.0, 90.0, 95.0, 100.0],
    }
    df = pd.DataFrame(data)
    # Add an exact duplicate row
    df = pd.concat([df, df.iloc[[0]]], ignore_index=True) # 21 rows total, 1 duplicate

    profile = ProfilerService.profile_dataframe(df)

    # 1. Row & column structure
    assert profile["total_rows"] == 21
    assert profile["total_columns"] == 4
    assert profile["duplicate_rows"] == 1
    assert profile["missing_cells_total"] == 2

    # 2. Reconciled outlier counts
    tickets_col = next(c for c in profile["columns"] if c["name"] == "tickets")
    assert tickets_col["outlier_count"] == 2
    assert tickets_col["stats"]["outliers_count"] == 2
    assert tickets_col["outlier_count"] == tickets_col["stats"]["outliers_count"]

    # Warnings must reflect the exact outlier count
    assert any("Column 'tickets' contains 2 statistical outliers." in w for w in profile["warnings"])

    # 3. Top-level stats fields
    charges_col = next(c for c in profile["columns"] if c["name"] == "charges")
    assert charges_col["missing_count"] == 2
    assert charges_col["missing_pct"] == charges_col["missing_percentage"]
    assert charges_col["mean_value"] is not None
    assert charges_col["median_value"] is not None
    assert charges_col["min_value"] is not None
    assert charges_col["max_value"] is not None

    contract_col = next(c for c in profile["columns"] if c["name"] == "contract")
    assert isinstance(contract_col["top_categories"], list)
    assert len(contract_col["top_categories"]) > 0
    assert "value" in contract_col["top_categories"][0]
    assert "count" in contract_col["top_categories"][0]

    # 4. Explicit Quality Score Breakdown
    breakdown = profile["quality_score_breakdown"]
    assert "completeness_pct" in breakdown
    assert "uniqueness_pct" in breakdown
    assert "validity_pct" in breakdown
    assert "formula" in breakdown
    assert 0.0 <= profile["quality_score_pct"] <= 100.0
    assert profile["quality_score_pct"] < 100.0  # Penalized for missing, dups, and outliers

