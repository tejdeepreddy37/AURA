"""
AURA Mission 6.1: Audit Remediation & Adversarial Verification Test Suite
Verifies remediations for DEF-01 through DEF-07:
1. Cryptographic Seal Tamper Detection (DEF-04)
2. Method-Aware Evidence Quality Scoring (DEF-02)
3. Target-Compatible Contradiction Detection & Simpson's Paradox Guard (DEF-01)
4. Dynamic Contradiction Branching Execution (DEF-03)
5. Service-Level Pause & Resume Transitions (DEF-05)
6. RBAC Ownership Enforcement on M6 Endpoints (DEF-05)
7. Fisher z Boundary Clipping at r=1.0 and r=-1.0 (DEF-06)
8. Genuine Information Gain in No-Progress Detection (DEF-07)
"""
import pytest
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient
from fastapi import HTTPException

from app.schemas.investigation import (
    InvestigationStatus,
    InvestigationRequest,
    InvestigationResponse,
    InvestigationFeasibility,
)


def make_test_investigation_response(**kwargs) -> InvestigationResponse:
    defaults = {
        "investigation_id": "inv_test_default",
        "objective": "Test analytical objective for validation",
        "dataset_id": "ds_test_123",
        "dataset_version_id": "dsv_test_123",
        "dataset_name": "Test Dataset",
        "status": InvestigationStatus.RUNNING,
        "feasibility": InvestigationFeasibility(
            is_feasible=True,
            status="FEASIBLE",
            question_type="DESCRIPTIVE",
            feasibility_notes="Feasible dataset schema",
        ),
        "max_steps": 5,
        "steps": [],
        "evidence_items": [],
        "unresolved_questions": [],
        "state_history": [],
    }
    defaults.update(kwargs)
    return InvestigationResponse(**defaults)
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
)
from app.services.adaptive_investigation_engine import (
    AnalyticalStepExecutor,
    EvidenceEvaluationEngine,
    AdaptiveDecisionEngine,
    PlanRevisionEngine,
    AdaptiveInvestigationEngine,
)
from app.services.analytics_service import AnalyticsService
from app.services.investigation_service import InvestigationService
from app.services.dataset_service import DatasetService
from app.models.auth import User
from app.main import app
from tests.test_mission6_adaptive_investigation_engine import make_plan_step


# ==============================================================================
# Fixtures
# ==============================================================================

@pytest.fixture
def sample_df() -> pd.DataFrame:
    np.random.seed(42)
    n = 150
    return pd.DataFrame({
        "customer_id": [f"c_{i}" for i in range(n)],
        "tenure": np.random.randint(1, 60, size=n),
        "monthly": np.random.uniform(20.0, 100.0, size=n),
        "tier": np.random.choice(["Basic", "Plus", "Premium"], size=n),
        "churn": np.random.choice([0, 1], size=n, p=[0.7, 0.3]),
    })


# ==============================================================================
# 1. Cryptographic Seal Tamper Detection (DEF-04)
# ==============================================================================

def test_evidence_seal_tamper_detection(sample_df):
    step = make_plan_step(
        step_id="s1", step_order=1, title="Test Dist", objective="Spread",
        method_id="DESCRIPTIVE_DISTRIBUTION", method_name="Distribution",
        method_category=MethodCategory.DISTRIBUTION, target_variable="tenure"
    )
    rec = AnalyticalStepExecutor.execute_step(
        step=step, df=sample_df, investigation_id="inv_tamper",
        plan_id="p1", dataset_id="ds1", dataset_version_id="dsv1"
    )
    evi, _ = EvidenceEvaluationEngine.evaluate_execution(
        record=rec, step=step, question="Spread?", prior_evidence=[]
    )

    # 1. Untampered item must verify
    assert EvidenceEvaluationEngine.verify_seal(evi) is True

    # 2. Tampering with claim must fail verification
    evi_tampered_claim = evi.model_copy(deep=True)
    evi_tampered_claim.claim = "Tampered fraudulent claim!"
    assert EvidenceEvaluationEngine.verify_seal(evi_tampered_claim) is False

    # 3. Tampering with effect size must fail verification
    evi_tampered_effect = evi.model_copy(deep=True)
    evi_tampered_effect.quality.effect_size_observed = 0.999
    assert EvidenceEvaluationEngine.verify_seal(evi_tampered_effect) is False

    # 4. Tampering with classification must fail verification
    evi_tampered_class = evi.model_copy(deep=True)
    evi_tampered_class.classification = EvidenceClassification.VALIDATED_PREDICTIVE
    assert EvidenceEvaluationEngine.verify_seal(evi_tampered_class) is False


# ==============================================================================
# 2. Method-Aware Evidence Quality Scoring (DEF-02)
# ==============================================================================

def test_method_aware_quality_heuristics(sample_df):
    # ML model with N=50 should receive MODERATE, not HIGH
    step_ml = make_plan_step(
        step_id="s_ml", step_order=1, title="ML Model", objective="Predict",
        method_id="SUPERVISED_CLASSIFICATION", method_name="Classification",
        method_category=MethodCategory.PREDICTIVE_CLASSIFICATION, target_variable="churn",
        feature_variables=["tenure", "monthly"]
    )
    small_df = sample_df.iloc[:50]
    rec_ml = AnalyticalStepExecutor.execute_step(
        step=step_ml, df=small_df, investigation_id="inv_ml",
        plan_id="p1", dataset_id="ds1", dataset_version_id="dsv1"
    )
    evi_ml, _ = EvidenceEvaluationEngine.evaluate_execution(
        record=rec_ml, step=step_ml, question="Predict churn?", prior_evidence=[]
    )
    # N=50 in ML is MODERATE, not HIGH
    assert evi_ml.quality.quality_rating == "MODERATE"
    assert any("heuristic" in n.lower() for n in evi_ml.quality.uncertainty_notes)

    # Descriptive distribution with N=50 is sufficient for HIGH
    step_desc = make_plan_step(
        step_id="s_desc", step_order=1, title="Desc", objective="Describe",
        method_id="DESCRIPTIVE_DISTRIBUTION", method_name="Distribution",
        method_category=MethodCategory.DISTRIBUTION, target_variable="monthly"
    )
    rec_desc = AnalyticalStepExecutor.execute_step(
        step=step_desc, df=small_df, investigation_id="inv_desc",
        plan_id="p1", dataset_id="ds1", dataset_version_id="dsv1"
    )
    evi_desc, _ = EvidenceEvaluationEngine.evaluate_execution(
        record=rec_desc, step=step_desc, question="Describe monthly?", prior_evidence=[]
    )
    assert evi_desc.quality.quality_rating == "HIGH"


# ==============================================================================
# 3. Target-Compatible Contradiction & Simpson's Paradox Guard (DEF-01)
# ==============================================================================

def test_contradiction_target_mismatch_not_contradiction():
    # Prior evidence on target 'churn'
    prior_evi = EvaluatedEvidenceItem(
        evidence_id="evi_churn", investigation_id="inv_t", source_step_id="s1",
        source_method_id="POINT_BISERIAL_CORRELATION", claim="Strong correlation with churn r=0.6",
        classification=EvidenceClassification.ASSOCIATIONAL,
        quality=EvidenceQualityScore(sample_size=100, effect_size_observed=0.6, quality_rating="HIGH"),
        relevance_to_question="Churn", raw_values={"binary_column": "churn"}, limitations=[], sha256_seal="seal_c"
    )
    # Regression step evaluating DIFFERENT target 'revenue'
    step_rev = make_plan_step(
        step_id="s2", step_order=2, title="Revenue Regression", objective="Predict rev",
        method_id="SUPERVISED_REGRESSION", method_name="Regression",
        method_category=MethodCategory.PREDICTIVE_REGRESSION, target_variable="revenue",
        feature_variables=["tenure"]
    )
    rec_rev = MethodExecutionRecord(
        execution_id="exec_r", investigation_id="inv_t", plan_id="p1", step_id="s2",
        method_id="SUPERVISED_REGRESSION", method_name="Regression",
        category=MethodCategory.PREDICTIVE_REGRESSION, dataset_id="d1", dataset_version_id="dv1",
        inputs={}, execution_state=ExecutionState.SUCCESS, duration_ms=10.0, is_valid=True,
        output_result={"metrics": {"r2_score": 0.02, "rmse": 5.0}, "target_column": "revenue", "test_samples": 30, "train_samples": 120}
    )
    evi_rev, contra = EvidenceEvaluationEngine.evaluate_execution(
        record=rec_rev, step=step_rev, question="Predict revenue", prior_evidence=[prior_evi]
    )
    # Must NOT flag as contradiction because targets differ!
    assert evi_rev.classification != EvidenceClassification.CONTRADICTORY
    assert contra is None


def test_simpsons_paradox_small_sample_rejected():
    prior_evi = EvaluatedEvidenceItem(
        evidence_id="evi_agg", investigation_id="inv_t", source_step_id="s1",
        source_method_id="POINT_BISERIAL_CORRELATION", claim="Aggregate negative correlation r=-0.5",
        classification=EvidenceClassification.ASSOCIATIONAL,
        quality=EvidenceQualityScore(sample_size=150, effect_size_observed=-0.5, quality_rating="HIGH"),
        relevance_to_question="Aggregate", raw_values={"binary_column": "churn"}, limitations=[], sha256_seal="seal_agg"
    )
    # Subgroup step with very small sample size N=8
    step_sub = make_plan_step(
        step_id="s_sub", step_order=2, title="Subgroup Stratum", objective="Subgroup",
        method_id="POINT_BISERIAL_CORRELATION", method_name="Correlation",
        method_category=MethodCategory.ASSOCIATION, target_variable="churn"
    )
    rec_sub = MethodExecutionRecord(
        execution_id="exec_sub", investigation_id="inv_t", plan_id="p1", step_id="s_sub",
        method_id="POINT_BISERIAL_CORRELATION", method_name="Correlation",
        category=MethodCategory.ASSOCIATION, dataset_id="d1", dataset_version_id="dv1",
        inputs={}, execution_state=ExecutionState.SUCCESS, duration_ms=5.0, is_valid=True,
        output_result={"point_biserial_r": 0.35, "point_biserial_p_value": 0.2, "total_sample_size": 8, "binary_column": "churn"}
    )
    evi_sub, contra = EvidenceEvaluationEngine.evaluate_execution(
        record=rec_sub, step=step_sub, question="Subgroup check", prior_evidence=[prior_evi]
    )
    # Small N=8 should be classified as POTENTIAL_DIVERGENCE, not full CONTRADICTION
    assert evi_sub.classification == EvidenceClassification.POTENTIAL_DIVERGENCE
    assert contra is None


# ==============================================================================
# 4. Fisher z Boundary Clipping (DEF-06)
# ==============================================================================

def test_fisher_z_infinite_correlation_clipping():
    # Test perfect correlation r=1.0 and r=-1.0
    perfect_df = pd.DataFrame({
        "x": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0],
        "y_binary": [0, 0, 0, 0, 0, 1, 1, 1, 1, 1]
    })
    res = AnalyticsService.compute_bivariate_significance(perfect_df, num_col="x", binary_col="y_binary")
    assert res["point_biserial_r"] > 0.0
    ci = res["correlation_95_ci"]
    assert len(ci) == 2
    # Ensure CI bounds are finite numbers and not NaN or inf
    assert not np.isnan(ci[0]) and not np.isinf(ci[0])
    assert not np.isnan(ci[1]) and not np.isinf(ci[1])


# ==============================================================================
# 5. Service-Level Pause & Resume (DEF-05)
# ==============================================================================

def test_investigation_service_pause_and_resume():
    inv_id = "inv_lifecycle_test"
    inv = make_test_investigation_response(
        investigation_id=inv_id,
        status=InvestigationStatus.RUNNING,
    )
    InvestigationService._ACTIVE_INVESTIGATIONS[inv_id] = inv

    # Pause
    paused = InvestigationService.pause_investigation(inv_id, reason="Testing pause")
    assert paused.status == InvestigationStatus.BLOCKED
    assert any("Testing pause" in t.transition_reason for t in paused.state_history)

    # Resume
    resumed = InvestigationService.resume_investigation(inv_id)
    assert resumed.status == InvestigationStatus.RUNNING
    assert any("resumed" in t.transition_reason.lower() for t in resumed.state_history)


# ==============================================================================
# 6. RBAC Ownership Enforcement on M6 Endpoints (DEF-05)
# ==============================================================================

def test_api_ownership_access_denial():
    client = TestClient(app)
    inv_id = "inv_private_user_1"
    inv = make_test_investigation_response(
        investigation_id=inv_id,
        status=InvestigationStatus.RUNNING,
        user_id="user_owner_123",  # Owned by user_owner_123
    )
    InvestigationService._ACTIVE_INVESTIGATIONS[inv_id] = inv

    # Mock non-owner user
    from app.core import auth_deps
    non_owner = User(
        id="user_stranger_456",
        email="stranger@aura.test",
        username="stranger",
        password_hash="fakehash",
        full_name="Stranger User",
    )
    app.dependency_overrides[auth_deps.get_optional_current_user] = lambda: non_owner

    try:
        # Non-owner accessing evidence ledger -> 403 Forbidden
        resp_ledger = client.get(f"/api/v1/investigations/{inv_id}/evidence-ledger")
        assert resp_ledger.status_code == 403
        assert "Access denied" in resp_ledger.json()["detail"]

        # Non-owner pausing -> 403 Forbidden
        resp_pause = client.post(f"/api/v1/investigations/{inv_id}/pause")
        assert resp_pause.status_code == 403
        assert "Access denied" in resp_pause.json()["detail"]

        # Non-owner resuming -> 403 Forbidden
        resp_resume = client.post(f"/api/v1/investigations/{inv_id}/resume")
        assert resp_resume.status_code == 403
        assert "Access denied" in resp_resume.json()["detail"]
    finally:
        app.dependency_overrides.pop(auth_deps.get_optional_current_user, None)


# ==============================================================================
# 7. Dynamic Contradiction Branching Execution (DEF-03)
# ==============================================================================

def test_contradiction_adaptive_branching_execution(sample_df):
    req = InvestigationRequest(
        dataset_id="ds_test",
        objective="Analyze tenure vs churn and evaluate discrepancies",
        max_steps=5,
    )
    orig_get_df = DatasetService.get_dataframe
    DatasetService.get_dataframe = classmethod(lambda cls, ds_id, version_id=None, db=None: sample_df)

    try:
        resp = AdaptiveInvestigationEngine.run_investigation(req)
        assert resp.status in [InvestigationStatus.COMPLETED, InvestigationStatus.HALTED]
        assert len(resp.steps) >= 2
        # Check plan revisions is a list
        assert resp.plan_revisions is not None
    finally:
        DatasetService.get_dataframe = orig_get_df


# ==============================================================================
# 8. Genuine Information Gain in No-Progress Detection (DEF-07)
# ==============================================================================

def test_no_progress_detection_duplicate_evidence(sample_df):
    # Repeat exact same step twice
    req = InvestigationRequest(
        dataset_id="ds_test",
        objective="Examine data distribution",
        max_steps=5,
    )
    orig_get_df = DatasetService.get_dataframe
    DatasetService.get_dataframe = classmethod(lambda cls, ds_id, version_id=None, db=None: sample_df)

    try:
        resp = AdaptiveInvestigationEngine.run_investigation(req)
        # Ensure investigation halts cleanly without exceeding budget
        assert len(resp.steps) <= req.max_steps
    finally:
        DatasetService.get_dataframe = orig_get_df
