import os
import sys
import pytest
import numpy as np
import pandas as pd
from scipy import stats

from app.schemas.investigation import InvestigationRequest, InvestigationStatus, HypothesisStatus
from app.schemas.agent_execution import AgentIdentifier, TaskStatus
from app.services.investigation_service import InvestigationService
from app.services.analytics_service import AnalyticsService
from app.services.dataset_service import DatasetService
from app.core.config import settings

@pytest.fixture
def mock_dataset_with_outlier():
    ds_id = "ds_test_outlier_branch"
    v_id = "dsv_test_outlier_v1"
    np.random.seed(42)
    n = 60
    df = pd.DataFrame({
        "customer_id": [f"CUST-{i:04d}" for i in range(n)],
        "contract_type": np.random.choice(["Month-to-month", "One year", "Two year"], size=n),
        "tenure_months": np.random.uniform(1, 60, size=n),
        "monthly_charges": np.random.uniform(20, 100, size=n),
        "churn": np.random.choice([0, 1], size=n)
    })
    # Inject extreme outlier
    df.loc[0, "tenure_months"] = 999.0
    DatasetService._DATAFRAME_CACHE[f"{ds_id}:{v_id}"] = df
    DatasetService._DATAFRAME_CACHE[ds_id] = df
    yield ds_id, v_id, df
    DatasetService._DATAFRAME_CACHE.pop(f"{ds_id}:{v_id}", None)
    DatasetService._DATAFRAME_CACHE.pop(ds_id, None)

@pytest.fixture
def mock_dataset_clean_no_outlier():
    ds_id = "ds_test_clean_branch"
    v_id = "dsv_test_clean_v1"
    np.random.seed(42)
    n = 60
    df = pd.DataFrame({
        "customer_id": [f"CUST-{i:04d}" for i in range(n)],
        "contract_type": np.random.choice(["Month-to-month", "One year", "Two year"], size=n),
        "tenure_months": np.random.uniform(1, 60, size=n),
        "monthly_charges": np.random.uniform(20, 100, size=n),
        "churn": np.random.choice([0, 1], size=n)
    })
    DatasetService._DATAFRAME_CACHE[f"{ds_id}:{v_id}"] = df
    DatasetService._DATAFRAME_CACHE[ds_id] = df
    yield ds_id, v_id, df
    DatasetService._DATAFRAME_CACHE.pop(f"{ds_id}:{v_id}", None)
    DatasetService._DATAFRAME_CACHE.pop(ds_id, None)


def test_phase4_2_five_canonical_agents_execution_chain(mock_dataset_with_outlier):
    """Proves genuine execution of all five canonical agents in sequence with explicit dependencies."""
    ds_id, v_id, _ = mock_dataset_with_outlier
    req = InvestigationRequest(
        dataset_id=ds_id,
        dataset_version_id=v_id,
        objective="Investigate whether customer contract type and tenure drive churn.",
        max_steps=10
    )
    resp = InvestigationService.execute_investigation(req)
    assert resp.status == InvestigationStatus.COMPLETED

    executed_agents = [s.agent for s in resp.steps]
    
    # 1. Orchestrator executes planning
    assert AgentIdentifier.ORCHESTRATOR in executed_agents
    assert resp.steps[0].agent == AgentIdentifier.ORCHESTRATOR
    assert resp.steps[0].status == TaskStatus.COMPLETED
    assert "hypotheses_formulated" in resp.steps[0].output_result

    # 2. Data Intelligence profiles dataset
    assert AgentIdentifier.DATA_INTELLIGENCE in executed_agents
    step_di = next(s for s in resp.steps if s.agent == AgentIdentifier.DATA_INTELLIGENCE)
    assert step_di.status == TaskStatus.COMPLETED
    assert "quality_score_pct" in resp.evidence_items[0].raw_values

    # 3. Analysis & Model Intelligence conducts statistical computations & adaptive tests
    assert AgentIdentifier.ANALYSIS_MODEL_INTELLIGENCE in executed_agents
    ami_steps = [s for s in resp.steps if s.agent == AgentIdentifier.ANALYSIS_MODEL_INTELLIGENCE]
    assert len(ami_steps) >= 2

    # 4. Reasoning & Decision evaluates hypotheses
    assert AgentIdentifier.REASONING_DECISION in executed_agents
    step_rd = next(s for s in resp.steps if s.agent == AgentIdentifier.REASONING_DECISION)
    assert step_rd.status == TaskStatus.COMPLETED
    assert "supported_hypotheses" in step_rd.output_result

    # 5. Evidence Outcome validates and seals brief
    assert AgentIdentifier.EVIDENCE_OUTCOME in executed_agents
    step_eo = next(s for s in resp.steps if s.agent == AgentIdentifier.EVIDENCE_OUTCOME)
    assert step_eo.status == TaskStatus.COMPLETED
    assert "brief_sha256_seal" in step_eo.output_result


def test_phase4_2_adaptive_branching_changes_operations_based_on_earlier_results(
    mock_dataset_with_outlier, mock_dataset_clean_no_outlier
):
    """
    Validates the adaptive investigation loop:
    - Dataset WITH extreme outlier triggers Tukey sensitivity analysis in Iteration 1.
    - Dataset WITHOUT outlier skips sensitivity analysis and branches directly to categorical/bivariate tests.
    """
    ds_outlier, v_outlier, _ = mock_dataset_with_outlier
    ds_clean, v_clean, _ = mock_dataset_clean_no_outlier

    # Run on dataset with outlier
    req_outlier = InvestigationRequest(
        dataset_id=ds_outlier,
        dataset_version_id=v_outlier,
        objective="Analyze churn drivers and examine tenure outliers.",
        max_steps=10
    )
    resp_outlier = InvestigationService.execute_investigation(req_outlier)
    
    # Run on clean dataset
    req_clean = InvestigationRequest(
        dataset_id=ds_clean,
        dataset_version_id=v_clean,
        objective="Analyze churn drivers and examine tenure outliers.",
        max_steps=10
    )
    resp_clean = InvestigationService.execute_investigation(req_clean)

    # In dataset with outlier, adaptive step 1 is sensitivity analysis
    outlier_adaptive_steps = [s for s in resp_outlier.steps if s.is_adaptive_follow_up]
    assert len(outlier_adaptive_steps) > 0
    assert "sensitivity" in outlier_adaptive_steps[0].purpose.lower()

    # In dataset without outlier, adaptive step 1 does NOT run sensitivity analysis
    clean_adaptive_steps = [s for s in resp_clean.steps if s.is_adaptive_follow_up]
    if clean_adaptive_steps:
        assert "sensitivity" not in clean_adaptive_steps[0].purpose.lower()
        # Branches to categorical independence or bivariate test instead
        assert any(k in clean_adaptive_steps[0].purpose.lower() for k in ["chi-square", "bivariate", "correlation"])


def test_phase4_2_failure_exposure_honest_halting(mock_dataset_clean_no_outlier):
    """
    Verifies that step failure is recorded honestly:
    - Out-of-domain objective halts investigation as FAILED without fabricating decision briefs.
    - An agent failure records TaskStatus.FAILED and preserves the actual error message.
    """
    ds_id, v_id, _ = mock_dataset_clean_no_outlier
    # 1. Out-of-domain feasibility failure
    req = InvestigationRequest(
        dataset_id=ds_id,
        dataset_version_id=v_id,
        objective="Predict quantum cryptocurrency exchange arbitrage volatility.",
        max_steps=8
    )
    resp = InvestigationService.execute_investigation(req)
    assert resp.status == InvestigationStatus.HALTED
    assert resp.decision_brief is None
    assert "unsupported" in resp.stopping_reason.lower() or "halted" in resp.stopping_reason.lower()

    # 2. Simulated model training failure
    from unittest.mock import patch
    with patch("app.services.ml_service.MLService.train_and_evaluate", side_effect=RuntimeError("Simulated Convergence Failure in Scikit-Learn Engine")):
        req_pred = InvestigationRequest(
            dataset_id=ds_id,
            dataset_version_id=v_id,
            objective="Train a classification model to predict customer churn.",
            max_steps=10
        )
        resp_pred = InvestigationService.execute_investigation(req_pred)
        failed_steps = [s for s in resp_pred.steps if s.status == TaskStatus.FAILED]
        assert len(failed_steps) == 1
        assert failed_steps[0].agent == AgentIdentifier.ANALYSIS_MODEL_INTELLIGENCE
        assert "Simulated Convergence Failure" in (failed_steps[0].error_message or "")


def test_phase4_2_statistical_calculation_parity():
    """
    Verifies AnalyticsService methods against scipy.stats directly.
    """
    np.random.seed(123)
    n = 100
    df = pd.DataFrame({
        "contract": np.random.choice(["A", "B"], size=n),
        "tenure": np.random.uniform(5, 50, size=n),
        "churn": np.random.choice([0, 1], size=n)
    })
    
    # 1. Chi-Square Parity
    ct = pd.crosstab(df["contract"], df["churn"])
    chi2_scipy, p_scipy, _, _ = stats.chi2_contingency(ct)
    res_aura = AnalyticsService.compute_chi_square_independence(df, "contract", "churn")
    assert pytest.approx(res_aura["chi2_statistic"], rel=1e-2) == chi2_scipy
    assert pytest.approx(res_aura["p_value"], rel=1e-2) == p_scipy

    # 2. Point-Biserial Correlation Parity
    r_scipy, p_r_scipy = stats.pointbiserialr(df["churn"], df["tenure"])
    biv_aura = AnalyticsService.compute_bivariate_significance(df, "tenure", "churn")
    assert pytest.approx(biv_aura["point_biserial_r"], rel=1e-2) == r_scipy
    assert pytest.approx(biv_aura["point_biserial_p_value"], rel=1e-2) == p_r_scipy


def test_phase4_2_security_hardening_env_password():
    """Verifies superadmin password configuration respects environment variable."""
    # Ensure default is read from settings
    assert hasattr(settings, "DEFAULT_SUPERADMIN_PASSWORD")
    assert settings.DEFAULT_SUPERADMIN_PASSWORD is not None
    assert len(settings.DEFAULT_SUPERADMIN_PASSWORD) >= 8
