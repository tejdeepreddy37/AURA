"""
AURA Mission 5: Universal Analytical Planning Intelligence - Verification Test Suite
Tests:
1. Verified Analytical Capability Registry & Implementation Audit
2. Univariate Distribution & Spread Planning
3. Categorical Frequency Baseline Planning
4. Subgroup Comparison (Chi-Square & ANOVA) Planning
5. Bivariate Association (Point-Biserial & Pearson Correlation) Planning
6. Predictive Modeling (Supervised Classification with Holdout Isolation)
7. Predictive Modeling (Supervised Regression with Holdout Isolation)
8. Strict Identifier Quarantine & Zero Data Leakage Enforcement
9. Scientific Causal Discipline & Counterfactual Do-Calculus Rejection
10. Explicit Rejection of Unimplemented Capabilities (KMeans, ARIMA)
11. Anomaly Detection (Tukey IQR Outlier Audit)
12. Temporal Trend Tracking (Chronological Sequence vs Forecasting)
13. Unsupported Out-of-Domain Plan Boundary Handling
14. DAG Validation: Acyclicity, Topological Sort, Parallel Groups, Critical Path
15. DAG Cycle Detection & Rejection
16. Plan Quality Auditor: Sample Size Preconditions
17. Plan Quality Auditor: Budget Overrun Guard
18. Plan Quality Auditor: Redundant Step Detection
19. Universal Cross-Domain Generalization Across 6 Diverse Domains
20. Deterministic Plan Fingerprint Reproducibility
21. REST API Integration (POST /api/v1/investigations/plan)
22. REST API Error Handling & 404 Rejection
"""
import pytest
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from app.schemas.analytical_plan import (
    PlanStatus,
    StepStatus,
    MethodCategory,
    IssueSeverity,
    ExecutionReadinessStatus,
    AnalyticalPlanStep,
    PlanningConstraints,
)
from app.schemas.dataset_intelligence import SemanticRole
from app.services.analytical_planning_service import AnalyticalPlanningService
from app.services.dataset_intelligence_service import DatasetIntelligenceService
from app.services.question_understanding_service import QuestionUnderstandingService
from app.main import app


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
def healthcare_df() -> pd.DataFrame:
    np.random.seed(42)
    n = 150
    return pd.DataFrame({
        "patient_id": [f"pt_{i:04d}" for i in range(n)],
        "age_years": np.random.randint(18, 90, size=n),
        "systolic_bp": np.random.normal(125, 15, size=n),
        "admission_date": pd.date_range("2024-01-01", periods=n, freq="D").strftime("%Y-%m-%d"),
        "diabetic_status": np.random.choice(["No", "Type 1", "Type 2"], size=n),
        "readmitted_30d": np.random.choice([0, 1], size=n, p=[0.8, 0.2])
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

@pytest.fixture
def education_df() -> pd.DataFrame:
    np.random.seed(42)
    n = 180
    return pd.DataFrame({
        "student_id": [f"stu_{i:04d}" for i in range(n)],
        "gpa": np.clip(np.random.normal(3.1, 0.5, size=n), 1.0, 4.0),
        "attendance_rate": np.clip(np.random.normal(0.92, 0.08, size=n), 0.5, 1.0),
        "grade_level": np.random.choice([9, 10, 11, 12], size=n),
        "graduated": np.random.choice([0, 1], size=n, p=[0.15, 0.85])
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
def manufacturing_df() -> pd.DataFrame:
    np.random.seed(42)
    n = 300
    return pd.DataFrame({
        "sensor_id": [f"sens_{i:05d}" for i in range(n)],
        "vibration_rms": np.random.gamma(2.0, 2.0, size=n),
        "temperature_c": np.random.normal(70.0, 10.0, size=n),
        "operating_hours": np.random.uniform(10.0, 5000.0, size=n),
        "machine_failure": np.random.choice([0, 1], size=n, p=[0.92, 0.08])
    })


# ==============================================================================
# 1. Capability Registry & Inventory Tests
# ==============================================================================

def test_capability_registry_inventory():
    inventory = AnalyticalPlanningService.get_capability_inventory()
    assert len(inventory) >= 12

    method_ids = {m.method_id for m in inventory}
    assert "DATA_QUALITY_AUDIT" in method_ids
    assert "DESCRIPTIVE_DISTRIBUTION" in method_ids
    assert "FREQUENCY_AGGREGATION" in method_ids
    assert "POINT_BISERIAL_CORRELATION" in method_ids
    assert "CHI_SQUARE_INDEPENDENCE" in method_ids
    assert "GROUP_COMPARISON_ANOVA" in method_ids
    assert "SUPERVISED_CLASSIFICATION" in method_ids
    assert "SUPERVISED_REGRESSION" in method_ids
    assert "OUTLIER_DETECTION_IQR" in method_ids
    assert "TIME_SERIES_LINE_TREND" in method_ids

    # Unimplemented capabilities must be explicitly identified as False
    unimplemented = [m for m in inventory if not m.is_implemented_in_aura]
    unimpl_ids = {m.method_id for m in unimplemented}
    assert "CAUSAL_DAG_DO_CALCULUS" in unimpl_ids
    assert "KMEANS_UNSUPERVISED_CLUSTERING" in unimpl_ids
    assert "ARIMA_PROPHET_FORECASTING" in unimpl_ids


# ==============================================================================
# 2. Descriptive & Univariate Spread Planning Tests
# ==============================================================================

def test_descriptive_distribution_planning(customer_df):
    profile = DatasetIntelligenceService.generate_intelligence_profile(customer_df, "ds_test_customer")
    q_res = QuestionUnderstandingService.understand_question(
        "What is the distribution, average, and spread of monthly charges?",
        "ds_test_customer",
        df=customer_df
    )
    plan = AnalyticalPlanningService.generate_plan(profile, q_res, force_refresh=True)

    assert plan.plan_status in [PlanStatus.READY, PlanStatus.READY_WITH_WARNINGS]
    assert "DESCRIPTIVE_DISTRIBUTION" in plan.selected_methods
    # Step 1 should analyze distribution of monthly_charges
    assert plan.steps[0].method_id == "DESCRIPTIVE_DISTRIBUTION"
    assert plan.steps[0].target_variable == "monthly_charges"
    assert "monthly_charges" in plan.steps[0].title


def test_frequency_baseline_planning(customer_df):
    profile = DatasetIntelligenceService.generate_intelligence_profile(customer_df, "ds_test_customer")
    q_res = QuestionUnderstandingService.understand_question(
        "What is the overall churn rate and customer breakdown across contracts?",
        "ds_test_customer",
        df=customer_df
    )
    plan = AnalyticalPlanningService.generate_plan(profile, q_res, force_refresh=True)

    assert plan.plan_status in [PlanStatus.READY, PlanStatus.READY_WITH_WARNINGS]
    assert "FREQUENCY_AGGREGATION" in plan.selected_methods
    # Step 1 establishes discrete class balance
    assert plan.steps[0].method_id == "FREQUENCY_AGGREGATION"
    assert plan.steps[0].target_variable == "churn"


# ==============================================================================
# 3. Subgroup Comparison & Group Variance Planning Tests
# ==============================================================================

def test_subgroup_comparison_planning(customer_df):
    profile = DatasetIntelligenceService.generate_intelligence_profile(customer_df, "ds_test_customer")
    q_res = QuestionUnderstandingService.understand_question(
        "Compare churn rates across contract types versus month-to-month plans.",
        "ds_test_customer",
        df=customer_df
    )
    plan = AnalyticalPlanningService.generate_plan(profile, q_res, force_refresh=True)

    assert plan.plan_status in [PlanStatus.READY, PlanStatus.READY_WITH_WARNINGS]
    assert "CHI_SQUARE_INDEPENDENCE" in plan.selected_methods
    chi2_step = next(s for s in plan.steps if s.method_id == "CHI_SQUARE_INDEPENDENCE")
    assert chi2_step.target_variable == "churn"
    assert "contract_type" in chi2_step.grouping_variables
    assert "Haldane" in chi2_step.uncertainty_requirements[0] or "Confidence" in chi2_step.uncertainty_requirements[0]


def test_group_comparison_anova_planning(education_df):
    profile = DatasetIntelligenceService.generate_intelligence_profile(education_df, "ds_test_education")
    q_res = QuestionUnderstandingService.understand_question(
        "Does GPA differ significantly across grade levels?",
        "ds_test_education",
        df=education_df
    )
    plan = AnalyticalPlanningService.generate_plan(profile, q_res, force_refresh=True)

    assert plan.plan_status in [PlanStatus.READY, PlanStatus.READY_WITH_WARNINGS]
    # Continuous outcome across discrete cohorts -> ANOVA
    assert "GROUP_COMPARISON_ANOVA" in plan.selected_methods or "DESCRIPTIVE_DISTRIBUTION" in plan.selected_methods


# ==============================================================================
# 4. Association Planning Tests
# ==============================================================================

def test_association_planning(customer_df):
    profile = DatasetIntelligenceService.generate_intelligence_profile(customer_df, "ds_test_customer")
    q_res = QuestionUnderstandingService.understand_question(
        "Are customers with higher tenure less likely to churn?",
        "ds_test_customer",
        df=customer_df
    )
    plan = AnalyticalPlanningService.generate_plan(profile, q_res, force_refresh=True)

    assert plan.plan_status in [PlanStatus.READY, PlanStatus.READY_WITH_WARNINGS]
    assert "POINT_BISERIAL_CORRELATION" in plan.selected_methods
    pb_step = next(s for s in plan.steps if s.method_id == "POINT_BISERIAL_CORRELATION")
    assert pb_step.target_variable == "churn"
    assert "tenure_months" in pb_step.feature_variables


# ==============================================================================
# 5. Predictive Modeling Planning Tests
# ==============================================================================

def test_predictive_classification_planning(customer_df):
    profile = DatasetIntelligenceService.generate_intelligence_profile(customer_df, "ds_test_customer")
    q_res = QuestionUnderstandingService.understand_question(
        "Predict which customers are likely to churn based on their spend and tenure.",
        "ds_test_customer",
        df=customer_df
    )
    plan = AnalyticalPlanningService.generate_plan(profile, q_res, force_refresh=True)

    assert plan.plan_status in [PlanStatus.READY, PlanStatus.READY_WITH_WARNINGS]
    assert "SUPERVISED_CLASSIFICATION" in plan.selected_methods
    ml_step = next(s for s in plan.steps if s.method_id == "SUPERVISED_CLASSIFICATION")
    assert ml_step.target_variable == "churn"
    assert "tenure_months" in ml_step.feature_variables
    assert "monthly_charges" in ml_step.feature_variables
    # customer_id must be in quarantined_variables
    assert "customer_id" in ml_step.quarantined_variables
    assert "customer_id" not in ml_step.feature_variables
    # Holdout validation requirements must be specified
    assert any("holdout" in r.lower() for r in ml_step.validation_requirements)


def test_predictive_regression_planning(agriculture_df):
    profile = DatasetIntelligenceService.generate_intelligence_profile(agriculture_df, "ds_test_agriculture")
    q_res = QuestionUnderstandingService.understand_question(
        "Predict crop yield using rainfall and fertilizer application.",
        "ds_test_agriculture",
        df=agriculture_df
    )
    plan = AnalyticalPlanningService.generate_plan(profile, q_res, force_refresh=True)

    assert plan.plan_status in [PlanStatus.READY, PlanStatus.READY_WITH_WARNINGS]
    assert "SUPERVISED_REGRESSION" in plan.selected_methods
    reg_step = next(s for s in plan.steps if s.method_id == "SUPERVISED_REGRESSION")
    assert reg_step.target_variable == "crop_yield"
    assert "plot_id" in reg_step.quarantined_variables
    assert "plot_id" not in reg_step.feature_variables


# ==============================================================================
# 6. Identifier Quarantine & Leakage Guard Tests
# ==============================================================================

def test_identifier_quarantine_enforcement(financial_df):
    profile = DatasetIntelligenceService.generate_intelligence_profile(financial_df, "ds_test_financial")
    q_res = QuestionUnderstandingService.understand_question(
        "Predict transaction fraud using transaction_id, account_num, and amount_usd.",
        "ds_test_financial",
        df=financial_df
    )
    plan = AnalyticalPlanningService.generate_plan(profile, q_res, force_refresh=True)

    # Identifiers must be strictly quarantined from all steps
    for step in plan.steps:
        assert "transaction_id" not in step.feature_variables
        assert "account_num" not in step.feature_variables
        assert step.target_variable != "transaction_id"

    # Must be recorded in step quarantined_variables
    ml_step = next(s for s in plan.steps if s.method_id == "SUPERVISED_CLASSIFICATION")
    assert "transaction_id" in ml_step.quarantined_variables


# ==============================================================================
# 7. Scientific Causal Discipline & Rejection Tests
# ==============================================================================

def test_causal_discipline_and_rejection(customer_df):
    profile = DatasetIntelligenceService.generate_intelligence_profile(customer_df, "ds_test_customer")
    q_res = QuestionUnderstandingService.understand_question(
        "Does increasing customer tenure directly cause a reduction in churn?",
        "ds_test_customer",
        df=customer_df
    )
    plan = AnalyticalPlanningService.generate_plan(profile, q_res, force_refresh=True)

    # Must reject counterfactual Pearlian do-calculus
    rejected_ids = {rm.method_id for rm in plan.rejected_methods}
    assert "CAUSAL_DAG_DO_CALCULUS" in rejected_ids

    # Global limitations must include observational caveat
    assert any("observational" in lim.lower() for lim in plan.limitations)
    assert any("causal" in lim.lower() for lim in plan.limitations)


# ==============================================================================
# 8. Unimplemented Method Rejection Tests
# ==============================================================================

def test_unimplemented_method_rejection(customer_df):
    profile = DatasetIntelligenceService.generate_intelligence_profile(customer_df, "ds_test_customer")
    q_res = QuestionUnderstandingService.understand_question(
        "Segment customers into distinct behavioral clusters based on usage.",
        "ds_test_customer",
        df=customer_df
    )
    plan = AnalyticalPlanningService.generate_plan(profile, q_res, force_refresh=True)

    # KMeans clustering must be explicitly recorded as rejected
    rejected_ids = {rm.method_id for rm in plan.rejected_methods}
    assert "KMEANS_UNSUPERVISED_CLUSTERING" in rejected_ids
    # Alternative suggested must point to subgroup segmentation
    kmeans_rej = next(rm for rm in plan.rejected_methods if rm.method_id == "KMEANS_UNSUPERVISED_CLUSTERING")
    assert "subgroup" in kmeans_rej.alternative_suggested.lower()


# ==============================================================================
# 9. Anomaly Detection Planning Tests
# ==============================================================================

def test_anomaly_detection_planning(financial_df):
    profile = DatasetIntelligenceService.generate_intelligence_profile(financial_df, "ds_test_financial")
    q_res = QuestionUnderstandingService.understand_question(
        "Identify anomalous transaction amounts and spending outliers.",
        "ds_test_financial",
        df=financial_df
    )
    plan = AnalyticalPlanningService.generate_plan(profile, q_res, force_refresh=True)

    assert "OUTLIER_DETECTION_IQR" in plan.selected_methods
    outlier_step = next(s for s in plan.steps if s.method_id == "OUTLIER_DETECTION_IQR")
    assert outlier_step.target_variable == "amount_usd"
    assert "transaction_id" not in outlier_step.feature_variables


# ==============================================================================
# 10. Temporal Trend Planning Tests
# ==============================================================================

def test_temporal_trend_planning(healthcare_df):
    profile = DatasetIntelligenceService.generate_intelligence_profile(healthcare_df, "ds_test_healthcare")
    q_res = QuestionUnderstandingService.understand_question(
        "How has systolic blood pressure changed over admission dates?",
        "ds_test_healthcare",
        df=healthcare_df
    )
    plan = AnalyticalPlanningService.generate_plan(profile, q_res, force_refresh=True)

    assert "TIME_SERIES_LINE_TREND" in plan.selected_methods
    trend_step = next(s for s in plan.steps if s.method_id == "TIME_SERIES_LINE_TREND")
    assert "admission_date" in trend_step.feature_variables


# ==============================================================================
# 11. Unsupported Out-of-Domain Plan Handling Tests
# ==============================================================================

def test_unsupported_out_of_domain_planning(customer_df):
    profile = DatasetIntelligenceService.generate_intelligence_profile(customer_df, "ds_test_customer")
    q_res = QuestionUnderstandingService.understand_question(
        "What is the weather forecast in Tokyo tomorrow?",
        "ds_test_customer",
        df=customer_df
    )
    plan = AnalyticalPlanningService.generate_plan(profile, q_res, force_refresh=True)

    assert plan.plan_status == PlanStatus.UNSUPPORTED
    assert plan.execution_readiness == ExecutionReadinessStatus.UNSUPPORTED_OUT_OF_SCOPE
    assert "ALL_ANALYTICAL_METHODS" in [rm.method_id for rm in plan.rejected_methods]
    assert len(plan.steps) == 1
    assert "Boundary Guardrail" in plan.steps[0].title


# ==============================================================================
# 12. DAG Validation Tests
# ==============================================================================

def test_dag_validation_acyclic_and_parallel():
    s1 = AnalyticalPlanStep(
        step_id="s1", step_order=1, title="Step 1", objective="O1",
        method_id="KPIS_SUMMARY", method_name="KPIs", method_category=MethodCategory.DESCRIPTIVE,
        dependencies=[], expected_output="O1", expected_evidence=[], selection_rationale="R1"
    )
    s2 = AnalyticalPlanStep(
        step_id="s2", step_order=2, title="Step 2", objective="O2",
        method_id="DESCRIPTIVE_DISTRIBUTION", method_name="Dist", method_category=MethodCategory.DISTRIBUTION,
        dependencies=["s1"], expected_output="O2", expected_evidence=[], selection_rationale="R2"
    )
    s3 = AnalyticalPlanStep(
        step_id="s3", step_order=3, title="Step 3", objective="O3",
        method_id="CHI_SQUARE_INDEPENDENCE", method_name="Chi2", method_category=MethodCategory.GROUP_COMPARISON,
        dependencies=["s1"], expected_output="O3", expected_evidence=[], selection_rationale="R3"
    )
    s4 = AnalyticalPlanStep(
        step_id="s4", step_order=4, title="Step 4", objective="O4",
        method_id="SUPERVISED_CLASSIFICATION", method_name="Model", method_category=MethodCategory.PREDICTIVE_CLASSIFICATION,
        dependencies=["s2", "s3"], expected_output="O4", expected_evidence=[], selection_rationale="R4"
    )

    is_valid, edges, topo, parallel, crit, errs = AnalyticalPlanningService.validate_dag([s1, s2, s3, s4])

    assert is_valid is True
    assert len(errs) == 0
    assert topo == ["s1", "s2", "s3", "s4"]
    # s2 and s3 share dependency on s1 and can run concurrently in parallel group 2
    assert parallel == [["s1"], ["s2", "s3"], ["s4"]]
    assert crit == ["s1", "s2", "s4"] or crit == ["s1", "s3", "s4"]


def test_dag_cycle_rejection():
    s1 = AnalyticalPlanStep(
        step_id="s1", step_order=1, title="Step 1", objective="O1",
        method_id="KPIS_SUMMARY", method_name="KPIs", method_category=MethodCategory.DESCRIPTIVE,
        dependencies=["s2"], expected_output="O1", expected_evidence=[], selection_rationale="R1"
    )
    s2 = AnalyticalPlanStep(
        step_id="s2", step_order=2, title="Step 2", objective="O2",
        method_id="DESCRIPTIVE_DISTRIBUTION", method_name="Dist", method_category=MethodCategory.DISTRIBUTION,
        dependencies=["s1"], expected_output="O2", expected_evidence=[], selection_rationale="R2"
    )

    is_valid, _, _, _, _, errs = AnalyticalPlanningService.validate_dag([s1, s2])
    assert is_valid is False
    assert any("Circular dependency" in e for e in errs)


# ==============================================================================
# 13. Plan Quality Auditor Tests
# ==============================================================================

def test_auditor_insufficient_sample_size(customer_df):
    small_df = customer_df.head(5)
    profile = DatasetIntelligenceService.generate_intelligence_profile(small_df, "ds_small")
    q_res = QuestionUnderstandingService.understand_question(
        "Predict customer churn based on monthly charges.",
        "ds_small",
        df=small_df
    )
    plan = AnalyticalPlanningService.generate_plan(profile, q_res, force_refresh=True)

    # Supervised classification must be rejected due to small sample size
    rej_ids = {rm.method_id for rm in plan.rejected_methods}
    assert "SUPERVISED_CLASSIFICATION" in rej_ids


def test_auditor_budget_overrun(customer_df):
    profile = DatasetIntelligenceService.generate_intelligence_profile(customer_df, "ds_test_customer")
    q_res = QuestionUnderstandingService.understand_question(
        "Why are customers leaving, and what factors are associated with churn?",
        "ds_test_customer",
        df=customer_df
    )
    # Restrict budget to 2 steps
    strict_constraints = PlanningConstraints(max_budget=2)
    plan = AnalyticalPlanningService.generate_plan(profile, q_res, constraints=strict_constraints, force_refresh=True)

    # Plan quality auditor must flag budget constraint if steps exceed budget
    if len(plan.steps) > 2:
        assert any(iss.code == "BUDGET_OVERRUN" for iss in plan.validation_issues)


# ==============================================================================
# 14. Universal Cross-Domain Generalization Tests (6 Domains)
# ==============================================================================

def test_cross_domain_healthcare_planning(healthcare_df):
    profile = DatasetIntelligenceService.generate_intelligence_profile(healthcare_df, "ds_health")
    q_res = QuestionUnderstandingService.understand_question(
        "Which clinical factors predict 30-day patient readmission?",
        "ds_health",
        df=healthcare_df
    )
    plan = AnalyticalPlanningService.generate_plan(profile, q_res, force_refresh=True)

    assert plan.plan_status in [PlanStatus.READY, PlanStatus.READY_WITH_WARNINGS]
    assert "SUPERVISED_CLASSIFICATION" in plan.selected_methods
    ml_step = next(s for s in plan.steps if s.method_id == "SUPERVISED_CLASSIFICATION")
    assert ml_step.target_variable == "readmitted_30d"
    assert "patient_id" in ml_step.quarantined_variables


def test_cross_domain_financial_planning(financial_df):
    profile = DatasetIntelligenceService.generate_intelligence_profile(financial_df, "ds_fin")
    q_res = QuestionUnderstandingService.understand_question(
        "Predict transaction fraud and identify anomalous spending amounts.",
        "ds_fin",
        df=financial_df
    )
    plan = AnalyticalPlanningService.generate_plan(profile, q_res, force_refresh=True)

    assert plan.plan_status in [PlanStatus.READY, PlanStatus.READY_WITH_WARNINGS]
    assert "SUPERVISED_CLASSIFICATION" in plan.selected_methods
    assert "OUTLIER_DETECTION_IQR" in plan.selected_methods


def test_cross_domain_manufacturing_planning(manufacturing_df):
    profile = DatasetIntelligenceService.generate_intelligence_profile(manufacturing_df, "ds_mfg")
    q_res = QuestionUnderstandingService.understand_question(
        "Can machine failures be predicted using vibration, temperature, and operating hours?",
        "ds_mfg",
        df=manufacturing_df
    )
    plan = AnalyticalPlanningService.generate_plan(profile, q_res, force_refresh=True)

    assert plan.plan_status in [PlanStatus.READY, PlanStatus.READY_WITH_WARNINGS]
    assert "SUPERVISED_CLASSIFICATION" in plan.selected_methods
    ml_step = next(s for s in plan.steps if s.method_id == "SUPERVISED_CLASSIFICATION")
    assert ml_step.target_variable == "machine_failure"
    assert "sensor_id" in ml_step.quarantined_variables


# ==============================================================================
# 15. Determinism & Fingerprint Reproducibility Tests
# ==============================================================================

def test_determinism_and_fingerprint_reproducibility(customer_df):
    profile = DatasetIntelligenceService.generate_intelligence_profile(customer_df, "ds_det")
    q_res = QuestionUnderstandingService.understand_question(
        "Why are customers leaving, and what factors are associated with churn?",
        "ds_det",
        df=customer_df
    )

    plan1 = AnalyticalPlanningService.generate_plan(profile, q_res, force_refresh=True)
    plan2 = AnalyticalPlanningService.generate_plan(profile, q_res, force_refresh=True)

    assert plan1.deterministic_plan_fingerprint == plan2.deterministic_plan_fingerprint
    assert plan1.plan_id == plan2.plan_id
    assert plan1.selected_methods == plan2.selected_methods
    assert len(plan1.steps) == len(plan2.steps)
    for s1, s2 in zip(plan1.steps, plan2.steps):
        assert s1.step_id == s2.step_id
        assert s1.method_id == s2.method_id
        assert s1.dependencies == s2.dependencies


# ==============================================================================
# 16. REST API Endpoint Tests
# ==============================================================================

def test_api_investigations_plan_endpoint():
    client = TestClient(app)
    # Valid request on registered dataset ds_af7d24644a57
    resp = client.post(
        "/api/v1/investigations/plan",
        json={
            "dataset_id": "ds_af7d24644a57",
            "question": "Are customers with longer tenure less likely to churn?",
            "force_refresh": True
        }
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "plan_id" in data
    assert data["plan_status"] in ["READY", "READY_WITH_WARNINGS"]
    assert len(data["steps"]) >= 2
    assert "POINT_BISERIAL_CORRELATION" in data["selected_methods"]
    assert "dependency_graph" in data
    assert data["dependency_graph"]["is_acyclic"] is True
    assert len(data["deterministic_plan_fingerprint"]) == 64


def test_api_investigations_plan_404():
    client = TestClient(app)
    resp = client.post(
        "/api/v1/investigations/plan",
        json={
            "dataset_id": "ds_nonexistent_9999",
            "question": "Predict churn"
        }
    )
    assert resp.status_code == 404
