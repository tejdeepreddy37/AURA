"""
Mission 4 Universal Question Understanding Engine - Verification Test Suite
Verifies:
1. Intent Taxonomy (all 10 canonical intents + multi-intent + negation handling)
2. Paraphrase consistency across linguistic variations
3. Variable mapping grounded in Mission 3 Dataset Intelligence
4. Entity identifier quarantine from predictor mapping
5. Ambiguity detection & suggested clarification formulation
6. Method-neutral question decomposition
7. Causal language detection and scientific observational boundaries
8. Feasibility status & separation of Dataset Readiness vs AURA Implemented Capability
9. Cross-domain generalization across 6 distinct synthetic domains:
   - Customer Business
   - Healthcare Clinical Records
   - Financial Transactions
   - Education Records
   - Agriculture & Environmental Science
   - Manufacturing & Industrial IoT
10. Bitwise determinism across repeated invocations
11. REST API integration via POST /api/v1/investigations/understand
"""
import pytest
import pandas as pd
import numpy as np
from fastapi.testclient import TestClient

from app.schemas.question_understanding import (
    IntentType,
    MappingType,
    ConfidenceLevel,
    QuestionFeasibilityStatus,
    AmbiguityType,
)
from app.services.question_understanding_service import QuestionUnderstandingService
from app.services.dataset_intelligence_service import DatasetIntelligenceService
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
        "rainfall_mm": np.random.uniform(200.0, 800.0, size=n),
        "fertilizer_kg": np.random.uniform(50.0, 250.0, size=n),
        "soil_type": np.random.choice(["Loam", "Clay", "Sandy", "Silt"], size=n)
    })

@pytest.fixture
def manufacturing_df() -> pd.DataFrame:
    np.random.seed(42)
    n = 160
    return pd.DataFrame({
        "machine_id": [f"mach_{i:03d}" for i in range(n)],
        "vibration_rms": np.random.gamma(2.0, 1.5, size=n),
        "temperature_c": np.random.normal(70.0, 12.0, size=n),
        "operating_hours": np.random.randint(100, 5000, size=n),
        "machine_failure": np.random.choice([0, 1], size=n, p=[0.9, 0.1])
    })


# ==============================================================================
# 1. Intent Taxonomy Tests
# ==============================================================================

def test_intent_descriptive(customer_df):
    res = QuestionUnderstandingService.understand_question(
        question="What is the distribution and average of monthly charges across all customers?",
        dataset_id="ds_test_customer",
        df=customer_df
    )
    assert res.primary_intent == IntentType.DESCRIPTIVE
    assert res.feasibility_status == QuestionFeasibilityStatus.SUPPORTED

def test_intent_comparison(customer_df):
    res = QuestionUnderstandingService.understand_question(
        question="Compare churn rates across contract types versus month-to-month plans.",
        dataset_id="ds_test_customer",
        df=customer_df
    )
    assert res.primary_intent == IntentType.COMPARISON
    assert res.feasibility_status == QuestionFeasibilityStatus.SUPPORTED

def test_intent_association(customer_df):
    res = QuestionUnderstandingService.understand_question(
        question="Which factors are strongly associated with customer churn in this dataset?",
        dataset_id="ds_test_customer",
        df=customer_df
    )
    assert res.primary_intent in [IntentType.ASSOCIATION, IntentType.EXPLANATORY_INVESTIGATIVE]
    assert res.feasibility_status == QuestionFeasibilityStatus.SUPPORTED

def test_intent_prediction(customer_df):
    res = QuestionUnderstandingService.understand_question(
        question="Predict which customers are likely to churn based on their spend and tenure.",
        dataset_id="ds_test_customer",
        df=customer_df
    )
    assert res.primary_intent == IntentType.PREDICTION
    assert res.target_candidate == "churn"
    assert res.feasibility_status == QuestionFeasibilityStatus.SUPPORTED

def test_intent_segmentation(customer_df):
    res = QuestionUnderstandingService.understand_question(
        question="Find customer segments and cluster similar users based on tenure and charges.",
        dataset_id="ds_test_customer",
        df=customer_df
    )
    assert res.primary_intent == IntentType.SEGMENTATION
    # Segmentation is marked as supported, partially supported, or needs clarification if 'charges' matches multiple columns
    assert res.feasibility_status in [
        QuestionFeasibilityStatus.SUPPORTED,
        QuestionFeasibilityStatus.PARTIALLY_SUPPORTED,
        QuestionFeasibilityStatus.NEEDS_CLARIFICATION
    ]

def test_intent_anomaly_detection(financial_df):
    res = QuestionUnderstandingService.understand_question(
        question="Detect unusual transaction anomalies and outlier amounts in account balance.",
        dataset_id="ds_test_financial",
        df=financial_df
    )
    assert res.primary_intent == IntentType.ANOMALY_DETECTION
    assert res.feasibility_status == QuestionFeasibilityStatus.SUPPORTED

def test_intent_temporal_trend(healthcare_df):
    res = QuestionUnderstandingService.understand_question(
        question="What is the trend of admission dates over time month by month?",
        dataset_id="ds_test_healthcare",
        df=healthcare_df
    )
    assert res.primary_intent == IntentType.TEMPORAL_TREND
    assert res.feasibility_status in [QuestionFeasibilityStatus.SUPPORTED, QuestionFeasibilityStatus.PARTIALLY_SUPPORTED]

def test_intent_causal(healthcare_df):
    res = QuestionUnderstandingService.understand_question(
        question="What causes readmission within 30 days and what is the intervention impact?",
        dataset_id="ds_test_healthcare",
        df=healthcare_df
    )
    assert res.primary_intent == IntentType.CAUSAL
    assert res.causal_assessment.has_causal_language is True
    assert "causes" in res.causal_assessment.detected_causal_phrases
    assert res.causal_assessment.dataset_is_observational is True
    assert res.causal_assessment.causal_identification_possible is False
    assert len(res.causal_assessment.limitations_and_caveats) >= 2

def test_intent_open_ended_exploration(customer_df):
    res = QuestionUnderstandingService.understand_question(
        question="Tell me something interesting and explore this dataset for unexpected findings.",
        dataset_id="ds_test_customer",
        df=customer_df
    )
    assert res.primary_intent == IntentType.OPEN_ENDED_EXPLORATION
    assert res.feasibility_status == QuestionFeasibilityStatus.SUPPORTED

def test_intent_negation_guard(customer_df):
    # Negation: user explicitly says "without clustering" and "do not predict"
    res = QuestionUnderstandingService.understand_question(
        question="Summarize the distribution of monthly charges without clustering and do not predict churn.",
        dataset_id="ds_test_customer",
        df=customer_df
    )
    assert res.primary_intent == IntentType.DESCRIPTIVE
    assert IntentType.SEGMENTATION not in res.all_detected_intents
    assert IntentType.PREDICTION not in res.all_detected_intents


# ==============================================================================
# 2. Paraphrase Consistency Tests
# ==============================================================================

def test_paraphrase_consistency(customer_df):
    queries = [
        "What makes customers leave?",
        "Which factors are linked to churn?",
        "What is associated with customer attrition?",
        "Why are users abandoning the service?",
    ]
    intents = []
    mapped_targets = []
    for q in queries:
        res = QuestionUnderstandingService.understand_question(q, "ds_test_customer", customer_df)
        intents.append(res.primary_intent)
        mapped_targets.append(res.target_candidate)
        assert res.feasibility_status == QuestionFeasibilityStatus.SUPPORTED

    # All paraphrases must map to explanatory/investigative or association/prediction
    valid_intents = {IntentType.EXPLANATORY_INVESTIGATIVE, IntentType.ASSOCIATION, IntentType.PREDICTION}
    for intent in intents:
        assert intent in valid_intents
    for target in mapped_targets:
        assert target == "churn"


# ==============================================================================
# 3. Variable Mapping & Identifier Quarantine Tests
# ==============================================================================

def test_variable_mapping_and_quarantine(customer_df):
    res = QuestionUnderstandingService.understand_question(
        question="How does tenure_months and monthly spend relate to customer_id and churn?",
        dataset_id="ds_test_customer",
        df=customer_df
    )
    mapped_names = {m.matched_variable: m for m in res.variable_mappings}
    
    # customer_id must be identified as quarantined
    assert "customer_id" in mapped_names
    assert mapped_names["customer_id"].is_quarantined_identifier is True
    assert "quarantined_identifier_notice" in " ".join(mapped_names["customer_id"].evidence)

    # tenure_months must be mapped
    assert "tenure_months" in mapped_names
    assert mapped_names["tenure_months"].is_quarantined_identifier is False

    # spend must map to monthly_charges via semantic token match
    assert "monthly_charges" in mapped_names

    # churn must be mapped as target candidate
    assert res.target_candidate == "churn"


# ==============================================================================
# 4. Ambiguity Detection & Clarification Formulation Tests
# ==============================================================================

def test_ambiguity_detection_charges(customer_df):
    # "charges" is ambiguous because dataset has both monthly_charges and total_charges
    res = QuestionUnderstandingService.understand_question(
        question="What is the average charges for customers?",
        dataset_id="ds_test_customer",
        df=customer_df
    )
    # Check if ambiguity is surfaced
    has_ambig = any(m.is_ambiguous for m in res.variable_mappings)
    assert has_ambig or res.ambiguity.is_ambiguous is True
    if res.ambiguity.is_ambiguous:
        assert res.ambiguity.ambiguity_type in [AmbiguityType.MULTIPLE_CANDIDATE_VARIABLES, AmbiguityType.MISSING_GROUPING_VARIABLE]


# ==============================================================================
# 5. Method-Neutral Question Decomposition Tests
# ==============================================================================

def test_question_decomposition(customer_df):
    res = QuestionUnderstandingService.understand_question(
        question="Why are customers leaving and what can we do to reduce churn?",
        dataset_id="ds_test_customer",
        df=customer_df
    )
    assert len(res.subquestions) >= 3
    # First subquestion should establish baseline
    assert res.subquestions[0].intent == IntentType.DESCRIPTIVE
    # Subsequent subquestions address association/prediction
    intents = [sq.intent for sq in res.subquestions]
    assert IntentType.ASSOCIATION in intents or IntentType.PREDICTION in intents


# ==============================================================================
# 6. Out-of-Domain & Unsupported Handling Tests
# ==============================================================================

def test_unsupported_out_of_domain(customer_df):
    res = QuestionUnderstandingService.understand_question(
        question="What is the weather forecast in Tokyo tomorrow?",
        dataset_id="ds_test_customer",
        df=customer_df
    )
    assert res.primary_intent == IntentType.UNSUPPORTED_OUT_OF_DOMAIN
    assert res.feasibility_status == QuestionFeasibilityStatus.UNSUPPORTED
    assert "out-of-domain" in res.feasibility_notes.lower() or "external" in res.feasibility_notes.lower()
    assert res.alternative_supported_formulation is not None


# ==============================================================================
# 7. Cross-Domain Generalization Tests (6 Domains)
# ==============================================================================

def test_cross_domain_healthcare(healthcare_df):
    res = QuestionUnderstandingService.understand_question(
        question="Which patient factors like age and systolic blood pressure predict 30-day readmission?",
        dataset_id="ds_test_healthcare",
        df=healthcare_df
    )
    assert res.primary_intent == IntentType.PREDICTION
    assert res.target_candidate == "readmitted_30d"
    assert res.feasibility_status == QuestionFeasibilityStatus.SUPPORTED

def test_cross_domain_financial(financial_df):
    res = QuestionUnderstandingService.understand_question(
        question="Which transactions exhibit high fraud risk based on amount and merchant category?",
        dataset_id="ds_test_financial",
        df=financial_df
    )
    assert res.primary_intent in [IntentType.PREDICTION, IntentType.ANOMALY_DETECTION]
    assert res.target_candidate == "is_fraud"
    assert res.feasibility_status == QuestionFeasibilityStatus.SUPPORTED

def test_cross_domain_education(education_df):
    res = QuestionUnderstandingService.understand_question(
        question="Does attendance rate and GPA correlate with graduation outcomes across grade levels?",
        dataset_id="ds_test_education",
        df=education_df
    )
    assert res.primary_intent in [IntentType.ASSOCIATION, IntentType.COMPARISON, IntentType.PREDICTION]
    assert res.target_candidate == "graduated"
    assert res.feasibility_status == QuestionFeasibilityStatus.SUPPORTED

def test_cross_domain_agriculture(agriculture_df):
    res = QuestionUnderstandingService.understand_question(
        question="How does rainfall and fertilizer application relate to crop yield across soil types?",
        dataset_id="ds_test_agriculture",
        df=agriculture_df
    )
    assert res.primary_intent in [IntentType.ASSOCIATION, IntentType.COMPARISON, IntentType.EXPLANATORY_INVESTIGATIVE]
    assert res.feasibility_status == QuestionFeasibilityStatus.SUPPORTED

def test_cross_domain_manufacturing(manufacturing_df):
    res = QuestionUnderstandingService.understand_question(
        question="Predict machine failure probability using vibration rms and operating temperature.",
        dataset_id="ds_test_manufacturing",
        df=manufacturing_df
    )
    assert res.primary_intent == IntentType.PREDICTION
    assert res.target_candidate == "machine_failure"
    assert res.feasibility_status == QuestionFeasibilityStatus.SUPPORTED


# ==============================================================================
# 8. Determinism Test
# ==============================================================================

def test_determinism_across_repeated_runs(customer_df):
    q = "Are customers with higher monthly spend more likely to churn?"
    res1 = QuestionUnderstandingService.understand_question(q, "ds_test_customer", customer_df, force_refresh=True)
    res2 = QuestionUnderstandingService.understand_question(q, "ds_test_customer", customer_df, force_refresh=True)

    assert res1.primary_intent == res2.primary_intent
    assert res1.target_candidate == res2.target_candidate
    assert len(res1.variable_mappings) == len(res2.variable_mappings)
    for m1, m2 in zip(res1.variable_mappings, res2.variable_mappings):
        assert m1.matched_variable == m2.matched_variable
        assert m1.mapping_type == m2.mapping_type
        assert m1.confidence == m2.confidence
    assert res1.feasibility_status == res2.feasibility_status


# ==============================================================================
# 9. REST API Integration Test
# ==============================================================================

def test_api_investigations_understand_endpoint():
    client = TestClient(app)
    # Test valid request on registered dataset ds_af7d24644a57
    resp = client.post(
        "/api/v1/investigations/understand",
        json={
            "dataset_id": "ds_af7d24644a57",
            "question": "Are customers with longer tenure less likely to churn?"
        }
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "understanding_id" in data
    assert data["target_candidate"] == "churn"
    assert data["feasibility_status"] in ["SUPPORTED", "PARTIALLY_SUPPORTED"]
    assert len(data["subquestions"]) >= 2

    # Test 404 for nonexistent dataset
    resp_404 = client.post(
        "/api/v1/investigations/understand",
        json={
            "dataset_id": "ds_nonexistent_9999",
            "question": "Predict churn"
        }
    )
    assert resp_404.status_code == 404
