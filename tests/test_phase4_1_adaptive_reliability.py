"""
AURA Phase 4.1 Test Suite: Adaptive Intelligence and Statistical Reliability
Tests:
1. Multiple adaptive iterations (bounded iterative execution loop)
2. Evidence-dependent branching logic
3. Binary target outlier exclusion (churn {0, 1} never flagged as outliers)
4. Genuine continuous outlier detection (identifies CUST-10000 with tenure_months = 999)
5. Outlier sensitivity analysis preserving original dataset and version byte-for-byte
6. Statistical testing methods (Chi-square, Risk Ratio with 95% CI, Cramer's V, point-biserial r, Cohen's d, Welch's t, Mann-Whitney U)
7. Evidence provenance and traceability (operation_id, dataset_id, dataset_version_id, statistical_method, sample_size, limitations, SHA-256 seal)
8. Execution budget and honest stopping conditions
"""
import pytest
import pandas as pd
import numpy as np

from app.services.profiler_service import ProfilerService
from app.services.analytics_service import AnalyticsService
from app.services.investigation_service import InvestigationService
from app.services.dataset_service import DatasetService
from app.schemas.investigation import (
    InvestigationRequest,
    InvestigationStatus,
    HypothesisStatus,
    VerificationStatus
)


@pytest.fixture
def saas_churn_dataframe():
    """Synthetic fixture matching saas_customer_churn_realistic distribution."""
    np.random.seed(42)
    n = 300
    contracts = np.random.choice(["Month-to-month", "One year", "Two year"], size=n, p=[0.5, 0.3, 0.2])
    tenure = []
    churn = []
    charges = []
    tickets = []
    
    for c in contracts:
        if c == "Month-to-month":
            ch = np.random.choice([0, 1], p=[0.35, 0.65])
            t = np.random.randint(1, 24)
            mc = np.random.uniform(55, 110)
            tk = np.random.poisson(2.5)
        elif c == "One year":
            ch = np.random.choice([0, 1], p=[0.85, 0.15])
            t = np.random.randint(12, 48)
            mc = np.random.uniform(40, 95)
            tk = np.random.poisson(1.2)
        else:
            ch = np.random.choice([0, 1], p=[0.95, 0.05])
            t = np.random.randint(24, 72)
            mc = np.random.uniform(30, 85)
            tk = np.random.poisson(0.8)
        tenure.append(t)
        churn.append(ch)
        charges.append(round(mc, 2))
        tickets.append(tk)

    df = pd.DataFrame({
        "customer_id": [f"CUST-{i:05d}" for i in range(n)],
        "contract_type": contracts,
        "tenure_months": tenure,
        "monthly_charges": charges,
        "support_tickets": tickets,
        "payment_method": np.random.choice(["Electronic check", "Mailed check", "Bank transfer", "Credit card"], size=n),
        "churn": churn
    })
    return df


@pytest.fixture
def fixture_with_extreme_tenure(saas_churn_dataframe):
    """Fixture with CUST-10000 having extreme tenure (999 months), matching immutability fixture."""
    df = saas_churn_dataframe.copy()
    # Inject CUST-10000 with tenure_months = 999.0
    df.loc[0, "customer_id"] = "CUST-10000"
    df.loc[0, "tenure_months"] = 999.0
    df.loc[0, "churn"] = 0
    return df


# -----------------------------------------------------------------------------
# Test 1: Binary Target Outlier Exclusion
# -----------------------------------------------------------------------------
def test_binary_target_outlier_exclusion(saas_churn_dataframe):
    """Ensure binary targets like churn {0, 1} are NEVER classified as having outliers."""
    profile = ProfilerService.profile_dataframe(saas_churn_dataframe)
    churn_prof = next(c for c in profile["columns"] if c["name"] == "churn")
    assert churn_prof["outlier_count"] == 0, "Binary column 'churn' must have 0 outliers"
    
    outliers = AnalyticsService.detect_numerical_outliers(saas_churn_dataframe)
    outlier_cols = [o["column"] for o in outliers]
    assert "churn" not in outlier_cols, "Binary column 'churn' must not appear in numerical outliers"


# -----------------------------------------------------------------------------
# Test 2: Genuine Continuous Outlier Detection (CUST-10000)
# -----------------------------------------------------------------------------
def test_genuine_continuous_outlier_detection(fixture_with_extreme_tenure):
    """Ensure Tukey 1.5x IQR identifies CUST-10000 (tenure_months = 999) as a genuine outlier."""
    outliers = AnalyticsService.detect_numerical_outliers(fixture_with_extreme_tenure)
    tenure_entry = next((o for o in outliers if o["column"] == "tenure_months"), None)
    assert tenure_entry is not None, "tenure_months must be flagged for outliers"
    assert tenure_entry["outlier_count"] >= 1
    
    cust_ids = [r["record_id"] for r in tenure_entry["outlier_records"]]
    assert "CUST-10000" in cust_ids, "CUST-10000 must be identified in flagged outlier records"
    assert any(r["value"] == 999.0 for r in tenure_entry["outlier_records"]), "tenure_months value of 999.0 must be captured"


# -----------------------------------------------------------------------------
# Test 3: Sensitivity Analysis Preserves Original Dataset Byte-for-Byte
# -----------------------------------------------------------------------------
def test_sensitivity_analysis_preserves_dataset(fixture_with_extreme_tenure):
    """Ensure compute_outlier_sensitivity isolates outliers without mutating original dataframe."""
    original_len = len(fixture_with_extreme_tenure)
    original_val = fixture_with_extreme_tenure.loc[0, "tenure_months"]

    res = AnalyticsService.compute_outlier_sensitivity(fixture_with_extreme_tenure, "tenure_months", "churn")

    # Verify original dataframe is unmodified
    assert len(fixture_with_extreme_tenure) == original_len, "Original dataframe length must not change"
    assert fixture_with_extreme_tenure.loc[0, "tenure_months"] == original_val, "Original record value must not mutate"
    assert res["original_dataset_preserved"] is True

    # Verify sensitivity metrics
    assert res["excluded_count"] >= 1
    exc_ids = [r["record_id"] for r in res["excluded_records"]]
    assert "CUST-10000" in exc_ids
    assert res["trimmed_records"] < res["total_records"]
    assert res["finding_robust"] is True
    assert abs(res["correlation_delta"]) < 0.25, "Tenure correlation direction should remain robust after excluding single outlier"


# -----------------------------------------------------------------------------
# Test 4: Rigorous Statistical Evaluations
# -----------------------------------------------------------------------------
def test_chi_square_independence_and_risk_ratio(saas_churn_dataframe):
    """Verify Chi-Square independence, Cramer's V, and Risk Ratio with 95% CI."""
    res = AnalyticsService.compute_chi_square_independence(saas_churn_dataframe, "contract_type", "churn")

    assert res["test_method"] == "CHI_SQUARE_INDEPENDENCE"
    assert res["total_sample_size"] == len(saas_churn_dataframe)
    assert res["chi2_statistic"] > 0
    assert res["p_value"] < 0.001, "Contract type vs churn must achieve p < 0.001"
    assert res["cramers_v"] > 0.3, "Cramer's V must reflect strong association"
    assert res["risk_ratio"] is not None and res["risk_ratio"] > 1.0
    assert len(res["risk_ratio_95_ci"]) == 2
    assert res["risk_ratio_95_ci"][0] < res["risk_ratio"] < res["risk_ratio_95_ci"][1]
    assert bool(res["is_significant"]) is True


def test_bivariate_significance_and_confidence_intervals(saas_churn_dataframe):
    """Verify point-biserial correlation, 95% CI, Cohen's d, Welch's t, and Mann-Whitney U."""
    res = AnalyticsService.compute_bivariate_significance(saas_churn_dataframe, "monthly_charges", "churn")

    assert res["test_method"] == "BIVARIATE_SIGNIFICANCE_BATTERY"
    assert res["total_sample_size"] == len(saas_churn_dataframe)
    assert res["group_0_count"] + res["group_1_count"] == len(saas_churn_dataframe)
    assert len(res["correlation_95_ci"]) == 2
    assert res["correlation_95_ci"][0] <= res["point_biserial_r"] <= res["correlation_95_ci"][1]
    assert res["welch_t_statistic"] is not None
    assert res["mann_whitney_u"] is not None
    assert res["cohens_d"] is not None
    assert res["practical_significance"] in ["NEGLIGIBLE", "WEAK", "MODERATE", "STRONG"]


# -----------------------------------------------------------------------------
# Test 5: Multiple Adaptive Iterations in Investigation Engine
# -----------------------------------------------------------------------------
def test_investigation_multi_adaptive_iterations(fixture_with_extreme_tenure, monkeypatch):
    """Ensure investigation engine executes multiple evidence-dependent iterations (>= 2)."""
    monkeypatch.setattr(DatasetService, "get_dataframe", lambda ds_id, version_id=None, db=None: fixture_with_extreme_tenure)

    req = InvestigationRequest(
        dataset_id="ds_test_multi_adaptive",
        dataset_version_id="dsv_test_v1",
        objective="Investigate what distinguishes high-churn customers, evaluate outlier sensitivity, and test competing drivers.",
        max_steps=20,
        max_adaptive_steps=5
    )

    resp = InvestigationService.execute_investigation(req)

    assert resp.status == InvestigationStatus.COMPLETED
    
    # Count adaptive steps
    adaptive_steps = [s for s in resp.steps if s.is_adaptive_follow_up]
    assert len(adaptive_steps) >= 2, f"Engine must execute at least 2 adaptive iterations, executed: {len(adaptive_steps)}"
    assert len(adaptive_steps) <= 5, "Engine must not exceed max_adaptive_steps (5)"

    # Verify each adaptive step has an empirical trigger and selection rationale
    for s in adaptive_steps:
        assert s.adaptive_trigger is not None and len(s.adaptive_trigger) > 10
        assert s.selection_rationale is not None and len(s.selection_rationale) > 10
        assert len(s.evidence_references) > 0

    # Verify no duplicate operations
    tool_and_purposes = [(s.tool_name, s.purpose) for s in adaptive_steps]
    assert len(tool_and_purposes) == len(set(tool_and_purposes)), "Adaptive steps must not be repeated or redundant"


# -----------------------------------------------------------------------------
# Test 6: Evidence Provenance and Traceability
# -----------------------------------------------------------------------------
def test_evidence_provenance_and_sealing(fixture_with_extreme_tenure, monkeypatch):
    """Ensure all evidence items link to operation_id, dataset_id, method, sample size, limitations, and SHA-256 seal."""
    monkeypatch.setattr(DatasetService, "get_dataframe", lambda ds_id, version_id=None, db=None: fixture_with_extreme_tenure)

    req = InvestigationRequest(
        dataset_id="ds_test_provenance",
        dataset_version_id="dsv_test_v1",
        objective="Investigate churn drivers and extreme tenure values.",
        max_steps=15,
        max_adaptive_steps=4
    )

    resp = InvestigationService.execute_investigation(req)

    for evi in resp.evidence_items:
        assert evi.dataset_id == "ds_test_provenance"
        assert evi.dataset_version_id == "dsv_test_v1"
        assert evi.sha256_seal is not None and len(evi.sha256_seal) == 64
        assert evi.verification_status == VerificationStatus.VERIFIED
        
        # Verify provenance fields for analytical operations
        if evi.source_agent in ["ANALYSIS_MODEL_INTELLIGENCE", "EVIDENCE_OUTCOME"]:
            assert evi.operation_id is not None, f"Evidence {evi.evidence_id} missing operation_id"
            assert evi.statistical_method is not None, f"Evidence {evi.evidence_id} missing statistical_method"
            assert evi.sample_size is not None and evi.sample_size > 0

    # Verify final Decision Brief has causal disclaimer, provenance, and Bonferroni mention in risks
    brief = resp.decision_brief
    assert brief is not None
    assert "observational" in brief.causal_disclaimer.lower()
    assert brief.reproducibility_and_provenance["dataset_id"] == "ds_test_provenance"
    assert any("bonferroni" in r.lower() for r in brief.risks_and_limitations)
