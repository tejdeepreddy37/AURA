import pytest
import io
import pandas as pd
import numpy as np
from fastapi.testclient import TestClient

from app.main import app
from app.services.analytics_service import (
    AnalyticsService,
    MAX_CORRELATION_COLUMNS,
    MAX_HISTOGRAM_BINS,
    MAX_AGGREGATION_TOP_N,
    MAX_CROSSTAB_TOP_N
)
from app.core.errors import ValidationException, NotFoundException
from app.core.database import SessionLocal
from app.models.evidence import EvidenceObject
from app.models.base import PipelineStage

client = TestClient(app)

# ----------------------------------------------------------------------
# 1. CROSSTAB PERCENTAGE CORRECTNESS & MATHEMATICAL PROOFS
# ----------------------------------------------------------------------
def test_crosstab_row_col_grand_percentage_mathematical_correctness():
    df = pd.DataFrame({
        "dept": ["Sales", "Sales", "Sales", "Eng", "Eng", "HR"],
        "location": ["US", "US", "EU", "EU", "APAC", "US"]
    })

    ct = AnalyticsService.get_crosstab(df, "dept", "location")

    assert ct.grand_total == 6
    assert len(ct.row_categories) == 3  # Sales, Eng, HR
    assert len(ct.col_categories) == 3  # US, EU, APAC

    # 1. Row percentages must sum to ~100% for each non-empty row
    for r_idx, r_cat in enumerate(ct.row_categories):
        r_sum = sum(ct.row_percentages[r_idx])
        assert np.isclose(r_sum, 100.0, atol=0.1), f"Row {r_cat} sum {r_sum}% does not equal 100%"

    # 2. Column percentages must sum to ~100% for each non-empty column
    for c_idx, c_cat in enumerate(ct.col_categories):
        c_sum = sum(ct.column_percentages[r_idx][c_idx] for r_idx in range(len(ct.row_categories)))
        assert np.isclose(c_sum, 100.0, atol=0.1), f"Col {c_cat} sum {c_sum}% does not equal 100%"

    # 3. Grand total percentages must sum to ~100% across the whole matrix
    grand_sum = sum(sum(row) for row in ct.grand_total_percentages)
    assert np.isclose(grand_sum, 100.0, atol=0.1), f"Grand total sum {grand_sum}% does not equal 100%"

    # Specific known cell verification:
    # Sales: US=2, EU=1, APAC=0. Row total = 3.
    sales_idx = ct.row_categories.index("Sales")
    us_idx = ct.col_categories.index("US")
    eu_idx = ct.col_categories.index("EU")
    apac_idx = ct.col_categories.index("APAC")

    assert ct.matrix_counts[sales_idx][us_idx] == 2
    assert ct.matrix_counts[sales_idx][eu_idx] == 1
    assert ct.matrix_counts[sales_idx][apac_idx] == 0

    assert ct.row_percentages[sales_idx][us_idx] == round(2 / 3 * 100, 2)  # 66.67%
    assert ct.row_percentages[sales_idx][eu_idx] == round(1 / 3 * 100, 2)  # 33.33%
    assert ct.row_percentages[sales_idx][apac_idx] == 0.0

    # US col: Sales=2, Eng=0, HR=1. Col total = 3.
    assert ct.column_percentages[sales_idx][us_idx] == round(2 / 3 * 100, 2)  # 66.67%

def test_crosstab_zero_denominator_and_invalid_top_n():
    df = pd.DataFrame({
        "cat1": ["A", "B", "C"],
        "cat2": ["X", "Y", "Z"]
    })

    # Invalid top_n bounds
    with pytest.raises(ValidationException):
        AnalyticsService.get_crosstab(df, "cat1", "cat2", top_n=0)

    with pytest.raises(ValidationException):
        AnalyticsService.get_crosstab(df, "cat1", "cat2", top_n=-5)

    with pytest.raises(ValidationException):
        AnalyticsService.get_crosstab(df, "cat1", "cat2", top_n=MAX_CROSSTAB_TOP_N + 1)

# ----------------------------------------------------------------------
# 2. CORRELATION SCALE GUARD & ROBUSTNESS
# ----------------------------------------------------------------------
def test_correlation_scale_guard_exceeding_max_columns():
    # Generate a DataFrame with 105 numeric columns (> MAX_CORRELATION_COLUMNS = 100)
    data = {f"num_feat_{i}": np.random.randn(20) for i in range(MAX_CORRELATION_COLUMNS + 5)}
    df_huge = pd.DataFrame(data)

    # Calling get_correlation without column subset must raise ValidationException
    with pytest.raises(ValidationException) as exc_info:
        AnalyticsService.get_correlation(df_huge)
    assert f"exceeds maximum limit of {MAX_CORRELATION_COLUMNS}" in str(exc_info.value)

    # Calling with an explicit subset <= 100 columns must succeed
    subset_cols = [f"num_feat_{i}" for i in range(5)]
    res = AnalyticsService.get_correlation(df_huge, columns=subset_cols)
    assert len(res.columns) == 5
    assert len(res.matrix) == 5

def test_correlation_constant_columns_and_invalid_method():
    df = pd.DataFrame({
        "const_col": [5.0, 5.0, 5.0, 5.0, 5.0],
        "var_col": [1.0, 2.0, 3.0, 4.0, 5.0]
    })
    corr = AnalyticsService.get_correlation(df, method="pearson")
    assert len(corr.columns) == 2
    # Constant column variance is 0, correlation with var_col is NaN/None
    assert corr.matrix[0][1] is None

    # Invalid method
    with pytest.raises(ValidationException):
        AnalyticsService.get_correlation(df, method="kendall_tau")

# ----------------------------------------------------------------------
# 3. TIME-SERIES AGGREGATION VALIDATION & DAY-OF-WEEK ORDERING
# ----------------------------------------------------------------------
def test_time_series_aggregation_validation():
    df = pd.DataFrame({
        "date": ["2023-01-01", "2023-01-02", "2023-01-03", "2023-01-04"],
        "val": [10.0, 20.0, 30.0, 40.0]
    })

    # Unsupported aggregation values must fail with ValidationException
    invalid_aggs = ["banana", "averagee", "invalid", "foo_bar"]
    for bad_agg in invalid_aggs:
        with pytest.raises(ValidationException) as exc:
            AnalyticsService.get_time_series(df, datetime_column="date", measure_column="val", aggregation=bad_agg)
        assert "Unsupported time-series aggregation" in str(exc.value)

    # Invalid frequency must fail
    with pytest.raises(ValidationException) as exc:
        AnalyticsService.get_time_series(df, datetime_column="date", frequency="hourly")
    assert "Unsupported frequency" in str(exc.value)

def test_time_series_day_of_week_chronological_ordering():
    # Dates for each day:
    # 2023-01-02 = Monday
    # 2023-01-03 = Tuesday
    # 2023-01-04 = Wednesday
    # 2023-01-05 = Thursday
    # 2023-01-06 = Friday
    # 2023-01-07 = Saturday
    # 2023-01-08 = Sunday
    df = pd.DataFrame({
        "date": [
            "2023-01-06",  # Friday
            "2023-01-02",  # Monday
            "2023-01-08",  # Sunday
            "2023-01-04",  # Wednesday
            "2023-01-03",  # Tuesday
            "2023-01-07",  # Saturday
            "2023-01-05",  # Thursday
        ],
        "val": [50.0, 10.0, 70.0, 30.0, 20.0, 60.0, 40.0]
    })

    ts = AnalyticsService.get_time_series(
        df,
        datetime_column="date",
        measure_column="val",
        aggregation="sum",
        frequency="dayofweek"
    )

    periods = [p.period for p in ts.points]
    expected_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    assert periods == expected_order, f"Actual periods {periods} do not match chronological calendar order {expected_order}"

# ----------------------------------------------------------------------
# 4. TREND ANALYSIS ROBUSTNESS
# ----------------------------------------------------------------------
def test_trend_analysis_robustness():
    # 1. Normal increasing series
    df_inc = pd.DataFrame({
        "d": ["2023-01-01", "2023-02-01", "2023-03-01", "2023-04-01"],
        "v": [10.0, 20.0, 30.0, 40.0]
    })
    ts_inc = AnalyticsService.get_time_series(df_inc, "d", "v", aggregation="mean", frequency="month")
    assert ts_inc.trend_direction == "INCREASING"
    assert ts_inc.trend_slope > 0

    # 2. Normal decreasing series
    df_dec = pd.DataFrame({
        "d": ["2023-01-01", "2023-02-01", "2023-03-01", "2023-04-01"],
        "v": [100.0, 80.0, 60.0, 40.0]
    })
    ts_dec = AnalyticsService.get_time_series(df_dec, "d", "v", aggregation="mean", frequency="month")
    assert ts_dec.trend_direction == "DECREASING"
    assert ts_dec.trend_slope < 0

    # 3. Constant series
    df_const = pd.DataFrame({
        "d": ["2023-01-01", "2023-02-01", "2023-03-01", "2023-04-01"],
        "v": [50.0, 50.0, 50.0, 50.0]
    })
    ts_const = AnalyticsService.get_time_series(df_const, "d", "v", aggregation="mean", frequency="month")
    assert ts_const.trend_direction == "STABLE"
    assert ts_const.trend_slope == 0.0

    # 4. Zero-mean series
    df_zero = pd.DataFrame({
        "d": ["2023-01-01", "2023-02-01", "2023-03-01"],
        "v": [-10.0, 0.0, 10.0]
    })
    ts_zero = AnalyticsService.get_time_series(df_zero, "d", "v", aggregation="mean", frequency="month")
    assert ts_zero.trend_direction == "INCREASING"

    # 5. Negative-valued series (e.g. losses: -100, -80, -60 => increasing/improving)
    df_neg = pd.DataFrame({
        "d": ["2023-01-01", "2023-02-01", "2023-03-01", "2023-04-01"],
        "v": [-100.0, -80.0, -60.0, -40.0]
    })
    ts_neg = AnalyticsService.get_time_series(df_neg, "d", "v", aggregation="mean", frequency="month")
    assert ts_neg.trend_direction == "INCREASING"
    assert ts_neg.trend_slope > 0

    # 6. Insufficient observations (N < 3)
    df_few = pd.DataFrame({
        "d": ["2023-01-01", "2023-02-01"],
        "v": [10.0, 20.0]
    })
    ts_few = AnalyticsService.get_time_series(df_few, "d", "v", aggregation="mean", frequency="month")
    assert ts_few.trend_direction == "INSUFFICIENT_EVIDENCE"
    assert ts_few.trend_slope is None

# ----------------------------------------------------------------------
# 5. EVIDENCE HASH DETERMINISM & SENSITIVITY
# ----------------------------------------------------------------------
def test_evidence_hash_determinism_and_value_sensitivity():
    sess_res = client.post("/api/v1/sessions")
    session_id = sess_res.json()["session_id"]

    # Ingest dataset 1
    csv_1 = "x,y\n1.0,10.0\n2.0,20.0\n3.0,30.0\n"
    files_1 = {"file": ("data1.csv", io.BytesIO(csv_1.encode("utf-8")), "text/csv")}
    res_up1 = client.post(f"/api/v1/sessions/{session_id}/datasets/upload", files=files_1)
    v1_id = res_up1.json()["dataset_version_id"]

    # Ingest dataset 2 (different values)
    csv_2 = "x,y\n1.0,99.0\n2.0,12.0\n3.0,5.0\n"
    files_2 = {"file": ("data2.csv", io.BytesIO(csv_2.encode("utf-8")), "text/csv")}
    res_up2 = client.post(f"/api/v1/sessions/{session_id}/datasets/upload", files=files_2)
    v2_id = res_up2.json()["dataset_version_id"]

    # Compute correlation on V1 twice -> must yield identical evidence hash
    corr1_a = client.post(f"/api/v1/sessions/{session_id}/datasets/{v1_id}/analytics/correlation", json={}).json()
    corr1_b = client.post(f"/api/v1/sessions/{session_id}/datasets/{v1_id}/analytics/correlation", json={}).json()
    assert corr1_a["evidence_hash"] == corr1_b["evidence_hash"]

    # Compute correlation on V2 (different correlation result) -> must yield different evidence hash
    corr2 = client.post(f"/api/v1/sessions/{session_id}/datasets/{v2_id}/analytics/correlation", json={}).json()
    assert corr1_a["evidence_hash"] != corr2["evidence_hash"]

    # Same for aggregation
    agg1 = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v1_id}/analytics/aggregation",
        json={"group_by": ["x"], "measures": ["y"], "aggregation": "sum"}
    ).json()
    agg2 = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v2_id}/analytics/aggregation",
        json={"group_by": ["x"], "measures": ["y"], "aggregation": "sum"}
    ).json()
    assert agg1["evidence_hash"] != agg2["evidence_hash"]

# ----------------------------------------------------------------------
# 6. TOP-N & BINS INPUT VALIDATION
# ----------------------------------------------------------------------
def test_top_n_and_bins_validation():
    df = pd.DataFrame({"num": [1.0, 2.0, 3.0, 4.0, 5.0], "cat": ["A", "B", "C", "D", "E"]})

    # Bins validation
    with pytest.raises(ValidationException):
        AnalyticsService.get_distribution(df, "num", bins_count=1)

    with pytest.raises(ValidationException):
        AnalyticsService.get_distribution(df, "num", bins_count=MAX_HISTOGRAM_BINS + 1)

    # Aggregation top_n validation
    with pytest.raises(ValidationException):
        AnalyticsService.get_aggregation(df, group_by=["cat"], measures=["num"], top_n=0)

    with pytest.raises(ValidationException):
        AnalyticsService.get_aggregation(df, group_by=["cat"], measures=["num"], top_n=MAX_AGGREGATION_TOP_N + 1)

# ----------------------------------------------------------------------
# 7. TYPE CLASSIFICATION CONSISTENCY
# ----------------------------------------------------------------------
def test_type_classification_consistency():
    n = 60
    df = pd.DataFrame({
        "emp_uuid": [f"550e8400-e29b-41d4-a716-44665544{i:04d}" for i in range(n)],
        "flag": [True if i % 2 == 0 else False for i in range(n)],
        "salary": [50000.0 + i * 100 for i in range(n)],
        "hire_date": ["2020-01-01"] * n,
        "department": ["Sales", "Eng", "HR", "Sales", "Eng"] * (n // 5),
        "notes": [f"Long freeform unstructured customer review and feedback text entry number {i}" for i in range(n)]
    })

    overview = AnalyticsService.get_dataset_overview(df)
    assert overview.column_types["emp_uuid"] == "IDENTIFIER"
    assert overview.column_types["flag"] == "BOOLEAN"
    assert overview.column_types["salary"] == "NUMERICAL"
    assert overview.column_types["hire_date"] == "DATETIME"
    assert overview.column_types["department"] == "CATEGORICAL"
    assert overview.column_types["notes"] == "TEXT"

# ----------------------------------------------------------------------
# 8. DATASET ISOLATION (A -> B -> A)
# ----------------------------------------------------------------------
def test_dataset_isolation_lifecycle_a_b_a():
    sess_res = client.post("/api/v1/sessions")
    session_id = sess_res.json()["session_id"]

    # Upload Dataset A
    csv_a = "item,qty\nApple,10\nBanana,20\n"
    files_a = {"file": ("dataset_a.csv", io.BytesIO(csv_a.encode("utf-8")), "text/csv")}
    res_a = client.post(f"/api/v1/sessions/{session_id}/datasets/upload", files=files_a)
    v_a = res_a.json()["dataset_version_id"]

    # Upload Dataset B
    csv_b = "device,status,reading\nSensor1,OK,100.5\nSensor2,ERR,200.5\nSensor3,OK,300.5\n"
    files_b = {"file": ("dataset_b.csv", io.BytesIO(csv_b.encode("utf-8")), "text/csv")}
    res_b = client.post(f"/api/v1/sessions/{session_id}/datasets/upload", files=files_b)
    v_b = res_b.json()["dataset_version_id"]

    # Query A
    over_a1 = client.get(f"/api/v1/sessions/{session_id}/datasets/{v_a}/analytics/overview").json()
    assert over_a1["col_count"] == 2
    assert "item" in over_a1["column_types"]

    # Query B
    over_b = client.get(f"/api/v1/sessions/{session_id}/datasets/{v_b}/analytics/overview").json()
    assert over_b["col_count"] == 3
    assert "device" in over_b["column_types"]

    # Return to A
    over_a2 = client.get(f"/api/v1/sessions/{session_id}/datasets/{v_a}/analytics/overview").json()
    assert over_a2["col_count"] == 2
    assert over_a2["evidence_hash"] == over_a1["evidence_hash"]

# ----------------------------------------------------------------------
# 9. API ENDPOINTS INTEGRATION TEST
# ----------------------------------------------------------------------
def test_analytics_api_endpoints_and_evidence():
    sess_res = client.post("/api/v1/sessions")
    session_id = sess_res.json()["session_id"]

    csv_data = (
        "id,product,price,units_sold,sale_date\n"
        "1,Widget A,10.0,100,2023-01-15\n"
        "2,Widget B,25.0,50,2023-02-10\n"
        "3,Widget A,10.0,80,2023-03-05\n"
        "4,Widget C,50.0,20,2023-04-12\n"
        "5,Widget B,25.0,60,2023-05-20\n"
    )
    files = {"file": ("sales_data.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")}
    upload_res = client.post(f"/api/v1/sessions/{session_id}/datasets/upload", files=files)
    v1_id = upload_res.json()["dataset_version_id"]

    # 1. Overview API
    overview_res = client.get(f"/api/v1/sessions/{session_id}/datasets/{v1_id}/analytics/overview")
    assert overview_res.status_code == 200
    assert overview_res.json()["evidence_hash"] is not None

    # 2. Descriptive Stats API
    desc_res = client.post(f"/api/v1/sessions/{session_id}/datasets/{v1_id}/analytics/descriptive", json={})
    assert desc_res.status_code == 200
    assert desc_res.json()["evidence_hash"] is not None

    # 3. Distribution API
    dist_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v1_id}/analytics/distribution",
        json={"column": "price", "bins_count": 5}
    )
    assert dist_res.status_code == 200
    assert dist_res.json()["evidence_hash"] is not None

    # 4. Aggregation API
    agg_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v1_id}/analytics/aggregation",
        json={"group_by": ["product"], "measures": ["units_sold"], "aggregation": "sum"}
    )
    assert agg_res.status_code == 200
    assert agg_res.json()["evidence_hash"] is not None

    # 5. Crosstab API
    cross_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v1_id}/analytics/crosstab",
        json={"row_column": "product", "column_column": "product"}
    )
    assert cross_res.status_code == 200
    assert cross_res.json()["row_percentages"] is not None
    assert cross_res.json()["column_percentages"] is not None
    assert cross_res.json()["evidence_hash"] is not None

    # 6. Correlation API
    corr_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v1_id}/analytics/correlation",
        json={"method": "pearson"}
    )
    assert corr_res.status_code == 200
    assert corr_res.json()["evidence_hash"] is not None

    # 7. Time Series API
    ts_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v1_id}/analytics/time-series",
        json={"datetime_column": "sale_date", "measure_column": "units_sold", "aggregation": "sum", "frequency": "month"}
    )
    assert ts_res.status_code == 200
    assert ts_res.json()["evidence_hash"] is not None

    # 8. Missingness API
    miss_res = client.get(f"/api/v1/sessions/{session_id}/datasets/{v1_id}/analytics/missingness")
    assert miss_res.status_code == 200
    assert miss_res.json()["evidence_hash"] is not None
