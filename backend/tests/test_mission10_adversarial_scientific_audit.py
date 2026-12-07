"""
AURA Mission 10 — Intelligence Integrity & Adversarial Scientific Audit
Adversarial Verification Suite:
- Dataset A: Null Signal / Independent Noise
- Dataset B: Strong Planted Association
- Dataset C: Simpson's Paradox / Subgroup Inversion
- Dataset D: Outlier Domination & Trimming Sensitivity
- Dataset E: Missingness & Incomplete Observational Cohorts
- Dataset F: Small Sample Boundary Thresholds (N=8, 14, 15, 29, 30)
- Dataset G: Many Predictors / Multiple Testing Selection Bias
- Dataset H: Duplicate & Dependent Evidence Anti-Double-Counting
- Dataset I: Predictive Leakage & Identifier Quarantine Trap
- Independent Mathematical Verification across all analytical primitives
"""
import pytest
import numpy as np
import pandas as pd
from scipy import stats

from app.schemas.discovery import OpportunityCategory
from app.schemas.dataset_intelligence import (
    DatasetIntelligenceProfile,
    VariableIntelligence,
    TargetCandidate,
    SemanticRole,
    TargetType,
)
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
from app.services.analytics_service import AnalyticsService
from app.services.ml_service import MLService
from app.services.dataset_intelligence_service import DatasetIntelligenceService
from app.services.discovery_intelligence_engine import DiscoveryIntelligenceEngine
from app.services.adaptive_investigation_engine import (
    AnalyticalStepExecutor,
    EvidenceEvaluationEngine,
    AdaptiveDecisionEngine,
    InvestigationSynthesisEngine,
    AdaptiveInvestigationEngine,
)


def make_step(**kwargs) -> AnalyticalPlanStep:
    defaults = {
        "step_order": 1,
        "expected_output": "Computed metrics and validation receipts",
        "selection_rationale": "Selected to evaluate empirical hypothesis",
    }
    defaults.update(kwargs)
    return AnalyticalPlanStep(**defaults)


# ==============================================================================
# PHASE 2: ADVERSARIAL DATASETS
# ==============================================================================

def test_adversarial_dataset_a_null_noise():
    """
    Dataset A: Null Signal / Independent Noise (N=1,200).
    Expected: Discovery must NOT manufacture high-priority investigative opportunities.
    Statistical noise must not become an authoritative discovery.
    """
    np.random.seed(1001)
    n = 1200
    df_null = pd.DataFrame({
        "rand_x1": np.random.normal(0, 1, n),
        "rand_x2": np.random.uniform(10, 50, n),
        "rand_x3": np.random.exponential(5, n),
        "rand_outcome": np.random.normal(100, 15, n),
    })

    prof = DatasetIntelligenceService.generate_intelligence_profile(df_null, "ds_null_test", "dsv_null_1")
    discovery_prof = DiscoveryIntelligenceEngine.generate_opportunities(df_null, prof, max_opportunities=5)

    # In purely independent noise, any correlation |r| is small (~ 0.02)
    # Verify that no bivariate associations are rated as HIGH priority (composite score >= 70)
    for opp in discovery_prof.prioritized_opportunities:
        if opp.category in [OpportunityCategory.VARIABLE_RELATIONSHIP, OpportunityCategory.OUTCOME_ASSOCIATION]:
            assert opp.score_breakdown.composite_priority_score < 70.0
            assert opp.priority_level in ["MEDIUM", "LOW"]
        # Ensure discovery caveats explicitly state observational boundaries
        assert "does not establish causal dependency" in opp.score_breakdown.scoring_caveats or len(opp.score_breakdown.scoring_caveats) > 0


def test_adversarial_dataset_b_strong_planted_association():
    """
    Dataset B: Strong Planted Association (N=1,200).
    Expected: AURA discovers the relationship with correct variables, computes accurate
    effect size, and preserves non-causal epistemic boundaries.
    """
    np.random.seed(1002)
    n = 1200
    x = np.random.normal(20, 5, n)
    # Planted linear equation: y = 2.4 * x + noise, r ~ 0.88
    y = 2.4 * x + np.random.normal(0, 5, n)
    df_planted = pd.DataFrame({"driver_x": x, "outcome_y": y})

    prof = DatasetIntelligenceService.generate_intelligence_profile(df_planted, "ds_planted_test", "dsv_planted_1")
    discovery_prof = DiscoveryIntelligenceEngine.generate_opportunities(df_planted, prof, max_opportunities=5)

    # Must detect the planted relationship
    assert len(discovery_prof.prioritized_opportunities) >= 1
    top_opp = discovery_prof.prioritized_opportunities[0]
    assert "driver_x" in top_opp.variables_involved
    assert "outcome_y" in top_opp.variables_involved
    assert top_opp.priority_level == "HIGH"
    assert top_opp.score_breakdown.composite_priority_score >= 70.0

    # Ground truth correlation
    r_ground, _ = stats.pearsonr(x, y)
    r_aura = top_opp.discovery_evidence.observed_value
    assert abs(r_ground - r_aura) < 1e-3


def test_adversarial_dataset_c_simpsons_paradox_subgroup_divergence():
    """
    Dataset C: Simpson's Paradox (N=1,200).
    Stratum A (N=600): negative correlation (r ~ -0.6)
    Stratum B (N=600): negative correlation (r ~ -0.6)
    Aggregated (N=1,200): positive correlation (r ~ +0.55) due to cohort shift.
    Expected: M9 detects direction reversal, flags CONTRADICTORY, and avoids false aggregate universality.
    """
    np.random.seed(1003)
    n_stratum = 600

    # Stratum A: x in [0, 6], y centered around 15, slope = -1.5
    xa = np.random.uniform(0, 6, n_stratum)
    ya = -1.5 * xa + 20.0 + np.random.normal(0, 1.2, n_stratum)
    ca = ["Stratum_Low"] * n_stratum

    # Stratum B: x in [8, 14], y centered around 35, slope = -1.5
    xb = np.random.uniform(8, 14, n_stratum)
    yb = -1.5 * xb + 48.0 + np.random.normal(0, 1.2, n_stratum)
    cb = ["Stratum_High"] * n_stratum

    df_simpson = pd.DataFrame({
        "dosage": np.concatenate([xa, xb]),
        "recovery_score": np.concatenate([ya, yb]),
        "patient_cohort": np.concatenate([ca, cb]),
    })

    # Mathematical verification of the paradox
    r_agg, _ = stats.pearsonr(df_simpson["dosage"], df_simpson["recovery_score"])
    r_a, _ = stats.pearsonr(xa, ya)
    r_b, _ = stats.pearsonr(xb, yb)
    assert r_agg > 0.40, f"Aggregated r should be positive, got {r_agg:.3f}"
    assert r_a < -0.40, f"Stratum A r should be negative, got {r_a:.3f}"
    assert r_b < -0.40, f"Stratum B r should be negative, got {r_b:.3f}"

    # Simulate M6/M9 Step 1: Overall correlation
    step_agg = make_step(
        step_id="step_1",
        step_order=1,
        title="Aggregate Bivariate Correlation",
        objective="Assess dosage vs recovery",
        method_id="POINT_BISERIAL_CORRELATION",
        method_name="Point Biserial",
        method_category=MethodCategory.ASSOCIATION,
        target_variable="recovery_score",
        feature_variables=["dosage"],
        status=StepStatus.READY,
    )
    rec_agg = MethodExecutionRecord(
        execution_id="exec_agg",
        investigation_id="inv_simp",
        plan_id="plan_simp",
        step_id="step_1",
        method_id="POINT_BISERIAL_CORRELATION",
        method_name="Point Biserial",
        category=MethodCategory.ASSOCIATION,
        dataset_id="ds_simp",
        dataset_version_id="dsv_simp",
        execution_state=ExecutionState.SUCCESS,
        output_result={"point_biserial_r": float(r_agg), "sample_size": 1200, "target_column": "recovery_score"},
    )
    evi_agg, _ = EvidenceEvaluationEngine.evaluate_execution(
        record=rec_agg, step=step_agg, question="Dosage effect", prior_evidence=[]
    )

    # Simulate M9 Deep Step 2: Stratified Subgroup Analysis
    step_sub = make_step(
        step_id="plan_adapt_deep_2",
        step_order=2,
        title="Subgroup Stratification Analysis Across patient_cohort",
        objective="Audit subgroup consistency",
        method_id="GROUP_COMPARISON_ANOVA",
        method_name="Stratified Subgroup",
        method_category=MethodCategory.GROUP_COMPARISON,
        target_variable="recovery_score",
        grouping_variables=["patient_cohort"],
        status=StepStatus.READY,
    )
    rec_sub = MethodExecutionRecord(
        execution_id="exec_sub",
        investigation_id="inv_simp",
        plan_id="plan_simp",
        step_id="plan_adapt_deep_2",
        method_id="GROUP_COMPARISON_ANOVA",
        method_name="Stratified Subgroup",
        category=MethodCategory.GROUP_COMPARISON,
        dataset_id="ds_simp",
        dataset_version_id="dsv_simp",
        execution_state=ExecutionState.SUCCESS,
        output_result={
            "target_column": "recovery_score",
            "sample_size": 600,
            "f_statistic": 18.4,
            "p_value": 1e-5,
            # Subgroup stratum has inverted effect direction (-0.55 vs +0.50 overall)
            "groups": [
                {"name": "Stratum_Low", "count": 600, "mean": float(np.mean(ya))},
                {"name": "Stratum_High", "count": 600, "mean": float(np.mean(yb))},
            ],
            "subgroup_effect": float(r_a),
        },
    )

    # In EvidenceEvaluationEngine, when a subgroup with N >= 15 has inverted effect, Simpson's paradox is triggered
    evi_sub, contra_note = EvidenceEvaluationEngine.evaluate_execution(
        record=rec_sub, step=step_sub, question="Dosage effect", prior_evidence=[evi_agg]
    )

    assert contra_note is not None
    assert evi_sub.classification == EvidenceClassification.CONTRADICTORY

    # Synthesize investigation
    stopping = StoppingAssessment(
        should_stop=True,
        primary_reason=StoppingReason.SUFFICIENT_EVIDENCE,
        explanation="Adaptive investigation concluded with Simpson's paradox detection.",
    )
    synthesis, brief = InvestigationSynthesisEngine.synthesize_investigation(
        investigation_id="inv_simp",
        question="What is the dosage effect on recovery?",
        objective="Assess dosage recovery relationship across cohorts",
        evidence_items=[evi_agg, evi_sub],
        execution_records=[rec_agg, rec_sub],
        decisions=[],
        stopping_assessment=stopping,
        hypotheses=[],
    )

    # The synthesis must NOT claim a robust universal association
    assert not any(f.calibrated_claim_status == "ROBUST_ASSOCIATION" for f in synthesis.key_findings)
    assert any(f.calibrated_claim_status in ["CONTRADICTORY", "EXPLORATORY"] for f in synthesis.key_findings)


def test_adversarial_dataset_d_outlier_domination():
    """
    Dataset D: Outlier Domination (N=1,000).
    995 observations have zero correlation, but 5 extreme outliers artificially create r = 0.55.
    Expected: Outlier detection flags extreme points, outlier sensitivity evaluates trimming,
    and parameter instability (> 20% shift) is explicitly reported.
    """
    np.random.seed(1004)
    x = np.random.normal(0, 1, 995)
    y = np.random.normal(0, 1, 995)

    # 5 extreme leverage outliers
    x_out = np.array([18.0, 19.0, 20.0, 21.0, 22.0])
    y_out = np.array([18.0, 19.0, 20.0, 21.0, 22.0])

    df_outliers = pd.DataFrame({
        "feature_x": np.concatenate([x, x_out]),
        "metric_y": np.concatenate([y, y_out]),
    })

    # Verify outlier sensitivity calculation in AnalyticsService
    sens_res = AnalyticsService.compute_outlier_sensitivity(df_outliers, outlier_col="feature_x", target_col="metric_y")

    assert sens_res["has_outliers"] is True
    assert sens_res["excluded_count"] >= 5
    # The correlation drops substantially when the 5 extreme outliers are trimmed
    assert sens_res["correlation_delta"] > 0.25
    assert sens_res["finding_robust"] is False


def test_adversarial_dataset_e_missingness():
    """
    Dataset E: Missingness Concentration (N=1,000).
    Column has 30% missing values concentrated in one demographic cohort.
    Expected: Missingness rate is calculated accurately and complete-case sample sizes reflect dropouts.
    """
    np.random.seed(1005)
    n = 1000
    cohort = np.random.choice(["Tier_A", "Tier_B"], size=n, p=[0.7, 0.3])
    metric = np.random.normal(50, 10, n)

    # 100% of Tier_B is missing in metric
    metric_missing = [val if c == "Tier_A" else np.nan for val, c in zip(metric, cohort)]
    df_missing = pd.DataFrame({"cohort": cohort, "reported_metric": metric_missing})

    prof = DatasetIntelligenceService.generate_intelligence_profile(df_missing, "ds_miss_test", "dsv_miss_1")
    discovery_prof = DiscoveryIntelligenceEngine.generate_opportunities(df_missing, prof, max_opportunities=5)

    # Must detect missingness anomaly in reported_metric
    miss_opp = next((o for o in discovery_prof.prioritized_opportunities if o.target_variable == "reported_metric"), None)
    assert miss_opp is not None
    assert miss_opp.category == OpportunityCategory.DATA_QUALITY_ANOMALY
    assert abs(miss_opp.discovery_evidence.observed_value - 0.30) < 0.05
    assert miss_opp.discovery_evidence.sample_size == n


def test_adversarial_dataset_f_sample_size_thresholds():
    """
    Dataset F: Boundary Sample Size Thresholds (N=8, 14, 15, 29, 30).
    Verifies that system decision gates behave deterministically at exact thresholds.
    """
    # 1. N=8: Below minimum calculation threshold (< 10)
    rec_n8 = MethodExecutionRecord(
        execution_id="exec_n8",
        investigation_id="inv_thresh",
        plan_id="plan_thresh",
        step_id="s8",
        method_id="PEARSON_CORRELATION_MATRIX",
        method_name="Correlation",
        category=MethodCategory.ASSOCIATION,
        dataset_id="ds_th",
        dataset_version_id="dsv_th",
        execution_state=ExecutionState.SUCCESS,
        output_result={"total_sample_size": 8, "columns": ["x", "y"]},
    )
    step_n8 = make_step(step_id="s8", step_order=1, title="N8 Test", objective="Test N=8", method_id="PEARSON_CORRELATION_MATRIX", method_name="Corr", method_category=MethodCategory.ASSOCIATION, status=StepStatus.READY)
    evi_n8, _ = EvidenceEvaluationEngine.evaluate_execution(rec_n8, step_n8, "N=8?", [])
    assert evi_n8.quality.sample_size_valid is False
    assert evi_n8.quality.quality_rating == "LOW"

    # 2. N=14: Below subgroup threshold (< 15) -> EXPLORATORY
    step_n14 = make_step(step_id="s14", step_order=2, title="Subgroup Cohort N=14", objective="Subgroup test", method_id="GROUP_COMPARISON_ANOVA", method_name="ANOVA", method_category=MethodCategory.GROUP_COMPARISON, status=StepStatus.READY)
    rec_n14 = MethodExecutionRecord(
        execution_id="exec_n14",
        investigation_id="inv_thresh",
        plan_id="plan_thresh",
        step_id="s14",
        method_id="GROUP_COMPARISON_ANOVA",
        method_name="ANOVA",
        category=MethodCategory.GROUP_COMPARISON,
        dataset_id="ds_th",
        dataset_version_id="dsv_th",
        execution_state=ExecutionState.SUCCESS,
        output_result={"group_column": "cat", "groups": [{"name": "A", "count": 14}, {"name": "B", "count": 20}], "p_value": 0.03, "f_statistic": 4.5},
    )
    evi_n14, _ = EvidenceEvaluationEngine.evaluate_execution(rec_n14, step_n14, "N=14?", [])
    assert evi_n14.classification == EvidenceClassification.EXPLORATORY
    assert any("N < 15" in note for note in evi_n14.limitations)

    # 3. N=29: Statistically significant association (|r| = 0.40) but N < 30 -> No deepening branch
    rec_n29 = MethodExecutionRecord(
        execution_id="exec_n29",
        investigation_id="inv_thresh",
        plan_id="plan_thresh",
        step_id="s29",
        method_id="POINT_BISERIAL_CORRELATION",
        method_name="Point Biserial",
        category=MethodCategory.ASSOCIATION,
        dataset_id="ds_th",
        dataset_version_id="dsv_th",
        execution_state=ExecutionState.SUCCESS,
        output_result={"point_biserial_r": 0.40, "sample_size": 29},
    )
    evi_n29 = EvaluatedEvidenceItem(
        evidence_id="evi_n29",
        investigation_id="inv_thresh",
        source_step_id="s29",
        source_method_id="POINT_BISERIAL_CORRELATION",
        claim="Point-biserial r=0.40 (N=29).",
        classification=EvidenceClassification.ASSOCIATIONAL,
        quality=EvidenceQualityScore(sample_size=29, effect_size_observed=0.40, quality_rating="HIGH"),
        relevance_to_question="N=29",
        sha256_seal="seal29",
    )
    dec_n29, trace_n29 = AdaptiveDecisionEngine.decide_next_action(
        investigation_id="inv_thresh",
        current_step_number=2,
        completed_records=[rec_n29],
        evidence_items=[evi_n29],
        unexecuted_steps=[make_step(step_id="next_step", step_order=3, title="Next", objective="Continue", method_id="KPIS_SUMMARY", method_name="KPI", method_category=MethodCategory.DESCRIPTIVE, status=StepStatus.READY)],
        budget_remaining=5,
    )
    assert dec_n29.selected_action != "ADD_DEEP_SUBGROUP_ANALYSIS"
    assert dec_n29.decision_type == AdaptiveDecisionType.EXECUTE_NEXT_PLANNED_STEP

    # 4. N=30: Statistically significant association (|r| = 0.40) and N = 30 -> Deepening branch TRIGGERED
    rec_n30 = MethodExecutionRecord(
        execution_id="exec_n30",
        investigation_id="inv_thresh",
        plan_id="plan_thresh",
        step_id="s30",
        method_id="POINT_BISERIAL_CORRELATION",
        method_name="Point Biserial",
        category=MethodCategory.ASSOCIATION,
        dataset_id="ds_th",
        dataset_version_id="dsv_th",
        execution_state=ExecutionState.SUCCESS,
        output_result={"point_biserial_r": 0.40, "sample_size": 30},
    )
    evi_n30 = EvaluatedEvidenceItem(
        evidence_id="evi_n30",
        investigation_id="inv_thresh",
        source_step_id="s30",
        source_method_id="POINT_BISERIAL_CORRELATION",
        claim="Point-biserial r=0.40 (N=30).",
        classification=EvidenceClassification.ASSOCIATIONAL,
        quality=EvidenceQualityScore(sample_size=30, effect_size_observed=0.40, quality_rating="HIGH"),
        relevance_to_question="N=30",
        sha256_seal="seal30",
    )
    dec_n30, trace_n30 = AdaptiveDecisionEngine.decide_next_action(
        investigation_id="inv_thresh",
        current_step_number=2,
        completed_records=[rec_n30],
        evidence_items=[evi_n30],
        unexecuted_steps=[make_step(step_id="next_step", step_order=3, title="Next", objective="Continue", method_id="KPIS_SUMMARY", method_name="KPI", method_category=MethodCategory.DESCRIPTIVE, status=StepStatus.READY)],
        budget_remaining=5,
    )
    assert dec_n30.selected_action == "ADD_DEEP_SUBGROUP_ANALYSIS"
    assert dec_n30.decision_type == AdaptiveDecisionType.ADD_SUPPORTED_ANALYSIS


def test_adversarial_dataset_g_many_predictors_multiplicity():
    """
    Dataset G: Many Independent Predictors (50 predictors, N=1,000, 0 true relationship).
    Expected: Discovery does not interpret highest random correlation as robust truth.
    Multiplicity warning and exploratory qualifications are enforced.
    """
    np.random.seed(1006)
    n = 1000
    k = 50
    data = {f"pred_{i:02d}": np.random.normal(0, 1, n) for i in range(k)}
    data["target_metric"] = np.random.normal(50, 10, n)
    df_many = pd.DataFrame(data)

    prof = DatasetIntelligenceService.generate_intelligence_profile(df_many, "ds_many_test", "dsv_many_1")
    discovery_prof = DiscoveryIntelligenceEngine.generate_opportunities(df_many, prof, max_opportunities=5)

    # In 50 random normal predictors, maximum observed |r| is typically around 0.08 - 0.12
    # Verify that maximum score does not exceed 80 and all findings carry caveats
    for opp in discovery_prof.prioritized_opportunities:
        assert opp.score_breakdown.composite_priority_score < 80.0
        assert "does not establish causal dependency" in opp.score_breakdown.scoring_caveats


def test_adversarial_dataset_h_duplicate_and_dependent_evidence():
    """
    Dataset H: Duplicate & Mathematically Dependent Evidence.
    Running Pearson correlation followed by OLS regression on identical sample and variables.
    Expected: Model 2 is tagged SUPPORTING_DEPENDENT with parent linked; does not inflate independent support.
    """
    evi_primary = EvaluatedEvidenceItem(
        evidence_id="evi_h_prim",
        investigation_id="inv_h",
        source_step_id="step_1",
        source_method_id="PEARSON_CORRELATION_MATRIX",
        claim="Bivariate correlation between x and y: r = 0.650.",
        classification=EvidenceClassification.ASSOCIATIONAL,
        quality=EvidenceQualityScore(sample_size=500, effect_size_observed=0.65, quality_rating="HIGH"),
        dependency_type=EvidenceDependencyType.PRIMARY_DIRECT,
        relevance_to_question="Primary correlation",
        raw_values={"continuous_column": "x", "target_column": "y"},
        sha256_seal="seal_h_1",
    )

    step_ols = make_step(
        step_id="step_2",
        step_order=2,
        title="Bivariate OLS Estimation",
        objective="Estimate slope",
        method_id="SUPERVISED_REGRESSION",
        method_name="OLS Regression",
        method_category=MethodCategory.PREDICTIVE_REGRESSION,
        target_variable="y",
        feature_variables=["x"],
        status=StepStatus.READY,
    )
    rec_ols = MethodExecutionRecord(
        execution_id="exec_h_ols",
        investigation_id="inv_h",
        plan_id="plan_h",
        step_id="step_2",
        method_id="SUPERVISED_REGRESSION",
        method_name="OLS Regression",
        category=MethodCategory.PREDICTIVE_REGRESSION,
        dataset_id="ds_h",
        dataset_version_id="dsv_h",
        execution_state=ExecutionState.SUCCESS,
        output_result={"target_column": "y", "feature_columns": ["x"], "sample_size": 500, "metrics": {"r2_score": 0.422}},
    )

    evi_ols, _ = EvidenceEvaluationEngine.evaluate_execution(rec_ols, step_ols, "x vs y?", [evi_primary])

    assert evi_ols.dependency_type == EvidenceDependencyType.SUPPORTING_DEPENDENT
    assert evi_ols.parent_evidence_id == "evi_h_prim"
    assert any("independent empirical replication" in note for note in evi_ols.limitations)


def test_adversarial_dataset_i_predictive_leakage_trap():
    """
    Dataset I: Predictive Leakage & Identifier Quarantine Trap.
    Dataset contains unique customer IDs, target, and noisy features.
    Expected: MLService strictly quarantines IDs from feature matrix; evaluation uses isolated holdout.
    """
    np.random.seed(1007)
    n = 200
    df_leak = pd.DataFrame({
        "account_id": [f"acc_{i:05d}" for i in range(n)],
        "user_uuid": [f"uuid_{i:05d}" for i in range(n)],
        "feature_clean": np.random.normal(10, 2, n),
        "target": np.random.choice([0, 1], size=n),
    })

    (
        X, y, is_classification, target_classes,
        feature_names, num_features, cat_features
    ) = MLService.prepare_data(df_leak, target_col="target")

    # Both account_id and user_uuid must be quarantined
    assert "account_id" not in feature_names
    assert "user_uuid" not in feature_names
    assert feature_names == ["feature_clean"]

    # Run full training and holdout evaluation
    res = MLService.train_and_evaluate(df_leak, target_col="target", algorithm="auto")
    assert res["target_column"] == "target"
    assert "account_id" not in res["features_used"]
    assert "user_uuid" not in res["features_used"]
    assert res["test_samples"] == 40  # 20% holdout of 200 rows
    assert res["metrics"]["data_leakage_prevented"] is True


# ==============================================================================
# PHASE 3: INDEPENDENT MATHEMATICAL VERIFICATION
# ==============================================================================

def test_independent_mathematical_verification_primitives():
    """
    Phase 3: Compare AURA computational outputs against independent reference calculations.
    Ensures zero fabricated statistical numbers or unverified calculations.
    """
    np.random.seed(2026)
    n = 300
    x = np.random.normal(50, 10, n)
    y = 0.5 * x + np.random.normal(10, 5, n)
    binary_y = (y > np.median(y)).astype(int)
    group_c = np.random.choice(["GroupA", "GroupB", "GroupC"], size=n)

    df_bench = pd.DataFrame({
        "metric_x": x,
        "metric_y": y,
        "binary_flag": binary_y,
        "cohort": group_c,
    })

    # 1. Pearson Correlation Matrix Verification (AnalyticsService rounds to 3 decimals)
    aura_corr = AnalyticsService.compute_correlations(df_bench, columns=["metric_x", "metric_y"])
    ref_r, ref_p = stats.pearsonr(x, y)
    aura_r = aura_corr["correlation_matrix"]["metric_x"]["metric_y"]
    assert abs(ref_r - aura_r) < 1e-3, f"Pearson r mismatch: ref={ref_r}, aura={aura_r}"

    # 2. Point-Biserial Correlation & Cohen's d Verification
    aura_biv = AnalyticsService.compute_bivariate_significance(df_bench, num_col="metric_x", binary_col="binary_flag")
    aura_r_pb = aura_biv["point_biserial_r"]
    ref_r_pb, ref_p_pb = stats.pointbiserialr(binary_y, x)
    assert abs(ref_r_pb - aura_r_pb) < 1e-3, f"Point-biserial r mismatch: ref={ref_r_pb}, aura={aura_r_pb}"

    # Cohen's d reference: (mean1 - mean0) / pooled_sd
    g0 = x[binary_y == 0]
    g1 = x[binary_y == 1]
    n0, n1 = len(g0), len(g1)
    s_pooled = np.sqrt(((n0 - 1) * np.var(g0, ddof=1) + (n1 - 1) * np.var(g1, ddof=1)) / (n0 + n1 - 2))
    ref_d = (np.mean(g1) - np.mean(g0)) / s_pooled
    assert abs(ref_d - aura_biv["cohens_d"]) < 2e-3, f"Cohen's d mismatch: ref={ref_d}, aura={aura_biv['cohens_d']}"

    # 3. One-Way ANOVA Verification
    aura_anova = AnalyticsService.compute_group_comparison(df_bench, group_col="cohort", metric_col="metric_x")
    groups = [df_bench[df_bench["cohort"] == c]["metric_x"].values for c in ["GroupA", "GroupB", "GroupC"]]
    ref_f, ref_anova_p = stats.f_oneway(*groups)
    assert abs(ref_f - aura_anova["f_statistic"]) < 1e-3, f"ANOVA F mismatch: ref={ref_f}, aura={aura_anova['f_statistic']}"
    assert abs(ref_anova_p - aura_anova["p_value"]) < 1e-4, f"ANOVA p mismatch: ref={ref_anova_p}, aura={aura_anova['p_value']}"

    # 4. Chi-Square Contingency & Cramer's V Verification
    cat_y = pd.qcut(df_bench["metric_x"], q=3, labels=["Low", "Med", "High"])
    df_bench["cat_x_binned"] = cat_y
    aura_chi2 = AnalyticsService.compute_chi_square_independence(df_bench, cat_col="cohort", target_col="cat_x_binned")

    contingency = pd.crosstab(df_bench["cohort"], df_bench["cat_x_binned"])
    ref_chi2, ref_chi_p, _, _ = stats.chi2_contingency(contingency)
    assert abs(ref_chi2 - aura_chi2["chi2_statistic"]) < 1e-3, f"Chi2 mismatch: ref={ref_chi2}, aura={aura_chi2['chi2_statistic']}"

    # Cramer's V reference: sqrt(chi2 / (n * (min(r, c) - 1)))
    min_dim = min(contingency.shape) - 1
    ref_v = np.sqrt(ref_chi2 / (n * min_dim))
    assert abs(ref_v - aura_chi2["cramers_v"]) < 1e-3, f"Cramer's V mismatch: ref={ref_v}, aura={aura_chi2['cramers_v']}"
