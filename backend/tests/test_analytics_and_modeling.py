"""
Test Suite: Power BI Aggregations, KPIs, Correlations, and Predictive Modeling
"""
import pytest
import pandas as pd
import numpy as np
from app.services.analytics_service import AnalyticsService
from app.services.ml_service import MLService


@pytest.fixture
def sample_sales_df():
    np.random.seed(42)
    n = 100
    return pd.DataFrame({
        "order_id": [f"ORD_{i:04d}" for i in range(n)],
        "region": np.random.choice(["North", "South", "East", "West"], n),
        "category": np.random.choice(["Electronics", "Furniture", "Supplies"], n),
        "sales": np.random.uniform(20.0, 500.0, n),
        "profit": np.random.uniform(-50.0, 150.0, n),
        "discount": np.random.choice([0.0, 0.1, 0.2], n),
        "high_value": (np.random.uniform(20.0, 500.0, n) > 250.0).astype(int),
    })


def test_kpi_card_generation(sample_sales_df):
    kpis = AnalyticsService.compute_kpis(sample_sales_df)
    assert len(kpis) >= 3

    labels = [k["label"] for k in kpis]
    assert "Total Volume" in labels
    assert any("Sales" in l for l in labels)


def test_grouped_aggregation_with_filters(sample_sales_df):
    agg_res = AnalyticsService.compute_aggregation(
        sample_sales_df,
        x_col="region",
        y_col="sales",
        agg_func="sum",
        filters={"category": ["Electronics"]},
        top_n=5,
    )
    assert agg_res["x_column"] == "region"
    assert agg_res["y_column"] == "sales"
    assert agg_res["aggregation"] == "sum"
    assert len(agg_res["data"]) <= 4

    # Verify calculation
    subset = sample_sales_df[sample_sales_df["category"] == "Electronics"]
    expected_sum = round(subset["sales"].sum(), 2)
    actual_sum = round(sum(r["y"] for r in agg_res["data"]), 2)
    assert np.isclose(expected_sum, actual_sum, atol=0.1)


def test_correlation_matrix(sample_sales_df):
    corr = AnalyticsService.compute_correlations(sample_sales_df, ["sales", "profit", "discount"])
    assert len(corr["columns"]) == 3
    assert len(corr["matrix"]) == 3
    # Diagonal correlation is 1.0
    assert corr["matrix"][0]["values"][0] == 1.0


def test_chart_recommendations(sample_sales_df):
    charts = AnalyticsService.recommend_visualizations(sample_sales_df)
    assert len(charts) >= 2
    types = [c["chart_type"] for c in charts]
    assert "BAR" in types


def test_classification_model_training(sample_sales_df):
    result = MLService.train_and_evaluate(
        sample_sales_df,
        target_col="high_value",
        algorithm="RandomForest",
    )
    assert result["task_type"] == "CLASSIFICATION"
    assert "accuracy" in result["metrics"]
    assert result["metrics"]["accuracy"] >= 0.0
    assert len(result["feature_importances"]) > 0


def test_regression_model_training(sample_sales_df):
    result = MLService.train_and_evaluate(
        sample_sales_df,
        target_col="profit",
        algorithm="GradientBoosting",
    )
    assert result["task_type"] == "REGRESSION"
    assert "r2_score" in result["metrics"]
    assert "rmse" in result["metrics"]
    assert len(result["feature_importances"]) > 0
