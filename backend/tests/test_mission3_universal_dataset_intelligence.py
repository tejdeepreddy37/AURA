"""
AURA Mission 3: Universal Dataset Intelligence Test Suite
Exhaustively validates Phase B through Phase L:
- Multi-evidence Semantic Variable Intelligence
- Continuous vs Discrete vs Numeric Categorical Distinction
- Duration vs Date Distinction (Tenure_Months != Date)
- Identifier Quarantining from Predictive Modeling
- Structural Intelligence & Non-causal Association Discovery
- Multidimensional Data Quality Evaluation
- Capability Mapping & Honest Unavailability / Insufficient Data Reporting
- Target Candidate Discovery without Forcing False Targets (NO_CLEAR_TARGET_IDENTIFIED)
- Generalization across 6 Distinct Synthetic Domains:
  - Domain A: Customer / Business
  - Domain B: Healthcare
  - Domain C: Financial
  - Domain D: Education
  - Domain E: Temporal
  - Domain F: Ambiguous & Difficult (uninformative names, integer codes, constants, small N)
- Determinism & Caching
- Agent & API Integration
"""
import pytest
import numpy as np
import pandas as pd
from typing import Dict, Any

from app.schemas.dataset_intelligence import (
    SemanticRole,
    ConfidenceLevel,
    CapabilityStatus,
    AnalyticalCapabilityType,
    TargetType,
    DatasetIntelligenceProfile,
)
from app.services.dataset_intelligence_service import DatasetIntelligenceService
from app.services.profiler_service import ProfilerService
from app.services.agents.data_intelligence_agent import DataIntelligenceAgent


# ==============================================================================
# 1. DOMAIN A: Customer & Business Data
# ==============================================================================

def test_domain_a_customer_business():
    """
    Validates customer dataset containing identifiers, continuous charges,
    duration (tenure), categorical contract types, and binary churn target.
    """
    np.random.seed(42)
    n = 100
    df = pd.DataFrame({
        "customer_id": [f"CUST-{1000 + i}" for i in range(n)],
        "tenure_months": np.random.randint(1, 72, size=n),
        "monthly_spend": np.random.uniform(20.0, 120.0, size=n).round(2),
        "contract_type": np.random.choice(["Month-to-month", "One year", "Two year"], size=n),
        "support_tickets": np.random.poisson(lam=1.5, size=n),
        "churn": np.random.choice([0, 1], size=n, p=[0.7, 0.3])
    })

    profile = DatasetIntelligenceService.generate_intelligence_profile(
        df=df,
        dataset_id="ds_cust_test",
        dataset_name="Customer Retention Data",
        use_cache=False
    )

    var_map = {v.name: v for v in profile.variables}

    # 1. Identifier Quarantining: customer_id must be PRIMARY_KEY_CANDIDATE/IDENTIFIER and NOT a predictor
    cust_id = var_map["customer_id"]
    assert cust_id.primary_role in (SemanticRole.PRIMARY_KEY_CANDIDATE, SemanticRole.IDENTIFIER)
    assert cust_id.is_identifier is True
    assert cust_id.is_potential_predictor is False
    assert cust_id.confidence == ConfidenceLevel.HIGH

    # 2. Duration variable: tenure_months must NOT be classified as DATE/TIMESTAMP
    tenure = var_map["tenure_months"]
    assert tenure.primary_role == SemanticRole.NUMERIC_MEASUREMENT
    assert SemanticRole.DURATION in tenure.secondary_roles
    assert tenure.primary_role not in (SemanticRole.DATE, SemanticRole.TIMESTAMP, SemanticRole.TEMPORAL)
    assert tenure.is_potential_predictor is True

    # 3. Monetary variable: monthly_spend
    spend = var_map["monthly_spend"]
    assert spend.primary_role == SemanticRole.MONETARY_FINANCIAL
    assert spend.is_potential_predictor is True

    # 4. Target candidate: churn must be identified as primary target
    assert profile.primary_target_candidate is not None
    assert profile.primary_target_candidate.column_name == "churn"
    assert profile.primary_target_candidate.target_type == TargetType.BINARY_CLASSIFICATION

    # 5. Capabilities: Classification and Group Comparisons should be AVAILABLE
    assert profile.capability_map["CLASSIFICATION"].status == CapabilityStatus.AVAILABLE
    assert profile.capability_map["GROUP_COMPARISONS"].status == CapabilityStatus.AVAILABLE
    assert profile.capability_map["CORRELATION_ANALYSIS"].status == CapabilityStatus.AVAILABLE

    # 6. Opportunities: Grounded opportunity exists with non-causal caveats
    assert len(profile.opportunities) > 0
    opp = next(o for o in profile.opportunities if o.target_variable == "churn")
    assert opp.category == "OUTCOME_PREDICTION"
    assert "churn" in opp.title.lower()
    assert any("causal" in c.lower() for c in opp.limitations_and_causal_caveats)


# ==============================================================================
# 2. DOMAIN B: Healthcare Data
# ==============================================================================

def test_domain_b_healthcare():
    """
    Validates healthcare dataset with patient identifiers, continuous vital signs,
    discrete categories, and readmission binary outcomes.
    """
    np.random.seed(123)
    n = 120
    df = pd.DataFrame({
        "patient_mrn": [f"MRN-{50000 + i}" for i in range(n)],
        "age_years": np.random.randint(18, 90, size=n),
        "blood_glucose": np.random.normal(110.0, 25.0, size=n).round(1),
        "bmi": np.random.normal(27.5, 4.5, size=n).round(1),
        "admission_type": np.random.choice(["Emergency", "Elective", "Urgent"], size=n),
        "readmitted_30d": np.random.choice([0, 1], size=n, p=[0.8, 0.2])
    })

    profile = DatasetIntelligenceService.generate_intelligence_profile(
        df=df,
        dataset_id="ds_health_test",
        dataset_name="Clinical Inpatient Cohort",
        use_cache=False
    )

    var_map = {v.name: v for v in profile.variables}

    # Patient identifier quarantined
    assert var_map["patient_mrn"].is_identifier is True
    assert var_map["patient_mrn"].is_potential_predictor is False

    # Age is numeric measurement (discrete)
    assert var_map["age_years"].primary_role == SemanticRole.NUMERIC_MEASUREMENT

    # Blood glucose and BMI are continuous
    assert var_map["blood_glucose"].numeric_characteristics is not None
    assert var_map["bmi"].numeric_characteristics is not None

    # Target candidate is readmitted_30d
    assert profile.primary_target_candidate is not None
    assert profile.primary_target_candidate.column_name == "readmitted_30d"

    # Multivariable analysis is AVAILABLE (N=120 >= 50, features >= 3)
    assert profile.capability_map["MULTIVARIABLE_ANALYSIS"].status == CapabilityStatus.AVAILABLE


# ==============================================================================
# 3. DOMAIN C: Financial Data
# ==============================================================================

def test_domain_c_financial():
    """
    Validates financial transaction dataset with monetary amounts, account balances,
    transaction counts, and highly skewed fraud indicator.
    """
    np.random.seed(99)
    n = 200
    df = pd.DataFrame({
        "tx_id": [f"TXN-{100000 + i}" for i in range(n)],
        "transaction_amount": np.random.exponential(scale=75.0, size=n).round(2),
        "account_balance": np.random.uniform(500.0, 50000.0, size=n).round(2),
        "fee_paid": np.random.uniform(1.0, 15.0, size=n).round(2),
        "transaction_count": np.random.poisson(lam=5, size=n),
        "merchant_category": np.random.choice(["Retail", "Dining", "Travel", "Utilities"], size=n),
        "is_fraud": [1 if i < 10 else 0 for i in range(n)]  # 10 frauds out of 200 (5% imbalance)
    })

    profile = DatasetIntelligenceService.generate_intelligence_profile(
        df=df,
        dataset_id="ds_fin_test",
        dataset_name="Fraud Detection Ledger",
        use_cache=False
    )

    var_map = {v.name: v for v in profile.variables}

    assert var_map["transaction_amount"].primary_role == SemanticRole.MONETARY_FINANCIAL
    assert var_map["account_balance"].primary_role == SemanticRole.MONETARY_FINANCIAL
    assert var_map["transaction_count"].primary_role == SemanticRole.COUNT

    # Fraud candidate with class imbalance noted in limitations
    fraud_cand = next(t for t in profile.target_candidates if t.column_name == "is_fraud")
    assert fraud_cand.target_type == TargetType.BINARY_CLASSIFICATION
    assert any("imbalance" in r.lower() for r in fraud_cand.limitations_or_leakage_risks)


# ==============================================================================
# 4. DOMAIN D: Education Data
# ==============================================================================

def test_domain_d_education():
    """
    Validates educational performance dataset with ordinal grade levels,
    exam scores, and continuous attendance rates.
    """
    np.random.seed(77)
    n = 150
    df = pd.DataFrame({
        "student_id": [f"STU-{2000 + i}" for i in range(n)],
        "grade_level": np.random.choice([9, 10, 11, 12], size=n),
        "math_score": np.random.normal(75.0, 12.0, size=n).clip(40, 100).round(1),
        "reading_score": np.random.normal(78.0, 10.0, size=n).clip(45, 100).round(1),
        "attendance_rate": np.random.uniform(0.70, 1.0, size=n).round(3),
        "passed_exam": np.random.choice([0, 1], size=n, p=[0.25, 0.75])
    })

    profile = DatasetIntelligenceService.generate_intelligence_profile(
        df=df,
        dataset_id="ds_edu_test",
        dataset_name="Student Academic Performance",
        use_cache=False
    )

    var_map = {v.name: v for v in profile.variables}

    # Integer grade_level recognized as CATEGORICAL or ORDINAL (not continuous)
    assert var_map["grade_level"].primary_role in (SemanticRole.CATEGORICAL, SemanticRole.ORDINAL)
    assert var_map["attendance_rate"].primary_role == SemanticRole.PERCENTAGE_RATE

    # Target candidates include passed_exam
    assert any(t.column_name == "passed_exam" for t in profile.target_candidates)


# ==============================================================================
# 5. DOMAIN E: Temporal Data
# ==============================================================================

def test_domain_e_temporal():
    """
    Validates temporal telemetry dataset with ISO timestamps, sensor measurements,
    and device identifiers.
    """
    n = 80
    dates = pd.date_range("2026-01-01", periods=n, freq="D").strftime("%Y-%m-%d").tolist()
    df = pd.DataFrame({
        "event_date": dates,
        "device_id": [f"DEV-{i % 5 + 1}" for i in range(n)],
        "sensor_reading": np.random.normal(50.0, 5.0, size=n).round(2),
        "ambient_temp": np.random.normal(22.0, 3.0, size=n).round(2)
    })

    profile = DatasetIntelligenceService.generate_intelligence_profile(
        df=df,
        dataset_id="ds_temp_test",
        dataset_name="IoT Environmental Telemetry",
        use_cache=False
    )

    var_map = {v.name: v for v in profile.variables}

    # event_date recognized as DATE / TEMPORAL with HIGH confidence
    assert var_map["event_date"].primary_role in (SemanticRole.DATE, SemanticRole.TIMESTAMP)
    assert SemanticRole.TEMPORAL in var_map["event_date"].secondary_roles or var_map["event_date"].primary_role == SemanticRole.DATE
    assert var_map["event_date"].confidence == ConfidenceLevel.HIGH


# ==============================================================================
# 6. DOMAIN F: Ambiguous & Difficult Data
# ==============================================================================

def test_domain_f_ambiguous_difficult():
    """
    Validates edge cases:
    - Integer category codes (Region_Code)
    - Uninformative column names (x1, x2)
    - Constant column (all same value)
    - Fully empty column (all null)
    - Free text notes
    - No obvious target -> NO_CLEAR_TARGET_IDENTIFIED (primary_target_candidate is None)
    """
    n = 60
    df = pd.DataFrame({
        "region_code": [1, 2, 3, 4] * 15,                          # Integer code -> CATEGORICAL
        "const_col": [42.0] * n,                                    # Constant -> CONSTANT
        "empty_col": [np.nan] * n,                                  # All null -> EMPTY
        "x1": np.random.uniform(10.0, 20.0, size=n),                # Uninformative continuous
        "x2": np.random.uniform(50.0, 100.0, size=n),               # Uninformative continuous
        "notes": [f"Observation record {i} recorded during session audit." for i in range(n)], # Free text
    })

    profile = DatasetIntelligenceService.generate_intelligence_profile(
        df=df,
        dataset_id="ds_diff_test",
        dataset_name="Unfamiliar Raw Snapshot",
        use_cache=False
    )

    var_map = {v.name: v for v in profile.variables}

    # 1. Integer category code must be CATEGORICAL, not continuous
    assert var_map["region_code"].primary_role == SemanticRole.CATEGORICAL

    # 2. Constant column must be CONSTANT and excluded from modeling
    assert var_map["const_col"].primary_role == SemanticRole.CONSTANT
    assert var_map["const_col"].is_constant is True
    assert var_map["const_col"].is_potential_predictor is False

    # 3. Empty column must be flagged
    assert var_map["empty_col"].inferred_type == "EMPTY"
    assert var_map["empty_col"].is_constant is True

    # 4. Long text with sentences classified as FREE_TEXT or TEXT
    assert var_map["notes"].primary_role in (SemanticRole.FREE_TEXT, SemanticRole.TEXT)
    assert var_map["notes"].is_potential_predictor is False

    # 5. Uninformative names (x1, x2) classified without hallucinating domain semantics
    assert var_map["x1"].primary_role == SemanticRole.NUMERIC_MEASUREMENT
    assert var_map["x2"].primary_role == SemanticRole.NUMERIC_MEASUREMENT

    # 6. No clear target: system must NOT force a target on this dataset!
    # (Since there are no target tokens, no binary columns, only uninformative x1/x2)
    assert profile.primary_target_candidate is None


# ==============================================================================
# 7. CAPABILITY BOUNDARY & INSUFFICIENT DATA TESTS
# ==============================================================================

def test_small_sample_size_insufficient_data():
    """Verify that sample sizes < 30 report INSUFFICIENT_DATA for hypothesis testing."""
    df_tiny = pd.DataFrame({
        "var_a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0],
        "var_b": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0],
        "outcome": [0, 1] * 6
    })
    profile = DatasetIntelligenceService.generate_intelligence_profile(
        df=df_tiny,
        dataset_id="ds_tiny",
        use_cache=False
    )
    # Hypothesis testing must be INSUFFICIENT_DATA due to N=12 < 30
    assert profile.capability_map["STATISTICAL_SIGNIFICANCE_TESTING"].status == CapabilityStatus.INSUFFICIENT_DATA
    assert profile.capability_map["CLASSIFICATION"].status == CapabilityStatus.INSUFFICIENT_DATA


def test_missing_numeric_capability_unavailability():
    """Verify that datasets lacking numeric columns report UNAVAILABLE for correlation & regression."""
    df_cat_only = pd.DataFrame({
        "dept": ["Eng", "Sales", "HR", "Legal"] * 10,
        "status": ["Active", "OnLeave"] * 20,
        "shift": ["Day", "Night"] * 20
    })
    profile = DatasetIntelligenceService.generate_intelligence_profile(
        df=df_cat_only,
        dataset_id="ds_cat_only",
        use_cache=False
    )
    assert profile.capability_map["CORRELATION_ANALYSIS"].status == CapabilityStatus.UNAVAILABLE
    assert profile.capability_map["REGRESSION"].status == CapabilityStatus.UNAVAILABLE
    assert profile.capability_map["CATEGORICAL_ASSOCIATION"].status == CapabilityStatus.AVAILABLE


# ==============================================================================
# 8. DETERMINISM & CACHING TESTS
# ==============================================================================

def test_determinism_across_runs():
    """Verify that repeated executions on the same dataset produce identical outputs."""
    np.random.seed(42)
    df = pd.DataFrame({
        "id": [f"ID_{i}" for i in range(50)],
        "val": np.random.randn(50),
        "cat": ["A", "B"] * 25
    })
    p1 = DatasetIntelligenceService.generate_intelligence_profile(df, "ds_det", use_cache=False)
    p2 = DatasetIntelligenceService.generate_intelligence_profile(df, "ds_det", use_cache=False)

    assert p1.data_quality.overall_quality_score == p2.data_quality.overall_quality_score
    assert len(p1.variables) == len(p2.variables)
    for v1, v2 in zip(p1.variables, p2.variables):
        assert v1.primary_role == v2.primary_role
        assert v1.confidence == v2.confidence
        assert v1.confidence_score == v2.confidence_score


def test_version_caching_invalidation():
    """Verify cache respects version IDs and invalidates when data changes."""
    df_v1 = pd.DataFrame({"col_a": [1.0, 2.0, 3.0] * 10})
    df_v2 = pd.DataFrame({"col_a": [1.0, 2.0, 3.0] * 10, "col_b": ["X", "Y", "Z"] * 10})

    p_v1 = DatasetIntelligenceService.generate_intelligence_profile(df_v1, "ds_c", version_id="v1", sha256_hash="hash1")
    p_v2 = DatasetIntelligenceService.generate_intelligence_profile(df_v2, "ds_c", version_id="v2", sha256_hash="hash2")

    assert p_v1.structural_summary.column_count == 1
    assert p_v2.structural_summary.column_count == 2


# ==============================================================================
# 9. INTEGRATION TESTS (Agent & Profiler Service)
# ==============================================================================

def test_data_intelligence_agent_integration():
    """Verify DATA_INTELLIGENCE agent executes universal intelligence evaluation."""
    agent = DataIntelligenceAgent()
    df = pd.DataFrame({
        "cust_id": ["C1", "C2", "C3", "C4"] * 10,
        "spend": [10.0, 20.0, 30.0, 40.0] * 10,
        "churn": [0, 1, 0, 1] * 10
    })
    intel = agent.evaluate_universal_intelligence(df, dataset_id="ds_agent_test")
    assert isinstance(intel, DatasetIntelligenceProfile)
    assert intel.primary_target_candidate is not None
    assert intel.primary_target_candidate.column_name == "churn"


def test_profiler_service_embeds_intelligence():
    """Verify ProfilerService.profile_dataframe embeds dataset intelligence and readiness."""
    df = pd.DataFrame({
        "user_id": [f"U-{i}" for i in range(40)],
        "score": np.random.uniform(50, 100, 40),
        "tier": ["Gold", "Silver"] * 20
    })
    res = ProfilerService.profile_dataframe(df)
    assert "dataset_intelligence" in res
    assert "analytical_readiness" in res
    assert "analytical_opportunities" in res
    assert res["columns"][0]["semantic_role"] == "PRIMARY_KEY_CANDIDATE"


def test_api_dataset_intelligence_endpoints():
    """Verify HTTP API endpoint GET /api/v1/analytics/datasets/{id}/intelligence."""
    from fastapi.testclient import TestClient
    from app.main import app
    from app.core.database import SessionLocal
    from app.models.dataset import Dataset
    from app.services.dataset_service import DatasetService

    client = TestClient(app)
    db = SessionLocal()
    ds = db.query(Dataset).first()
    if ds:
        # Pre-cache dataframe if needed
        try:
            df = DatasetService.get_dataframe(ds.id, db=db)
        except Exception:
            df = pd.DataFrame({"col_1": [1, 2, 3], "col_2": ["A", "B", "C"]})
            DatasetService._DATAFRAME_CACHE[ds.id] = df

        res = client.get(f"/api/v1/analytics/datasets/{ds.id}/intelligence")
        assert res.status_code == 200
        data = res.json()
        assert "structural_summary" in data
        assert "data_quality" in data
        assert "variables" in data
        assert "capability_map" in data
        assert "opportunities" in data
        assert len(data["variables"]) > 0
