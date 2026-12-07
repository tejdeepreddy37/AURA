"""
AURA Mission 6: Adaptive Investigation Engine Test Suite
Comprehensive verification covering:
1. AnalyticalStepExecutor: real computation, parameter validation, and unsupported rejection
2. Identifier Quarantine & Data Leakage Guards
3. EvidenceEvaluationEngine: quality scoring, uncertainty, and contradiction detection
4. InvestigationStoppingController: sufficient evidence, budget, no-progress, and cancellation
5. AdaptiveDecisionEngine: evidence-driven next steps and 13-field causality traces
6. PlanRevisionEngine: versioned plan mutations and DAG revalidation
7. InvestigationSynthesisEngine: evidence-grounded briefs without hallucination
8. End-to-End Real Investigations Across Domains (Customer Churn, Agriculture, etc.)
9. REST API Integration (/adaptive/start, /evidence-ledger, /synthesis, /pause, /resume)
10. Determinism & Cryptographic Reproducibility
"""
import pytest
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from app.schemas.agent_execution import AgentIdentifier
from app.schemas.investigation import (
    InvestigationStatus,
    InvestigationRequest,
    InvestigationResponse,
    InvestigationStateTransition,
)
from app.schemas.analytical_plan import (
    AnalyticalPlan,
    AnalyticalPlanStep,
    MethodCategory,
    StepStatus,
    PlanStatus,
    ExecutionReadinessStatus,
    DependencyGraph,
)
from app.schemas.adaptive_investigation import (
    ExecutionState,
    EvidenceClassification,
    AdaptiveDecisionType,
    StoppingReason,
    MethodExecutionRecord,
    EvidenceQualityScore,
    EvaluatedEvidenceItem,
    AdaptiveDecision,
    PlanRevision,
    StoppingAssessment,
)
from app.services.adaptive_investigation_engine import (
    AnalyticalStepExecutor,
    EvidenceEvaluationEngine,
    InvestigationStoppingController,
    AdaptiveDecisionEngine,
    PlanRevisionEngine,
    InvestigationSynthesisEngine,
    AdaptiveInvestigationEngine,
)
from app.services.dataset_service import DatasetService
from app.services.dataset_intelligence_service import DatasetIntelligenceService
from app.services.question_understanding_service import QuestionUnderstandingService
from app.services.analytical_planning_service import AnalyticalPlanningService
from app.services.investigation_service import InvestigationService
from app.main import app


def make_plan_step(**kwargs) -> AnalyticalPlanStep:
    defaults = {
        "expected_output": "Computed statistical metrics and validation artifacts",
        "selection_rationale": "Selected based on dataset profile and objective alignment",
    }
    defaults.update(kwargs)
    return AnalyticalPlanStep(**defaults)


# ==============================================================================
# Domain Data Fixtures
# ==============================================================================

@pytest.fixture
def customer_df() -> pd.DataFrame:
    np.random.seed(42)
    n = 200
    return pd.DataFrame({
        "customer_id": [f"cust_{i:04d}" for i in range(n)],
        "monthly_charges": np.random.uniform(20.0, 120.0, size=n),
        "total_charges": np.random.uniform(100.0, 3000.0, size=n),
        "tenure_months": np.random.randint(1, 72, size=n),
        "contract_type": np.random.choice(["Month-to-month", "One year", "Two year"], size=n),
        "churn": np.random.choice([0, 1], size=n, p=[0.75, 0.25])
    })

@pytest.fixture
def agriculture_df() -> pd.DataFrame:
    np.random.seed(42)
    n = 120
    return pd.DataFrame({
        "plot_id": [f"plot_{i:03d}" for i in range(n)],
        "crop_yield": np.random.normal(45.0, 8.0, size=n),
        "rainfall_mm": np.random.uniform(300.0, 1200.0, size=n),
        "fertilizer_kg": np.random.uniform(50.0, 300.0, size=n),
        "soil_ph": np.random.normal(6.5, 0.5, size=n)
    })

@pytest.fixture
def financial_df() -> pd.DataFrame:
    np.random.seed(42)
    n = 250
    return pd.DataFrame({
        "transaction_id": [f"tx_{i:06d}" for i in range(n)],
        "account_num": [f"acc_{np.random.randint(100, 200)}" for _ in range(n)],
        "amount_usd": np.random.exponential(150, size=n) + 1.0,
        "account_balance": np.random.uniform(500, 50000, size=n),
        "merchant_category": np.random.choice(["Retail", "Grocery", "Travel", "Utility"], size=n),
        "is_fraud": np.random.choice([0, 1], size=n, p=[0.96, 0.04])
    })


# ==============================================================================
# 1. Step Executor Real Calculation Tests
# ==============================================================================

def test_step_executor_descriptive_distribution(customer_df):
    step = make_plan_step(
        step_id="plan_s1",
        step_order=1,
        title="Distribution of Monthly Charges",
        objective="Compute spread parameters",
        method_id="DESCRIPTIVE_DISTRIBUTION",
        method_name="Univariate Spread",
        method_category=MethodCategory.DISTRIBUTION,
        target_variable="monthly_charges",
        feature_variables=[],
    )
    rec = AnalyticalStepExecutor.execute_step(
        step=step, df=customer_df, investigation_id="inv_test",
        plan_id="plan_test", dataset_id="ds_test", dataset_version_id="dsv_test"
    )

    assert rec.execution_state == ExecutionState.SUCCESS
    assert rec.is_valid is True
    assert "mean" in rec.output_result
    assert "median" in rec.output_result
    assert "iqr" in rec.output_result
    assert rec.duration_ms >= 0.0


def test_step_executor_point_biserial(customer_df):
    step = make_plan_step(
        step_id="plan_s2",
        step_order=2,
        title="Bivariate Significance",
        objective="Test tenure vs churn",
        method_id="POINT_BISERIAL_CORRELATION",
        method_name="Point-Biserial Correlation",
        method_category=MethodCategory.ASSOCIATION,
        target_variable="churn",
        feature_variables=["tenure_months"],
    )
    rec = AnalyticalStepExecutor.execute_step(
        step=step, df=customer_df, investigation_id="inv_test",
        plan_id="plan_test", dataset_id="ds_test", dataset_version_id="dsv_test"
    )

    assert rec.execution_state == ExecutionState.SUCCESS
    assert "point_biserial_r" in rec.output_result
    assert "point_biserial_p_value" in rec.output_result
    assert "cohens_d" in rec.output_result


def test_step_executor_supervised_classification(customer_df):
    step = make_plan_step(
        step_id="plan_s3",
        step_order=3,
        title="Holdout Classification",
        objective="Predict churn",
        method_id="SUPERVISED_CLASSIFICATION",
        method_name="Holdout Classification Pipeline",
        method_category=MethodCategory.PREDICTIVE_CLASSIFICATION,
        target_variable="churn",
        feature_variables=["monthly_charges", "tenure_months"],
        quarantined_variables=["customer_id"],
    )
    rec = AnalyticalStepExecutor.execute_step(
        step=step, df=customer_df, investigation_id="inv_test",
        plan_id="plan_test", dataset_id="ds_test", dataset_version_id="dsv_test"
    )

    assert rec.execution_state == ExecutionState.SUCCESS
    assert "metrics" in rec.output_result
    assert "accuracy" in rec.output_result["metrics"]
    assert "customer_id" not in rec.inputs["features"]


def test_step_executor_supervised_regression(agriculture_df):
    step = make_plan_step(
        step_id="plan_s1",
        step_order=1,
        title="Holdout Regression",
        objective="Predict crop yield",
        method_id="SUPERVISED_REGRESSION",
        method_name="Holdout Regression Pipeline",
        method_category=MethodCategory.PREDICTIVE_REGRESSION,
        target_variable="crop_yield",
        feature_variables=["rainfall_mm", "fertilizer_kg"],
        quarantined_variables=["plot_id"],
    )
    rec = AnalyticalStepExecutor.execute_step(
        step=step, df=agriculture_df, investigation_id="inv_test",
        plan_id="plan_test", dataset_id="ds_test", dataset_version_id="dsv_test"
    )

    assert rec.execution_state == ExecutionState.SUCCESS
    assert "metrics" in rec.output_result
    assert "r2_score" in rec.output_result["metrics"]
    assert "plot_id" not in rec.inputs["features"]


# ==============================================================================
# 2. Unsupported Method & Identifier Quarantine Tests
# ==============================================================================

def test_step_executor_unsupported_method_rejection(customer_df):
    unsupported_steps = [
        ("KMEANS_UNSUPERVISED_CLUSTERING", MethodCategory.SEGMENTATION),
        ("ARIMA_PROPHET_FORECASTING", MethodCategory.TEMPORAL_TREND),
        ("CAUSAL_DAG_DO_CALCULUS", MethodCategory.CAUSAL),
    ]
    for mid, cat in unsupported_steps:
        step = make_plan_step(
            step_id="plan_s_unsupp",
            step_order=1,
            title="Unsupported Test",
            objective="Test unsupported rejection",
            method_id=mid,
            method_name="Unsupported Method",
            method_category=cat,
            target_variable="churn",
        )
        rec = AnalyticalStepExecutor.execute_step(
            step=step, df=customer_df, investigation_id="inv_test",
            plan_id="plan_test", dataset_id="ds_test", dataset_version_id="dsv_test"
        )
        assert rec.execution_state == ExecutionState.FAILED
        assert rec.is_valid is False
        assert len(rec.errors) > 0


def test_step_executor_identifier_quarantine_blocking(financial_df):
    step = make_plan_step(
        step_id="plan_s_id",
        step_order=1,
        title="Target on Identifier",
        objective="Model transaction ID",
        method_id="SUPERVISED_CLASSIFICATION",
        method_name="Holdout Classification Pipeline",
        method_category=MethodCategory.PREDICTIVE_CLASSIFICATION,
        target_variable="transaction_id",
        feature_variables=["amount_usd"],
        quarantined_variables=["transaction_id", "account_num"],
    )
    rec = AnalyticalStepExecutor.execute_step(
        step=step, df=financial_df, investigation_id="inv_test",
        plan_id="plan_test", dataset_id="ds_test", dataset_version_id="dsv_test"
    )
    assert rec.execution_state == ExecutionState.BLOCKED
    assert rec.is_valid is False
    assert any("quarantined" in e.lower() for e in rec.errors)


# ==============================================================================
# 3. Evidence Evaluation Engine Tests
# ==============================================================================

def test_evidence_evaluator_validity_and_quality(customer_df):
    step = make_plan_step(
        step_id="plan_s1",
        step_order=1,
        title="Point-Biserial Test",
        objective="Test correlation",
        method_id="POINT_BISERIAL_CORRELATION",
        method_name="Point-Biserial Correlation",
        method_category=MethodCategory.ASSOCIATION,
        target_variable="churn",
        feature_variables=["tenure_months"],
    )
    rec = AnalyticalStepExecutor.execute_step(
        step=step, df=customer_df, investigation_id="inv_test",
        plan_id="plan_test", dataset_id="ds_test", dataset_version_id="dsv_test"
    )
    evaluated, contradiction = EvidenceEvaluationEngine.evaluate_execution(
        record=rec, step=step, question="Does tenure predict churn?", prior_evidence=[]
    )

    assert evaluated.classification == EvidenceClassification.ASSOCIATIONAL
    assert evaluated.quality.quality_rating in ["HIGH", "MODERATE"]
    assert evaluated.quality.effect_size_observed is not None
    assert len(evaluated.sha256_seal) == 64
    assert contradiction is None


def test_evidence_evaluator_contradiction_detection(customer_df):
    # Construct a prior evidence with strong positive association
    prior_evi = EvaluatedEvidenceItem(
        evidence_id="evi_prior",
        investigation_id="inv_test",
        source_step_id="plan_s1",
        source_method_id="POINT_BISERIAL_CORRELATION",
        claim="Tenure exhibits strong association r=0.65",
        classification=EvidenceClassification.ASSOCIATIONAL,
        quality=EvidenceQualityScore(
            sample_size=200,
            sample_size_valid=True,
            assumptions_met=True,
            effect_size_observed=0.65,
            uncertainty_quantified=True,
            quality_rating="HIGH",
        ),
        relevance_to_question="Prior test",
        answered_objectives=["association"],
        raw_values={"r": 0.65},
        limitations=[],
        sha256_seal="seal123",
    )

    # Now simulate a regression step with R2 = 0.01 (collapsing model)
    step = make_plan_step(
        step_id="plan_s2",
        step_order=2,
        title="Regression Test",
        objective="Explain variance",
        method_id="SUPERVISED_REGRESSION",
        method_name="Supervised Holdout Regression Pipeline",
        method_category=MethodCategory.PREDICTIVE_REGRESSION,
        target_variable="churn",
        feature_variables=["tenure_months"],
    )
    rec = MethodExecutionRecord(
        execution_id="exec_reg",
        investigation_id="inv_test",
        plan_id="plan_test",
        step_id="plan_s2",
        method_id="SUPERVISED_REGRESSION",
        method_name="Regression",
        category=MethodCategory.PREDICTIVE_REGRESSION,
        dataset_id="ds_test",
        dataset_version_id="dsv_test",
        inputs={},
        execution_state=ExecutionState.SUCCESS,
        output_result={"holdout_test_metrics": {"r2": 0.01, "rmse": 0.4}, "target_column": "churn", "sample_size": 200},
        duration_ms=15.0,
        is_valid=True,
    )

    evaluated, contradiction = EvidenceEvaluationEngine.evaluate_execution(
        record=rec, step=step, question="Test query", prior_evidence=[prior_evi]
    )

    assert evaluated.classification == EvidenceClassification.CONTRADICTORY
    assert contradiction is not None
    assert "Contradiction detected" in contradiction


# ==============================================================================
# 4. Investigation Stopping Controller Tests
# ==============================================================================

def test_stopping_controller_sufficient_evidence():
    evi = EvaluatedEvidenceItem(
        evidence_id="evi_1", investigation_id="inv_1", source_step_id="s1",
        source_method_id="KPIS", claim="Baseline verified",
        classification=EvidenceClassification.DESCRIPTIVE,
        quality=EvidenceQualityScore(sample_size=100, quality_rating="HIGH"),
        relevance_to_question="Q1", raw_values={}, limitations=[], sha256_seal="seal1"
    )
    assessment = InvestigationStoppingController.evaluate_stopping(
        completed_step_count=3,
        max_budget=10,
        evidence_items=[evi],
        consecutive_no_progress=0,
        unexecuted_steps=[],  # no steps left
    )
    assert assessment.should_stop is True
    assert assessment.primary_reason == StoppingReason.SUFFICIENT_EVIDENCE


def test_stopping_controller_budget_exhaustion():
    step_remaining = make_plan_step(
        step_id="s4", step_order=4, title="Step 4", objective="O4",
        method_id="ANOVA", method_name="Anova", method_category=MethodCategory.GROUP_COMPARISON
    )
    assessment = InvestigationStoppingController.evaluate_stopping(
        completed_step_count=5,
        max_budget=5,  # budget reached
        evidence_items=[],
        consecutive_no_progress=0,
        unexecuted_steps=[step_remaining],
    )
    assert assessment.should_stop is True
    assert assessment.primary_reason == StoppingReason.BUDGET_EXHAUSTED


def test_stopping_controller_no_progress():
    step_remaining = make_plan_step(
        step_id="s3", step_order=3, title="Step 3", objective="O3",
        method_id="ANOVA", method_name="Anova", method_category=MethodCategory.GROUP_COMPARISON
    )
    assessment = InvestigationStoppingController.evaluate_stopping(
        completed_step_count=2,
        max_budget=10,
        evidence_items=[],
        consecutive_no_progress=2,  # 2 consecutive iterations with no progress
        unexecuted_steps=[step_remaining],
    )
    assert assessment.should_stop is True
    assert assessment.primary_reason == StoppingReason.NO_PROGRESS


# ==============================================================================
# 5. Adaptive Decision Engine Tests
# ==============================================================================

def test_adaptive_decision_engine_continue():
    step_next = make_plan_step(
        step_id="s2", step_order=2, title="Step 2", objective="O2",
        method_id="POINT_BISERIAL_CORRELATION", method_name="Point Biserial",
        method_category=MethodCategory.ASSOCIATION
    )
    dec, trace = AdaptiveDecisionEngine.decide_next_action(
        investigation_id="inv_1",
        current_step_number=1,
        completed_records=[],
        evidence_items=[],
        unexecuted_steps=[step_next],
        budget_remaining=5,
    )
    assert dec.decision_type == AdaptiveDecisionType.EXECUTE_NEXT_PLANNED_STEP
    assert dec.selected_action == "s2"
    assert trace.decision_action.value == "CONTINUE"


def test_adaptive_decision_engine_contradiction_branch():
    step_next = make_plan_step(
        step_id="s3", step_order=3, title="Step 3", objective="O3",
        method_id="ANOVA", method_name="Anova", method_category=MethodCategory.GROUP_COMPARISON
    )
    dec, trace = AdaptiveDecisionEngine.decide_next_action(
        investigation_id="inv_1",
        current_step_number=2,
        completed_records=[],
        evidence_items=[],
        unexecuted_steps=[step_next],
        budget_remaining=5,
        latest_contradiction="Subgroup Simpson's paradox detected",
    )
    assert dec.decision_type == AdaptiveDecisionType.INVESTIGATE_CONTRADICTION
    assert trace.decision_action.value == "BRANCH"
    assert "Simpson" in dec.trigger


# ==============================================================================
# 6. Plan Revision Engine Tests
# ==============================================================================

def test_plan_revision_engine():
    s1 = make_plan_step(
        step_id="s1", step_order=1, title="S1", objective="O1",
        method_id="KPIS", method_name="KPIs", method_category=MethodCategory.DESCRIPTIVE,
        dependencies=[]
    )
    dag = DependencyGraph(nodes=["s1"], edges=[], is_acyclic=True, topological_order=["s1"], parallelizable_groups=[["s1"]], critical_path=["s1"])
    plan = AnalyticalPlan(
        plan_id="plan_1", dataset_id="ds_1", dataset_version_id="dsv_1",
        question="Q", normalized_question="Q", overall_objective="O",
        primary_intent="DESCRIPTIVE", steps=[s1], dependency_graph=dag,
        plan_status=PlanStatus.READY,
        execution_readiness=ExecutionReadinessStatus.READY_FOR_EXECUTION,
        summary="Test analytical plan",
        deterministic_plan_fingerprint="fp1", budget=10
    )

    s2 = make_plan_step(
        step_id="s2", step_order=2, title="S2", objective="O2",
        method_id="OUTLIER_SENSITIVITY", method_name="Sens", method_category=MethodCategory.ANOMALY_DETECTION,
        dependencies=["s1"]
    )

    updated_plan, rev = PlanRevisionEngine.revise_plan(
        current_plan=plan, added_steps=[s2], removed_step_ids=[], deferred_step_ids=[],
        trigger_evidence_id="evi_1", trigger_rationale="Outlier sensitivity needed"
    )

    assert rev.version == 2
    assert len(updated_plan.steps) == 2
    assert updated_plan.dependency_graph.is_acyclic is True
    assert updated_plan.dependency_graph.topological_order == ["s1", "s2"]


# ==============================================================================
# 7. Investigation Synthesis Engine Tests
# ==============================================================================

def test_investigation_synthesis_engine():
    evi = EvaluatedEvidenceItem(
        evidence_id="evi_1", investigation_id="inv_1", source_step_id="s1",
        source_method_id="POINT_BISERIAL", claim="Tenure correlates with churn (r=-0.42)",
        classification=EvidenceClassification.ASSOCIATIONAL,
        quality=EvidenceQualityScore(sample_size=200, effect_size_observed=-0.42, quality_rating="HIGH"),
        relevance_to_question="Direct", raw_values={"r": -0.42}, limitations=["Observational"], sha256_seal="seal1"
    )
    stopping = StoppingAssessment(
        should_stop=True, primary_reason=StoppingReason.SUFFICIENT_EVIDENCE, explanation="All steps verified"
    )
    synthesis, brief = InvestigationSynthesisEngine.synthesize_investigation(
        investigation_id="inv_1",
        question="Why do customers churn?",
        objective="Analyze churn drivers",
        evidence_items=[evi],
        execution_records=[],
        decisions=[],
        stopping_assessment=stopping,
        hypotheses=[],
    )

    assert len(synthesis.key_findings) == 1
    assert "r=-0.42" in synthesis.key_findings[0].claim
    assert len(synthesis.reproducibility_token) == 64
    assert brief.executive_conclusion is not None
    assert len(brief.key_findings) >= 1


# ==============================================================================
# 8. Full End-to-End Real Acceptance Investigations
# ==============================================================================

def test_full_adaptive_investigation_loop_churn(customer_df):
    """Scenario 1: Full Churn Investigation with genuine execution and evidence evaluation."""
    req = InvestigationRequest(
        dataset_id="ds_test_customer",
        objective="Why are customers leaving, and what factors are associated with churn?",
        max_steps=6,
    )
    # Mock DatasetService to return our customer_df
    orig_get_df = DatasetService.get_dataframe
    DatasetService.get_dataframe = classmethod(lambda cls, ds_id, version_id=None, db=None: customer_df)

    try:
        resp = AdaptiveInvestigationEngine.run_investigation(req)
        assert resp.status in [InvestigationStatus.COMPLETED, InvestigationStatus.HALTED]
        assert len(resp.steps) >= 2
        assert len(resp.evidence_items) >= 2
        assert resp.evidence_ledger is not None
        assert len(resp.evidence_ledger) >= 2
        assert resp.decision_brief is not None
        assert resp.investigation_synthesis is not None
        assert len(resp.deterministic_replay_token) == 64
        assert any("churn" in q.lower() for q in resp.questions_investigated)
    finally:
        DatasetService.get_dataframe = orig_get_df


def test_full_adaptive_investigation_loop_regression(agriculture_df):
    """Scenario 2: Predictive Crop Yield Investigation."""
    req = InvestigationRequest(
        dataset_id="ds_test_agriculture",
        objective="Predict crop yield using rainfall and fertilizer application.",
        max_steps=5,
    )
    orig_get_df = DatasetService.get_dataframe
    DatasetService.get_dataframe = classmethod(lambda cls, ds_id, version_id=None, db=None: agriculture_df)

    try:
        resp = AdaptiveInvestigationEngine.run_investigation(req)
        assert resp.status in [InvestigationStatus.COMPLETED, InvestigationStatus.HALTED]
        assert len(resp.steps) >= 2
        assert resp.evidence_ledger is not None
        assert any("yield" in q.lower() or "crop" in q.lower() for q in resp.questions_investigated)
        # Verify holdout regression was evaluated
        assert any(r["method_id"] == "SUPERVISED_REGRESSION" for r in resp.execution_records or [])
    finally:
        DatasetService.get_dataframe = orig_get_df


def test_full_adaptive_investigation_unsupported_objective(customer_df):
    """Scenario 3: Tokyo Weather Unsupported Objective Clean Rejection."""
    req = InvestigationRequest(
        dataset_id="ds_test_customer",
        objective="What is tomorrow's weather forecast and rainfall probability in Tokyo?",
        max_steps=5,
    )
    orig_get_df = DatasetService.get_dataframe
    DatasetService.get_dataframe = classmethod(lambda cls, ds_id, version_id=None, db=None: customer_df)

    try:
        resp = AdaptiveInvestigationEngine.run_investigation(req)
        assert resp.status == InvestigationStatus.HALTED
        assert resp.feasibility.is_feasible is False
        assert len(resp.evidence_items) == 0
        assert "out-of-domain" in resp.stopping_reason.lower() or "unsupported" in resp.stopping_reason.lower()
    finally:
        DatasetService.get_dataframe = orig_get_df


# ==============================================================================
# 9. REST API Integration Tests
# ==============================================================================

def test_api_adaptive_investigation_endpoints(customer_df):
    client = TestClient(app)
    orig_get_df = DatasetService.get_dataframe
    DatasetService.get_dataframe = classmethod(lambda cls, ds_id, version_id=None, db=None: customer_df)

    try:
        # 1. Start adaptive investigation
        resp = client.post(
            "/api/v1/investigations/adaptive/start",
            json={
                "dataset_id": "ds_af7d24644a57",
                "objective": "Are customers with longer tenure less likely to churn?",
                "max_steps": 5,
            }
        )
        assert resp.status_code == 200
        data = resp.json()
        inv_id = data["investigation_id"]
        assert "evidence_ledger" in data
        assert "investigation_synthesis" in data

        # 2. Get evidence ledger
        resp_ledger = client.get(f"/api/v1/investigations/{inv_id}/evidence-ledger")
        assert resp_ledger.status_code == 200
        ledger = resp_ledger.json()
        assert len(ledger) >= 1

        # 3. Get synthesis
        resp_synth = client.get(f"/api/v1/investigations/{inv_id}/synthesis")
        assert resp_synth.status_code == 200
        synth = resp_synth.json()
        assert "executive_conclusion" in synth

        # 4. Pause investigation
        resp_pause = client.post(f"/api/v1/investigations/{inv_id}/pause")
        assert resp_pause.status_code == 200

        # 5. Resume investigation
        resp_resume = client.post(f"/api/v1/investigations/{inv_id}/resume")
        assert resp_resume.status_code == 200
    finally:
        DatasetService.get_dataframe = orig_get_df


# ==============================================================================
# 10. Advanced Stopping, Decision, and Reproducibility Tests
# ==============================================================================

def test_stopping_controller_user_cancellation():
    assessment = InvestigationStoppingController.evaluate_stopping(
        completed_step_count=2,
        max_budget=10,
        evidence_items=[],
        consecutive_no_progress=0,
        unexecuted_steps=[],
        user_cancelled=True,
    )
    assert assessment.should_stop is True
    assert assessment.primary_reason == StoppingReason.USER_CANCELLED


def test_stopping_controller_critical_failure():
    assessment = InvestigationStoppingController.evaluate_stopping(
        completed_step_count=1,
        max_budget=10,
        evidence_items=[],
        consecutive_no_progress=0,
        unexecuted_steps=[],
        has_critical_failure=True,
    )
    assert assessment.should_stop is True
    assert assessment.primary_reason == StoppingReason.CRITICAL_FAILURE


def test_stopping_controller_unsupported_scope():
    assessment = InvestigationStoppingController.evaluate_stopping(
        completed_step_count=0,
        max_budget=10,
        evidence_items=[],
        consecutive_no_progress=0,
        unexecuted_steps=[],
        is_unsupported_scope=True,
    )
    assert assessment.should_stop is True
    assert assessment.primary_reason == StoppingReason.UNSUPPORTED_SCOPE


def test_adaptive_decision_engine_backtrack():
    step_fail = make_plan_step(
        step_id="s_fail", step_order=3, title="Failing step", objective="Fail",
        method_id="SUPERVISED_REGRESSION", method_name="Regression",
        method_category=MethodCategory.PREDICTIVE_REGRESSION
    )
    rec_fail = MethodExecutionRecord(
        execution_id="exec_f", investigation_id="inv_1", plan_id="p1", step_id="s_fail",
        method_id="SUPERVISED_REGRESSION", method_name="Regression",
        category=MethodCategory.PREDICTIVE_REGRESSION, dataset_id="d1", dataset_version_id="dv1",
        inputs={}, execution_state=ExecutionState.FAILED, is_valid=False, duration_ms=10.0,
        output_result={}, errors=["Singular matrix encountered"]
    )
    dec, trace = AdaptiveDecisionEngine.decide_next_action(
        investigation_id="inv_1",
        current_step_number=3,
        completed_records=[rec_fail, rec_fail],
        evidence_items=[],
        unexecuted_steps=[step_fail],
        budget_remaining=5,
        consecutive_failures=2,
    )
    assert dec.decision_type == AdaptiveDecisionType.BACKTRACK_TO_PREVIOUS_BRANCH
    assert trace.decision_action.value == "BRANCH"


def test_adaptive_decision_engine_refine_hypothesis():
    evi = EvaluatedEvidenceItem(
        evidence_id="evi_corr", investigation_id="inv_1", source_step_id="s1",
        source_method_id="POINT_BISERIAL", claim="Significant relationship observed",
        classification=EvidenceClassification.ASSOCIATIONAL,
        quality=EvidenceQualityScore(sample_size=100, effect_size_observed=0.45, quality_rating="HIGH"),
        relevance_to_question="High", raw_values={}, limitations=[], sha256_seal="seal_abc"
    )
    dec, trace = AdaptiveDecisionEngine.decide_next_action(
        investigation_id="inv_1",
        current_step_number=2,
        completed_records=[],
        evidence_items=[evi],
        unexecuted_steps=[],
        budget_remaining=0,
    )
    assert dec.decision_type == AdaptiveDecisionType.STOP_SUFFICIENT_EVIDENCE
    assert trace.decision_action.value == "STOP"


def test_evidence_evaluator_simpsons_paradox_subgroup_contradiction():
    prior_evi = EvaluatedEvidenceItem(
        evidence_id="evi_global", investigation_id="inv_test", source_step_id="s1",
        source_method_id="POINT_BISERIAL_CORRELATION", claim="Global negative trend",
        classification=EvidenceClassification.ASSOCIATIONAL,
        quality=EvidenceQualityScore(sample_size=200, effect_size_observed=-0.52, quality_rating="HIGH"),
        relevance_to_question="Global effect", raw_values={"r": -0.52}, limitations=[], sha256_seal="seal_glob"
    )
    step_sub = make_plan_step(
        step_id="s_sub", step_order=2, title="Subgroup Cohort Analysis",
        objective="Stratified effect", method_id="POINT_BISERIAL_CORRELATION",
        method_name="Point-Biserial Correlation", method_category=MethodCategory.ASSOCIATION,
        target_variable="churn", feature_variables=["tenure_months"]
    )
    rec_sub = MethodExecutionRecord(
        execution_id="exec_sub", investigation_id="inv_test", plan_id="p1", step_id="s_sub",
        method_id="POINT_BISERIAL_CORRELATION", method_name="Point-Biserial",
        category=MethodCategory.ASSOCIATION, dataset_id="d1", dataset_version_id="dv1",
        inputs={}, execution_state=ExecutionState.SUCCESS, is_valid=True, duration_ms=5.0,
        output_result={
            "point_biserial_r": 0.48, "point_biserial_p_value": 0.001, "cohens_d": 0.65,
            "total_sample_size": 80, "continuous_column": "tenure_months", "binary_column": "churn"
        }
    )
    evaluated, contradiction = EvidenceEvaluationEngine.evaluate_execution(
        record=rec_sub, step=step_sub, question="Subgroup trend query", prior_evidence=[prior_evi]
    )
    assert evaluated.classification == EvidenceClassification.CONTRADICTORY
    assert contradiction is not None
    assert "Simpson" in contradiction or "Subgroup contradiction" in contradiction


def test_plan_revision_dag_cycle_detection_rejection():
    s1 = make_plan_step(
        step_id="s1", step_order=1, title="S1", objective="O1",
        method_id="KPIS", method_name="KPIs", method_category=MethodCategory.DESCRIPTIVE,
        dependencies=["s2"]  # Depends on s2
    )
    s2 = make_plan_step(
        step_id="s2", step_order=2, title="S2", objective="O2",
        method_id="ANOVA", method_name="Anova", method_category=MethodCategory.GROUP_COMPARISON,
        dependencies=["s1"]  # Depends on s1 -> CYCLE!
    )
    dag = DependencyGraph(nodes=["s1"], edges=[], is_acyclic=True, topological_order=["s1"], parallelizable_groups=[["s1"]], critical_path=["s1"])
    plan = AnalyticalPlan(
        plan_id="plan_cycle", dataset_id="ds_1", dataset_version_id="dsv_1",
        question="Q", normalized_question="Q", overall_objective="O",
        primary_intent="DESCRIPTIVE", steps=[s1], dependency_graph=dag,
        plan_status=PlanStatus.READY, execution_readiness=ExecutionReadinessStatus.READY_FOR_EXECUTION,
        summary="Test cycle detection", deterministic_plan_fingerprint="fp_c", budget=5
    )
    with pytest.raises(ValueError, match="Cycle detected"):
        PlanRevisionEngine.revise_plan(
            current_plan=plan, added_steps=[s2], removed_step_ids=[], deferred_step_ids=[],
            trigger_evidence_id="evi_cyc", trigger_rationale="Adding cyclic step must fail"
        )


def test_deterministic_reproducibility_token_and_replay(customer_df):
    req = InvestigationRequest(
        dataset_id="ds_test_customer",
        objective="Analyze factors associated with churn",
        max_steps=4,
    )
    orig_get_df = DatasetService.get_dataframe
    DatasetService.get_dataframe = classmethod(lambda cls, ds_id, version_id=None, db=None: customer_df)

    try:
        resp1 = AdaptiveInvestigationEngine.run_investigation(req)
        resp2 = AdaptiveInvestigationEngine.run_investigation(req)
        # Deterministic Replay Tokens must match
        assert resp1.deterministic_replay_token == resp2.deterministic_replay_token
        assert len(resp1.deterministic_replay_token) == 64
        # Step count and evidence count must match
        assert len(resp1.steps) == len(resp2.steps)
        assert len(resp1.evidence_items) == len(resp2.evidence_items)
    finally:
        DatasetService.get_dataframe = orig_get_df
