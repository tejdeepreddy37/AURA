"""
Test Suite: Natural Language Query & Multi-Agent Orchestration DAG
"""
import pytest
import pandas as pd
import numpy as np
from app.services.agents.orchestrator_agent import OrchestratorAgent
from app.schemas.agent_execution import TaskStatus, AgentIdentifier


@pytest.fixture
def ecommerce_df():
    np.random.seed(42)
    n = 60
    return pd.DataFrame({
        "order_id": [f"ID_{i}" for i in range(n)],
        "category": np.random.choice(["Laptops", "Phones", "Accessories"], n),
        "revenue": np.random.uniform(100.0, 1500.0, n),
        "is_returned": np.random.choice([0, 1], n),
    })


def test_targeted_query_orchestration(ecommerce_df):
    """If user asks a descriptive question, Orchestrator executes aggregation and skips ML."""
    orchestrator = OrchestratorAgent()
    query = "Which product category has the highest revenue?"

    response = orchestrator.execute_workflow(
        df=ecommerce_df,
        objective=query,
        dataset_id="ds_test_123",
        version_id="dsv_test_123",
        auto_all=False,
    )

    assert response.plan.status == TaskStatus.COMPLETED
    assert len(response.answer) > 10
    assert "revenue" in response.answer.lower() or "category" in response.answer.lower()

    # Verify that Orchestrator planning step is explicitly recorded at Step 0
    assert response.plan.steps[0].agent == AgentIdentifier.ORCHESTRATOR
    assert response.plan.steps[0].tool_name.value == "plan_workflow"
    assert response.plan.steps[0].status == TaskStatus.COMPLETED

    # Verify that model training step was SKIPPED because query didn't ask for ML
    agents_executed = [s.agent for s in response.plan.steps]
    assert AgentIdentifier.ORCHESTRATOR in agents_executed
    assert AgentIdentifier.DATA_INTELLIGENCE in agents_executed
    assert AgentIdentifier.ANALYSIS_MODEL_INTELLIGENCE in agents_executed
    assert AgentIdentifier.REASONING_DECISION in agents_executed
    assert AgentIdentifier.EVIDENCE_OUTCOME in agents_executed

    # Verify dependency DAG link: step 1 depends on step 0
    step_0_id = response.plan.steps[0].task_id
    assert step_0_id in response.plan.steps[1].dependencies

    trained_models = [s for s in response.plan.steps if s.tool_name.value == "train_model"]
    assert len(trained_models) == 0  # Not unnecessarily trained!


def test_predictive_query_orchestration(ecommerce_df):
    """If user asks for a predictive model, Orchestrator includes ML step."""
    orchestrator = OrchestratorAgent()
    query = "Train a model to predict is_returned"

    response = orchestrator.execute_workflow(
        df=ecommerce_df,
        objective=query,
        dataset_id="ds_test_456",
        version_id="dsv_test_456",
        auto_all=False,
    )

    assert response.plan.status == TaskStatus.COMPLETED
    assert response.plan.steps[0].agent == AgentIdentifier.ORCHESTRATOR
    assert response.plan.steps[0].tool_name.value == "plan_workflow"

    trained_models = [s for s in response.plan.steps if s.tool_name.value == "train_model"]
    assert len(trained_models) == 1
    assert trained_models[0].status == TaskStatus.COMPLETED
    assert response.model_summary is not None
    assert "metrics" in response.model_summary


def test_out_of_domain_query_guardrail(ecommerce_df):
    """If user asks an unsupportable out-of-domain question, Orchestrator handles it with honest boundary notice."""
    orchestrator = OrchestratorAgent()
    query = "What is the weather in Tokyo tomorrow?"

    response = orchestrator.execute_workflow(
        df=ecommerce_df,
        objective=query,
        dataset_id="ds_test_789",
        version_id="dsv_test_789",
        auto_all=False,
    )

    assert response.plan.status == TaskStatus.COMPLETED
    assert "outside the scope of analytical data intelligence" in response.answer.lower()
    # Model should not have been trained
    trained_models = [s for s in response.plan.steps if s.tool_name.value == "train_model"]
    assert len(trained_models) == 0
