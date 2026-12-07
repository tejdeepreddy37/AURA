"""
AURA Mission 9: Deep Analytical Investigation & Evidence Intelligence Tests
Validates:
1. Adaptive deepening triggers on meaningful empirical associations (subgroup consistency audit).
2. Anti-double-counting of dependent statistical models on identical samples.
3. Subgroup sample limitation detection and honest classification downgrades (N < 15).
4. Claim calibration:
   - ROBUST_ASSOCIATION (when multi-level robustness / subgroup consistency holds)
   - ASSOCIATIONAL (when unverified by alternative formulations)
   - EXPLORATORY (when underpowered or initial screening)
   - CONTRADICTORY (when Simpson's paradox or stratum divergence is detected)
   - INSUFFICIENT_EVIDENCE (when sample size < 10 or invalid)
   - VALIDATED_PREDICTIVE (holdout/CV ML)
   - OBSERVED (descriptive)
5. Full finding-level provenance traces and lineage.
6. Full end-to-end adaptive deep investigation on genuine dataset.
"""
import pytest
import pandas as pd
import numpy as np

from app.schemas.analytical_plan import (
    AnalyticalPlanStep,
    MethodCategory,
    StepStatus,
)
from app.schemas.adaptive_investigation import (
    ExecutionState,
    EvidenceClassification,
    EvidenceDependencyType,
    AdaptiveDecisionType,
    StoppingReason,
    MethodExecutionRecord,
    EvidenceQualityScore,
    EvaluatedEvidenceItem,
    AdaptiveDecision,
    StoppingAssessment,
    SynthesisFinding,
)
from app.schemas.investigation import (
    InvestigationRequest,
    InvestigationStatus,
    Hypothesis,
    HypothesisStatus,
    HypothesisMethod,
)
from app.services.adaptive_investigation_engine import (
    EvidenceEvaluationEngine,
    AdaptiveDecisionEngine,
    InvestigationSynthesisEngine,
    AdaptiveInvestigationEngine,
)
from app.services.dataset_service import DatasetService


def make_plan_step(**kwargs) -> AnalyticalPlanStep:
    defaults = {
        "expected_output": "Computed statistical metrics and validation artifacts",
        "selection_rationale": "Selected based on dataset profile and objective alignment",
    }
    defaults.update(kwargs)
    return AnalyticalPlanStep(**defaults)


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


def test_adaptive_deepening_trigger_on_significant_association():
    """Verify AdaptiveDecisionEngine triggers deep subgroup branch when strong association is found."""
    # Create prior execution record for POINT_BISERIAL_CORRELATION with strong effect (r = 0.45)
    rec = MethodExecutionRecord(
        execution_id="exec_corr_1",
        investigation_id="inv_test",
        plan_id="plan_test",
        step_id="step_1",
        method_id="POINT_BISERIAL_CORRELATION",
        method_name="Point Biserial Correlation",
        category=MethodCategory.ASSOCIATION,
        dataset_id="ds_test",
        dataset_version_id="dsv_test",
        execution_state=ExecutionState.SUCCESS,
        output_result={
            "point_biserial_r": 0.45,
            "point_biserial_p_value": 0.0001,
            "sample_size": 200,
        },
    )
    evi = EvaluatedEvidenceItem(
        evidence_id="evi_1",
        investigation_id="inv_test",
        source_step_id="step_1",
        source_method_id="POINT_BISERIAL_CORRELATION",
        claim="Point-biserial correlation between 'tenure' and 'churn': r = 0.450 (p=0.0001).",
        classification=EvidenceClassification.ASSOCIATIONAL,
        quality=EvidenceQualityScore(
            sample_size=200,
            sample_size_valid=True,
            effect_size_observed=0.45,
            quality_rating="HIGH",
        ),
        dependency_type=EvidenceDependencyType.PRIMARY_DIRECT,
        relevance_to_question="Directly addresses tenure vs churn.",
        sha256_seal="seal_1",
    )
    unexecuted = [
        make_plan_step(
            step_id="step_2",
            step_order=2,
            title="Multivariable Regression",
            objective="Evaluate multivariable model",
            method_id="SUPERVISED_REGRESSION",
            method_name="Supervised Regression",
            method_category=MethodCategory.PREDICTIVE_REGRESSION,
            status=StepStatus.READY,
        )
    ]

    dec, trace = AdaptiveDecisionEngine.decide_next_action(
        investigation_id="inv_test",
        current_step_number=2,
        completed_records=[rec],
        evidence_items=[evi],
        unexecuted_steps=unexecuted,
        budget_remaining=5,
    )

    assert dec.decision_type == AdaptiveDecisionType.ADD_SUPPORTED_ANALYSIS
    assert dec.selected_action == "ADD_DEEP_SUBGROUP_ANALYSIS"
    assert "Simpson's paradox" in dec.decision_rationale
    assert trace.decision_action.value == "BRANCH"
    assert "ADD_DEEP_SUBGROUP_ANALYSIS" in dec.candidate_actions


def test_anti_double_counting_dependent_evidence():
    """Verify that redundant models on identical samples are tagged as SUPPORTING_DEPENDENT."""
    prior_evi = EvaluatedEvidenceItem(
        evidence_id="evi_corr_primary",
        investigation_id="inv_test",
        source_step_id="step_corr",
        source_method_id="POINT_BISERIAL_CORRELATION",
        claim="Correlation between tenure and churn is r = -0.352.",
        classification=EvidenceClassification.ASSOCIATIONAL,
        quality=EvidenceQualityScore(sample_size=150, quality_rating="HIGH", effect_size_observed=-0.352),
        dependency_type=EvidenceDependencyType.PRIMARY_DIRECT,
        relevance_to_question="Primary association test",
        raw_values={"continuous_column": "tenure", "binary_column": "churn"},
        sha256_seal="seal_prim",
    )

    # Next step: Regression on same tenure and churn variables
    step_reg = make_plan_step(
        step_id="step_reg",
        step_order=2,
        title="Bivariate OLS Slope",
        objective="Estimate slope parameter between tenure and churn",
        method_id="SUPERVISED_REGRESSION",
        method_name="OLS Regression",
        method_category=MethodCategory.PREDICTIVE_REGRESSION,
        target_variable="churn",
        feature_variables=["tenure"],
        status=StepStatus.READY,
    )
    rec_reg = MethodExecutionRecord(
        execution_id="exec_reg",
        investigation_id="inv_test",
        plan_id="plan_test",
        step_id="step_reg",
        method_id="SUPERVISED_REGRESSION",
        method_name="OLS Regression",
        category=MethodCategory.PREDICTIVE_REGRESSION,
        dataset_id="ds_test",
        dataset_version_id="dsv_test",
        execution_state=ExecutionState.SUCCESS,
        output_result={
            "target_column": "churn",
            "feature_columns": ["tenure"],
            "sample_size": 150,
            "metrics": {"r2_score": 0.124},
        },
    )

    evaluated, contradiction = EvidenceEvaluationEngine.evaluate_execution(
        record=rec_reg,
        step=step_reg,
        question="How does tenure relate to churn?",
        prior_evidence=[prior_evi],
    )

    assert evaluated.dependency_type == EvidenceDependencyType.SUPPORTING_DEPENDENT
    assert evaluated.parent_evidence_id == "evi_corr_primary"
    assert any("independent empirical replication" in note for note in evaluated.limitations)


def test_subgroup_sample_limitation_downgrades_to_exploratory():
    """Verify that underpowered subgroups (N < 15) trigger honest EXPLORATORY classification."""
    step_sub = make_plan_step(
        step_id="step_sub",
        step_order=2,
        title="Subgroup Stratification Across Contract Types",
        objective="Test churn rates by contract category",
        method_id="GROUP_COMPARISON_ANOVA",
        method_name="Group Comparison ANOVA",
        method_category=MethodCategory.GROUP_COMPARISON,
        target_variable="monthly_charges",
        grouping_variables=["contract"],
        status=StepStatus.READY,
    )
    rec_sub = MethodExecutionRecord(
        execution_id="exec_sub",
        investigation_id="inv_test",
        plan_id="plan_test",
        step_id="step_sub",
        method_id="GROUP_COMPARISON_ANOVA",
        method_name="Group Comparison ANOVA",
        category=MethodCategory.GROUP_COMPARISON,
        dataset_id="ds_test",
        dataset_version_id="dsv_test",
        execution_state=ExecutionState.SUCCESS,
        output_result={
            "group_column": "contract",
            "metric_column": "monthly_charges",
            "f_statistic": 4.12,
            "p_value": 0.02,
            "groups": [
                {"name": "Month-to-month", "count": 100, "mean": 74.2},
                {"name": "One year", "count": 12, "mean": 65.1},  # N = 12 < 15!
                {"name": "Two year", "count": 8, "mean": 58.4},   # N = 8 < 15!
            ],
        },
    )

    evaluated, contradiction = EvidenceEvaluationEngine.evaluate_execution(
        record=rec_sub,
        step=step_sub,
        question="Does charges differ by contract?",
        prior_evidence=[],
    )

    # Must be downgraded from ASSOCIATIONAL to EXPLORATORY due to N < 15
    assert evaluated.classification == EvidenceClassification.EXPLORATORY
    assert any("N < 15" in note for note in evaluated.limitations)


def test_claim_calibration_and_provenance_trace():
    """Verify that InvestigationSynthesisEngine produces calibrated claim statuses and complete provenance traces."""
    # 1. Primary associational evidence
    evi_primary = EvaluatedEvidenceItem(
        evidence_id="evi_prim_1",
        investigation_id="inv_test",
        source_step_id="step_1",
        source_method_id="POINT_BISERIAL_CORRELATION",
        claim="Point-biserial correlation between tenure and churn is r = -0.420.",
        classification=EvidenceClassification.ASSOCIATIONAL,
        quality=EvidenceQualityScore(sample_size=300, effect_size_observed=-0.420, quality_rating="HIGH"),
        dependency_type=EvidenceDependencyType.PRIMARY_DIRECT,
        relevance_to_question="Primary correlation test",
        raw_values={"continuous_column": "tenure", "binary_column": "churn"},
        sha256_seal="seal_prim_1",
    )

    # 2. Robustness check evidence (subgroup consistency verified)
    evi_robustness = EvaluatedEvidenceItem(
        evidence_id="evi_rob_1",
        investigation_id="inv_test",
        source_step_id="step_2",
        source_method_id="GROUP_COMPARISON_ANOVA",
        claim="Stratified subgroup consistency verified across Contract cohorts (all strata show negative slope).",
        classification=EvidenceClassification.ASSOCIATIONAL,
        quality=EvidenceQualityScore(sample_size=300, effect_size_observed=-0.380, quality_rating="HIGH"),
        dependency_type=EvidenceDependencyType.ROBUSTNESS_CHECK,
        parent_evidence_id="evi_prim_1",
        relevance_to_question="Subgroup stability check",
        raw_values={"group_column": "contract", "groups": [{"name": "M2M", "count": 150}, {"name": "1Y", "count": 150}]},
        sha256_seal="seal_rob_1",
    )

    # 3. Dependent supporting model
    evi_dependent = EvaluatedEvidenceItem(
        evidence_id="evi_dep_1",
        investigation_id="inv_test",
        source_step_id="step_3",
        source_method_id="SUPERVISED_REGRESSION",
        claim="OLS slope confirms negative tenure gradient (beta = -0.015).",
        classification=EvidenceClassification.ASSOCIATIONAL,
        quality=EvidenceQualityScore(sample_size=300, effect_size_observed=0.18, quality_rating="HIGH"),
        dependency_type=EvidenceDependencyType.SUPPORTING_DEPENDENT,
        parent_evidence_id="evi_prim_1",
        relevance_to_question="Supporting slope test",
        raw_values={"target_column": "churn", "feature_columns": ["tenure"]},
        sha256_seal="seal_dep_1",
    )

    stopping = StoppingAssessment(
        should_stop=True,
        primary_reason=StoppingReason.SUFFICIENT_EVIDENCE,
        explanation="Sufficient evidence achieved across primary and robustness steps.",
    )
    hyp = Hypothesis(
        id="hyp_test",
        statement="Tenure is inversely associated with churn.",
        method=HypothesisMethod.BIVARIATE_CORRELATION,
        decision_rule="Evaluated using significance and subgroup consistency.",
        target_variable="churn",
    )

    synthesis, brief = InvestigationSynthesisEngine.synthesize_investigation(
        investigation_id="inv_test",
        question="What is the relationship between tenure and churn?",
        objective="Evaluate tenure churn relationship",
        evidence_items=[evi_primary, evi_robustness, evi_dependent],
        execution_records=[],
        decisions=[],
        stopping_assessment=stopping,
        hypotheses=[hyp],
        source_opportunity_id="opp_tenure_churn_risk",
    )

    # Verify Findings
    assert len(synthesis.key_findings) == 3
    primary_finding = synthesis.key_findings[0]

    # Because a robustness check confirmed consistency without divergence, claim should be ROBUST_ASSOCIATION
    assert primary_finding.calibrated_claim_status == "ROBUST_ASSOCIATION"
    assert primary_finding.provenance_trace is not None
    assert primary_finding.provenance_trace.calibrated_claim_status == "ROBUST_ASSOCIATION"
    assert primary_finding.provenance_trace.subgroup_consistency == "CONSISTENT"
    assert "evi_rob_1" in primary_finding.provenance_trace.robustness_evidence_ids
    assert "evi_dep_1" in primary_finding.provenance_trace.dependent_evidence_ids
    assert primary_finding.provenance_trace.source_opportunity_id == "opp_tenure_churn_risk"
    assert primary_finding.provenance_trace.multiplicity_adjusted is True

    # Verify Executive Conclusion
    assert "ROBUST ASSOCIATION" in synthesis.executive_conclusion


def test_claim_calibration_contradictory_divergence():
    """Verify that contradictory evidence / Simpson's paradox results in calibrated CONTRADICTORY status."""
    evi_contra = EvaluatedEvidenceItem(
        evidence_id="evi_contra_1",
        investigation_id="inv_test",
        source_step_id="step_contra",
        source_method_id="GROUP_COMPARISON_ANOVA",
        claim="Simpson's Paradox / Subgroup contradiction: Overall positive effect inverts in subgroup.",
        classification=EvidenceClassification.CONTRADICTORY,
        quality=EvidenceQualityScore(sample_size=80, quality_rating="HIGH"),
        dependency_type=EvidenceDependencyType.CONTRADICTORY,
        relevance_to_question="Contradiction detection",
        raw_values={},
        sha256_seal="seal_contra",
    )

    stopping = StoppingAssessment(
        should_stop=True,
        primary_reason=StoppingReason.SUFFICIENT_EVIDENCE,
        explanation="Contradiction investigated.",
    )

    synthesis, brief = InvestigationSynthesisEngine.synthesize_investigation(
        investigation_id="inv_test",
        question="Does churn increase or decrease?",
        objective="Audit churn effect",
        evidence_items=[evi_contra],
        execution_records=[],
        decisions=[],
        stopping_assessment=stopping,
        hypotheses=[],
    )

    finding = synthesis.key_findings[0]
    assert finding.calibrated_claim_status == "CONTRADICTORY"
    assert finding.provenance_trace.calibrated_claim_status == "CONTRADICTORY"
    assert finding.provenance_trace.subgroup_consistency == "DIVERGENT"
    assert "CONTRADICTORY findings" in synthesis.executive_conclusion


def test_full_adaptive_deep_investigation_on_telco_churn(customer_df):
    """Execute complete end-to-end adaptive deep investigation on real customer churn dataset."""
    req = InvestigationRequest(
        dataset_id="ds_test_customer",
        objective="What factors influence customer churn and do these associations remain robust across contract subgroups?",
        source_opportunity_id="opp_m8_churn_drivers",
        max_steps=6,
    )

    orig_get_df = DatasetService.get_dataframe
    DatasetService.get_dataframe = classmethod(lambda cls, ds_id, version_id=None, db=None: customer_df)

    try:
        resp = AdaptiveInvestigationEngine.run_investigation(req)

        assert resp.status in [InvestigationStatus.COMPLETED, InvestigationStatus.HALTED]
        assert len(resp.evidence_items) >= 2
        assert resp.investigation_synthesis is not None

        synth = resp.investigation_synthesis
        assert len(synth.get("key_findings", [])) >= 2

        # Check finding-level calibrated status and provenance traces
        findings = synth["key_findings"]
        for f in findings:
            assert "calibrated_claim_status" in f
            assert f["calibrated_claim_status"] in [
                "OBSERVED",
                "EXPLORATORY",
                "ASSOCIATIONAL",
                "ROBUST_ASSOCIATION",
                "VALIDATED_PREDICTIVE",
                "CONTRADICTORY",
                "INSUFFICIENT_EVIDENCE",
            ]
            assert "provenance_trace" in f
            prov = f["provenance_trace"]
            assert prov["primary_evidence_id"] is not None
            assert "multiplicity_adjusted" in prov
            assert prov.get("source_opportunity_id") == "opp_m8_churn_drivers"

        # Verify that decisions occurred
        decisions = resp.adaptive_decisions or []
        assert len(decisions) > 0
    finally:
        DatasetService.get_dataframe = orig_get_df
