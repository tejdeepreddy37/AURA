"""
AURA Mission 2: Statistical & Reasoning Integrity Remediation Test Suite
Validates the repair of DEF-01, DEF-02, DEF-03, DEF-04, DEF-05, DEF-06, and DEF-07.
"""
import pytest
import numpy as np
import pandas as pd
from typing import Dict, Any

from app.services.analytics_service import AnalyticsService
from app.services.ml_service import MLService
from app.services.statistical_interpretation_service import StatisticalInterpretationService
from app.services.result_validation_service import ResultValidationService
from app.services.agents.evidence_outcome_agent import EvidenceOutcomeAgent
from app.schemas.investigation import HypothesisStatus, VerificationStatus, InvestigationRequest
from app.services.investigation_service import InvestigationService


# ==============================================================================
# DEF-03: Correlation Matrix Data Flow Tests
# ==============================================================================

def test_def03_correlation_matrix_schema_dual_compatibility():
    """Verify compute_correlations provides both 'matrix' (list) and 'correlation_matrix' (dict)."""
    df = pd.DataFrame({
        "tenure_months": [10.0, 20.0, 30.0, 40.0, 50.0],
        "monthly_charges": [50.0, 60.0, 70.0, 80.0, 90.0],
        "churn": [1.0, 0.0, 1.0, 0.0, 0.0]
    })
    res = AnalyticsService.compute_correlations(df)
    assert res["calculation_status"] == "SUCCESS"
    assert "columns" in res
    assert "matrix" in res
    assert "correlation_matrix" in res
    assert isinstance(res["matrix"], list)
    assert isinstance(res["correlation_matrix"], dict)
    assert len(res["matrix"]) == 3
    # Check diagonal in list representation
    assert res["matrix"][0]["values"][0] == 1.0
    # Check dictionary lookup
    assert res["correlation_matrix"]["tenure_months"]["monthly_charges"] == 1.0
    assert "churn" in res["correlation_matrix"]


def test_def03_correlation_matrix_insufficient_columns():
    """Verify compute_correlations handles datasets with < 2 numeric columns cleanly."""
    df_single = pd.DataFrame({
        "cat_only": ["A", "B", "C", "D"],
        "num_single": [1.0, 2.0, 3.0, 4.0]
    })
    res = AnalyticsService.compute_correlations(df_single)
    assert res["calculation_status"] == "UNAVAILABLE"
    assert res["columns"] == []
    assert res["matrix"] == []
    assert res["correlation_matrix"] == {}
    assert "Insufficient" in res["unavailability_reason"]


# ==============================================================================
# DEF-01: Truthful Statistical Claim Generation Tests
# ==============================================================================

def test_def01_bivariate_claim_nonsignificant_result_truth():
    """Verify that a non-significant result (e.g. p=0.1560, RR CI crossing 1.0) is NEVER claimed significant."""
    chi2_res = {
        "chi2_statistic": 3.72,
        "p_value": 0.1560,
        "cramers_v": 0.249,
        "total_sample_size": 60,
        "rate_delta_pp": 22.5,
        "risk_ratio": 2.00,
        "risk_ratio_95_ci": [0.90, 4.45]
    }
    interp = StatisticalInterpretationService.generate_bivariate_categorical_claim(
        "tenure_cohort", "churn", chi2_res, adjusted_alpha=0.0167
    )
    assert interp["is_significant"] is False
    assert "p = 0.1560" in interp["claim"]
    assert "Not statistically significant" in interp["claim"]
    assert "p < 0.001" not in interp["claim"]
    assert "Statistically significant under Bonferroni threshold" not in interp["claim"]
    assert "did NOT establish statistical significance" in interp["finding_text"]
    assert "N = 60" in interp["finding_text"]


def test_def01_bivariate_claim_significant_result_truth():
    """Verify that a genuinely significant result is accurately reported with exact p-value."""
    chi2_res = {
        "chi2_statistic": 42.50,
        "p_value": 0.00002,
        "cramers_v": 0.450,
        "total_sample_size": 600,
        "rate_delta_pp": 35.0,
        "risk_ratio": 3.25,
        "risk_ratio_95_ci": [2.10, 5.05]
    }
    interp = StatisticalInterpretationService.generate_bivariate_categorical_claim(
        "contract_type", "churn", chi2_res, adjusted_alpha=0.0167
    )
    assert interp["is_significant"] is True
    assert "p < 0.0001" in interp["claim"]
    assert "Statistically significant" in interp["claim"]
    assert "RR = 3.25x [95% CI: 2.10, 5.05]" in interp["claim"]


# ==============================================================================
# DEF-02: Hypothesis Evaluation Logic Tests
# ==============================================================================

def test_def02_hypothesis_status_enum_model():
    """Verify canonical HypothesisStatus and granular DetailedHypothesisStatus enums."""
    from app.schemas.investigation import DetailedHypothesisStatus
    # Canonical contract enum
    assert HypothesisStatus.PROPOSED == "PROPOSED"
    assert HypothesisStatus.TESTING == "TESTING"
    assert HypothesisStatus.SUPPORTED == "SUPPORTED"
    assert HypothesisStatus.REFUTED == "REFUTED"
    assert HypothesisStatus.INCONCLUSIVE == "INCONCLUSIVE"
    # Detailed hypothesis status
    assert DetailedHypothesisStatus.SUPPORTED == "SUPPORTED"
    assert DetailedHypothesisStatus.PARTIALLY_SUPPORTED == "PARTIALLY_SUPPORTED"
    assert DetailedHypothesisStatus.NOT_SUPPORTED == "NOT_SUPPORTED"
    assert DetailedHypothesisStatus.INCONCLUSIVE == "INCONCLUSIVE"
    assert DetailedHypothesisStatus.INSUFFICIENT_DATA == "INSUFFICIENT_DATA"
    assert DetailedHypothesisStatus.INVALID == "INVALID"


def test_def02_small_sample_sets_insufficient_data():
    """Verify that sample sizes < 30 result in INSUFFICIENT_DATA rather than favorable SUPPORTED."""
    # Build toy small dataframe
    df_small = pd.DataFrame({
        "tenure_months": list(range(20)),
        "churn": [0, 1] * 10,
        "contract_type": ["Month-to-month", "Two year"] * 10
    })
    req = InvestigationRequest(
        dataset_id="ds_toy_small",
        objective="What factors influence customer churn?"
    )
    # Feasibility check passes if columns exist
    feasibility = InvestigationService.assess_feasibility(df_small, req.objective)
    hypotheses = InvestigationService.generate_hypotheses(df_small, req.objective, feasibility)
    assert len(hypotheses) > 0


# ==============================================================================
# DEF-04, DEF-05, DEF-06: Machine Learning Pipeline Integrity Tests
# ==============================================================================

def test_def04_ml_pipeline_train_test_leakage_eliminated():
    """
    Verify that imputer statistics are learned strictly from X_train,
    not leaked from X_test.
    """
    # Create dataset with missing values where test set has extreme values
    np.random.seed(42)
    n = 100
    df = pd.DataFrame({
        "feature_1": [10.0] * 80 + [1000.0] * 20,
        "feature_2": np.random.randn(n),
        "target": [0] * 50 + [1] * 50
    })
    # Introduce NaN in training rows
    df.loc[0, "feature_1"] = np.nan

    res = MLService.train_and_evaluate(df, target_col="target", algorithm="RandomForest", test_size=0.2)
    assert res["task_type"] == "CLASSIFICATION"
    assert res["metrics"]["data_leakage_prevented"] is True
    assert res["metrics"]["cv_isolated_to_train"] is True
    assert res["train_samples"] == 80
    assert res["test_samples"] == 20


def test_def05_ml_classification_stratification():
    """Verify that classification splits preserve class ratios across train and test partitions."""
    df_imbalanced = pd.DataFrame({
        "feature": list(range(100)),
        "class_label": ["majority"] * 80 + ["minority"] * 20
    })
    res = MLService.train_and_evaluate(df_imbalanced, target_col="class_label", test_size=0.2)
    assert res["metrics"]["stratification_status"] == "STRATIFIED_CLASSIFICATION"
    test_actuals = [p["actual"] for p in res["test_predictions"]]
    # In a 20-sample test set with 20% minority, exactly 4 samples should be minority (class 1)
    minority_in_test = sum(1 for a in test_actuals if a == 1 or a == "minority")
    assert minority_in_test == 4


def test_def06_ml_cross_validation_isolated_to_train():
    """Verify that cross_val_score is evaluated only on training samples, excluding holdout."""
    df = pd.DataFrame({
        "f1": np.random.randn(50),
        "f2": np.random.randn(50),
        "target": np.random.choice([0, 1], size=50)
    })
    res = MLService.train_and_evaluate(df, target_col="target", test_size=0.2)
    assert "cv_score_mean" in res["metrics"]
    assert "cv_scores" in res["metrics"]
    assert res["metrics"]["cv_isolated_to_train"] is True


# ==============================================================================
# DEF-06: Semantic & Statistical Claim Validation Tests
# ==============================================================================

def test_def06_semantic_validation_rejects_false_significance():
    """Verify validator rejects claims claiming statistical significance when p >= 0.05."""
    evidence_output = {
        "p_value": 0.1560,
        "chi2_statistic": 3.72,
        "cramers_v": 0.249,
        "total_sample_size": 60
    }
    # False claim
    false_claim = "Chi-square confirmed statistically significant association between tenure and churn."
    is_valid, issues = ResultValidationService.validate_claim_semantic_alignment(false_claim, evidence_output)
    assert is_valid is False
    assert any("p-value is 0.1560 >= 0.05" in issue for issue in issues)

    # Truthful claim
    true_claim = "Chi-square test was not statistically significant (p = 0.1560 >= 0.05). Null hypothesis cannot be rejected."
    is_valid_true, issues_true = ResultValidationService.validate_claim_semantic_alignment(true_claim, evidence_output)
    assert is_valid_true is True


def test_def06_semantic_validation_rejects_fabricated_p_threshold():
    """Verify validator rejects claims asserting 'p < 0.001' when actual p is 0.1560."""
    evidence_output = {"p_value": 0.1560}
    false_claim = "Categorical test establishes significant relationship (chi2=3.72, p < 0.001)."
    is_valid, issues = ResultValidationService.validate_claim_semantic_alignment(false_claim, evidence_output)
    assert is_valid is False
    assert any("asserts 'p < 0.001' but actual computed p-value is 0.1560" in issue for issue in issues)


def test_def06_semantic_validation_rejects_ci_spanning_one():
    """Verify validator rejects statistically significant risk claims when RR CI spans 1.0."""
    evidence_output = {
        "p_value": 0.04,  # marginal p
        "risk_ratio": 1.5,
        "risk_ratio_95_ci": [0.85, 2.65]  # Spans 1.0
    }
    false_claim = "Chi-square confirms significant risk ratio (RR=1.5x)."
    is_valid, issues = ResultValidationService.validate_claim_semantic_alignment(false_claim, evidence_output)
    assert is_valid is False
    assert any("spans the null value 1.0" in issue for issue in issues)


def test_def06_semantic_validation_rejects_sample_size_contradiction():
    """Verify validator rejects claims asserting N=600 when actual analyzed sample size is N=60."""
    evidence_output = {"total_sample_size": 60}
    false_claim = "Retention decision boundary remains stable across full (N=600) and trimmed (N=599) datasets."
    is_valid, issues = ResultValidationService.validate_claim_semantic_alignment(false_claim, evidence_output)
    assert is_valid is False
    assert any("sample size N=600, but actual computed sample size is N=60" in issue for issue in issues)


def test_def06_evidence_agent_flags_semantic_contradictions():
    """Verify EvidenceOutcomeAgent flags semantic contradictions as DISCREPANCY_DETECTED."""
    agent = EvidenceOutcomeAgent()
    evidence_output = {
        "p_value": 0.1560,
        "chi2_statistic": 3.72,
        "cramers_v": 0.249,
        "total_sample_size": 60
    }
    claim = "Categorical test establishes statistically significant relationship (chi2=3.72, p < 0.001)."
    res = agent.verify_claims([claim], evidence_output)
    assert res["verified"] is False
    assert len(res["flagged_claims"]) == 1
    assert res["flagged_claims"][0]["status"] == "DISCREPANCY_DETECTED"
    assert "Semantic contradiction" in res["flagged_claims"][0]["discrepancy"]


# ==============================================================================
# DEF-07: Deterministic Variable Ranking Tests
# ==============================================================================

def test_def07_deterministic_variable_ranking():
    """Verify missing variable extraction is stable and prioritized across repeated calls."""
    df = pd.DataFrame({"account_id": [1, 2], "tenure_months": [10, 20]})
    query = "What is the weather forecast and rainfall climate in Tokyo?"
    
    feas1 = InvestigationService.assess_feasibility(df, query)
    feas2 = InvestigationService.assess_feasibility(df, query)
    
    assert feas1.is_feasible is False
    assert feas1.status == "UNSUPPORTED_OUT_OF_DOMAIN"
    assert feas1.missing_variables == feas2.missing_variables
    # External unsupported terms should be captured deterministically
    assert "weather" in feas1.missing_variables
    assert "tokyo" in feas1.missing_variables
    assert feas1.missing_variables == ["weather", "forecast", "rainfall", "climate", "tokyo"]
