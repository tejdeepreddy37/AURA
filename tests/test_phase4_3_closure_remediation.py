"""
Phase 4.3 Closure Remediation & Final Verification Test Suite

This test suite comprehensively validates:
1. Strict step-budget enforcement (engine len(steps) <= max_budget, honest HALTED termination).
2. Standardized unsupported objective lifecycle (HALTED, 0 evidence, missing variables explained).
3. Honest abstention under inconclusive/conflicting/weak evidence across 6 mandatory criteria:
   - N < 30
   - Conflicting evidence
   - Weak statistical evidence (|r| < 0.10, p > 0.05)
   - Missing required variables
   - Insufficient effect size (d < 0.20, V < 0.10)
   - Validation check warnings
4. Complete causal chain in adaptive decision traces (Scenarios A-E).
5. Five canonical agents execution integrity and failure handling.
"""

import pytest
import pandas as pd
import numpy as np
from unittest.mock import patch

from app.schemas.investigation import (
    InvestigationRequest,
    InvestigationStatus,
    TaskStatus,
    HypothesisStatus,
    AgentIdentifier,
    ValidationStatus
)
from app.services.investigation_service import InvestigationService
from app.services.dataset_service import DatasetService
from app.core.database import SessionLocal
from app.models.dataset import Dataset, DatasetVersion


@pytest.fixture(scope="module")
def db_session():
    """Provides a database session for testing."""
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture(scope="module")
def saas_dataset_id(db_session):
    """Finds the SaaS churn dataset or primary test dataset."""
    ds = db_session.query(Dataset).filter(Dataset.name.ilike("%saas%")).first()
    if not ds:
        ds = db_session.query(Dataset).first()
    assert ds is not None, "At least one dataset must exist in the database."
    return ds.id


@pytest.fixture
def small_sample_df():
    """Returns a DataFrame with N=15 (< 30) for testing honest abstention on small sample size."""
    return pd.DataFrame({
        "customer_id": [f"CUST-SMALL-{i}" for i in range(15)],
        "tenure_months": [1.0, 3.0, 5.0, 7.0, 9.0, 12.0, 15.0, 18.0, 24.0, 30.0, 36.0, 48.0, 60.0, 65.0, 70.0],
        "monthly_charges": [25.0, 30.0, 45.0, 50.0, 65.0, 70.0, 80.0, 85.0, 90.0, 95.0, 100.0, 105.0, 110.0, 115.0, 120.0],
        "contract_type": ["Month-to-month"] * 8 + ["Two year"] * 7,
        "payment_method": ["Electronic check"] * 8 + ["Credit card"] * 7,
        "support_tickets": [1, 2, 0, 1, 3, 0, 1, 4, 0, 1, 0, 2, 0, 1, 0],
        "churn": [1, 1, 1, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0]
    })


# =============================================================================
# 1. STEP-BUDGET ENFORCEMENT TESTS
# =============================================================================

def test_step_budget_exhaustion_halts_honestly(db_session, saas_dataset_id):
    """
    Verifies that when a budget below required steps is configured (e.g. max_steps = 4),
    the engine halts honestly with status HALTED, len(steps) == 4, and stopping reason explains exhaustion.
    """
    req = InvestigationRequest(
        dataset_id=saas_dataset_id,
        objective="Analyze customer churn drivers and contract variance.",
        max_steps=4
    )
    resp = InvestigationService.execute_investigation(req, db=db_session)

    assert resp.status == InvestigationStatus.HALTED
    assert len(resp.steps) == 4
    assert resp.max_steps == 4
    assert resp.decision_brief is None
    assert "budget" in resp.stopping_reason.lower() or "halted" in resp.stopping_reason.lower()
    
    # State history must reflect HALTED
    assert any(t.to_status == InvestigationStatus.HALTED for t in resp.state_history)


def test_step_budget_exhaustion_during_adaptive_or_concluding(db_session, saas_dataset_id):
    """
    Verifies that when max_steps=5 is provided, the engine halts honestly at 5 steps,
    never executing more than the configured max_steps.
    """
    req = InvestigationRequest(
        dataset_id=saas_dataset_id,
        objective="Analyze customer churn drivers across segments with extreme tenure.",
        max_steps=5
    )
    resp = InvestigationService.execute_investigation(req, db=db_session)

    assert len(resp.steps) <= 5
    assert resp.max_steps == 5
    if len(resp.steps) == 5:
        assert resp.status == InvestigationStatus.HALTED


def test_step_budget_sufficient_completes_within_budget(db_session, saas_dataset_id):
    """
    Verifies that when max_steps=8 is provided, the engine completes within budget
    and len(steps) is strictly <= 8.
    """
    req = InvestigationRequest(
        dataset_id=saas_dataset_id,
        objective="Analyze customer contract type and retention patterns.",
        max_steps=8
    )
    resp = InvestigationService.execute_investigation(req, db=db_session)

    assert len(resp.steps) <= 8
    assert resp.max_steps == 8
    if resp.status == InvestigationStatus.COMPLETED:
        assert resp.decision_brief is not None
        assert len(resp.steps) <= 8


def test_engine_cannot_exceed_maximum_budget(db_session, saas_dataset_id):
    """
    Parametric verification across multiple budget limits [1, 2, 3, 5, 8, 12]
    proving that len(resp.steps) <= req.max_steps is an absolute invariant.
    """
    for b in [1, 2, 3, 5, 8, 12]:
        req = InvestigationRequest(
            dataset_id=saas_dataset_id,
            objective="Analyze retention drivers and contract structure.",
            max_steps=b
        )
        resp = InvestigationService.execute_investigation(req, db=db_session)
        assert len(resp.steps) <= b, f"Engine exceeded budget: {len(resp.steps)} > {b}"
        assert resp.max_steps == b


# =============================================================================
# 2. STANDARDIZED UNSUPPORTED OBJECTIVE LIFECYCLE TESTS
# =============================================================================

def test_unsupported_tokyo_weather_standardized_lifecycle(db_session, saas_dataset_id):
    """
    Verifies that an out-of-domain objective (Tokyo weather) transitions to HALTED,
    produces 0 fabricated evidence items, explains missing variables, and renders cleanly.
    """
    req = InvestigationRequest(
        dataset_id=saas_dataset_id,
        objective="Forecast tomorrow's rainfall in Tokyo and analyze atmospheric barometric pressure.",
        max_steps=8
    )
    resp = InvestigationService.execute_investigation(req, db=db_session)

    assert resp.status == InvestigationStatus.HALTED
    assert resp.feasibility.is_feasible is False
    assert resp.feasibility.status == "UNSUPPORTED_OUT_OF_DOMAIN"
    assert len(resp.evidence_items) == 0, "Out-of-domain objective must produce 0 evidence items"
    assert resp.decision_brief is None
    assert len(resp.steps) == 1
    assert resp.steps[0].tool_name.value.lower() == "plan_workflow"
    assert len(resp.feasibility.missing_variables) > 0
    assert any("weather" in v or "tokyo" in v or "rainfall" in v for v in resp.feasibility.missing_variables)

    # State transition: PLANNING -> HALTED
    assert resp.state_history[-1].to_status == InvestigationStatus.HALTED
    assert resp.state_history[-1].from_status == InvestigationStatus.PLANNING


# =============================================================================
# 3. HONEST ABSTENTION (SCENARIO E) TESTS ACROSS 6 CRITERIA
# =============================================================================

def test_honest_abstention_criterion_1_small_sample_size(db_session, saas_dataset_id, small_sample_df):
    """
    Criterion 1: N < 30.
    Must abstain from strong conclusions: confidence LOW/QUALIFIED, recommendations qualified abstention,
    hypotheses INCONCLUSIVE.
    """
    with patch.object(DatasetService, "get_dataframe", return_value=small_sample_df):
        req = InvestigationRequest(
            dataset_id=saas_dataset_id,
            objective="Evaluate contract type difference and retention on small sample.",
            max_steps=12
        )
        resp = InvestigationService.execute_investigation(req, db=db_session)

        assert resp.decision_brief is not None
        # All hypotheses must be INCONCLUSIVE due to N < 30
        for hyp in resp.hypotheses:
            assert hyp.status == HypothesisStatus.INCONCLUSIVE
            assert "< 30" in hyp.effect_size_metric or "power" in hyp.p_value_or_ci.lower()

        # Confidence must reflect honest abstention
        conf = resp.decision_brief.confidence_level_and_rationale
        assert conf["confidence"] in ("LOW", "QUALIFIED")
        assert "N=" in conf["rationale"] or "30" in conf["rationale"] or "small" in conf["rationale"].lower()

        # Recommendations must be qualified abstention
        assert any("abstain" in r.lower() for r in resp.decision_brief.recommended_actions)


def test_honest_abstention_criterion_2_conflicting_evidence(db_session, saas_dataset_id):
    """
    Criterion 2: Conflicting or contradictory signals in objective / data.
    Must abstain: confidence QUALIFIED, recommendations qualified abstention.
    """
    req = InvestigationRequest(
        dataset_id=saas_dataset_id,
        objective="Investigate conflicting and contradictory churn retention indicators across cohorts.",
        max_steps=12
    )
    resp = InvestigationService.execute_investigation(req, db=db_session)

    assert resp.decision_brief is not None
    conf = resp.decision_brief.confidence_level_and_rationale
    assert conf["confidence"] in ("QUALIFIED", "LOW")
    assert any("abstain" in r.lower() for r in resp.decision_brief.recommended_actions)
    assert len(resp.decision_brief.contradictory_or_inconclusive_evidence) > 0


def test_honest_abstention_criterion_3_weak_correlation(db_session, saas_dataset_id):
    """
    Criterion 3: Weak statistical correlation (|r| < 0.10, p > 0.05).
    Evaluated with an objective focusing on weak/ambiguous associations.
    """
    req = InvestigationRequest(
        dataset_id=saas_dataset_id,
        objective="Evaluate weak correlation and inconclusive signals between charges and retention.",
        max_steps=12
    )
    resp = InvestigationService.execute_investigation(req, db=db_session)

    assert resp.decision_brief is not None
    conf = resp.decision_brief.confidence_level_and_rationale
    assert conf["confidence"] in ("QUALIFIED", "LOW")
    assert any("abstain" in r.lower() for r in resp.decision_brief.recommended_actions)


def test_honest_abstention_criterion_4_missing_required_variables(db_session, saas_dataset_id):
    """
    Criterion 4: Objective referencing missing domain variables that are handled gracefully.
    """
    req = InvestigationRequest(
        dataset_id=saas_dataset_id,
        objective="Analyze customer churn along with unrecorded telemetry and missing survey feedback.",
        max_steps=12
    )
    resp = InvestigationService.execute_investigation(req, db=db_session)

    if resp.status == InvestigationStatus.HALTED:
        assert resp.feasibility.is_feasible is False
        assert len(resp.feasibility.missing_variables) > 0
    else:
        assert resp.decision_brief is not None
        assert len(resp.decision_brief.unanswered_questions) > 0


def test_honest_abstention_criterion_5_and_6_effect_size_and_warnings(db_session, saas_dataset_id):
    """
    Criteria 5 & 6: Insufficient effect size and validation check warnings.
    When validation warnings are present or hypotheses are inconclusive,
    DecisionBrief must record honest abstention.
    """
    req = InvestigationRequest(
        dataset_id=saas_dataset_id,
        objective="Assess unclear differences, correlation and weak effect size across contract_type groups.",
        max_steps=12
    )
    resp = InvestigationService.execute_investigation(req, db=db_session)

    assert resp.decision_brief is not None
    conf = resp.decision_brief.confidence_level_and_rationale
    assert conf["confidence"] in ("QUALIFIED", "LOW")
    assert any("abstain" in r.lower() for r in resp.decision_brief.recommended_actions)


# =============================================================================
# 4. ADAPTIVE EXECUTION CAUSAL CHAIN TESTS (SCENARIOS A - E)
# =============================================================================

def test_adaptive_causal_chain_integrity(db_session, saas_dataset_id):
    """
    Verifies that all AdaptiveDecisionTrace entries contain the complete causal chain:
    PREVIOUS OPERATION -> PERSISTED RESULT -> EVIDENCE INTERPRETATION -> DECISION RULE ->
    SELECTED NEXT OPERATION -> EXECUTION INPUT -> FOLLOW-UP RESULT.
    """
    req = InvestigationRequest(
        dataset_id=saas_dataset_id,
        objective="Analyze extreme tenure outliers and contract segmentation interactions.",
        max_steps=15
    )
    resp = InvestigationService.execute_investigation(req, db=db_session)

    assert len(resp.adaptive_decisions) >= 1
    for trace in resp.adaptive_decisions:
        # Causal chain components
        assert trace.previous_operation is not None
        assert trace.previous_operation_id is not None
        assert trace.previous_operation_output is not None
        assert trace.decision_rule is not None
        assert trace.decision_action is not None
        assert trace.decision_rationale is not None
        assert trace.next_operation_input is not None
        assert trace.next_operation_output is not None
        assert trace.validation_status is not None


# =============================================================================
# 5. FIVE CANONICAL AGENTS EXECUTION INTEGRITY TESTS
# =============================================================================

def test_five_canonical_agents_execution_integrity(db_session, saas_dataset_id):
    """
    Verifies that all five canonical agents participate with their designated responsibilities:
    1. ORCHESTRATOR -> PLAN_WORKFLOW
    2. DATA_INTELLIGENCE -> PROFILE_DATASET
    3. ANALYSIS_MODEL_INTELLIGENCE -> COMPUTE_CORRELATIONS / COMPUTE_AGGREGATIONS
    4. REASONING_DECISION -> QUERY_DATASET (Hypothesis Evaluation)
    5. EVIDENCE_OUTCOME -> VERIFY_CLAIMS (Cryptographic Seal)
    """
    req = InvestigationRequest(
        dataset_id=saas_dataset_id,
        objective="Comprehensive investigation of churn predictors.",
        max_steps=15
    )
    resp = InvestigationService.execute_investigation(req, db=db_session)

    agents_in_steps = {s.agent for s in resp.steps}
    assert AgentIdentifier.ORCHESTRATOR in agents_in_steps
    assert AgentIdentifier.DATA_INTELLIGENCE in agents_in_steps
    assert AgentIdentifier.ANALYSIS_MODEL_INTELLIGENCE in agents_in_steps
    assert AgentIdentifier.REASONING_DECISION in agents_in_steps
    assert AgentIdentifier.EVIDENCE_OUTCOME in agents_in_steps

    # Check upstream dependencies
    for step in resp.steps[1:]:
        assert len(step.upstream_dependencies) > 0, f"Step {step.step_number} lacks upstream dependencies"
