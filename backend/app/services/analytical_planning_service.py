"""
AURA Mission 5: Universal Analytical Planning Intelligence Engine
Translates DatasetIntelligenceProfile (Mission 3) and QuestionUnderstandingResponse (Mission 4)
into structured, dataset-aware, scientifically defensible, capability-verified, dependency-aware
investigation plans (AnalyticalPlan).
"""
import hashlib
import json
import logging
import re
import threading
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Set, Tuple

import numpy as np
import pandas as pd

from app.schemas.analytical_plan import (
    PlanStatus,
    StepStatus,
    MethodCategory,
    IssueSeverity,
    ExecutionReadinessStatus,
    ValidationIssue,
    MethodRequirement,
    RejectedMethod,
    DAGEdge,
    DependencyGraph,
    AnalyticalPlanStep,
    PlanningConstraints,
    AnalyticalPlanRequest,
    AnalyticalPlan,
)
from app.schemas.dataset_intelligence import (
    DatasetIntelligenceProfile,
    VariableIntelligence,
    SemanticRole,
    AnalyticalCapabilityType,
    CapabilityStatus,
    TargetType,
)
from app.schemas.question_understanding import (
    IntentType,
    QuestionUnderstandingResponse,
    QuestionFeasibilityStatus,
    AmbiguityType,
)
from app.services.dataset_intelligence_service import DatasetIntelligenceService
from app.services.dataset_service import DatasetService
from app.services.question_understanding_service import QuestionUnderstandingService

logger = logging.getLogger("aura.analytical_planning_service")


class AnalyticalPlanningService:
    """
    Core engine providing deterministic, dataset-grounded analytical investigation planning.
    Determines HOW an investigation should be scientifically and computationally conducted.
    """
    _cache: Dict[str, AnalyticalPlan] = {}
    _cache_lock = threading.Lock()
    _MAX_CACHE_SIZE = 512

    # Canonical Capability Registry: Audited against AURA's real executable services
    CAPABILITY_REGISTRY: Dict[str, MethodRequirement] = {
        "DATA_QUALITY_AUDIT": MethodRequirement(
            method_id="DATA_QUALITY_AUDIT",
            method_name="Data Quality & Integrity Audit",
            category=MethodCategory.DATA_QUALITY,
            min_sample_size=1,
            supported_target_types=[],
            supported_feature_types=["ALL"],
            requires_target=False,
            requires_group=False,
            assumptions=["Data records represent valid observations", "System format conforms to tabular schema"],
            limitations=["Does not verify external real-world ground truth beyond recorded values"],
            is_implemented_in_aura=True,
            execution_source="app.services.dataset_intelligence_service.DatasetIntelligenceService.assess_quality",
        ),
        "DESCRIPTIVE_DISTRIBUTION": MethodRequirement(
            method_id="DESCRIPTIVE_DISTRIBUTION",
            method_name="Univariate Distribution & Spread Analysis",
            category=MethodCategory.DISTRIBUTION,
            min_sample_size=1,
            supported_target_types=["CONTINUOUS", "NUMERIC_MEASUREMENT", "DURATION", "MONETARY_FINANCIAL"],
            supported_feature_types=[],
            requires_target=True,
            requires_group=False,
            assumptions=["Numeric measurements are scalar values"],
            limitations=["Univariate spread does not reveal multi-feature interactions or subgroup disparities"],
            is_implemented_in_aura=True,
            execution_source="app.services.analytics_service.AnalyticsService.compute_distribution_metrics",
        ),
        "FREQUENCY_AGGREGATION": MethodRequirement(
            method_id="FREQUENCY_AGGREGATION",
            method_name="Categorical Frequency & Proportional Share",
            category=MethodCategory.DESCRIPTIVE,
            min_sample_size=1,
            supported_target_types=["CATEGORICAL", "BINARY_INDICATOR", "CODE"],
            supported_feature_types=[],
            requires_target=True,
            requires_group=False,
            assumptions=["Category definitions are mutually exclusive or discrete"],
            limitations=["Proportional share reflects historical snapshot and may be subject to selection bias"],
            is_implemented_in_aura=True,
            execution_source="app.services.analytics_service.AnalyticsService.compute_aggregation",
        ),
        "KPIS_SUMMARY": MethodRequirement(
            method_id="KPIS_SUMMARY",
            method_name="Headline Metric & KPI Benchmarking",
            category=MethodCategory.DESCRIPTIVE,
            min_sample_size=1,
            supported_target_types=[],
            supported_feature_types=["ALL"],
            requires_target=False,
            requires_group=False,
            assumptions=["Aggregations represent complete dataset sample"],
            limitations=["High-level sums and averages mask underlying variance"],
            is_implemented_in_aura=True,
            execution_source="app.services.analytics_service.AnalyticsService.compute_kpis",
        ),
        "OUTLIER_DETECTION_IQR": MethodRequirement(
            method_id="OUTLIER_DETECTION_IQR",
            method_name="Tukey 1.5x IQR Outlier Detection",
            category=MethodCategory.ANOMALY_DETECTION,
            min_sample_size=10,
            supported_target_types=["CONTINUOUS", "NUMERIC_MEASUREMENT", "MONETARY_FINANCIAL"],
            supported_feature_types=[],
            requires_target=True,
            requires_group=False,
            assumptions=["Measurements follow roughly unimodal continuous distributions", "IQR bounds reflect statistical rarity"],
            limitations=["Strictly non-applicable to binary indicators or discrete codes", "May flag genuine extreme values as anomalies"],
            is_implemented_in_aura=True,
            execution_source="app.services.analytics_service.AnalyticsService.detect_numerical_outliers",
        ),
        "OUTLIER_SENSITIVITY_ANALYSIS": MethodRequirement(
            method_id="OUTLIER_SENSITIVITY_ANALYSIS",
            method_name="Outlier Sensitivity & Truncation Stability",
            category=MethodCategory.ANOMALY_DETECTION,
            min_sample_size=15,
            supported_target_types=["CONTINUOUS", "NUMERIC_MEASUREMENT"],
            supported_feature_types=[],
            requires_target=True,
            requires_group=False,
            assumptions=["Metric sensitivity between raw and trimmed samples is evaluable"],
            limitations=["Trimming records alters effective sample size"],
            is_implemented_in_aura=True,
            execution_source="app.services.analytics_service.AnalyticsService.compute_outlier_sensitivity",
        ),
        "PEARSON_CORRELATION_MATRIX": MethodRequirement(
            method_id="PEARSON_CORRELATION_MATRIX",
            method_name="Bivariate Pearson Correlation Matrix",
            category=MethodCategory.ASSOCIATION,
            min_sample_size=10,
            supported_target_types=["CONTINUOUS", "NUMERIC_MEASUREMENT", "DURATION", "MONETARY_FINANCIAL"],
            supported_feature_types=["CONTINUOUS", "NUMERIC_MEASUREMENT", "DURATION", "MONETARY_FINANCIAL"],
            requires_target=False,
            requires_group=False,
            assumptions=["Variables exhibit continuous linear relationships", "Variables are bivariate normally distributed"],
            limitations=["Does not detect non-linear dependencies", "Sensitive to extreme outliers", "Does not imply causal direction"],
            is_implemented_in_aura=True,
            execution_source="app.services.analytics_service.AnalyticsService.compute_correlations",
        ),
        "POINT_BISERIAL_CORRELATION": MethodRequirement(
            method_id="POINT_BISERIAL_CORRELATION",
            method_name="Point-Biserial Correlation & Two-Sample Significance",
            category=MethodCategory.ASSOCIATION,
            min_sample_size=15,
            supported_target_types=["BINARY_INDICATOR"],
            supported_feature_types=["CONTINUOUS", "NUMERIC_MEASUREMENT", "DURATION", "MONETARY_FINANCIAL"],
            requires_target=True,
            requires_group=False,
            assumptions=["Binary variable reflects two distinct groups", "Continuous measure has positive variance in both groups"],
            limitations=["Welch t-test and Cohen's d reflect observational separation, not causal effect"],
            is_implemented_in_aura=True,
            execution_source="app.services.analytics_service.AnalyticsService.compute_bivariate_significance",
        ),
        "CHI_SQUARE_INDEPENDENCE": MethodRequirement(
            method_id="CHI_SQUARE_INDEPENDENCE",
            method_name="Chi-Square Contingency & Categorical Risk Analysis",
            category=MethodCategory.GROUP_COMPARISON,
            min_sample_size=20,
            supported_target_types=["BINARY_INDICATOR", "CATEGORICAL"],
            supported_feature_types=["CATEGORICAL", "CODE"],
            requires_target=True,
            requires_group=True,
            assumptions=["Observations are independent", "Cochran's rule: expected cell counts >= 5"],
            limitations=["Odds ratio and risk ratios are observational associations", "Unmeasured confounding may drive disparities"],
            is_implemented_in_aura=True,
            execution_source="app.services.analytics_service.AnalyticsService.compute_chi_square_independence",
        ),
        "GROUP_COMPARISON_ANOVA": MethodRequirement(
            method_id="GROUP_COMPARISON_ANOVA",
            method_name="One-Way ANOVA & Cohort Variance Comparison",
            category=MethodCategory.GROUP_COMPARISON,
            min_sample_size=20,
            supported_target_types=["CONTINUOUS", "NUMERIC_MEASUREMENT", "DURATION", "MONETARY_FINANCIAL"],
            supported_feature_types=["CATEGORICAL", "CODE"],
            requires_target=True,
            requires_group=True,
            assumptions=["Independent observations", "Homogeneity of variance across cohorts", "Normal distribution within cohorts"],
            limitations=["Significant F-stat indicates at least one cohort differs, but does not identify pairwise source without post-hoc tests"],
            is_implemented_in_aura=True,
            execution_source="app.services.analytics_service.AnalyticsService.compute_group_comparison",
        ),
        "SUPERVISED_CLASSIFICATION": MethodRequirement(
            method_id="SUPERVISED_CLASSIFICATION",
            method_name="Supervised Holdout Classification Pipeline",
            category=MethodCategory.PREDICTIVE_CLASSIFICATION,
            min_sample_size=25,
            supported_target_types=["BINARY_INDICATOR", "CATEGORICAL"],
            supported_feature_types=["CONTINUOUS", "NUMERIC_MEASUREMENT", "DURATION", "MONETARY_FINANCIAL", "CATEGORICAL"],
            requires_target=True,
            requires_group=False,
            assumptions=["Train and test partitions are drawn from the same underlying distribution", "Target classes are reliably labelled"],
            limitations=["Feature importances indicate predictive correlation, not causal leverage", "Subject to label noise and historical bias"],
            is_implemented_in_aura=True,
            execution_source="app.services.ml_service.MLService.train_and_evaluate",
        ),
        "SUPERVISED_REGRESSION": MethodRequirement(
            method_id="SUPERVISED_REGRESSION",
            method_name="Supervised Holdout Regression Pipeline",
            category=MethodCategory.PREDICTIVE_REGRESSION,
            min_sample_size=25,
            supported_target_types=["CONTINUOUS", "NUMERIC_MEASUREMENT", "DURATION", "MONETARY_FINANCIAL"],
            supported_feature_types=["CONTINUOUS", "NUMERIC_MEASUREMENT", "DURATION", "MONETARY_FINANCIAL", "CATEGORICAL"],
            requires_target=True,
            requires_group=False,
            assumptions=["Continuous target with non-zero variance", "Additive linear/non-linear relationship with features"],
            limitations=["Regression coefficients reflect partial correlations, not causal elasticities"],
            is_implemented_in_aura=True,
            execution_source="app.services.ml_service.MLService.train_and_evaluate",
        ),
        "TIME_SERIES_LINE_TREND": MethodRequirement(
            method_id="TIME_SERIES_LINE_TREND",
            method_name="Temporal Chronological Aggregation & Trend",
            category=MethodCategory.TEMPORAL_TREND,
            min_sample_size=10,
            supported_target_types=["CONTINUOUS", "NUMERIC_MEASUREMENT", "MONETARY_FINANCIAL"],
            supported_feature_types=["DATE", "TIMESTAMP", "TEMPORAL"],
            requires_target=True,
            requires_group=True,
            assumptions=["Temporal column reflects genuine chronological order", "Observations are timestamped consistently"],
            limitations=["Descriptive trend tracking only; does not perform forward ARIMA/Prophet predictive forecasting"],
            is_implemented_in_aura=True,
            execution_source="app.services.analytics_service.AnalyticsService.recommend_visualizations",
        ),
        # Explicitly recorded unexecutable or unsupported capabilities
        "ARIMA_PROPHET_FORECASTING": MethodRequirement(
            method_id="ARIMA_PROPHET_FORECASTING",
            method_name="Autoregressive Integrated Moving Average / Prophet Forecasting",
            category=MethodCategory.TEMPORAL_TREND,
            min_sample_size=50,
            supported_target_types=["CONTINUOUS"],
            supported_feature_types=["DATE", "TIMESTAMP"],
            requires_target=True,
            requires_group=False,
            assumptions=["Stationary time series or identifiable seasonal decomposition"],
            limitations=["Not implemented in AURA execution engine"],
            is_implemented_in_aura=False,
            execution_source="UNIMPLEMENTED",
        ),
        "KMEANS_UNSUPERVISED_CLUSTERING": MethodRequirement(
            method_id="KMEANS_UNSUPERVISED_CLUSTERING",
            method_name="K-Means Unsupervised Clustering",
            category=MethodCategory.SEGMENTATION,
            min_sample_size=30,
            supported_target_types=[],
            supported_feature_types=["CONTINUOUS", "NUMERIC_MEASUREMENT"],
            requires_target=False,
            requires_group=False,
            assumptions=["Spherical clusters of similar variance", "All features scaled to comparable variance"],
            limitations=["Imported in dependencies but execution pipeline is incomplete in ml_service"],
            is_implemented_in_aura=False,
            execution_source="UNIMPLEMENTED",
        ),
        "CAUSAL_DAG_DO_CALCULUS": MethodRequirement(
            method_id="CAUSAL_DAG_DO_CALCULUS",
            method_name="Causal DAG Pearlian Do-Calculus & Counterfactual Estimation",
            category=MethodCategory.CAUSAL,
            min_sample_size=100,
            supported_target_types=["ALL"],
            supported_feature_types=["ALL"],
            requires_target=True,
            requires_group=False,
            assumptions=["No unobserved confounders (backdoor criterion satisfied)", "Positivity and consistency hold"],
            limitations=["Observational data without experimental randomization or instrumental variables cannot identify causal DAG"],
            is_implemented_in_aura=False,
            execution_source="UNIMPLEMENTED",
        ),
    }

    @classmethod
    def get_capability_inventory(cls) -> List[MethodRequirement]:
        """Returns the full verified analytical capability inventory."""
        return list(cls.CAPABILITY_REGISTRY.values())

    @classmethod
    def validate_dag(cls, steps: List[AnalyticalPlanStep]) -> Tuple[bool, List[DAGEdge], List[str], List[List[str]], List[str], List[str]]:
        """
        Validates the step dependency graph:
        - Unique step IDs
        - All referenced dependencies exist
        - No self-dependencies
        - No cycles (Kahn's algorithm)
        - Calculates topological sort order
        - Computes parallelizable step groups
        - Identifies critical path
        Returns:
            (is_valid, edges, topological_order, parallel_groups, critical_path, errors)
        """
        errors: List[str] = []
        step_ids = [s.step_id for s in steps]
        step_id_set = set(step_ids)

        # 1. Unique step IDs
        if len(step_ids) != len(step_id_set):
            errors.append("Duplicate step IDs detected in plan.")

        edges: List[DAGEdge] = []
        adj: Dict[str, List[str]] = defaultdict(list)
        in_degree: Dict[str, int] = {sid: 0 for sid in step_ids}

        for s in steps:
            for dep in s.dependencies:
                # 2. Dependencies reference existing steps
                if dep not in step_id_set:
                    errors.append(f"Step '{s.step_id}' references non-existent dependency '{dep}'.")
                    continue
                # 3. No self dependencies
                if dep == s.step_id:
                    errors.append(f"Step '{s.step_id}' cannot depend on itself.")
                    continue
                edges.append(DAGEdge(from_step_id=dep, to_step_id=s.step_id, dependency_type="hard_prerequisite"))
                adj[dep].append(s.step_id)
                in_degree[s.step_id] += 1

        # 4. Cycle Detection using Kahn's algorithm
        queue = deque([sid for sid in step_ids if in_degree[sid] == 0])
        topological_order: List[str] = []
        parallel_groups: List[List[str]] = []

        # Current level tracking for parallel groups
        level_map: Dict[str, int] = {sid: 0 for sid in step_ids}

        while queue:
            current_level_nodes = list(queue)
            queue.clear()
            parallel_groups.append(current_level_nodes)

            for u in current_level_nodes:
                topological_order.append(u)
                for v in adj[u]:
                    in_degree[v] -= 1
                    level_map[v] = max(level_map[v], level_map[u] + 1)
                    if in_degree[v] == 0:
                        queue.append(v)

        is_acyclic = len(topological_order) == len(step_ids)
        if not is_acyclic:
            errors.append("Circular dependency detected in analytical plan steps.")

        # 5. Critical Path Calculation
        # Longest path in DAG from any start node to any terminal node
        critical_path: List[str] = []
        if is_acyclic and topological_order:
            dist: Dict[str, int] = {sid: 1 for sid in step_ids}
            parent: Dict[str, Optional[str]] = {sid: None for sid in step_ids}

            for u in topological_order:
                for v in adj[u]:
                    if dist[u] + 1 > dist[v]:
                        dist[v] = dist[u] + 1
                        parent[v] = u

            end_node = max(step_ids, key=lambda sid: dist[sid]) if step_ids else None
            curr = end_node
            while curr:
                critical_path.append(curr)
                curr = parent[curr]
            critical_path.reverse()

        return is_acyclic, edges, topological_order, parallel_groups, critical_path, errors

    @classmethod
    def audit_plan_quality(
        cls,
        steps: List[AnalyticalPlanStep],
        profile: DatasetIntelligenceProfile,
        question_res: QuestionUnderstandingResponse,
        constraints: PlanningConstraints,
    ) -> Tuple[List[ValidationIssue], PlanStatus, ExecutionReadinessStatus]:
        """
        Rigorous plan quality auditing layer:
        - Inspects methods against AURA capabilities
        - Verifies identifier quarantine integrity
        - Checks sample size, class balance, target variation
        - Verifies observational & non-causal boundaries
        - Validates DAG acyclicity
        - Detects redundant steps or budget overruns
        - Derives overall PlanStatus and ExecutionReadinessStatus
        """
        issues: List[ValidationIssue] = []
        issue_counter = 1

        def add_issue(sev: IssueSeverity, code: str, msg: str, step_id: Optional[str] = None, var: Optional[str] = None, rem: Optional[str] = None):
            nonlocal issue_counter
            issues.append(
                ValidationIssue(
                    issue_id=f"val_iss_{issue_counter:03d}",
                    severity=sev,
                    code=code,
                    message=msg,
                    affected_step_id=step_id,
                    affected_variable=var,
                    remediation_suggestion=rem,
                )
            )
            issue_counter += 1

        total_rows = profile.structural_summary.row_count if profile.structural_summary else 0
        quarantined_cols = set(profile.structural_summary.identifier_columns) if profile.structural_summary else set()

        # 1. Budget & Step Count Check
        if len(steps) > constraints.max_budget:
            add_issue(
                IssueSeverity.ERROR,
                "BUDGET_OVERRUN",
                f"Generated plan has {len(steps)} steps, exceeding maximum budget of {constraints.max_budget}.",
                rem="Prune lower-priority auxiliary steps or increase step budget."
            )

        # 2. DAG Validation
        is_dag_valid, _, _, _, _, dag_errors = cls.validate_dag(steps)
        for err in dag_errors:
            add_issue(
                IssueSeverity.CRITICAL,
                "DAG_STRUCTURE_INVALID",
                err,
                rem="Resolve step dependencies to ensure an acyclic execution order."
            )

        # 3. Method-Level Checks
        seen_method_targets: Set[Tuple[str, Optional[str]]] = set()
        has_baseline_descriptive = False

        for step in steps:
            req = cls.CAPABILITY_REGISTRY.get(step.method_id)

            # A. Implementation check
            if not req or not req.is_implemented_in_aura or not step.can_execute:
                add_issue(
                    IssueSeverity.CRITICAL if step.status == StepStatus.READY else IssueSeverity.WARNING,
                    "UNIMPLEMENTED_METHOD",
                    f"Step '{step.step_id}' uses method '{step.method_name}' which is not executable in AURA.",
                    step_id=step.step_id,
                    rem="Replace with an implemented method or mark step NOT_EXECUTABLE."
                )

            # B. Identifier Quarantine check (Zero tolerance for data leakage)
            for f in step.feature_variables:
                if f in quarantined_cols:
                    add_issue(
                        IssueSeverity.CRITICAL,
                        "IDENTIFIER_DATA_LEAKAGE",
                        f"Step '{step.step_id}' includes quarantined identifier '{f}' in feature variables.",
                        step_id=step.step_id,
                        var=f,
                        rem="Remove entity identifiers from predictive features and models."
                    )

            if step.target_variable and step.target_variable in quarantined_cols:
                add_issue(
                    IssueSeverity.CRITICAL,
                    "IDENTIFIER_AS_TARGET",
                    f"Step '{step.step_id}' designates entity identifier '{step.target_variable}' as a target variable.",
                    step_id=step.step_id,
                    var=step.target_variable,
                    rem="Remove identifier from target designation."
                )

            # C. Minimum Sample Size check
            if req and total_rows < req.min_sample_size:
                add_issue(
                    IssueSeverity.ERROR,
                    "INSUFFICIENT_SAMPLE_SIZE",
                    f"Method '{step.method_name}' requires at least {req.min_sample_size} rows, but dataset only has {total_rows}.",
                    step_id=step.step_id,
                    rem="Collect additional records or use non-parametric low-N descriptive methods."
                )

            # D. Target Existence and Variance check
            if step.target_variable:
                target_var_intel = next((v for v in profile.variables if v.name == step.target_variable), None)
                if not target_var_intel:
                    add_issue(
                        IssueSeverity.CRITICAL,
                        "MISSING_TARGET_VARIABLE",
                        f"Target variable '{step.target_variable}' does not exist in dataset profile.",
                        step_id=step.step_id,
                        var=step.target_variable,
                        rem="Verify column names against dataset profile."
                    )
                elif target_var_intel.is_constant:
                    add_issue(
                        IssueSeverity.CRITICAL,
                        "ZERO_VARIANCE_TARGET",
                        f"Target variable '{step.target_variable}' has zero variance (constant value).",
                        step_id=step.step_id,
                        var=step.target_variable,
                        rem="Cannot train predictive models or assess associations against constant targets."
                    )

            # E. Redundant / Duplicate step detection
            key = (step.method_id, step.target_variable)
            if key in seen_method_targets:
                add_issue(
                    IssueSeverity.WARNING,
                    "REDUNDANT_STEP_METHOD",
                    f"Duplicate execution of '{step.method_name}' on target '{step.target_variable}'.",
                    step_id=step.step_id,
                    rem="Consolidate duplicate method evaluations into a single step."
                )
            seen_method_targets.add(key)

            if step.method_category in [MethodCategory.DESCRIPTIVE, MethodCategory.DISTRIBUTION, MethodCategory.DATA_QUALITY]:
                has_baseline_descriptive = True

        # 4. Global Scientific Checks
        has_predictive = any(s.method_category in [MethodCategory.PREDICTIVE_CLASSIFICATION, MethodCategory.PREDICTIVE_REGRESSION] for s in steps)
        if has_predictive and not has_baseline_descriptive:
            add_issue(
                IssueSeverity.WARNING,
                "MISSING_BASELINE_DESCRIPTIVE",
                "Plan includes predictive modeling without a preceding baseline distribution analysis.",
                rem="Prepend a descriptive distribution step to establish empirical baseline before modeling."
            )

        # 5. Causal Boundary Guard
        if question_res.causal_assessment.has_causal_language:
            add_issue(
                IssueSeverity.INFO,
                "OBSERVATIONAL_CAUSAL_LIMITATION",
                "Question contains active causal terms. All planned associations and feature importances reflect observational correlations, not counterfactual proofs.",
                rem="Enforce causal disclaimer on all downstream evidence synthesis."
            )

        # 6. Ambiguity Guard
        if question_res.ambiguity.is_ambiguous:
            clarif = (
                getattr(question_res.ambiguity, "suggested_clarification_question", None)
                or getattr(question_res.ambiguity, "details", None)
                or "Unresolved analytical ambiguity"
            )
            add_issue(
                IssueSeverity.WARNING,
                "UNRESOLVED_AMBIGUITY",
                f"Question contains ambiguity: {clarif}",
                rem="Present clarification options to user before executing conditional steps."
            )

        # Derive PlanStatus and ExecutionReadinessStatus
        severities = [iss.severity for iss in issues]
        if question_res.feasibility_status == QuestionFeasibilityStatus.UNSUPPORTED:
            plan_status = PlanStatus.UNSUPPORTED
            readiness = ExecutionReadinessStatus.UNSUPPORTED_OUT_OF_SCOPE
        elif IssueSeverity.CRITICAL in severities:
            plan_status = PlanStatus.BLOCKED
            readiness = ExecutionReadinessStatus.BLOCKED_MISSING_PREREQUISITES
        elif question_res.ambiguity.is_ambiguous and getattr(question_res.ambiguity, "clarification_needed", False):
            plan_status = PlanStatus.NEEDS_CLARIFICATION
            readiness = ExecutionReadinessStatus.REQUIRES_USER_INPUT
        elif IssueSeverity.ERROR in severities:
            plan_status = PlanStatus.PARTIALLY_SUPPORTED
            readiness = ExecutionReadinessStatus.DEGRADED_EXECUTION
        elif any(s.status == StepStatus.NOT_EXECUTABLE for s in steps):
            plan_status = PlanStatus.PARTIALLY_SUPPORTED
            readiness = ExecutionReadinessStatus.DEGRADED_EXECUTION
        elif IssueSeverity.WARNING in severities:
            plan_status = PlanStatus.READY_WITH_WARNINGS
            readiness = ExecutionReadinessStatus.READY_FOR_EXECUTION
        else:
            plan_status = PlanStatus.READY
            readiness = ExecutionReadinessStatus.READY_FOR_EXECUTION

        return issues, plan_status, readiness

    @classmethod
    def generate_plan(
        cls,
        profile: DatasetIntelligenceProfile,
        question_res: QuestionUnderstandingResponse,
        constraints: Optional[PlanningConstraints] = None,
        force_refresh: bool = False,
    ) -> AnalyticalPlan:
        """
        Synthesizes a scientifically defensible, minimum sufficient, capability-verified
        analytical investigation plan based on M3 Dataset Intelligence and M4 Question Understanding.
        """
        constraints = constraints or PlanningConstraints()
        total_rows = profile.structural_summary.row_count if profile.structural_summary else 0
        quarantined_cols = set(profile.structural_summary.identifier_columns) if profile.structural_summary else set()
        if profile.variables:
            for v in profile.variables:
                if getattr(v, "is_identifier", False) or v.primary_role in [
                    SemanticRole.IDENTIFIER,
                    SemanticRole.PRIMARY_KEY_CANDIDATE,
                    SemanticRole.FOREIGN_KEY_CANDIDATE,
                ]:
                    quarantined_cols.add(v.name)
                elif (
                    v.name.lower().endswith(("_id", "_uuid", "_num", "_no", "_key"))
                    or v.name.lower() == "id"
                    or v.name.lower().startswith("id_")
                    or v.name.lower() in [
                        "account_num", "transaction_id", "customer_id", "student_id",
                        "plot_id", "sensor_id", "patient_id"
                    ]
                ):
                    quarantined_cols.add(v.name)

        ver_id = str(profile.version_id or "dsv_active")

        # Cache lookup
        cache_key = hashlib.sha256(
            f"{profile.dataset_id}:{ver_id}:{question_res.normalized_question}:{constraints.max_budget}".encode()
        ).hexdigest()

        if not force_refresh:
            with cls._cache_lock:
                if cache_key in cls._cache:
                    return cls._cache[cache_key]

        steps: List[AnalyticalPlanStep] = []
        selected_method_ids: List[str] = []
        rejected_methods: List[RejectedMethod] = []
        step_counter = 1

        # ---------------------------------------------------------------------
        # Case 0: Out-of-Domain or Unsupported Question
        # ---------------------------------------------------------------------
        if question_res.feasibility_status == QuestionFeasibilityStatus.UNSUPPORTED:
            rejected_methods.append(
                RejectedMethod(
                    method_id="ALL_ANALYTICAL_METHODS",
                    method_name="Standard Analytical Pipeline",
                    category=MethodCategory.DATA_QUALITY,
                    rejection_reason="User question is outside the analytical domain of the loaded dataset.",
                    missing_requirements=["Relevant domain variables in dataset"],
                    alternative_suggested=question_res.alternative_supported_formulation or "Explore internal dataset distributions."
                )
            )
            step_boundary = AnalyticalPlanStep(
                step_id="plan_s1",
                step_order=1,
                title="Boundary Guardrail: Acknowledge Unsupported Objective",
                objective="State boundary limitations and explain why query cannot be answered by this dataset.",
                method_id="DATA_QUALITY_AUDIT",
                method_name="Data Quality & Integrity Audit",
                method_category=MethodCategory.DATA_QUALITY,
                status=StepStatus.READY,
                target_variable=None,
                feature_variables=[],
                grouping_variables=[],
                quarantined_variables=[],
                preconditions=["Dataset metadata available"],
                assumptions=[],
                validation_requirements=["Honest boundary explanation without fabricated numbers"],
                dependencies=[],
                expected_output="Boundary explanation detailing why question is out-of-domain.",
                expected_evidence=["Boundary Guardrail Audit Log"],
                selection_rationale="Prevents hallucinated or fabricated analytical results on external inquiries.",
                estimated_cost=1,
                can_execute=True,
            )
            steps.append(step_boundary)
            selected_method_ids.append("DATA_QUALITY_AUDIT")

            dep_graph = DependencyGraph(
                nodes=["plan_s1"],
                edges=[],
                is_acyclic=True,
                topological_order=["plan_s1"],
                parallelizable_groups=[["plan_s1"]],
                critical_path=["plan_s1"],
            )

            plan = AnalyticalPlan(
                plan_id=f"plan_{hashlib.sha256(cache_key.encode()).hexdigest()[:12]}",
                dataset_id=profile.dataset_id,
                dataset_version_id=ver_id,
                question=question_res.original_question,
                normalized_question=question_res.normalized_question,
                overall_objective=question_res.objective_summary,
                primary_intent=question_res.primary_intent.value,
                secondary_intents=[i.value for i in question_res.secondary_intents],
                plan_status=PlanStatus.UNSUPPORTED,
                execution_readiness=ExecutionReadinessStatus.UNSUPPORTED_OUT_OF_SCOPE,
                summary=f"Investigation plan halted at boundary: {question_res.feasibility_notes}",
                selected_methods=selected_method_ids,
                rejected_methods=rejected_methods,
                steps=steps,
                dependency_graph=dep_graph,
                expected_evidence=["Boundary Guardrail Log"],
                assumptions=[],
                limitations=["Dataset does not contain external variables required for this objective."],
                warnings=[question_res.feasibility_notes or "Query is unsupported."],
                blocking_issues=["Out-of-domain objective"],
                budget=constraints.max_budget,
                estimated_complexity="LOW",
                deterministic_plan_fingerprint=hashlib.sha256(f"{cache_key}:UNSUPPORTED".encode()).hexdigest(),
            )
            with cls._cache_lock:
                cls._cache[cache_key] = plan
            return plan

        # ---------------------------------------------------------------------
        # Resolve Target, Features, and Grouping Columns
        # ---------------------------------------------------------------------
        q_text_lower = (question_res.original_question or "").lower()
        target_col = question_res.target_candidate

        # Check if question explicitly references an outcome variable from variable mappings
        mapped_vars_in_q = []
        for m in question_res.variable_mappings:
            var_name = m.matched_variable
            if var_name not in quarantined_cols:
                tokens = [var_name.lower()] + var_name.lower().split("_")
                if any(t in q_text_lower for t in tokens if len(t) >= 3):
                    mapped_vars_in_q.append(var_name)

        # Check if question contains both a continuous measurement and a categorical/ordinal grouping variable
        # In scientific group comparison (ANOVA / Cohen's d), the continuous measure is the dependent target,
        # and the discrete/ordinal/categorical variable is the independent group.
        group_col = None
        numeric_in_q = []
        group_in_q = []
        for mv in mapped_vars_in_q:
            v_intel = next((v for v in profile.variables if v.name == mv), None)
            if v_intel:
                if v_intel.primary_role in [
                    SemanticRole.CONTINUOUS, SemanticRole.NUMERIC_MEASUREMENT,
                    SemanticRole.DURATION, SemanticRole.MONETARY_FINANCIAL
                ]:
                    numeric_in_q.append(mv)
                elif v_intel.primary_role in [
                    SemanticRole.CATEGORICAL, SemanticRole.GROUPING_SEGMENT, SemanticRole.ORDINAL
                ]:
                    group_in_q.append(mv)

        if numeric_in_q and group_in_q:
            target_col = numeric_in_q[0]
            group_col = group_in_q[0]
        elif target_col is None or (
            target_col.lower() not in q_text_lower
            and not any(t in q_text_lower for t in target_col.lower().split("_") if len(t) >= 3)
        ):
            for mv in mapped_vars_in_q:
                v_intel = next((v for v in profile.variables if v.name == mv), None)
                if v_intel and v_intel.primary_role in [
                    SemanticRole.CONTINUOUS, SemanticRole.NUMERIC_MEASUREMENT,
                    SemanticRole.DURATION, SemanticRole.MONETARY_FINANCIAL,
                    SemanticRole.BINARY, SemanticRole.CATEGORICAL
                ]:
                    target_col = mv
                    break

        target_var_intel = next((v for v in profile.variables if v.name == target_col), None) if target_col else None
        
        # Check target quarantine
        if target_col and target_col in quarantined_cols:
            rejected_methods.append(
                RejectedMethod(
                    method_id="TARGET_MODELING",
                    method_name="Modeling on Entity Identifier",
                    category=MethodCategory.PREDICTIVE_CLASSIFICATION,
                    rejection_reason=f"Column '{target_col}' is a quarantined entity identifier and cannot serve as an analytical target.",
                    missing_requirements=["Non-identifier outcome variable"],
                )
            )
            target_col = None
            target_var_intel = None

        # Resolve candidate features (strictly exclude quarantined columns and target)
        candidate_features = [
            m.matched_variable for m in question_res.variable_mappings
            if m.matched_variable not in quarantined_cols
            and m.matched_variable != target_col
        ]
        # Supplement with M3 feature candidates if needed
        if len(candidate_features) < 2 and profile.feature_candidates:
            for fc in profile.feature_candidates:
                col_n = fc.column_name
                if col_n not in quarantined_cols and col_n != target_col and col_n not in candidate_features:
                    candidate_features.append(col_n)

        candidate_features = candidate_features[:constraints.max_feature_count]

        # Resolve candidate grouping column if not already determined
        if not group_col:
            for m in question_res.variable_mappings:
                if m.matched_variable != target_col and m.matched_variable not in quarantined_cols:
                    v_intel = next((v for v in profile.variables if v.name == m.matched_variable), None)
                    if v_intel and v_intel.primary_role in [SemanticRole.CATEGORICAL, SemanticRole.GROUPING_SEGMENT, SemanticRole.ORDINAL]:
                        group_col = m.matched_variable
                        break

        if not group_col:
            cat_cols = [v.name for v in profile.variables if v.primary_role in [SemanticRole.CATEGORICAL, SemanticRole.GROUPING_SEGMENT, SemanticRole.ORDINAL]]
            for c in cat_cols:
                if c not in quarantined_cols and c != target_col:
                    group_col = c
                    break

        # Resolve temporal column
        time_col = None
        temporal_cols = [v.name for v in profile.variables if v.primary_role in [SemanticRole.DATE, SemanticRole.TIMESTAMP, SemanticRole.TEMPORAL]]
        if temporal_cols:
            time_col = temporal_cols[0]

        # ---------------------------------------------------------------------
        # Stage 1: Empirical Baseline & Distribution Analysis
        # ---------------------------------------------------------------------
        # Baseline is essential for understanding data scale, spread, and imbalance
        if target_col and target_var_intel:
            is_numeric = target_var_intel.primary_role in [
                SemanticRole.CONTINUOUS, SemanticRole.NUMERIC_MEASUREMENT,
                SemanticRole.DURATION, SemanticRole.MONETARY_FINANCIAL
            ]
            if is_numeric:
                s1 = AnalyticalPlanStep(
                    step_id=f"plan_s{step_counter}",
                    step_order=step_counter,
                    title=f"Empirical Baseline: Distribution of {target_col}",
                    objective=f"Compute parametric and robust distribution metrics (mean, median, IQR, skewness) for '{target_col}'.",
                    method_id="DESCRIPTIVE_DISTRIBUTION",
                    method_name="Univariate Distribution & Spread Analysis",
                    method_category=MethodCategory.DISTRIBUTION,
                    status=StepStatus.READY,
                    target_variable=target_col,
                    feature_variables=[],
                    grouping_variables=[],
                    quarantined_variables=list(quarantined_cols),
                    preconditions=[f"Column '{target_col}' exists and contains numeric values"],
                    assumptions=["Scalar numerical measurements"],
                    validation_requirements=["Metrics must be finite numbers; IQR >= 0"],
                    dependencies=[],
                    expected_output=f"Summary spread parameters and histogram bin distributions for '{target_col}'.",
                    expected_evidence=[f"Distribution Metrics for {target_col}"],
                    uncertainty_requirements=["IQR and standard deviation bounds"],
                    selection_rationale="Establishes empirical reference scale and verifies distribution symmetry prior to modeling.",
                    estimated_cost=1,
                    can_execute=True,
                    is_parallelizable=True,
                )
                steps.append(s1)
                selected_method_ids.append("DESCRIPTIVE_DISTRIBUTION")
                step_counter += 1
            else:
                s1 = AnalyticalPlanStep(
                    step_id=f"plan_s{step_counter}",
                    step_order=step_counter,
                    title=f"Empirical Baseline: Frequency Share of {target_col}",
                    objective=f"Analyze proportional class balance and category distribution for outcome '{target_col}'.",
                    method_id="FREQUENCY_AGGREGATION",
                    method_name="Categorical Frequency & Proportional Share",
                    method_category=MethodCategory.DESCRIPTIVE,
                    status=StepStatus.READY,
                    target_variable=target_col,
                    feature_variables=[],
                    grouping_variables=[],
                    quarantined_variables=list(quarantined_cols),
                    preconditions=[f"Column '{target_col}' exists with discrete classes"],
                    assumptions=["Discrete categorical classes"],
                    validation_requirements=["Sum of class frequencies equals total non-null rows"],
                    dependencies=[],
                    expected_output=f"Class prevalence counts and percentage share for '{target_col}'.",
                    expected_evidence=[f"Class Distribution Table for {target_col}"],
                    uncertainty_requirements=["Percentage shares and sample size N"],
                    selection_rationale="Audits class imbalance and determines whether stratified sampling is mandatory.",
                    estimated_cost=1,
                    can_execute=True,
                    is_parallelizable=True,
                )
                steps.append(s1)
                selected_method_ids.append("FREQUENCY_AGGREGATION")
                step_counter += 1
        else:
            # Global KPIs & Data Health baseline when no specific target is named
            s1 = AnalyticalPlanStep(
                step_id=f"plan_s{step_counter}",
                step_order=step_counter,
                title="Empirical Baseline: Global KPIs & Health Diagnostics",
                objective="Audit dataset completeness, row counts, and headline aggregations across key measures.",
                method_id="KPIS_SUMMARY",
                method_name="Headline Metric & KPI Benchmarking",
                method_category=MethodCategory.DESCRIPTIVE,
                status=StepStatus.READY,
                target_variable=None,
                feature_variables=candidate_features[:3],
                grouping_variables=[],
                quarantined_variables=list(quarantined_cols),
                preconditions=["Dataset records loaded in memory"],
                assumptions=["Tabular integrity"],
                validation_requirements=["KPI calculations must reconcile with raw row counts"],
                dependencies=[],
                expected_output="Headline metrics and global summaries.",
                expected_evidence=["Executive Metric Cards"],
                selection_rationale="Establishes structural benchmark metrics across available dimensions.",
                estimated_cost=1,
                can_execute=True,
                is_parallelizable=True,
            )
            steps.append(s1)
            selected_method_ids.append("KPIS_SUMMARY")
            step_counter += 1

        baseline_step_id = steps[0].step_id

        # ---------------------------------------------------------------------
        # Stage 2: Subgroup Comparison & Group Variance
        # ---------------------------------------------------------------------
        # Add subgroup comparison if comparison/investigation intent or grouping variable exists
        wants_comparison = (
            question_res.primary_intent in [IntentType.COMPARISON, IntentType.EXPLANATORY_INVESTIGATIVE, IntentType.ASSOCIATION]
            or IntentType.COMPARISON in question_res.secondary_intents
            or group_col is not None
        )
        if wants_comparison and group_col:
            if target_col and target_var_intel and target_var_intel.primary_role == SemanticRole.BINARY:
                # Binary outcome: Chi-square test of independence
                s2 = AnalyticalPlanStep(
                    step_id=f"plan_s{step_counter}",
                    step_order=step_counter,
                    title=f"Subgroup Analysis: {target_col} across {group_col}",
                    objective=f"Evaluate statistical independence, rate disparities, odds ratios, and risk ratios for '{target_col}' grouped by '{group_col}'.",
                    method_id="CHI_SQUARE_INDEPENDENCE",
                    method_name="Chi-Square Contingency & Categorical Risk Analysis",
                    method_category=MethodCategory.GROUP_COMPARISON,
                    status=StepStatus.READY,
                    target_variable=target_col,
                    feature_variables=[],
                    grouping_variables=[group_col],
                    quarantined_variables=list(quarantined_cols),
                    preconditions=[f"Columns '{target_col}' and '{group_col}' exist", "Total N >= 20"],
                    assumptions=["Independent observations", "Cochran's rule: minimum expected cell frequencies >= 5"],
                    validation_requirements=["Chi2 test statistic >= 0; p-value in [0, 1]; Haldane-corrected OR computed"],
                    dependencies=[baseline_step_id],
                    expected_output=f"Cross-tabulation contingency table, Chi2 p-value, Cramer's V, and Haldane-Anscombe odds ratios.",
                    expected_evidence=[f"Contingency Table & Effect Sizes ({target_col} by {group_col})"],
                    uncertainty_requirements=["95% Woolf and Haldane Confidence Intervals for Risk and Odds Ratios"],
                    selection_rationale=f"Scientifically evaluates whether '{target_col}' rates vary significantly across cohorts of '{group_col}'.",
                    estimated_cost=1,
                    can_execute=True,
                    is_parallelizable=True,
                )
                steps.append(s2)
                selected_method_ids.append("CHI_SQUARE_INDEPENDENCE")
                step_counter += 1
            elif target_col and target_var_intel and target_var_intel.primary_role != SemanticRole.BINARY:
                # Numeric continuous outcome: One-Way ANOVA & Cohen's d
                s2 = AnalyticalPlanStep(
                    step_id=f"plan_s{step_counter}",
                    step_order=step_counter,
                    title=f"Group Comparison: {target_col} variance by {group_col}",
                    objective=f"Assess between-group mean differences and variance in '{target_col}' across '{group_col}' cohorts using ANOVA and Cohen's d.",
                    method_id="GROUP_COMPARISON_ANOVA",
                    method_name="One-Way ANOVA & Cohort Variance Comparison",
                    method_category=MethodCategory.GROUP_COMPARISON,
                    status=StepStatus.READY,
                    target_variable=target_col,
                    feature_variables=[],
                    grouping_variables=[group_col],
                    quarantined_variables=list(quarantined_cols),
                    preconditions=[f"Columns '{target_col}' and '{group_col}' exist", "Total N >= 20"],
                    assumptions=["Independent observations", "Cohort variances are approximately homogeneous"],
                    validation_requirements=["ANOVA F-statistic >= 0; p-value finite"],
                    dependencies=[baseline_step_id],
                    expected_output=f"Cohort means, standard deviations, F-statistic, p-value, and pairwise Cohen's d effect size.",
                    expected_evidence=[f"Cohort Comparison Table ({target_col} by {group_col})"],
                    uncertainty_requirements=["Cohen's d standardized effect sizes with cohort IQRs"],
                    selection_rationale=f"Evaluates whether '{target_col}' levels differ systematically across segments of '{group_col}'.",
                    estimated_cost=1,
                    can_execute=True,
                    is_parallelizable=True,
                )
                steps.append(s2)
                selected_method_ids.append("GROUP_COMPARISON_ANOVA")
                step_counter += 1

        # ---------------------------------------------------------------------
        # Stage 3: Statistical Association & Bivariate Correlation
        # ---------------------------------------------------------------------
        wants_association = (
            question_res.primary_intent in [IntentType.ASSOCIATION, IntentType.EXPLANATORY_INVESTIGATIVE, IntentType.PREDICTION]
            or IntentType.ASSOCIATION in question_res.secondary_intents
            or any(w in question_res.normalized_question for w in ["correlat", "associat", "relat", "linked", "likely to", "longer", "shorter", "higher", "lower", "depend"])
        )
        if wants_association and candidate_features:
            if target_col and target_var_intel and target_var_intel.primary_role == SemanticRole.BINARY:
                # Continuous features vs binary target -> Point-biserial correlation & Welch t-test
                for feat in candidate_features[:2]:
                    f_intel = next((v for v in profile.variables if v.name == feat), None)
                    if f_intel and f_intel.primary_role in [
                        SemanticRole.CONTINUOUS, SemanticRole.NUMERIC_MEASUREMENT,
                        SemanticRole.DURATION, SemanticRole.MONETARY_FINANCIAL
                    ]:
                        s_assoc = AnalyticalPlanStep(
                            step_id=f"plan_s{step_counter}",
                            step_order=step_counter,
                            title=f"Bivariate Association: {feat} vs {target_col}",
                            objective=f"Test point-biserial correlation, Cohen's d, Welch's t-test, and Mann-Whitney U test between '{feat}' and '{target_col}'.",
                            method_id="POINT_BISERIAL_CORRELATION",
                            method_name="Point-Biserial Correlation & Two-Sample Significance",
                            method_category=MethodCategory.ASSOCIATION,
                            status=StepStatus.READY,
                            target_variable=target_col,
                            feature_variables=[feat],
                            grouping_variables=[],
                            quarantined_variables=list(quarantined_cols),
                            preconditions=[f"Numeric '{feat}' and binary '{target_col}' present", "N >= 15"],
                            assumptions=["Continuous measurement in feature", "Binary target partitioning"],
                            validation_requirements=["Fisher z 95% confidence intervals; p-values reported"],
                            dependencies=[baseline_step_id],
                            expected_output=f"Point-biserial correlation coefficient r, Welch t-statistic, Mann-Whitney U, and Cohen's d.",
                            expected_evidence=[f"Bivariate Significance Card ({feat} & {target_col})"],
                            uncertainty_requirements=["Fisher z 95% Confidence Interval for correlation r"],
                            selection_rationale=f"Evaluates whether continuous variation in '{feat}' is significantly linked with '{target_col}'.",
                            estimated_cost=1,
                            can_execute=True,
                            is_parallelizable=True,
                        )
                        steps.append(s_assoc)
                        selected_method_ids.append("POINT_BISERIAL_CORRELATION")
                        step_counter += 1
            elif len(candidate_features) >= 2:
                # Multi-numeric correlation matrix
                s_corr = AnalyticalPlanStep(
                    step_id=f"plan_s{step_counter}",
                    step_order=step_counter,
                    title="Bivariate Correlation Matrix across Candidate Features",
                    objective="Compute pairwise Pearson correlation coefficients, p-values, and collinearity indicators.",
                    method_id="PEARSON_CORRELATION_MATRIX",
                    method_name="Bivariate Pearson Correlation Matrix",
                    method_category=MethodCategory.ASSOCIATION,
                    status=StepStatus.READY,
                    target_variable=target_col,
                    feature_variables=candidate_features[:5],
                    grouping_variables=[],
                    quarantined_variables=list(quarantined_cols),
                    preconditions=["At least 2 numeric continuous variables available", "N >= 10"],
                    assumptions=["Linear relationships", "Bivariate normal distributions"],
                    validation_requirements=["Correlation matrix must be symmetric with 1.0 along the diagonal"],
                    dependencies=[baseline_step_id],
                    expected_output="Pairwise correlation matrix and significance matrix.",
                    expected_evidence=["Pearson Correlation Matrix & Heatmap"],
                    uncertainty_requirements=["Two-tailed p-values for each pairwise coefficient"],
                    selection_rationale="Identifies linear associations and detects multicollinearity between predictors.",
                    estimated_cost=1,
                    can_execute=True,
                    is_parallelizable=True,
                )
                steps.append(s_corr)
                selected_method_ids.append("PEARSON_CORRELATION_MATRIX")
                step_counter += 1

        # ---------------------------------------------------------------------
        # Stage 4: Outlier Detection & Anomaly Analysis
        # ---------------------------------------------------------------------
        wants_anomaly = (
            question_res.primary_intent == IntentType.ANOMALY_DETECTION
            or IntentType.ANOMALY_DETECTION in question_res.secondary_intents
            or any(w in question_res.normalized_question for w in ["anomal", "outlier", "unusual", "fraud", "irregular"])
        )
        if wants_anomaly:
            num_targets = [f for f in candidate_features if f not in quarantined_cols]
            if target_col and target_var_intel and target_var_intel.primary_role != SemanticRole.BINARY:
                num_targets.insert(0, target_col)

            if num_targets:
                s_outlier = AnalyticalPlanStep(
                    step_id=f"plan_s{step_counter}",
                    step_order=step_counter,
                    title="Anomaly Detection: Tukey IQR Outlier Audit",
                    objective=f"Detect extreme numerical outliers using 1.5x IQR boundary rules on continuous measures ({', '.join(num_targets[:2])}).",
                    method_id="OUTLIER_DETECTION_IQR",
                    method_name="Tukey 1.5x IQR Outlier Detection",
                    method_category=MethodCategory.ANOMALY_DETECTION,
                    status=StepStatus.READY,
                    target_variable=num_targets[0],
                    feature_variables=num_targets[:3],
                    grouping_variables=[],
                    quarantined_variables=list(quarantined_cols),
                    preconditions=["Continuous numeric columns present", "N >= 10"],
                    assumptions=["Continuous distributions with non-zero IQR"],
                    validation_requirements=["Binary columns strictly excluded from outlier labeling"],
                    dependencies=[baseline_step_id],
                    expected_output="Outlier record counts, upper/lower bounds, and flagged outlier record IDs.",
                    expected_evidence=["Outlier Diagnostic Register"],
                    uncertainty_requirements=["Interquartile range and boundary violation metrics"],
                    selection_rationale="Discovers anomalous records and identifies data skew that could destabilize modeling.",
                    estimated_cost=1,
                    can_execute=True,
                    is_parallelizable=True,
                )
                steps.append(s_outlier)
                selected_method_ids.append("OUTLIER_DETECTION_IQR")
                step_counter += 1

        # ---------------------------------------------------------------------
        # Stage 5: Temporal Trend Tracking
        # ---------------------------------------------------------------------
        wants_temporal = (
            question_res.primary_intent == IntentType.TEMPORAL_TREND
            or IntentType.TEMPORAL_TREND in question_res.secondary_intents
            or any(w in question_res.normalized_question for w in ["trend", "over time", "month over month", "seasonality"])
        )
        if wants_temporal:
            if time_col and candidate_features:
                s_trend = AnalyticalPlanStep(
                    step_id=f"plan_s{step_counter}",
                    step_order=step_counter,
                    title=f"Temporal Trend Analysis: Tracking across {time_col}",
                    objective=f"Compute chronological aggregations and trajectory of '{candidate_features[0]}' over '{time_col}'.",
                    method_id="TIME_SERIES_LINE_TREND",
                    method_name="Temporal Chronological Aggregation & Trend",
                    method_category=MethodCategory.TEMPORAL_TREND,
                    status=StepStatus.READY,
                    target_variable=candidate_features[0],
                    feature_variables=[time_col],
                    grouping_variables=[time_col],
                    quarantined_variables=list(quarantined_cols),
                    preconditions=[f"Temporal column '{time_col}' and metric exist", "N >= 10"],
                    assumptions=["Temporal column reflects genuine chronological sequence"],
                    validation_requirements=["Chronological sorting and temporal interval consistency"],
                    dependencies=[baseline_step_id],
                    expected_output=f"Aggregated chronological series of '{candidate_features[0]}' over '{time_col}'.",
                    expected_evidence=[f"Temporal Trend Line Chart ({candidate_features[0]} over {time_col})"],
                    uncertainty_requirements=["Period-over-period delta and trend direction"],
                    selection_rationale="Evaluates chronological progression without extrapolating unverified forward forecasts.",
                    estimated_cost=1,
                    can_execute=True,
                    is_parallelizable=True,
                )
                steps.append(s_trend)
                selected_method_ids.append("TIME_SERIES_LINE_TREND")
                step_counter += 1
            else:
                rejected_methods.append(
                    RejectedMethod(
                        method_id="TIME_SERIES_LINE_TREND",
                        method_name="Temporal Chronological Aggregation & Trend",
                        category=MethodCategory.TEMPORAL_TREND,
                        rejection_reason="Dataset does not contain a verified date or timestamp column.",
                        missing_requirements=["Genuine date/timestamp column (e.g. created_at, date)"],
                        alternative_suggested="Analyze metric variance across categorical cohorts or duration bins."
                    )
                )

        # ---------------------------------------------------------------------
        # Stage 6: Supervised Predictive Modeling (Holdout Validation)
        # ---------------------------------------------------------------------
        wants_predictive = (
            constraints.allow_predictive_modeling and (
                question_res.primary_intent in [IntentType.PREDICTION, IntentType.EXPLANATORY_INVESTIGATIVE]
                or IntentType.PREDICTION in question_res.secondary_intents
                or any(w in question_res.normalized_question for w in ["predict", "risk", "likely to", "forecast", "importance", "drivers"])
            )
        )
        if wants_predictive and target_col and target_var_intel and candidate_features:
            is_classif = target_var_intel.primary_role in [SemanticRole.BINARY, SemanticRole.CATEGORICAL]
            
            if is_classif:
                # Supervised Classification
                if total_rows >= 25:
                    prev_step_ids = [s.step_id for s in steps if s.step_id != f"plan_s{step_counter}"]
                    s_model = AnalyticalPlanStep(
                        step_id=f"plan_s{step_counter}",
                        step_order=step_counter,
                        title=f"Predictive Modeling: Holdout Classification for {target_col}",
                        objective=f"Train and evaluate supervised classification pipeline (LogisticRegression / RandomForest) to predict '{target_col}', extract feature importances, and assess out-of-sample generalizability.",
                        method_id="SUPERVISED_CLASSIFICATION",
                        method_name="Supervised Holdout Classification Pipeline",
                        method_category=MethodCategory.PREDICTIVE_CLASSIFICATION,
                        status=StepStatus.READY,
                        target_variable=target_col,
                        feature_variables=candidate_features,
                        grouping_variables=[],
                        quarantined_variables=list(quarantined_cols),
                        preconditions=[
                            f"Target '{target_col}' has >= 2 classes",
                            f"Dataset N >= 25 (actual N={total_rows})",
                            "Strict train/test isolation; no preprocessing before partition"
                        ],
                        assumptions=[
                            "Holdout test partition reflects future observation distribution",
                            "Feature values are accessible prior to target realization (no temporal leakage)"
                        ],
                        validation_requirements=[
                            "Stratified 5-fold cross validation strictly within train set",
                            "Unbiased holdout test evaluation (Accuracy, Precision, Recall, F1, Confusion Matrix)"
                        ],
                        dependencies=prev_step_ids[-2:] if len(prev_step_ids) >= 2 else [baseline_step_id],
                        expected_output="Cross-validation scores, holdout metrics, confusion matrix, and ranked feature importances.",
                        expected_evidence=[
                            f"Model Performance Scorecard ({target_col})",
                            f"Feature Importance Ranking ({target_col})"
                        ],
                        uncertainty_requirements=["Cross-validation fold standard deviation and holdout test metrics"],
                        limitations=[
                            "Feature importances indicate empirical predictive weight, not causal intervention efficacy.",
                            "Historical correlations may degrade under structural domain shifts."
                        ],
                        warnings=["Observational association: high importance does not guarantee causal impact."],
                        selection_rationale=f"Quantifies multi-variable predictive power for '{target_col}' while isolating preprocessing to eliminate data leakage.",
                        estimated_cost=2,
                        can_execute=True,
                        is_parallelizable=False,
                    )
                    steps.append(s_model)
                    selected_method_ids.append("SUPERVISED_CLASSIFICATION")
                    step_counter += 1
                else:
                    rejected_methods.append(
                        RejectedMethod(
                            method_id="SUPERVISED_CLASSIFICATION",
                            method_name="Supervised Holdout Classification Pipeline",
                            category=MethodCategory.PREDICTIVE_CLASSIFICATION,
                            rejection_reason=f"Sample size ({total_rows} rows) is below the minimum threshold (25 rows) required for holdout train/test partitioning.",
                            missing_requirements=["Dataset sample size >= 25"],
                            alternative_suggested="Use bivariate point-biserial and contingency table comparisons."
                        )
                    )
            else:
                # Supervised Regression
                if total_rows >= 25:
                    prev_step_ids = [s.step_id for s in steps if s.step_id != f"plan_s{step_counter}"]
                    s_model = AnalyticalPlanStep(
                        step_id=f"plan_s{step_counter}",
                        step_order=step_counter,
                        title=f"Predictive Modeling: Holdout Regression for {target_col}",
                        objective=f"Train and evaluate supervised regression models (Ridge / RandomForestRegressor) to explain variance in '{target_col}' and extract top feature weights.",
                        method_id="SUPERVISED_REGRESSION",
                        method_name="Supervised Holdout Regression Pipeline",
                        method_category=MethodCategory.PREDICTIVE_REGRESSION,
                        status=StepStatus.READY,
                        target_variable=target_col,
                        feature_variables=candidate_features,
                        grouping_variables=[],
                        quarantined_variables=list(quarantined_cols),
                        preconditions=[
                            f"Target '{target_col}' is continuous with non-zero variance",
                            f"Dataset N >= 25 (actual N={total_rows})",
                            "Strict train/test isolation"
                        ],
                        assumptions=["Residuals are approximately normally distributed", "Zero-leakage preprocessing"],
                        validation_requirements=["5-fold cross validation on train partition; R2, MSE, MAE on holdout partition"],
                        dependencies=prev_step_ids[-2:] if len(prev_step_ids) >= 2 else [baseline_step_id],
                        expected_output="Holdout R2, MSE, MAE, cross-validation scores, and feature coefficients/importances.",
                        expected_evidence=[
                            f"Regression Evaluation Scorecard ({target_col})",
                            f"Feature Coefficient Ranking ({target_col})"
                        ],
                        uncertainty_requirements=["Cross-validation fold R2 variance and holdout test error"],
                        limitations=["Regression coefficients represent partial correlations, not causal elasticities."],
                        warnings=["Multicollinearity among features may destabilize coefficient magnitude."],
                        selection_rationale=f"Evaluates multivariable continuous variance explanation for '{target_col}'.",
                        estimated_cost=2,
                        can_execute=True,
                        is_parallelizable=False,
                    )
                    steps.append(s_model)
                    selected_method_ids.append("SUPERVISED_REGRESSION")
                    step_counter += 1
                else:
                    rejected_methods.append(
                        RejectedMethod(
                            method_id="SUPERVISED_REGRESSION",
                            method_name="Supervised Holdout Regression Pipeline",
                            category=MethodCategory.PREDICTIVE_REGRESSION,
                            rejection_reason=f"Sample size ({total_rows} rows) is below the minimum threshold (25 rows) required for holdout regression partitioning.",
                            missing_requirements=["Dataset sample size >= 25"],
                            alternative_suggested="Use bivariate Pearson correlation and ANOVA group comparisons."
                        )
                    )

        # ---------------------------------------------------------------------
        # Record Explicit Rejections for Complex / Unimplemented Methods
        # ---------------------------------------------------------------------
        if question_res.causal_assessment.has_causal_language:
            rejected_methods.append(
                RejectedMethod(
                    method_id="CAUSAL_DAG_DO_CALCULUS",
                    method_name="Causal DAG Pearlian Do-Calculus & Counterfactual Estimation",
                    category=MethodCategory.CAUSAL,
                    rejection_reason="The dataset consists of observational historical records without experimental randomization or instrumental variables. Unobserved confounders cannot be mathematically ruled out.",
                    missing_requirements=["Randomized Controlled Trial (RCT) design or verifiable instrumental variables"],
                    alternative_suggested="Use multi-variable holdout predictive modeling and subgroup correlation as observational evidence."
                )
            )

        if question_res.primary_intent == IntentType.SEGMENTATION or IntentType.SEGMENTATION in question_res.secondary_intents:
            rejected_methods.append(
                RejectedMethod(
                    method_id="KMEANS_UNSUPERVISED_CLUSTERING",
                    method_name="K-Means Unsupervised Clustering",
                    category=MethodCategory.SEGMENTATION,
                    rejection_reason="Unsupervised KMeans clustering execution pipeline is incomplete in the execution engine.",
                    missing_requirements=["Fully connected unsupervised clustering pipeline in backend"],
                    alternative_suggested="Subgroup segmentation across verified categorical cohorts (Chi-Square & ANOVA)."
                )
            )

        if wants_temporal and not time_col:
            rejected_methods.append(
                RejectedMethod(
                    method_id="ARIMA_PROPHET_FORECASTING",
                    method_name="Autoregressive Integrated Moving Average / Prophet Forecasting",
                    category=MethodCategory.TEMPORAL_TREND,
                    rejection_reason="Formal time-series forecasting models (ARIMA/Prophet) are not implemented in AURA execution engine.",
                    missing_requirements=["Connected time-series forecasting library and timestamp column"],
                    alternative_suggested="Descriptive trend visualization over historical intervals."
                )
            )

        # ---------------------------------------------------------------------
        # Stage 7: Build DAG & Perform Plan Quality Audit
        # ---------------------------------------------------------------------
        is_dag_valid, dag_edges, topo_order, parallel_groups, crit_path, dag_errors = cls.validate_dag(steps)

        dep_graph = DependencyGraph(
            nodes=[s.step_id for s in steps],
            edges=dag_edges,
            is_acyclic=is_dag_valid,
            topological_order=topo_order,
            parallelizable_groups=parallel_groups,
            critical_path=crit_path,
        )

        validation_issues, plan_status, exec_readiness = cls.audit_plan_quality(
            steps=steps,
            profile=profile,
            question_res=question_res,
            constraints=constraints,
        )

        # Assemble global evidence, assumptions, limitations, and warnings
        expected_ev = []
        global_assumptions = []
        global_limitations = []
        global_warnings = []
        blocking_issues = []

        for s in steps:
            expected_ev.extend(s.expected_evidence)
            global_assumptions.extend(s.assumptions)
            global_limitations.extend(s.limitations)
            global_warnings.extend(s.warnings)
            if s.status == StepStatus.BLOCKED and s.blocked_reason:
                blocking_issues.append(f"{s.title}: {s.blocked_reason}")

        # Deduplicate while preserving order
        expected_ev = list(dict.fromkeys(expected_ev))
        global_assumptions = list(dict.fromkeys(global_assumptions))
        global_limitations = list(dict.fromkeys(global_limitations))
        global_warnings = list(dict.fromkeys(global_warnings))

        if question_res.causal_assessment.has_causal_language:
            global_limitations.append(
                "All statistical associations and feature importances reflect empirical observational patterns; they do not establish causal directionality or guarantee counterfactual outcomes."
            )

        # Complexity assessment
        step_count = len(steps)
        if step_count <= 2:
            complexity = "LOW"
        elif step_count <= 4:
            complexity = "MODERATE"
        else:
            complexity = "HIGH"

        # Deterministic Plan Fingerprint
        fp_components = [
            profile.dataset_id,
            ver_id,
            question_res.normalized_question,
            ",".join(selected_method_ids),
            str(constraints.max_budget),
            plan_status.value,
        ]
        fingerprint = hashlib.sha256(":".join(fp_components).encode()).hexdigest()

        summary_parts = [
            f"Synthesized a scientifically defensible {len(steps)}-step analytical investigation plan for objective: '{question_res.objective_summary}'.",
            f"Plan status: {plan_status.value} ({exec_readiness.value}).",
            f"Selected methods: {', '.join(selected_method_ids)}.",
        ]
        if rejected_methods:
            summary_parts.append(f"Rejected {len(rejected_methods)} unsupported/unsuitable methods.")
        if quarantined_cols:
            summary_parts.append(f"Strictly quarantined {len(quarantined_cols)} entity identifiers to prevent data leakage.")

        plan = AnalyticalPlan(
            plan_id=f"plan_{fingerprint[:12]}",
            dataset_id=profile.dataset_id,
            dataset_version_id=ver_id,
            question=question_res.original_question,
            normalized_question=question_res.normalized_question,
            overall_objective=question_res.objective_summary,
            primary_intent=question_res.primary_intent.value,
            secondary_intents=[i.value for i in question_res.secondary_intents],
            plan_status=plan_status,
            execution_readiness=exec_readiness,
            summary=" ".join(summary_parts),
            selected_methods=selected_method_ids,
            rejected_methods=rejected_methods,
            steps=steps,
            dependency_graph=dep_graph,
            expected_evidence=expected_ev,
            assumptions=global_assumptions,
            limitations=global_limitations,
            warnings=global_warnings,
            blocking_issues=blocking_issues,
            clarification_requirements=(
                [question_res.ambiguity.suggested_clarification_question or question_res.ambiguity.details]
                if question_res.ambiguity.is_ambiguous and (question_res.ambiguity.suggested_clarification_question or question_res.ambiguity.details)
                else []
            ),
            validation_issues=validation_issues,
            budget=constraints.max_budget,
            estimated_complexity=complexity,
            deterministic_plan_fingerprint=fingerprint,
            created_at=datetime.now(timezone.utc).isoformat(),
        )

        with cls._cache_lock:
            if len(cls._cache) >= cls._MAX_CACHE_SIZE:
                cls._cache.pop(next(iter(cls._cache)))
            cls._cache[cache_key] = plan

        return plan
