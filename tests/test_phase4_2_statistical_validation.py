import os
import sys
import pytest
import numpy as np
import pandas as pd
from scipy import stats

from app.core.database import SessionLocal
from app.services.dataset_service import DatasetService
from app.services.analytics_service import AnalyticsService

@pytest.fixture(scope="module")
def fixture_dataframe():
    db = SessionLocal()
    try:
        df = DatasetService.get_dataframe("ds_793e41ba5b43", version_id="dsv_d175cf3b271b", db=db)
        yield df
    finally:
        db.close()


def test_dataset_integrity_and_sample_size(fixture_dataframe):
    """Component C: Verifies exact sample size N=600 and zero missingness."""
    assert len(fixture_dataframe) == 600
    assert fixture_dataframe.isna().sum().sum() == 0
    assert "tenure_months" in fixture_dataframe.columns
    assert "churn" in fixture_dataframe.columns
    assert "contract_type" in fixture_dataframe.columns


def test_raw_record_immutability_cust_10000(fixture_dataframe):
    """Component D: Verifies byte-for-byte preservation of CUST-10000 with tenure_months=999.0."""
    cust_10000 = fixture_dataframe[fixture_dataframe["customer_id"] == "CUST-10000"]
    assert len(cust_10000) == 1
    assert float(cust_10000["tenure_months"].iloc[0]) == 999.0
    assert str(cust_10000["contract_type"].iloc[0]) == "Two year"
    assert int(cust_10000["churn"].iloc[0]) == 0


def test_chi_square_and_cochrans_rule(fixture_dataframe):
    """Component C: Validates Pearson Chi-Square, Cochran's rule (>=5), and Cramer's V."""
    ct = pd.crosstab(fixture_dataframe["contract_type"], fixture_dataframe["churn"])
    chi2, p_val, dof, expected = stats.chi2_contingency(ct)
    
    assert dof == 2
    assert chi2 == pytest.approx(165.82, rel=1e-2)
    assert p_val < 1e-30
    
    # Cochran's rule: all expected cell counts >= 5.0
    assert np.all(expected >= 5.0)
    assert expected.min() >= 48.0  # Exact min is 49.21

    # Cramer's V
    v_stat = float(np.sqrt(chi2 / (len(fixture_dataframe) * 1)))
    assert v_stat == pytest.approx(0.526, rel=1e-2)


def test_risk_ratio_and_odds_ratio(fixture_dataframe):
    """Component C: Validates exact uncorrected and Haldane continuity-corrected Risk Ratio and Odds Ratio."""
    m2m = fixture_dataframe[fixture_dataframe["contract_type"] == "Month-to-month"]["churn"]
    two_yr = fixture_dataframe[fixture_dataframe["contract_type"] == "Two year"]["churn"]
    
    # Cell counts
    a, b = float(m2m.sum()), float(len(m2m) - m2m.sum()) # 204, 115
    c, d = float(two_yr.sum()), float(len(two_yr) - two_yr.sum()) # 5, 117
    
    # Exact uncorrected
    rr_uncorrected = (a / len(m2m)) / (c / len(two_yr))
    assert rr_uncorrected == pytest.approx(15.6038, rel=1e-3)
    
    odds_ratio_uncorrected = (a * d) / (b * c)
    assert odds_ratio_uncorrected == pytest.approx(41.5096, rel=1e-3)

    # Haldane-Anscombe continuity-corrected (+0.5)
    a_h, b_h, c_h, d_h = a + 0.5, b + 0.5, c + 0.5, d + 0.5
    rr_haldane = (a_h / (a_h + b_h)) / (c_h / (c_h + d_h))
    assert rr_haldane == pytest.approx(14.2918, rel=1e-3)

    or_haldane = (a_h * d_h) / (b_h * c_h)
    assert or_haldane == pytest.approx(37.8257, rel=1e-3)

    # Verify AnalyticsService produces both exact uncorrected and Haldane-corrected values
    chi2_res = AnalyticsService.compute_chi_square_independence(fixture_dataframe, "contract_type", "churn")
    assert chi2_res["odds_ratio"] == pytest.approx(41.5096, rel=1e-3)
    assert chi2_res["haldane_odds_ratio"] == pytest.approx(37.8257, rel=1e-3)
    assert chi2_res["risk_ratio"] == pytest.approx(15.6038, rel=1e-3)
    assert chi2_res["haldane_risk_ratio"] == pytest.approx(14.2918, rel=1e-3)
    assert chi2_res["cochrans_rule_satisfied"] is True
    assert chi2_res["min_expected_frequency"] == pytest.approx(49.2067, rel=1e-3)


def test_continuous_bivariate_battery_and_bonferroni(fixture_dataframe):
    """Component C: Validates point-biserial r, Welch t, Mann-Whitney U, and Bonferroni adjustment."""
    predictors = ["tenure_months", "monthly_charges", "support_tickets"]
    bonferroni_threshold = 0.05 / len(predictors)  # 0.01667

    for pred in predictors:
        r_pb, p_pb = stats.pointbiserialr(fixture_dataframe["churn"], fixture_dataframe[pred])
        assert p_pb < bonferroni_threshold, f"{pred} must remain significant under Bonferroni correction"

    # Tenure specific checks via AnalyticsService
    biv_tenure = AnalyticsService.compute_bivariate_significance(fixture_dataframe, "tenure_months", "churn")
    r_tenure = biv_tenure["point_biserial_r"]
    assert r_tenure == pytest.approx(-0.2147, rel=1e-2)
    # Welch t: churned (1) minus retained (0) is negative; reversed is positive
    assert biv_tenure["welch_t_statistic"] == pytest.approx(-6.2680, rel=1e-2)
    assert biv_tenure["welch_t_statistic_reversed"] == pytest.approx(6.2680, rel=1e-2)
    assert biv_tenure["mann_whitney_u"] == pytest.approx(22991.5, rel=1e-2)
    assert biv_tenure["mann_whitney_u_reversed"] == pytest.approx(63644.5, rel=1e-2)
    assert biv_tenure["correlation_95_ci"][0] == pytest.approx(-0.2905, abs=0.01)
    assert biv_tenure["correlation_95_ci"][1] == pytest.approx(-0.1362, abs=0.01)

    # Monthly charges specific checks
    r_charges, _ = stats.pointbiserialr(fixture_dataframe["churn"], fixture_dataframe["monthly_charges"])
    assert r_charges == pytest.approx(0.186, rel=1e-2)

    # Support tickets specific checks
    r_tickets, _ = stats.pointbiserialr(fixture_dataframe["churn"], fixture_dataframe["support_tickets"])
    assert r_tickets == pytest.approx(0.218, rel=1e-2)


def test_non_destructive_outlier_sensitivity(fixture_dataframe):
    """Component D: Validates Tukey 1.5x IQR sensitivity analysis without source data mutation."""
    sens_res = AnalyticsService.compute_outlier_sensitivity(fixture_dataframe, "tenure_months", "churn")
    
    assert sens_res["total_records"] == 600
    assert sens_res["trimmed_records"] == 599
    assert sens_res["excluded_count"] == 1
    assert sens_res["iqr_bounds"]["upper"] == pytest.approx(109.5, abs=0.5)
    
    # Shifts
    assert sens_res["full_mean"] == pytest.approx(37.02, abs=0.1)
    assert sens_res["trimmed_mean"] == pytest.approx(35.42, abs=0.1)
    assert sens_res["mean_delta"] == pytest.approx(1.61, abs=0.1)
    
    # Standard deviations: sample (ddof=1) vs population (ddof=0)
    s_full = fixture_dataframe["tenure_months"]
    s_trimmed = fixture_dataframe[fixture_dataframe["customer_id"] != "CUST-10000"]["tenure_months"]
    assert float(s_full.std(ddof=1)) == pytest.approx(44.4694, rel=1e-3)
    assert float(s_full.std(ddof=0)) == pytest.approx(44.4323, rel=1e-3)
    assert float(s_trimmed.std(ddof=1)) == pytest.approx(20.7546, rel=1e-3)
    assert float(s_trimmed.std(ddof=0)) == pytest.approx(20.7372, rel=1e-3)
    
    # Correlation shift
    assert sens_res["full_correlation"] == pytest.approx(-0.215, abs=0.01)
    assert sens_res["trimmed_correlation"] == pytest.approx(-0.397, abs=0.01)
    assert sens_res["correlation_delta"] == pytest.approx(0.182, abs=0.01)
    
    # Finding robustness
    assert sens_res["finding_robust"] is True
    
    # Verify raw DataFrame was NOT mutated
    assert len(fixture_dataframe) == 600
    assert float(fixture_dataframe.loc[fixture_dataframe["customer_id"] == "CUST-10000", "tenure_months"].iloc[0]) == 999.0
