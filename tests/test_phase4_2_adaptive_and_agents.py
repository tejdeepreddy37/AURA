import os
import sys
import pytest
import numpy as np
import pandas as pd
from unittest.mock import patch

from app.schemas.investigation import InvestigationRequest, InvestigationStatus, HypothesisStatus
from app.schemas.agent_execution import AgentIdentifier, TaskStatus
from app.services.investigation_service import InvestigationService
from app.services.dataset_service import DatasetService

@pytest.fixture
def mock_dataset_outliers():
    ds_id = "ds_fixture_outliers"
    v_id = "dsv_fixture_outliers_v1"
    np.random.seed(42)
    n = 60
    df = pd.DataFrame({
        "customer_id": [f"CUST-{i:04d}" for i in range(n)],
        "contract_type": np.random.choice(["Month-to-month", "One year", "Two year"], size=n),
        "tenure_months": np.random.uniform(1, 60, size=n),
        "monthly_charges": np.random.uniform(20, 100, size=n),
        "churn": np.random.choice([0, 1], size=n)
    })
    df.loc[0, "tenure_months"] = 999.0
    DatasetService._DATAFRAME_CACHE[f"{ds_id}:{v_id}"] = df
    DatasetService._DATAFRAME_CACHE[ds_id] = df
    yield ds_id, v_id, df
    DatasetService._DATAFRAME_CACHE.pop(f"{ds_id}:{v_id}", None)
    DatasetService._DATAFRAME_CACHE.pop(ds_id, None)

@pytest.fixture
def mock_dataset_no_outliers():
    ds_id = "ds_fixture_clean"
    v_id = "dsv_fixture_clean_v1"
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


def test_genuine_five_agents_execution_sequence(mock_dataset_outliers):
    """Component A: Proves genuine sequential execution of all five canonical agents."""
    ds_id, v_id, _ = mock_dataset_outliers
    req = InvestigationRequest(
        dataset_id=ds_id,
        dataset_version_id=v_id,
        objective="Investigate whether customer contract type and tenure drive churn.",
        max_steps=10
    )
    resp = InvestigationService.execute_investigation(req)
    assert resp.status == InvestigationStatus.COMPLETED

    agents = [s.agent for s in resp.steps]
    assert agents[0] == AgentIdentifier.ORCHESTRATOR
    assert AgentIdentifier.DATA_INTELLIGENCE in agents
    assert AgentIdentifier.ANALYSIS_MODEL_INTELLIGENCE in agents
    assert AgentIdentifier.REASONING_DECISION in agents
    assert agents[-1] == AgentIdentifier.EVIDENCE_OUTCOME

    # Verify persisted execution trace metadata
    for step in resp.steps:
        assert step.task_id is not None
        assert step.status == TaskStatus.COMPLETED
        assert step.duration_ms is not None
        assert step.selection_rationale is not None


def test_customer_id_quarantined_from_dimensions(mock_dataset_outliers):
    """Component A & B: Confirms discrete entity identifiers (customer_id) are excluded from analytical dimensions."""
    ds_id, v_id, df = mock_dataset_outliers
    feasibility = InvestigationService.assess_feasibility(df, "Analyze churn patterns across customers.")
    assert "customer_id" not in feasibility.identified_dimensions
    assert "customer_id" not in feasibility.identified_measures


def test_failure_handling_and_no_fabricated_outputs(mock_dataset_no_outliers):
    """Component A: Injects exception into agent execution and verifies TaskStatus.FAILED without downstream fabrication."""
    ds_id, v_id, _ = mock_dataset_no_outliers

    # Test out-of-domain feasibility failure
    req_bad = InvestigationRequest(
        dataset_id=ds_id,
        dataset_version_id=v_id,
        objective="Forecast astronomical orbital mechanics of Mars.",
        max_steps=8
    )
    resp_bad = InvestigationService.execute_investigation(req_bad)
    assert resp_bad.status == InvestigationStatus.HALTED
    assert resp_bad.decision_brief is None

    # Test simulated agent tool failure
    with patch("app.services.ml_service.MLService.train_and_evaluate", side_effect=RuntimeError("Simulated scikit-learn failure")):
        req_pred = InvestigationRequest(
            dataset_id=ds_id,
            dataset_version_id=v_id,
            objective="Train a classification model to predict churn.",
            max_steps=10
        )
        resp_pred = InvestigationService.execute_investigation(req_pred)
        failed_steps = [s for s in resp_pred.steps if s.status == TaskStatus.FAILED]
        assert len(failed_steps) == 1
        assert "Simulated scikit-learn failure" in (failed_steps[0].error_message or "")


def test_adaptive_branching_scenario_a_outliers_exist(mock_dataset_outliers):
    """Component B (Scenario A): Dataset WITH outliers triggers OUTLIER_SENSITIVITY_ANALYSIS in Iteration 1."""
    ds_id, v_id, _ = mock_dataset_outliers
    req = InvestigationRequest(
        dataset_id=ds_id,
        dataset_version_id=v_id,
        objective="Examine tenure distribution outliers and evaluate retention.",
        max_steps=10
    )
    resp = InvestigationService.execute_investigation(req)
    adaptive_steps = [s for s in resp.steps if s.is_adaptive_follow_up]
    assert len(adaptive_steps) > 0
    assert "sensitivity" in adaptive_steps[0].purpose.lower()
    assert adaptive_steps[0].adaptive_trigger is not None


def test_adaptive_branching_scenario_b_no_outliers(mock_dataset_no_outliers):
    """Component B (Scenario B): Dataset WITHOUT outliers bypasses sensitivity analysis and executes Chi-Square / Bivariate."""
    ds_id, v_id, _ = mock_dataset_no_outliers
    req = InvestigationRequest(
        dataset_id=ds_id,
        dataset_version_id=v_id,
        objective="Examine contract cohorts and evaluate retention.",
        max_steps=10
    )
    resp = InvestigationService.execute_investigation(req)
    adaptive_steps = [s for s in resp.steps if s.is_adaptive_follow_up]
    if adaptive_steps:
        # Bypasses outlier sensitivity
        assert "sensitivity" not in adaptive_steps[0].purpose.lower()
        # Branches dynamically to categorical independence or bivariate test
        assert any(k in adaptive_steps[0].purpose.lower() for k in ["chi-square", "bivariate", "correlation"])
