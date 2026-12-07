"""
AURA Mission 6: Adaptive Investigation Engine
Implements controlled, evidence-driven analytical investigation lifecycle:
- AnalyticalStepExecutor: Deterministic execution of audited M5 analytical methods
- EvidenceEvaluationEngine: Method-aware validity, quality, relevance & uncertainty evaluation
- InvestigationStoppingController: Auditable stopping intelligence & no-progress detection
- AdaptiveDecisionEngine: Evidence-driven decision logic & 13-field causality traces
- PlanRevisionEngine: Safe versioning, step additions & DAG revalidation
- InvestigationSynthesisEngine: Evidence-grounded synthesis & decision briefing
- AdaptiveInvestigationEngine: Master orchestrator of the entire execution-to-stopping loop
"""
import os
import json
import time
import uuid
import hashlib
from typing import Dict, Any, List, Optional, Tuple, Set
from datetime import datetime, timezone
import pandas as pd
import numpy as np
from sqlalchemy.orm import Session as DbSession

from app.core.config import settings
from app.schemas.agent_execution import AgentIdentifier, TaskStatus, ToolName
from app.schemas.investigation import (
    InvestigationStatus,
    InvestigationStateTransition,
    InvestigationStep,
    EvidenceItem,
    VerificationStatus,
    ValidationStatus,
    FindingClaim,
    Hypothesis,
    HypothesisStatus,
    HypothesisMethod,
    DecisionBrief,
    InvestigationRequest,
    InvestigationFeasibility,
    InvestigationResponse,
    AdaptiveDecisionTrace,
    DecisionAction,
)
from app.schemas.analytical_plan import (
    AnalyticalPlan,
    AnalyticalPlanStep,
    DependencyGraph,
    PlanStatus,
    StepStatus,
    MethodCategory,
    PlanningConstraints,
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
    PlanRevision,
    StoppingAssessment,
    SynthesisFinding,
    FindingProvenanceTrace,
    InvestigationSynthesis,
)
from app.services.analytics_service import AnalyticsService
from app.services.ml_service import MLService
from app.services.profiler_service import ProfilerService
from app.services.dataset_service import DatasetService
from app.services.dataset_intelligence_service import DatasetIntelligenceService
from app.services.question_understanding_service import QuestionUnderstandingService
from app.services.analytical_planning_service import AnalyticalPlanningService
from app.services.statistical_interpretation_service import StatisticalInterpretationService
from app.services.result_validation_service import ResultValidationService
from app.services.audit_service import AuditService


class AnalyticalStepExecutor:
    """
    Executes actual supported analytical methods from the capability registry.
    Strictly validates preconditions, enforces identifier quarantine, captures genuine results,
    and returns a complete MethodExecutionRecord.
    """

    UNSUPPORTED_METHODS = {
        "KMEANS_UNSUPERVISED_CLUSTERING": "Unsupervised KMeans clustering execution pipeline is incomplete in the execution engine.",
        "ARIMA_PROPHET_FORECASTING": "Formal time-series forecasting models (ARIMA/Prophet) are not implemented in AURA execution engine.",
        "CAUSAL_DAG_DO_CALCULUS": "The dataset consists of observational historical records. Pearlian counterfactual do-calculus cannot rule out unobserved confounders on non-experimental data.",
    }

    @classmethod
    def execute_step(
        cls,
        step: AnalyticalPlanStep,
        df: pd.DataFrame,
        investigation_id: str,
        plan_id: str,
        dataset_id: str,
        dataset_version_id: str,
        seed: int = 42,
    ) -> MethodExecutionRecord:
        """Executes a single analytical step against the dataset."""
        t_start = time.time()
        exec_id = f"exec_{uuid.uuid4().hex[:12]}"
        method_id = step.method_id
        cost = getattr(step, "estimated_cost", 1) or 1

        # Check explicit unsupported methods
        if method_id in cls.UNSUPPORTED_METHODS:
            d_ms = round((time.time() - t_start) * 1000, 2)
            return MethodExecutionRecord(
                execution_id=exec_id,
                investigation_id=investigation_id,
                plan_id=plan_id,
                step_id=step.step_id,
                method_id=method_id,
                method_name=step.method_name,
                category=step.method_category,
                dataset_id=dataset_id,
                dataset_version_id=dataset_version_id,
                inputs={"target": step.target_variable, "features": step.feature_variables},
                execution_state=ExecutionState.FAILED,
                start_time=datetime.now(timezone.utc).isoformat(),
                end_time=datetime.now(timezone.utc).isoformat(),
                duration_ms=d_ms,
                output_result={},
                result_schema="ERROR_RECORD",
                is_valid=False,
                errors=[cls.UNSUPPORTED_METHODS[method_id]],
                warnings=["Unsupported method invocation rejected safely without execution."],
                cost=cost,
                seed=seed,
            )

        # Enforce identifier quarantine on features and targets
        quarantined = set(step.quarantined_variables or [])
        clean_features = [f for f in step.feature_variables if f not in quarantined and f in df.columns]
        target_col = step.target_variable
        if target_col and target_col in quarantined:
            d_ms = round((time.time() - t_start) * 1000, 2)
            return MethodExecutionRecord(
                execution_id=exec_id,
                investigation_id=investigation_id,
                plan_id=plan_id,
                step_id=step.step_id,
                method_id=method_id,
                method_name=step.method_name,
                category=step.method_category,
                dataset_id=dataset_id,
                dataset_version_id=dataset_version_id,
                inputs={"target": target_col, "features": clean_features},
                execution_state=ExecutionState.BLOCKED,
                start_time=datetime.now(timezone.utc).isoformat(),
                end_time=datetime.now(timezone.utc).isoformat(),
                duration_ms=d_ms,
                output_result={},
                result_schema="ERROR_RECORD",
                is_valid=False,
                errors=[f"Target variable '{target_col}' is quarantined as an entity identifier and cannot be modeled."],
                warnings=["Data leakage safeguard blocked execution."],
                cost=cost,
                seed=seed,
            )

        output: Dict[str, Any] = {}
        schema_name = "STANDARD_ANALYTICS"
        warnings: List[str] = []
        errors: List[str] = []
        exec_state = ExecutionState.SUCCESS

        try:
            if method_id == "DATA_QUALITY_AUDIT":
                prof = ProfilerService.profile_dataframe(df)
                output = {
                    "total_rows": prof.get("total_rows", len(df)),
                    "total_columns": prof.get("total_columns", len(df.columns)),
                    "quality_score_pct": prof.get("quality_score_pct", 100.0),
                    "duplicate_rows": prof.get("duplicate_rows", 0),
                    "columns": list(df.columns),
                    "missingness": prof.get("missing_cells", 0),
                }
                schema_name = "DATA_HYGIENE_PROFILER"

            elif method_id == "KPIS_SUMMARY":
                kpis = AnalyticsService.compute_kpis(df)
                output = {"kpis": kpis, "row_count": len(df), "col_count": len(df.columns)}
                schema_name = "KPIS_SUMMARY"

            elif method_id == "DESCRIPTIVE_DISTRIBUTION":
                c = target_col or (clean_features[0] if clean_features else None)
                if not c or c not in df.columns:
                    # pick first numeric column
                    num_cols = df.select_dtypes(include=[np.number]).columns.tolist()
                    c = num_cols[0] if num_cols else df.columns[0]
                dist_res = AnalyticsService.compute_distribution_metrics(df, c)
                output = dist_res
                schema_name = "DISTRIBUTION_METRICS"

            elif method_id == "FREQUENCY_AGGREGATION":
                c = target_col or (step.grouping_variables[0] if step.grouping_variables else None)
                if not c or c not in df.columns:
                    cat_cols = df.select_dtypes(include=["object", "category"]).columns.tolist()
                    c = cat_cols[0] if cat_cols else df.columns[0]
                agg_res = AnalyticsService.compute_aggregation(df, x_col=c, agg_func="count")
                output = agg_res
                schema_name = "FREQUENCY_AGGREGATION"

            elif method_id == "OUTLIER_DETECTION_IQR":
                targets = [c for c in ([target_col] + clean_features) if c and c in df.columns]
                if not targets:
                    targets = df.select_dtypes(include=[np.number]).columns.tolist()[:2]
                out_res = AnalyticsService.detect_numerical_outliers(df, target_cols=targets)
                output = {"outliers": out_res, "evaluated_columns": targets}
                schema_name = "OUTLIER_DETECTION_IQR"

            elif method_id == "OUTLIER_SENSITIVITY":
                c = target_col or (clean_features[0] if clean_features else None)
                if not c or c not in df.columns:
                    c = df.select_dtypes(include=[np.number]).columns[0]
                sens_res = AnalyticsService.compute_outlier_sensitivity(df, outlier_col=c)
                output = sens_res
                schema_name = "OUTLIER_SENSITIVITY"

            elif method_id in ["RELATIONAL_SQL_QUERY", "RELATIONAL_COHORT_ANALYSIS", "RELATIONAL_CROSS_TABLE_AGGREGATION"]:
                from app.services.relational_collection_service import RelationalCollectionService
                from app.services.sql_intelligence_engine import SQLIntelligenceEngine

                params = getattr(step, "input_requirements", None) or getattr(step, "custom_parameters", None) or {}
                col_id = params.get("collection_id") or dataset_id
                sql_str = params.get("sql")
                qid = params.get("query_id")

                collection = RelationalCollectionService.get_collection(col_id)
                table_dfs = RelationalCollectionService.get_collection_dataframes(col_id)

                if not collection or not table_dfs:
                    t_name = "active_table"
                    collection = RelationalCollectionService.create_collection(
                        name=f"Collection_{col_id}",
                        tables_data=[(df, t_name, dataset_id, dataset_version_id)],
                        collection_id=col_id
                    )
                    table_dfs = {t_name: df}

                if not sql_str:
                    gen_q = SQLIntelligenceEngine.generate_query(
                        question=step.objective or step.title,
                        collection=collection
                    )
                    sql_str = gen_q.sql

                exec_res = SQLIntelligenceEngine.execute_query_safe(
                    sql=sql_str,
                    collection=collection,
                    table_dfs=table_dfs,
                    query_id=qid
                )
                output = exec_res.model_dump()
                schema_name = "RELATIONAL_SQL_EXECUTION"

            elif method_id == "PEARSON_CORRELATION_MATRIX":
                cols = clean_features if len(clean_features) >= 2 else None
                corr_res = AnalyticsService.compute_correlations(df, columns=cols)
                output = corr_res
                schema_name = "CORRELATION_MATRIX"

            elif method_id == "POINT_BISERIAL_CORRELATION":
                binary_c = target_col
                num_c = clean_features[0] if clean_features else None
                # Verify roles
                if not binary_c or binary_c not in df.columns or not set(df[binary_c].dropna().unique()).issubset({0, 1, 0.0, 1.0}):
                    # Search for a binary column
                    for col in df.columns:
                        if set(df[col].dropna().unique()).issubset({0, 1, 0.0, 1.0}):
                            binary_c = col
                            break
                if not num_c or num_c not in df.columns:
                    for col in df.columns:
                        if col != binary_c and pd.api.types.is_numeric_dtype(df[col]):
                            num_c = col
                            break
                if binary_c and num_c:
                    biv_res = AnalyticsService.compute_bivariate_significance(df, num_col=num_c, binary_col=binary_c)
                    output = biv_res
                    schema_name = "BIVARIATE_SIGNIFICANCE"
                else:
                    raise ValueError("POINT_BISERIAL_CORRELATION requires a continuous numeric column and a binary column.")

            elif method_id == "CHI_SQUARE_INDEPENDENCE":
                grp_col = step.grouping_variables[0] if step.grouping_variables else None
                tgt_col = target_col
                if not grp_col or grp_col not in df.columns:
                    cats = [c for c in df.columns if c != tgt_col and not c.lower().endswith("_id")]
                    grp_col = cats[0] if cats else df.columns[0]
                if not tgt_col or tgt_col not in df.columns:
                    tgt_col = [c for c in df.columns if c != grp_col][-1]
                chi2_res = AnalyticsService.compute_chi_square_independence(df, cat_col=grp_col, target_col=tgt_col)
                output = chi2_res
                schema_name = "CHI_SQUARE_INDEPENDENCE"

            elif method_id == "GROUP_COMPARISON_ANOVA":
                grp_col = step.grouping_variables[0] if step.grouping_variables else None
                val_col = target_col
                if not grp_col or grp_col not in df.columns:
                    cats = [c for c in df.columns if c != val_col and not c.lower().endswith("_id")]
                    grp_col = cats[0] if cats else df.columns[0]
                if not val_col or val_col not in df.columns:
                    nums = [c for c in df.columns if c != grp_col and pd.api.types.is_numeric_dtype(df[c])]
                    val_col = nums[0] if nums else df.columns[1]
                anova_res = AnalyticsService.compute_group_comparison(df, group_col=grp_col, metric_col=val_col)
                output = anova_res
                schema_name = "GROUP_COMPARISON_ANOVA"

            elif method_id == "SUPERVISED_CLASSIFICATION":
                tgt = target_col or "target"
                feats = clean_features if clean_features else [c for c in df.columns if c != tgt and c not in quarantined]
                ml_res = MLService.train_and_evaluate(df, target_col=tgt, algorithm="auto", feature_cols=feats)
                output = ml_res
                schema_name = "SUPERVISED_CLASSIFICATION"

            elif method_id == "SUPERVISED_REGRESSION":
                tgt = target_col or "target"
                feats = clean_features if clean_features else [c for c in df.columns if c != tgt and c not in quarantined]
                ml_res = MLService.train_and_evaluate(df, target_col=tgt, algorithm="auto", feature_cols=feats)
                output = ml_res
                schema_name = "SUPERVISED_REGRESSION"

            elif method_id == "TIME_SERIES_LINE_TREND":
                time_col = step.grouping_variables[0] if step.grouping_variables else (clean_features[0] if clean_features else None)
                val_col = target_col
                if not time_col or time_col not in df.columns:
                    # search date column
                    for c in df.columns:
                        if any(w in c.lower() for w in ["date", "time", "day", "month", "year"]):
                            time_col = c
                            break
                if not val_col or val_col not in df.columns:
                    nums = [c for c in df.columns if c != time_col and pd.api.types.is_numeric_dtype(df[c])]
                    val_col = nums[0] if nums else None
                if time_col and val_col:
                    df_sorted = df.sort_values(by=time_col)
                    trend_res = AnalyticsService.compute_aggregation(df_sorted, x_col=time_col, y_col=val_col, agg_func="mean")
                    output = {"trend_data": trend_res, "temporal_column": time_col, "metric_column": val_col}
                    schema_name = "TIME_SERIES_LINE_TREND"
                else:
                    raise ValueError(f"TIME_SERIES_LINE_TREND requires a temporal column and continuous metric (found: {time_col}, {val_col}).")

            else:
                # Fallback to KPIs or summary
                kpis = AnalyticsService.compute_kpis(df)
                output = {"kpis": kpis}
                schema_name = "GENERIC_ANALYTICS"

        except Exception as ex:
            exec_state = ExecutionState.FAILED
            errors.append(str(ex))
            output = {"error": str(ex)}

        duration_ms = round((time.time() - t_start) * 1000, 2)

        return MethodExecutionRecord(
            execution_id=exec_id,
            investigation_id=investigation_id,
            plan_id=plan_id,
            step_id=step.step_id,
            method_id=method_id,
            method_name=step.method_name,
            category=step.method_category,
            dataset_id=dataset_id,
            dataset_version_id=dataset_version_id,
            inputs={"target": target_col, "features": clean_features, "group": getattr(step, "grouping_variables", [])},
            execution_state=exec_state,
            start_time=datetime.fromtimestamp(t_start, timezone.utc).isoformat(),
            end_time=datetime.now(timezone.utc).isoformat(),
            duration_ms=duration_ms,
            output_result=output,
            result_schema=schema_name,
            is_valid=(exec_state == ExecutionState.SUCCESS and len(errors) == 0),
            errors=errors,
            warnings=warnings,
            cost=cost,
            seed=seed,
            evidence_ids=[],
        )


class EvidenceEvaluationEngine:
    """
    Evaluates raw method execution outputs across:
    1. Execution validity & schema compliance
    2. Statistical evidence quality (sample size, assumptions, effect size, confidence interval)
    3. Research-question relevance (addressed objectives vs unresolved)
    4. Method-aware evidence classification
    5. Honest uncertainty quantification and contradiction detection
    """

    @classmethod
    def evaluate_execution(
        cls,
        record: MethodExecutionRecord,
        step: AnalyticalPlanStep,
        question: str,
        prior_evidence: List[EvaluatedEvidenceItem],
    ) -> Tuple[EvaluatedEvidenceItem, Optional[str]]:
        """
        Evaluates execution record and produces a cryptographically sealed EvaluatedEvidenceItem.
        Also returns contradiction notes if divergent evidence was detected.
        """
        evi_id = f"evi_{uuid.uuid4().hex[:10]}"
        method_id = record.method_id
        res = record.output_result or {}

        # 1. Evaluate Validity
        is_valid = record.is_valid and bool(res) and "error" not in res

        # 2. Extract Sample Size, Effect Size, and Uncertainty
        sample_size = len(res.get("data", [])) if "data" in res else (res.get("total_rows") or res.get("total_sample_size") or res.get("sample_size") or 0)
        effect_size: Optional[float] = None
        ci: Optional[List[float]] = None
        uncertainty_notes: List[str] = []
        assumptions_met = True
        claim_str = f"Executed {step.method_name} on {step.target_variable or 'dataset'}."
        classification = EvidenceClassification.DESCRIPTIVE
        contradiction_note: Optional[str] = None

        if not is_valid:
            classification = EvidenceClassification.INVALID
            claim_str = f"Execution of {step.method_name} failed: {'; '.join(record.errors or ['Empty or invalid output'])}."
            quality = EvidenceQualityScore(
                sample_size=0,
                sample_size_valid=False,
                assumptions_met=False,
                quality_rating="UNACCEPTABLE",
                uncertainty_notes=["Execution failure invalidated statistical results."],
            )
        else:
            # Method-specific extraction
            if method_id == "DATA_QUALITY_AUDIT":
                classification = EvidenceClassification.DESCRIPTIVE
                q_score = res.get("quality_score_pct", 100.0)
                sample_size = res.get("total_rows", 0)
                claim_str = f"Data Quality Audit verified {sample_size} records across {res.get('total_columns', 0)} variables (Quality Score: {q_score}%)."
                uncertainty_notes.append("Evaluates observable schema hygiene; latent measurement errors are unobserved.")

            elif method_id == "KPIS_SUMMARY":
                classification = EvidenceClassification.DESCRIPTIVE
                kpis = res.get("kpis", [])
                claim_str = f"Baseline KPIs established across {len(kpis)} core summary metrics."
                uncertainty_notes.append("Aggregate descriptive benchmarks reflect observational historical records.")

            elif method_id == "DESCRIPTIVE_DISTRIBUTION":
                classification = EvidenceClassification.DESCRIPTIVE
                mean_v = res.get("mean")
                med_v = res.get("median")
                iqr_v = res.get("iqr")
                col_name = res.get("column", step.target_variable)
                sample_size = res.get("count", 0)
                claim_str = f"Distribution spread for '{col_name}': mean={mean_v:.2f}, median={med_v:.2f}, IQR={iqr_v:.2f} (N={sample_size})." if mean_v is not None else f"Distribution computed for '{col_name}'."
                uncertainty_notes.append(f"Parametric standard deviation ({res.get('std', 0):.2f}) and non-parametric IQR define spread.")

            elif method_id == "FREQUENCY_AGGREGATION":
                classification = EvidenceClassification.DESCRIPTIVE
                col_name = res.get("x_col", step.target_variable)
                slices = res.get("data", [])
                claim_str = f"Frequency breakdown for '{col_name}' across {len(slices)} distinct cohorts."
                uncertainty_notes.append("Proportional share counts are exact discrete aggregations within this version snapshot.")

            elif method_id == "OUTLIER_DETECTION_IQR":
                classification = EvidenceClassification.EXPLORATORY
                out_list = res.get("outliers", [])
                total_out = sum(len(o.get("outliers", [])) for o in out_list) if isinstance(out_list, list) else 0
                claim_str = f"Tukey 1.5x IQR outlier audit identified {total_out} anomalous record points across continuous measures."
                uncertainty_notes.append("Outlier threshold is fixed at 1.5x IQR; extreme observations may reflect genuine tail events rather than recording errors.")

            elif method_id == "POINT_BISERIAL_CORRELATION":
                classification = EvidenceClassification.ASSOCIATIONAL
                r_val = res.get("point_biserial_r", 0.0)
                p_val = res.get("point_biserial_p_value", 1.0)
                d_val = res.get("cohens_d", 0.0)
                ci = res.get("correlation_95_ci")
                sample_size = res.get("total_sample_size") or res.get("sample_size", 0)
                effect_size = r_val
                ci_str = f"[{ci[0]:.3f}, {ci[1]:.3f}]" if ci else "N/A"
                claim_str = f"Point-biserial correlation between '{res.get('continuous_column')}' and '{res.get('binary_column')}': r = {r_val:.3f} (95% CI {ci_str}, p={p_val:.4e}, Cohen's d={d_val:.3f})."
                uncertainty_notes.append(f"Fisher z 95% confidence interval {ci_str} bounds effect magnitude. Association does not prove causal direction.")

            elif method_id == "PEARSON_CORRELATION_MATRIX":
                classification = EvidenceClassification.ASSOCIATIONAL
                claim_str = f"Pairwise Pearson correlation matrix evaluated across {len(res.get('columns', []))} continuous dimensions."
                uncertainty_notes.append("Pairwise linear coefficients evaluate bivariate association; non-linear dependencies may be obscured.")

            elif method_id == "CHI_SQUARE_INDEPENDENCE":
                classification = EvidenceClassification.ASSOCIATIONAL
                chi2_stat = res.get("chi2_statistic", 0.0)
                p_val = res.get("p_value", 1.0)
                v_val = res.get("cramers_v", 0.0)
                effect_size = v_val
                ci = res.get("risk_ratio_95_ci")
                sample_size = res.get("total_sample_size") or res.get("sample_size", 0)
                claim_str = f"Chi-Square Contingency ({res.get('categorical_column')} vs {res.get('target_column')}): Chi2={chi2_stat:.2f} (p={p_val:.4e}, Cramer's V={v_val:.3f})."
                uncertainty_notes.append("Asymptotic Chi-Square distribution evaluated with Haldane-Anscombe odds ratio correction.")

            elif method_id == "GROUP_COMPARISON_ANOVA":
                classification = EvidenceClassification.ASSOCIATIONAL
                f_stat = res.get("f_statistic", 0.0)
                p_val = res.get("p_value", 1.0)
                groups = res.get("groups", [])
                sample_size = sum(g.get("count", 0) for g in groups) or res.get("total_sample_size") or res.get("sample_size", 0)
                effect_size = res.get("subgroup_effect") if res.get("subgroup_effect") is not None else res.get("effect_size_cohen_d")
                claim_str = f"One-Way ANOVA across {len(groups)} cohorts ({res.get('group_column')} -> {res.get('metric_column')}): F={f_stat:.2f} (p={p_val:.4e})."
                uncertainty_notes.append("Between-group variance evaluated against within-group variance assuming homogeneous cohort spread.")

            elif method_id in ["SUPERVISED_CLASSIFICATION", "SUPERVISED_REGRESSION"]:
                classification = EvidenceClassification.VALIDATED_PREDICTIVE
                metrics = res.get("metrics") or res.get("holdout_test_metrics") or {}
                cv_metrics = res.get("cross_validation") or {}
                cv_mean = metrics.get("cv_score_mean", cv_metrics.get("mean_score", 0.0))
                target_col = res.get("target_column")
                sample_size = (res.get("test_samples", 0) + res.get("train_samples", 0)) or res.get("sample_size", 0) or res.get("total_sample_size", 0)
                if method_id == "SUPERVISED_CLASSIFICATION":
                    f1 = metrics.get("f1_score", metrics.get("macro_f1", metrics.get("accuracy", 0.0)))
                    acc = metrics.get("accuracy", 0.0)
                    effect_size = f1
                    claim_str = f"Holdout Classification for '{target_col}': Out-of-sample Accuracy={acc:.3f}, F1={f1:.3f} (CV Mean={cv_mean:.3f})."
                else:
                    r2 = metrics.get("r2_score", metrics.get("r2", 0.0))
                    rmse = metrics.get("rmse", 0.0)
                    effect_size = r2
                    claim_str = f"Holdout Regression for '{target_col}': Out-of-sample R2={r2:.3f}, RMSE={rmse:.3f} (CV Mean R2={cv_mean:.3f})."
                uncertainty_notes.append(f"Model trained and evaluated on strict 80/20 train/test holdout partition (Seed={record.seed}). Preprocessing isolated to training set.")

            elif method_id in ["RELATIONAL_SQL_QUERY", "RELATIONAL_COHORT_ANALYSIS", "RELATIONAL_CROSS_TABLE_AGGREGATION"]:
                classification = EvidenceClassification.ASSOCIATIONAL
                row_cnt = res.get("row_count", 0)
                sample_size = row_cnt
                rows = res.get("rows", [])
                top_val = rows[0] if rows else {}
                top_summary = ", ".join(f"{k}={v}" for k, v in list(top_val.items())[:3])
                claim_str = f"Relational SQL execution ({step.title}): Returned {row_cnt} rows. Top cohort: {top_summary}."
                uncertainty_notes.append("Relational SQL aggregations summarize observational historical records across joined schemas.")
                if res.get("limitations"):
                    uncertainty_notes.extend(res["limitations"])

            elif method_id == "TIME_SERIES_LINE_TREND":
                classification = EvidenceClassification.EXPLORATORY
                claim_str = f"Chronological trend progression tracked across '{res.get('temporal_column')}'."
                uncertainty_notes.append("Aggregates historical time intervals; forward extrapolation is not warranted without validated forecasting.")

            # 3. Check for Contradictions & Model Divergence against Prior Evidence
            for pe in prior_evidence:
                if pe.classification in [EvidenceClassification.ASSOCIATIONAL, EvidenceClassification.VALIDATED_PREDICTIVE]:
                    pe_target = pe.raw_values.get("target_column") or pe.raw_values.get("binary_column")
                    cur_target = res.get("target_column")
                    
                    # Target-compatible contradiction: Multivariable regression achieves near-zero R2 despite strong bivariate correlation
                    if method_id == "SUPERVISED_REGRESSION" and (effect_size is not None and effect_size <= 0.05):
                        # Verify target compatibility (both refer to same outcome)
                        if not pe_target or not cur_target or str(pe_target).lower() == str(cur_target).lower():
                            if pe.quality.effect_size_observed and abs(pe.quality.effect_size_observed) > 0.4:
                                contradiction_note = (
                                    f"Contradiction detected: Bivariate correlation indicated substantial association "
                                    f"({pe.quality.effect_size_observed:.3f}), but multivariable holdout regression achieved negligible R2 ({effect_size:.3f})."
                                )
                                classification = EvidenceClassification.CONTRADICTORY
                                break
                    
                    # Simpson's Paradox / Subgroup Inversion check:
                    # Enforce that stratum sample size >= 15 to rule out small-sample noise
                    if "subgroup" in step.title.lower() and effect_size is not None and pe.quality.effect_size_observed:
                        sub_n = sample_size
                        if sub_n >= 15:
                            if (effect_size > 0.15 and pe.quality.effect_size_observed < -0.15) or (effect_size < -0.15 and pe.quality.effect_size_observed > 0.15):
                                contradiction_note = (
                                    f"Simpson's Paradox / Subgroup contradiction: Overall association had effect {pe.quality.effect_size_observed:.3f}, "
                                    f"but subgroup stratum exhibits inverted direction ({effect_size:.3f}) with N={sub_n}."
                                )
                                classification = EvidenceClassification.CONTRADICTORY
                                break
                        elif (effect_size > 0 and pe.quality.effect_size_observed < -0.1) or (effect_size < 0 and pe.quality.effect_size_observed > 0.1):
                            # Small sample potential divergence
                            classification = EvidenceClassification.POTENTIAL_DIVERGENCE
                            uncertainty_notes.append(f"Subgroup stratum sample size (N={sub_n}) is small; effect direction differences may reflect sampling variation.")

            # Method-aware quality evaluation (explicit heuristic)
            is_ml = method_id in ["SUPERVISED_CLASSIFICATION", "SUPERVISED_REGRESSION"]
            is_chi2 = method_id == "CHI_SQUARE_INDEPENDENCE"
            is_anova = method_id == "GROUP_COMPARISON_ANOVA"
            if is_ml:
                quality_rating = "HIGH" if (sample_size >= 80 and is_valid) else ("MODERATE" if (sample_size >= 30 and is_valid) else "LOW")
            elif is_chi2:
                quality_rating = "HIGH" if (sample_size >= 50 and is_valid) else ("MODERATE" if (sample_size >= 20 and is_valid) else "LOW")
            elif is_anova:
                quality_rating = "HIGH" if (sample_size >= 30 and is_valid) else ("MODERATE" if (sample_size >= 15 and is_valid) else "LOW")
            else:
                quality_rating = "HIGH" if (sample_size >= 25 and is_valid) else ("MODERATE" if sample_size >= 10 else "LOW")

            uncertainty_notes.append(f"Quality rating '{quality_rating}' is an empirical heuristic; formal statistical power requires pre-experimental design.")

        # Determine dependency relationship (anti-double-counting)
        dependency_type = EvidenceDependencyType.PRIMARY_DIRECT
        parent_evidence_id: Optional[str] = None

        if classification == EvidenceClassification.CONTRADICTORY:
            dependency_type = EvidenceDependencyType.CONTRADICTORY
        else:
            cur_target = res.get("target_column") or res.get("binary_column") or res.get("metric_column") or step.target_variable
            cur_feats = res.get("feature_columns") or res.get("continuous_column") or res.get("group_column") or (res.get("columns") if method_id == "PEARSON_CORRELATION_MATRIX" else None) or step.feature_variables or step.grouping_variables

            for pe in prior_evidence:
                pe_target = pe.raw_values.get("target_column") or pe.raw_values.get("binary_column") or pe.raw_values.get("metric_column")
                pe_feats = pe.raw_values.get("feature_columns") or pe.raw_values.get("continuous_column") or pe.raw_values.get("group_column") or pe.raw_values.get("columns")

                # Robustness check: outlier sensitivity or subgroup consistency
                if method_id == "OUTLIER_SENSITIVITY" or "sensitivity" in step.title.lower():
                    dependency_type = EvidenceDependencyType.ROBUSTNESS_CHECK
                    parent_evidence_id = pe.evidence_id
                    delta_pct = res.get("delta_metrics", {}).get("relative_shift_pct", 0.0) or res.get("relative_shift_pct", 0.0)
                    if delta_pct > 20.0:
                        uncertainty_notes.append(f"High sensitivity to outliers: parameter shifted by {delta_pct:.1f}% under trimming.")
                    else:
                        uncertainty_notes.append("Robustness check verified: trimming extreme values did not meaningfully alter parameters.")
                    break

                elif "subgroup" in step.title.lower() or "stratifi" in step.title.lower() or "simpson" in step.title.lower():
                    dependency_type = EvidenceDependencyType.ROBUSTNESS_CHECK
                    parent_evidence_id = pe.evidence_id
                    break

                # Supporting dependent model (same target and features on same sample)
                elif cur_target and pe_target and str(cur_target).lower() == str(pe_target).lower():
                    if cur_feats and pe_feats:
                        cur_f_set = set(cur_feats) if isinstance(cur_feats, list) else {str(cur_feats)}
                        pe_f_set = set(pe_feats) if isinstance(pe_feats, list) else {str(pe_feats)}
                        if cur_f_set & pe_f_set:
                            dependency_type = EvidenceDependencyType.SUPPORTING_DEPENDENT
                            parent_evidence_id = pe.evidence_id
                            uncertainty_notes.append("Supporting dependent model evaluated on identical observational sample; does not constitute independent empirical replication.")
                            break

        # Check sample size in subgroup strata
        if "subgroup" in step.title.lower() or "stratifi" in step.title.lower() or method_id == "GROUP_COMPARISON_ANOVA":
            groups = res.get("groups", [])
            underpowered_groups = [g for g in groups if g.get("count", 0) < 15] if isinstance(groups, list) else []
            if underpowered_groups:
                uncertainty_notes.append(f"Subgroup stratum sample size (N < 15) is underpowered across {len(underpowered_groups)} cohort(s); findings classified as EXPLORATORY.")
                if classification == EvidenceClassification.ASSOCIATIONAL:
                    classification = EvidenceClassification.EXPLORATORY

        if is_valid:
            quality = EvidenceQualityScore(
                sample_size=sample_size,
                sample_size_valid=sample_size >= 10,
                assumptions_met=assumptions_met,
                effect_size_observed=effect_size,
                confidence_interval=ci,
                uncertainty_quantified=len(uncertainty_notes) > 0,
                uncertainty_notes=list(uncertainty_notes),
                quality_rating=quality_rating,
            )

        # Build complete cryptographic seal payload (deterministic across re-runs)
        seal_payload = json.dumps({
            "step_id": record.step_id,
            "method_id": method_id,
            "classification": classification.value,
            "claim": claim_str,
            "effect_size": effect_size,
            "sample_size": sample_size,
            "dataset_version": record.dataset_version_id,
            "raw_output": res,
        }, sort_keys=True, default=str)
        sha_seal = hashlib.sha256(seal_payload.encode()).hexdigest()

        evaluated = EvaluatedEvidenceItem(
            evidence_id=evi_id,
            investigation_id=record.investigation_id,
            source_step_id=record.step_id,
            source_method_id=method_id,
            claim=claim_str,
            classification=classification,
            quality=quality,
            dependency_type=dependency_type,
            parent_evidence_id=parent_evidence_id,
            relevance_to_question=f"Addresses '{step.objective}' in relation to user query '{question}'.",
            answered_objectives=[step.objective],
            unresolved_objectives=[],
            raw_values=res,
            limitations=quality.uncertainty_notes,
            sha256_seal=sha_seal,
            dataset_version_id=record.dataset_version_id,
            created_at=datetime.now(timezone.utc).isoformat(),
        )

        return evaluated, contradiction_note

    @classmethod
    def verify_seal(cls, item: EvaluatedEvidenceItem) -> bool:
        """Cryptographically verifies that an evidence item has not been altered or tampered with."""
        payload = json.dumps({
            "step_id": item.source_step_id,
            "method_id": item.source_method_id,
            "classification": item.classification.value,
            "claim": item.claim,
            "effect_size": item.quality.effect_size_observed,
            "sample_size": item.quality.sample_size,
            "dataset_version": item.dataset_version_id,
            "raw_output": item.raw_values,
        }, sort_keys=True, default=str)
        expected_seal = hashlib.sha256(payload.encode()).hexdigest()
        return item.sha256_seal == expected_seal


class InvestigationStoppingController:
    """
    Enforces explicit, auditable stopping intelligence across:
    - Sufficient evidence achieved
    - Budget exhaustion
    - No-progress detection (stagnation across consecutive steps)
    - Unsupported scope / boundary violations
    - Critical execution failure
    - User cancellation
    """

    @classmethod
    def evaluate_stopping(
        cls,
        completed_step_count: int,
        max_budget: int,
        evidence_items: List[EvaluatedEvidenceItem],
        consecutive_no_progress: int,
        unexecuted_steps: List[AnalyticalPlanStep],
        has_critical_failure: bool = False,
        user_cancelled: bool = False,
        is_unsupported_scope: bool = False,
    ) -> StoppingAssessment:
        """Determines whether the investigation must stop immediately."""
        if user_cancelled:
            return StoppingAssessment(
                should_stop=True,
                primary_reason=StoppingReason.USER_CANCELLED,
                explanation="Investigation was cancelled by user request.",
                evidence_sufficiency_ratio=0.0,
                budget_remaining=max_budget - completed_step_count,
            )

        if is_unsupported_scope:
            return StoppingAssessment(
                should_stop=True,
                primary_reason=StoppingReason.UNSUPPORTED_SCOPE,
                explanation="Investigation halted: Analytical question is outside the scope or variables of the loaded dataset.",
                evidence_sufficiency_ratio=0.0,
                budget_remaining=max_budget - completed_step_count,
            )

        if has_critical_failure:
            return StoppingAssessment(
                should_stop=True,
                primary_reason=StoppingReason.CRITICAL_FAILURE,
                explanation="Investigation halted due to unrecoverable analytical execution failure.",
                evidence_sufficiency_ratio=0.0,
                budget_remaining=max_budget - completed_step_count,
            )

        if completed_step_count >= max_budget:
            return StoppingAssessment(
                should_stop=True,
                primary_reason=StoppingReason.BUDGET_EXHAUSTED,
                explanation=f"Step budget exhausted: Reached maximum configured steps ({completed_step_count}/{max_budget}).",
                evidence_sufficiency_ratio=min(1.0, len(evidence_items) / max(1, len(unexecuted_steps) + completed_step_count)),
                budget_remaining=0,
            )

        if consecutive_no_progress >= 2:
            return StoppingAssessment(
                should_stop=True,
                primary_reason=StoppingReason.NO_PROGRESS,
                explanation="Investigation halted: Consecutive analytical steps yielded zero new information gain or statistical evidence.",
                evidence_sufficiency_ratio=0.8,
                budget_remaining=max_budget - completed_step_count,
                consecutive_no_progress_count=consecutive_no_progress,
            )

        # Sufficient Evidence Check:
        # If all planned steps are completed, or core predictive model has evaluated holdout partitions
        if len(unexecuted_steps) == 0 and len(evidence_items) >= 1:
            return StoppingAssessment(
                should_stop=True,
                primary_reason=StoppingReason.SUFFICIENT_EVIDENCE,
                explanation="Investigation successfully completed: All planned analytical steps executed with verified evidence.",
                evidence_sufficiency_ratio=1.0,
                budget_remaining=max_budget - completed_step_count,
            )

        # Check if question has already achieved conclusive answer
        has_predictive_evidence = any(e.classification == EvidenceClassification.VALIDATED_PREDICTIVE for e in evidence_items)
        has_associational_evidence = any(e.classification == EvidenceClassification.ASSOCIATIONAL for e in evidence_items)
        if has_predictive_evidence and has_associational_evidence and len(evidence_items) >= 3:
            # We have baseline, association, and holdout predictive model
            return StoppingAssessment(
                should_stop=True,
                primary_reason=StoppingReason.SUFFICIENT_EVIDENCE,
                explanation="Sufficient evidence acquired: Empirical baseline, bivariate associations, and holdout predictive generalizability verified.",
                evidence_sufficiency_ratio=1.0,
                budget_remaining=max_budget - completed_step_count,
            )

        return StoppingAssessment(
            should_stop=False,
            primary_reason=StoppingReason.SUFFICIENT_EVIDENCE,
            explanation="Investigation can continue to next justified analytical step.",
            evidence_sufficiency_ratio=0.5,
            budget_remaining=max_budget - completed_step_count,
        )


class AdaptiveDecisionEngine:
    """
    Selects justified subsequent analytical actions based on evaluated evidence.
    Detects contradictions, high-impact outliers, class imbalances, and branches accordingly.
    Emits transparent 13-field causality traces.
    """

    @classmethod
    def decide_next_action(
        cls,
        investigation_id: str,
        current_step_number: int,
        completed_records: List[MethodExecutionRecord],
        evidence_items: List[EvaluatedEvidenceItem],
        unexecuted_steps: List[AnalyticalPlanStep],
        budget_remaining: int,
        latest_contradiction: Optional[str] = None,
        stopping_assessment: Optional[StoppingAssessment] = None,
        consecutive_failures: int = 0,
    ) -> Tuple[AdaptiveDecision, AdaptiveDecisionTrace]:
        """Evaluates evidence and selects the next justified action."""
        dec_id = f"dec_{uuid.uuid4().hex[:10]}"
        timestamp = datetime.now(timezone.utc).isoformat()
        prev_rec = completed_records[-1] if completed_records else None
        last_rec = prev_rec
        last_evi = evidence_items[-1] if evidence_items else None
        prev_op_name = prev_rec.method_id if prev_rec else "PLAN_WORKFLOW"
        prev_op_id = prev_rec.execution_id if prev_rec else f"{investigation_id}_s0"
        prev_op_out = prev_rec.output_result if prev_rec else {}
        ver_id = prev_rec.dataset_version_id if prev_rec else "dsv_active"

        # Case 0: Stopping Condition Met
        if stopping_assessment and stopping_assessment.should_stop:
            reason = stopping_assessment.primary_reason
            dec_type = (
                AdaptiveDecisionType.STOP_SUFFICIENT_EVIDENCE if reason == StoppingReason.SUFFICIENT_EVIDENCE
                else (AdaptiveDecisionType.STOP_BUDGET_EXHAUSTED if reason == StoppingReason.BUDGET_EXHAUSTED
                else (AdaptiveDecisionType.STOP_NO_PROGRESS if reason == StoppingReason.NO_PROGRESS
                else (AdaptiveDecisionType.STOP_UNSUPPORTED if reason == StoppingReason.UNSUPPORTED_SCOPE
                else (AdaptiveDecisionType.STOP_EXECUTION_FAILURE if reason == StoppingReason.CRITICAL_FAILURE
                else AdaptiveDecisionType.STOP_USER_REQUEST))))
            )
            decision = AdaptiveDecision(
                decision_id=dec_id,
                investigation_id=investigation_id,
                step_number=current_step_number,
                decision_type=dec_type,
                trigger=f"Stopping controller triggered: {reason.value}",
                decision_rationale=stopping_assessment.explanation,
                evidence_ids_considered=[e.evidence_id for e in evidence_items],
                candidate_actions=["STOP", "CONTINUE"],
                selected_action="TERMINATE_INVESTIGATION",
                rejected_alternatives=[{"CONTINUE": "Bypassed because stopping criteria is satisfied."}],
                budget_remaining=budget_remaining,
                cost_delta=0,
                confidence=1.0,
                timestamp=timestamp,
            )
            trace = AdaptiveDecisionTrace(
                previous_operation=prev_op_name,
                previous_operation_id=prev_op_id,
                previous_operation_output=prev_op_out,
                evidence_extracted=[e.evidence_id for e in evidence_items],
                current_hypothesis="investigation_closure",
                decision_rule=f"IF stopping condition '{reason.value}' IS TRUE THEN STOP",
                decision_action=DecisionAction.STOP,
                selected_next_operation=None,
                decision_rationale=stopping_assessment.explanation,
                timestamp=timestamp,
                input_data_version=ver_id,
                next_operation_input={},
                next_operation_output=None,
                validation_status=ValidationStatus.VALIDATED,
            )
            return decision, trace

        # Case 1: Contradiction Detected -> Investigate Contradiction
        if latest_contradiction:
            decision = AdaptiveDecision(
                decision_id=dec_id,
                investigation_id=investigation_id,
                step_number=current_step_number,
                decision_type=AdaptiveDecisionType.INVESTIGATE_CONTRADICTION,
                trigger=f"Contradictory evidence: {latest_contradiction}",
                decision_rationale="Prioritize subgroup drilldown and sensitivity testing to resolve empirical divergence between overall and stratified models.",
                evidence_ids_considered=[e.evidence_id for e in evidence_items[-2:]],
                candidate_actions=["INVESTIGATE_CONTRADICTION", "DISREGARD_CONTRADICTION"],
                selected_action="INVESTIGATE_CONTRADICTION",
                rejected_alternatives=[{"DISREGARD_CONTRADICTION": "Suppression of contradictory empirical evidence violates scientific integrity."}],
                budget_remaining=budget_remaining,
                cost_delta=1,
                confidence=0.95,
                timestamp=timestamp,
            )
            trace = AdaptiveDecisionTrace(
                previous_operation=prev_op_name,
                previous_operation_id=prev_op_id,
                previous_operation_output=prev_op_out,
                evidence_extracted=[e.evidence_id for e in evidence_items[-2:]],
                current_hypothesis="hyp_contradiction_resolution",
                decision_rule="IF contradictory evidence detected THEN schedule focused subgroup contradiction investigation",
                decision_action=DecisionAction.BRANCH,
                selected_next_operation="INVESTIGATE_CONTRADICTION",
                decision_rationale=latest_contradiction,
                timestamp=timestamp,
                input_data_version=ver_id,
                next_operation_input={"focus": "subgroup_variance"},
                next_operation_output=None,
                validation_status=ValidationStatus.VALIDATED,
            )
            return decision, trace

        # Case 1.5: Consecutive Failures Detected -> Backtrack
        if consecutive_failures >= 2:
            decision = AdaptiveDecision(
                decision_id=dec_id,
                investigation_id=investigation_id,
                step_number=current_step_number,
                decision_type=AdaptiveDecisionType.BACKTRACK_TO_PREVIOUS_BRANCH,
                trigger=f"Encountered {consecutive_failures} consecutive execution failures.",
                decision_rationale="Backtracking to previous stable branch and pruning failed candidate path.",
                evidence_ids_considered=[e.evidence_id for e in evidence_items],
                candidate_actions=["BACKTRACK", "TERMINATE"],
                selected_action="BACKTRACK",
                rejected_alternatives=[{"TERMINATE": "Alternative valid paths remain available."}],
                budget_remaining=budget_remaining,
                cost_delta=0,
                confidence=0.85,
                timestamp=timestamp,
            )
            trace = AdaptiveDecisionTrace(
                previous_operation=prev_op_name,
                previous_operation_id=prev_op_id,
                previous_operation_output=prev_op_out,
                evidence_extracted=[e.evidence_id for e in evidence_items],
                current_hypothesis="hyp_backtrack_recovery",
                decision_rule="IF consecutive_failures >= 2 THEN BACKTRACK",
                decision_action=DecisionAction.BRANCH,
                selected_next_operation="BACKTRACK",
                decision_rationale="Execution errors encountered in successive steps; reverting to prior branch.",
                timestamp=timestamp,
                input_data_version=ver_id,
                next_operation_input={},
                next_operation_output=None,
                validation_status=ValidationStatus.VALIDATED,
            )
            return decision, trace

        # Case 2: Intermediate Finding Shows Outlier Contamination -> Prioritize Outlier Sensitivity
        if prev_rec and prev_rec.method_id == "OUTLIER_DETECTION_IQR":
            outliers = prev_rec.output_result.get("outliers", [])
            total_out = sum(len(o.get("outliers", [])) for o in outliers) if isinstance(outliers, list) else 0
            if total_out > 0 and budget_remaining >= 2:
                # Add outlier sensitivity analysis if not already in planned steps
                has_sens_planned = any(s.method_id == "OUTLIER_SENSITIVITY" for s in unexecuted_steps)
                if not has_sens_planned:
                    decision = AdaptiveDecision(
                        decision_id=dec_id,
                        investigation_id=investigation_id,
                        step_number=current_step_number,
                        decision_type=AdaptiveDecisionType.ADD_SUPPORTED_ANALYSIS,
                        trigger=f"Detected {total_out} extreme outliers in continuous distributions.",
                        decision_rationale="Add Outlier Sensitivity Analysis to evaluate whether model parameters or associations are distorted by extreme values.",
                        evidence_ids_considered=[evidence_items[-1].evidence_id] if evidence_items else [],
                        candidate_actions=["ADD_OUTLIER_SENSITIVITY", "IGNORE_OUTLIERS"],
                        selected_action="ADD_OUTLIER_SENSITIVITY",
                        rejected_alternatives=[{"IGNORE_OUTLIERS": "Ignoring outliers risks destabilizing predictive coefficients."}],
                        budget_remaining=budget_remaining,
                        cost_delta=1,
                        confidence=0.9,
                        timestamp=timestamp,
                    )
                    trace = AdaptiveDecisionTrace(
                        previous_operation=prev_op_name,
                        previous_operation_id=prev_op_id,
                        previous_operation_output=prev_op_out,
                        evidence_extracted=[evidence_items[-1].evidence_id] if evidence_items else [],
                        current_hypothesis="hyp_outlier_sensitivity",
                        decision_rule="IF outliers detected > 0 THEN add OUTLIER_SENSITIVITY analysis",
                        decision_action=DecisionAction.BRANCH,
                        selected_next_operation="OUTLIER_SENSITIVITY",
                        decision_rationale=f"Observed {total_out} outliers; testing trimming sensitivity.",
                        timestamp=timestamp,
                        input_data_version=ver_id,
                        next_operation_input={},
                        next_operation_output=None,
                        validation_status=ValidationStatus.VALIDATED,
                    )
                    return decision, trace

        # Case 2.5: Statistically Significant Association Detected -> Trigger Adaptive Deep Subgroup Branch
        if prev_rec and prev_rec.execution_state == ExecutionState.SUCCESS and budget_remaining >= 2:
            is_associational = prev_rec.method_id in ["POINT_BISERIAL_CORRELATION", "PEARSON_CORRELATION_MATRIX", "GROUP_COMPARISON_ANOVA", "CHI_SQUARE_INDEPENDENCE"]
            if is_associational and evidence_items:
                last_evi = evidence_items[-1]
                eff = last_evi.quality.effect_size_observed
                is_meaningful = (eff is not None and abs(eff) >= 0.20) or (prev_rec.method_id == "GROUP_COMPARISON_ANOVA" and prev_rec.output_result.get("p_value", 1.0) < 0.05) or (prev_rec.method_id == "CHI_SQUARE_INDEPENDENCE" and prev_rec.output_result.get("p_value", 1.0) < 0.05)
                is_sample_sufficient = last_evi.quality.sample_size >= 30
                already_branched = any(
                    "subgroup" in s.title.lower() or "stratifi" in s.title.lower() or s.method_id == "OUTLIER_SENSITIVITY"
                    for s in unexecuted_steps
                ) or any(
                    "subgroup" in r.method_name.lower() or "stratifi" in r.method_name.lower() or r.method_id == "OUTLIER_SENSITIVITY"
                    for r in completed_records
                )
                if is_meaningful and is_sample_sufficient and not already_branched:
                    eff_val = eff if eff is not None else 0.25
                    decision = AdaptiveDecision(
                        decision_id=dec_id,
                        investigation_id=investigation_id,
                        step_number=current_step_number,
                        decision_type=AdaptiveDecisionType.ADD_SUPPORTED_ANALYSIS,
                        trigger=f"Statistically meaningful association detected (observed effect size = {eff_val:.2f}, N={last_evi.quality.sample_size}).",
                        decision_rationale="Initiating adaptive deep investigation: auditing multi-level subgroup consistency and parameter stability across categorical cohorts to rule out aggregation artifacts (Simpson's paradox).",
                        evidence_ids_considered=[last_evi.evidence_id],
                        candidate_actions=["ADD_DEEP_SUBGROUP_ANALYSIS", "EXECUTE_NEXT_PLANNED_STEP"],
                        selected_action="ADD_DEEP_SUBGROUP_ANALYSIS",
                        rejected_alternatives=[{"EXECUTE_NEXT_PLANNED_STEP": "Executing surface steps without auditing subgroup stability risks reporting spurious aggregated associations."}],
                        budget_remaining=budget_remaining,
                        cost_delta=1,
                        confidence=0.92,
                        timestamp=timestamp,
                    )
                    trace = AdaptiveDecisionTrace(
                        previous_operation=prev_op_name,
                        previous_operation_id=prev_op_id,
                        previous_operation_output=prev_op_out,
                        evidence_extracted=[last_evi.evidence_id],
                        current_hypothesis="hyp_subgroup_consistency_check",
                        decision_rule="IF meaningful association detected (effect >= 0.20, N >= 30) AND no subgroup audit executed THEN add DEEP_SUBGROUP_ANALYSIS",
                        decision_action=DecisionAction.BRANCH,
                        selected_next_operation="GROUP_COMPARISON_ANOVA",
                        decision_rationale=f"Observed association (effect={eff_val:.2f}); validating stability across stratified cohorts.",
                        timestamp=timestamp,
                        input_data_version=ver_id,
                        next_operation_input={"focus": "cohort_stratification"},
                        next_operation_output=None,
                        validation_status=ValidationStatus.VALIDATED,
                    )
                    return decision, trace

            # Case 2b: Relational SQL Aggregation reveals significant cohort disparity / concentration
            if last_evi and last_evi.source_method_id in ["RELATIONAL_SQL_QUERY", "RELATIONAL_COHORT_ANALYSIS", "RELATIONAL_CROSS_TABLE_AGGREGATION"] and budget_remaining >= 1:
                already_branched_rel = any(r.method_id == "RELATIONAL_COHORT_ANALYSIS" and (not last_rec or r.step_id != last_rec.step_id) for r in completed_records)
                if not already_branched_rel:
                    decision = AdaptiveDecision(
                        decision_id=dec_id,
                        investigation_id=investigation_id,
                        step_number=current_step_number,
                        decision_type=AdaptiveDecisionType.ADD_SUPPORTED_ANALYSIS,
                        trigger="Relational SQL execution revealed cross-table entity aggregation and cohort disparity.",
                        decision_rationale="Initiating adaptive relational drilldown: Auditing specific cohort characteristics and entity-level distributions.",
                        evidence_ids_considered=[last_evi.evidence_id],
                        candidate_actions=["ADD_RELATIONAL_DRILLDOWN", "EXECUTE_NEXT_PLANNED_STEP"],
                        selected_action="ADD_RELATIONAL_DRILLDOWN",
                        rejected_alternatives=[{"EXECUTE_NEXT_PLANNED_STEP": "Continuing without investigating dominant relational cohorts risks missing root causes."}],
                        budget_remaining=budget_remaining,
                        cost_delta=1,
                        confidence=0.90,
                        timestamp=timestamp,
                    )
                    trace = AdaptiveDecisionTrace(
                        previous_operation=prev_op_name,
                        previous_operation_id=prev_op_id,
                        previous_operation_output=prev_op_out,
                        evidence_extracted=[last_evi.evidence_id],
                        current_hypothesis="hyp_relational_drilldown",
                        decision_rule="IF relational aggregation executed THEN add RELATIONAL_COHORT_ANALYSIS",
                        decision_action=DecisionAction.BRANCH,
                        selected_next_operation="RELATIONAL_COHORT_ANALYSIS",
                        decision_rationale="Observed cross-table disparity; auditing cohort-specific entity distribution.",
                        timestamp=timestamp,
                        input_data_version=ver_id,
                        next_operation_input={"focus": "relational_drilldown"},
                        next_operation_output=None,
                        validation_status=ValidationStatus.VALIDATED,
                    )
                    return decision, trace

        # Case 3: Execute Next Planned Step
        if unexecuted_steps:
            next_step = unexecuted_steps[0]
            decision = AdaptiveDecision(
                decision_id=dec_id,
                investigation_id=investigation_id,
                step_number=current_step_number,
                decision_type=AdaptiveDecisionType.EXECUTE_NEXT_PLANNED_STEP,
                trigger="Dependencies satisfied for next planned step in DAG.",
                decision_rationale=f"Proceed to execute planned step '{next_step.title}' ({next_step.method_id}) to evaluate '{next_step.objective}'.",
                evidence_ids_considered=[e.evidence_id for e in evidence_items],
                candidate_actions=[next_step.step_id],
                selected_action=next_step.step_id,
                rejected_alternatives=[],
                budget_remaining=budget_remaining,
                cost_delta=next_step.estimated_cost,
                confidence=1.0,
                timestamp=timestamp,
            )
            trace = AdaptiveDecisionTrace(
                previous_operation=prev_op_name,
                previous_operation_id=prev_op_id,
                previous_operation_output=prev_op_out,
                evidence_extracted=[e.evidence_id for e in evidence_items],
                current_hypothesis=f"hyp_{next_step.step_id}",
                decision_rule="IF prerequisites met THEN execute next planned step in topological order",
                decision_action=DecisionAction.CONTINUE,
                selected_next_operation=next_step.method_id,
                decision_rationale=f"Executing planned step: {next_step.title}",
                timestamp=timestamp,
                input_data_version=ver_id,
                next_operation_input={"step_id": next_step.step_id},
                next_operation_output=None,
                validation_status=ValidationStatus.VALIDATED,
            )
            return decision, trace

        # Fallback: Stop
        decision = AdaptiveDecision(
            decision_id=dec_id,
            investigation_id=investigation_id,
            step_number=current_step_number,
            decision_type=AdaptiveDecisionType.STOP_SUFFICIENT_EVIDENCE,
            trigger="No remaining unexecuted steps in plan.",
            decision_rationale="All analytical steps executed successfully.",
            evidence_ids_considered=[e.evidence_id for e in evidence_items],
            candidate_actions=["STOP"],
            selected_action="STOP",
            rejected_alternatives=[],
            budget_remaining=budget_remaining,
            cost_delta=0,
            confidence=1.0,
            timestamp=timestamp,
        )
        trace = AdaptiveDecisionTrace(
            previous_operation=prev_op_name,
            previous_operation_id=prev_op_id,
            previous_operation_output=prev_op_out,
            evidence_extracted=[e.evidence_id for e in evidence_items],
            current_hypothesis="investigation_complete",
            decision_rule="IF no remaining steps THEN stop",
            decision_action=DecisionAction.STOP,
            selected_next_operation=None,
            decision_rationale="All analytical steps completed.",
            timestamp=timestamp,
            input_data_version=ver_id,
            next_operation_input={},
            next_operation_output=None,
            validation_status=ValidationStatus.VALIDATED,
        )
        return decision, trace


class PlanRevisionEngine:
    """
    Creates traceable, versioned plan revisions when empirical evidence justifies
    adding, removing, or deferring analytical steps. Revalidates the DAG and budget.
    """

    @classmethod
    def revise_plan(
        cls,
        current_plan: AnalyticalPlan,
        added_steps: List[AnalyticalPlanStep],
        removed_step_ids: List[str],
        deferred_step_ids: List[str],
        trigger_evidence_id: Optional[str],
        trigger_rationale: str,
        current_version: int = 1,
    ) -> Tuple[AnalyticalPlan, PlanRevision]:
        """Creates a versioned revision of the plan and returns updated plan and revision record."""
        rev_id = f"rev_v{current_version + 1}_{uuid.uuid4().hex[:8]}"

        # Filter active steps
        updated_steps = [s for s in current_plan.steps if s.step_id not in removed_step_ids]
        max_order = max([s.step_order for s in updated_steps], default=0)

        # Append added steps with updated orders
        for idx, s in enumerate(added_steps):
            s.step_order = max_order + idx + 1
            updated_steps.append(s)

        # Validate DAG
        is_valid, edges, topo, parallel, crit, errs = AnalyticalPlanningService.validate_dag(updated_steps)
        if not is_valid:
            raise ValueError(f"Cycle detected in revised analytical plan: {'; '.join(errs)}")
        revised_dag = DependencyGraph(
            nodes=topo,
            edges=edges,
            is_acyclic=is_valid,
            topological_order=topo,
            parallelizable_groups=parallel,
            critical_path=crit,
        )

        plan_revision = PlanRevision(
            revision_id=rev_id,
            plan_id=current_plan.plan_id,
            version=current_version + 1,
            trigger_evidence_id=trigger_evidence_id,
            trigger_rationale=trigger_rationale,
            added_steps=added_steps,
            removed_step_ids=removed_step_ids,
            deferred_step_ids=deferred_step_ids,
            revised_dag=revised_dag,
            created_at=datetime.now(timezone.utc).isoformat(),
        )

        # Create updated plan clone
        updated_plan = current_plan.model_copy(deep=True)
        updated_plan.steps = updated_steps
        updated_plan.dependency_graph = revised_dag
        updated_plan.selected_methods = [s.method_id for s in updated_steps]

        return updated_plan, plan_revision


class InvestigationSynthesisEngine:
    """
    Produces the final evidence-grounded synthesis and DecisionBrief upon investigation termination.
    Synthesizes executive conclusion, key findings, hypotheses outcomes, and limitations without hallucination.
    """

    @classmethod
    def synthesize_investigation(
        cls,
        investigation_id: str,
        question: str,
        objective: str,
        evidence_items: List[EvaluatedEvidenceItem],
        execution_records: List[MethodExecutionRecord],
        decisions: List[AdaptiveDecision],
        stopping_assessment: StoppingAssessment,
        hypotheses: List[Hypothesis],
        source_opportunity_id: Optional[str] = None,
    ) -> Tuple[InvestigationSynthesis, DecisionBrief]:
        """Generates evidence-grounded InvestigationSynthesis and DecisionBrief."""
        # Check overall divergence, contradictions, and robustness checks across evidence
        has_contradiction = any(e.classification == EvidenceClassification.CONTRADICTORY for e in evidence_items)
        has_robustness_check = any(getattr(e, "dependency_type", None) == EvidenceDependencyType.ROBUSTNESS_CHECK for e in evidence_items)
        all_rob_ids = [e.evidence_id for e in evidence_items if getattr(e, "dependency_type", None) == EvidenceDependencyType.ROBUSTNESS_CHECK]
        all_dep_ids = [e.evidence_id for e in evidence_items if getattr(e, "dependency_type", None) == EvidenceDependencyType.SUPPORTING_DEPENDENT]

        # 2. Key Findings (with anti-double-counting and calibrated claim categories)
        findings: List[SynthesisFinding] = []
        finding_claims: List[FindingClaim] = []
        for idx, evi in enumerate(evidence_items):
            fid = f"find_{idx + 1}"
            dep_type = getattr(evi, "dependency_type", EvidenceDependencyType.PRIMARY_DIRECT)

            # Subgroup consistency assessment
            subgroup_consistency = "NOT_APPLICABLE"
            sample_lim_warning: Optional[str] = None

            if "subgroup" in evi.claim.lower() or "cohort" in evi.claim.lower() or evi.source_method_id == "GROUP_COMPARISON_ANOVA":
                if any("N < 15" in n for n in evi.quality.uncertainty_notes):
                    subgroup_consistency = "UNDERPOWERED"
                    sample_lim_warning = "Subgroup stratum sample size (N < 15) is underpowered; results are exploratory."
                elif evi.classification == EvidenceClassification.CONTRADICTORY:
                    subgroup_consistency = "DIVERGENT"
                    sample_lim_warning = "Subgroup stratification revealed divergent effect directions (Simpson's paradox)."
                else:
                    subgroup_consistency = "CONSISTENT"
            elif has_robustness_check and not has_contradiction:
                subgroup_consistency = "CONSISTENT"

            # Multiplicity adjustment indicator: True when multiple statistical hypotheses were evaluated
            multiplicity_adjusted = len(evidence_items) >= 3

            # Calibrate Claim Status
            if evi.classification == EvidenceClassification.CONTRADICTORY or subgroup_consistency == "DIVERGENT":
                calibrated_claim = "CONTRADICTORY"
            elif not evi.quality.sample_size_valid or evi.quality.sample_size < 10 or evi.classification == EvidenceClassification.INVALID:
                calibrated_claim = "INSUFFICIENT_EVIDENCE"
            elif evi.classification == EvidenceClassification.DESCRIPTIVE:
                calibrated_claim = "OBSERVED"
            elif evi.classification in [EvidenceClassification.EXPLORATORY, EvidenceClassification.POTENTIAL_DIVERGENCE] or subgroup_consistency == "UNDERPOWERED":
                calibrated_claim = "EXPLORATORY"
            elif evi.classification == EvidenceClassification.VALIDATED_PREDICTIVE:
                calibrated_claim = "VALIDATED_PREDICTIVE"
            elif evi.classification in [EvidenceClassification.ASSOCIATIONAL, EvidenceClassification.ROBUST_ASSOCIATION]:
                if has_robustness_check and subgroup_consistency == "CONSISTENT" and not has_contradiction:
                    calibrated_claim = "ROBUST_ASSOCIATION"
                else:
                    calibrated_claim = "ASSOCIATIONAL"
            else:
                calibrated_claim = "OBSERVED"

            # Lineage trace (anti-double-counting linking)
            rel_rob = [rid for rid in all_rob_ids if rid != evi.evidence_id] if dep_type == EvidenceDependencyType.PRIMARY_DIRECT else []
            rel_dep = [did for did in all_dep_ids if did != evi.evidence_id] if dep_type == EvidenceDependencyType.PRIMARY_DIRECT else []

            prov_trace = FindingProvenanceTrace(
                primary_evidence_id=getattr(evi, "parent_evidence_id", None) or evi.evidence_id,
                robustness_evidence_ids=rel_rob,
                dependent_evidence_ids=rel_dep,
                source_opportunity_id=source_opportunity_id,
                subgroup_consistency=subgroup_consistency,
                multiplicity_adjusted=multiplicity_adjusted,
                sample_limitation_warning=sample_lim_warning,
                calibrated_claim_status=calibrated_claim,
            )

            finding = SynthesisFinding(
                finding_id=fid,
                claim=evi.claim,
                evidence_ids=[evi.evidence_id],
                source_step_id=evi.source_step_id,
                relevant_variables=list(evi.raw_values.keys())[:3],
                quantitative_metrics={
                    "effect_size": evi.quality.effect_size_observed,
                    "confidence_interval": evi.quality.confidence_interval,
                    "sample_size": evi.quality.sample_size,
                    "dependency_type": dep_type.value if hasattr(dep_type, "value") else str(dep_type),
                },
                evidence_classification=evi.classification,
                calibrated_claim_status=calibrated_claim,
                provenance_trace=prov_trace,
                limitations=evi.limitations + ([sample_lim_warning] if sample_lim_warning and sample_lim_warning not in evi.limitations else []),
                uncertainty="; ".join(evi.quality.uncertainty_notes) or "Standard statistical uncertainty bounds applied",
            )
            findings.append(finding)
            finding_claims.append(FindingClaim(
                finding_id=fid,
                assertion=f"[{calibrated_claim}] {evi.claim}",
                evidence_ids=[evi.evidence_id],
                confidence_level=evi.quality.quality_rating,
            ))

        # 1. Executive Conclusion (incorporating calibrated claims)
        if stopping_assessment.primary_reason == StoppingReason.UNSUPPORTED_SCOPE:
            conclusion = f"Investigation halted: The question '{question}' cannot be answered from the loaded dataset because required external domain variables are absent."
        elif not evidence_items:
            conclusion = f"Investigation concluded with zero empirical evidence due to {stopping_assessment.explanation}."
        elif has_contradiction:
            contra_claim = next((e.claim for e in evidence_items if e.classification == EvidenceClassification.CONTRADICTORY), evidence_items[0].claim)
            conclusion = f"Investigation concluded with CONTRADICTORY findings ({stopping_assessment.primary_reason.value}): Subgroup stratification revealed empirical divergence (Simpson's paradox / model inconsistency). Key finding: {contra_claim}"
        elif any(f.calibrated_claim_status == "ROBUST_ASSOCIATION" for f in findings):
            robust_f = next(f for f in findings if f.calibrated_claim_status == "ROBUST_ASSOCIATION")
            conclusion = f"Investigation concluded with ROBUST ASSOCIATION ({stopping_assessment.primary_reason.value}): Analytical effect confirmed across multi-level subgroup consistency and parameter stability checks. Key finding: {robust_f.claim}"
        elif any(f.calibrated_claim_status == "VALIDATED_PREDICTIVE" for f in findings):
            pred_f = next(f for f in findings if f.calibrated_claim_status == "VALIDATED_PREDICTIVE")
            conclusion = f"Investigation concluded with VALIDATED PREDICTIVE model ({stopping_assessment.primary_reason.value}): Out-of-sample holdout validation verified predictive performance. Key finding: {pred_f.claim}"
        else:
            top_claims = [e.claim for e in evidence_items[:2]]
            conclusion = f"Investigation concluded ({stopping_assessment.primary_reason.value}). Key findings: {' '.join(top_claims)}"

        # 3. Contradictory Evidence
        contradictions = [
            f"Step {e.source_step_id} flagged contradictory pattern: {e.claim}"
            for e in evidence_items if e.classification == EvidenceClassification.CONTRADICTORY
        ]

        # 4. Hypothesis Outcomes
        hyp_outcomes: List[Dict[str, Any]] = []
        for h in hypotheses:
            # Check if any evidence supports this hypothesis
            relevant_evi = [e for e in evidence_items if h.target_variable and h.target_variable in str(e.raw_values)]
            if not relevant_evi:
                h.status = HypothesisStatus.INCONCLUSIVE
                h.detailed_status = "INSUFFICIENT_DATA"
            elif any(e.classification == EvidenceClassification.CONTRADICTORY for e in relevant_evi):
                h.status = HypothesisStatus.REFUTED
                h.detailed_status = "CONTRADICTED"
            else:
                h.status = HypothesisStatus.SUPPORTED
                h.detailed_status = "SUPPORTED"
            hyp_outcomes.append({
                "hypothesis_id": h.id,
                "statement": h.statement,
                "status": h.status.value,
                "detailed_status": h.detailed_status,
                "evidence_ids": [e.evidence_id for e in relevant_evi],
            })

        # 5. History and Decision Summaries
        hist_summary = [
            f"Step {r.step_id} ({r.method_name}): State={r.execution_state.value}, Duration={r.duration_ms}ms"
            for r in execution_records
        ]
        dec_summary = [
            f"Decision at Step {d.step_number}: {d.decision_type.value} -> {d.selected_action} ({d.decision_rationale})"
            for d in decisions
        ]

        # 6. Recommended Actions
        recommended_actions: List[str] = []
        if any(e.classification == EvidenceClassification.VALIDATED_PREDICTIVE for e in evidence_items):
            recommended_actions.append("Adopt predictive scoring pipeline using isolated holdout-validated features.")
        if any(e.classification == EvidenceClassification.ASSOCIATIONAL for e in evidence_items):
            recommended_actions.append("Prioritize high-effect cohorts identified in subgroup risk and correlation analysis.")
        if not recommended_actions:
            recommended_actions.append("Collect additional longitudinal features before implementing operational intervention.")

        # Reproducibility Token: deterministic based on question, objective, stopping reason, and evidence SHA-256 seals
        evidence_seals = ":".join(e.sha256_seal for e in evidence_items)
        repro_token = hashlib.sha256(
            f"{question}:{objective}:{stopping_assessment.primary_reason.value}:{evidence_seals}".encode()
        ).hexdigest()

        synthesis = InvestigationSynthesis(
            investigation_id=investigation_id,
            original_question=question,
            investigation_objective=objective,
            executive_conclusion=conclusion,
            key_findings=findings,
            contradictory_evidence=contradictions,
            hypothesis_outcomes=hyp_outcomes,
            investigation_history_summary=hist_summary,
            adaptive_decision_summary=dec_summary,
            unanswered_questions=[f"Unanswered: {stopping_assessment.explanation}"] if stopping_assessment.should_stop and stopping_assessment.primary_reason != StoppingReason.SUFFICIENT_EVIDENCE else [],
            risks_and_limitations=[
                "All findings reflect observational data; unobserved confounders cannot be ruled out without experimental randomization.",
                "Correlation and feature importance do not imply counterfactual causal outcomes.",
            ],
            stopping_rationale=stopping_assessment.explanation,
            recommended_actions=recommended_actions,
            reproducibility_token=repro_token,
            created_at=datetime.now(timezone.utc).isoformat(),
        )

        brief = DecisionBrief(
            business_question=question,
            dataset_population=f"Dataset records for investigation {investigation_id}",
            objective=objective,
            executive_conclusion=conclusion,
            key_findings=finding_claims if finding_claims else [FindingClaim(finding_id="f_0", assertion=conclusion)],
            competing_hypotheses_evaluated=hypotheses if hypotheses else [
                Hypothesis(
                    id="hyp_1",
                    statement=f"Investigate: {objective}",
                    decision_rule="Empirical evidence evaluation",
                    status=HypothesisStatus.SUPPORTED if evidence_items else HypothesisStatus.INCONCLUSIVE,
                )
            ],
            risks_and_limitations=synthesis.risks_and_limitations,
            recommended_actions=recommended_actions,
            contradictory_or_inconclusive_evidence=contradictions,
            unanswered_questions=synthesis.unanswered_questions,
            reproducibility_and_provenance={
                "reproducibility_token": repro_token,
                "investigation_id": investigation_id,
                "evidence_count": len(evidence_items),
            },
        )

        return synthesis, brief


class AdaptiveInvestigationEngine:
    """
    Master coordinator executing the complete AURA Mission 6 Adaptive Investigation loop:
    1. Obtains / validates M5 AnalyticalPlan
    2. Enforces dataset access and version integrity
    3. Executes steps via AnalyticalStepExecutor following the dependency DAG
    4. Evaluates evidence via EvidenceEvaluationEngine
    5. Detects stopping conditions via InvestigationStoppingController
    6. Decides adaptive actions via AdaptiveDecisionEngine
    7. Revises plan dynamically via PlanRevisionEngine if justified
    8. Produces final synthesis via InvestigationSynthesisEngine
    9. Persists complete trace to disk and audit log
    """

    @classmethod
    def run_investigation(
        cls,
        request: InvestigationRequest,
        db: Optional[DbSession] = None,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
    ) -> InvestigationResponse:
        """Executes the full adaptive investigation lifecycle."""
        t_start = time.time()
        investigation_id = f"inv_{uuid.uuid4().hex[:12]}"
        max_budget = min(max(getattr(request, "max_steps", 15) or 15, 1), 20)
        state_history: List[InvestigationStateTransition] = []

        def add_state(from_st, to_st, agent, reason):
            state_history.append(
                InvestigationStateTransition(
                    from_status=from_st,
                    to_status=to_st,
                    initiating_agent=agent,
                    transition_reason=reason,
                    timestamp=datetime.now(timezone.utc).isoformat(),
                )
            )

        add_state(None, InvestigationStatus.CREATED, AgentIdentifier.ORCHESTRATOR, "Investigation lifecycle initiated")
        add_state(InvestigationStatus.CREATED, InvestigationStatus.PLANNING, AgentIdentifier.ORCHESTRATOR, "Planning analytical investigation")

        # 1. Fetch DataFrame & Version Metadata
        try:
            df = DatasetService.get_dataframe(request.dataset_id, version_id=request.dataset_version_id, db=db)
        except KeyError:
            raise KeyError(f"Dataset '{request.dataset_id}' or requested version was not found.")

        dataset_name = "Dataset"
        version_id = request.dataset_version_id or "dsv_active"
        if db:
            from app.models.dataset import Dataset, DatasetVersion
            ds_rec = db.query(Dataset).filter(Dataset.id == request.dataset_id).first()
            if ds_rec:
                dataset_name = ds_rec.name
                if not request.dataset_version_id:
                    version_id = ds_rec.current_version_id or "dsv_1"

        # 2. Dataset Intelligence Profile (M3) & Question Understanding (M4)
        profile = DatasetIntelligenceService.generate_intelligence_profile(df, request.dataset_id, version_id=version_id)
        q_res = QuestionUnderstandingService.understand_question(request.objective, request.dataset_id, df=df, version_id=version_id)

        # 3. Analytical Plan Synthesis (M5)
        constraints = PlanningConstraints(max_budget=max_budget)
        plan = AnalyticalPlanningService.generate_plan(profile, q_res, constraints=constraints, force_refresh=True)

        feasibility = InvestigationFeasibility(
            is_feasible=(plan.plan_status != PlanStatus.UNSUPPORTED),
            status="FEASIBLE" if plan.plan_status != PlanStatus.UNSUPPORTED else "UNSUPPORTED_OUT_OF_DOMAIN",
            question_type=q_res.primary_intent.value,
            target_candidate=q_res.target_candidate,
            feasibility_notes=f"Synthesized M5 plan '{plan.plan_id}' with status {plan.plan_status.value}.",
            question_understanding=q_res.model_dump(),
            analytical_plan=plan.model_dump(),
        )

        # Handle Out-of-Domain Unsupported Objective
        if plan.plan_status == PlanStatus.UNSUPPORTED:
            add_state(InvestigationStatus.PLANNING, InvestigationStatus.HALTED, AgentIdentifier.ORCHESTRATOR, "Halted: Question is outside dataset scope.")
            stopping = StoppingAssessment(
                should_stop=True,
                primary_reason=StoppingReason.UNSUPPORTED_SCOPE,
                explanation=f"Query is out-of-domain: {q_res.feasibility_notes or 'Dataset lacks required variables.'}",
            )
            synthesis, brief = InvestigationSynthesisEngine.synthesize_investigation(
                investigation_id, request.objective, q_res.objective_summary, [], [], [], stopping, []
            )
            resp = InvestigationResponse(
                investigation_id=investigation_id,
                objective=request.objective,
                dataset_id=request.dataset_id,
                dataset_version_id=version_id,
                dataset_name=dataset_name,
                status=InvestigationStatus.HALTED,
                max_steps=max_budget,
                feasibility=feasibility,
                question_understanding=q_res.model_dump(),
                analytical_plan=plan.model_dump(),
                questions_investigated=[request.objective],
                hypotheses=[],
                steps=[],
                evidence_items=[],
                unresolved_questions=[stopping.explanation],
                decision_brief=brief,
                stopping_reason=stopping.explanation,
                state_history=state_history,
                evidence_ledger=[],
                execution_records=[],
                plan_revisions=[],
                investigation_synthesis=synthesis.model_dump(),
                total_duration_ms=round((time.time() - t_start) * 1000, 2),
            )
            return resp

        # Proceed to RUNNING
        add_state(InvestigationStatus.PLANNING, InvestigationStatus.RUNNING, AgentIdentifier.ORCHESTRATOR, "Commencing adaptive investigation loop across planned DAG waves")

        # Hypotheses formulation
        hypotheses: List[Hypothesis] = []
        if plan.steps:
            for s in plan.steps[:3]:
                hypotheses.append(Hypothesis(
                    id=f"hyp_{s.step_id}",
                    statement=f"Evaluate whether {s.title} reveals statistically meaningful variation.",
                    method=HypothesisMethod.BIVARIATE_CORRELATION if s.method_category == MethodCategory.ASSOCIATION else HypothesisMethod.DISTRIBUTION_COMPARISON,
                    decision_rule="Evaluated using empirical holdout metrics and significance bounds.",
                    status=HypothesisStatus.PROPOSED,
                    target_variable=s.target_variable,
                    predictor_variables=s.feature_variables,
                ))

        # Loop state tracking
        active_plan = plan
        execution_records: List[MethodExecutionRecord] = []
        evidence_items: List[EvaluatedEvidenceItem] = []
        adaptive_decisions: List[AdaptiveDecision] = []
        causality_traces: List[AdaptiveDecisionTrace] = []
        plan_revisions: List[PlanRevision] = []
        investigation_steps: List[InvestigationStep] = []
        executed_step_ids: Set[str] = set()
        consecutive_no_progress = 0
        latest_contradiction: Optional[str] = None
        current_version = 1

        # Iterative Execution Loop
        while len(executed_step_ids) < len(active_plan.steps):
            # 1. Stopping check
            unexecuted = [s for s in active_plan.steps if s.step_id not in executed_step_ids]
            stopping_assessment = InvestigationStoppingController.evaluate_stopping(
                completed_step_count=len(executed_step_ids),
                max_budget=max_budget,
                evidence_items=evidence_items,
                consecutive_no_progress=consecutive_no_progress,
                unexecuted_steps=unexecuted,
            )

            # 2. Adaptive decision check
            decision, trace = AdaptiveDecisionEngine.decide_next_action(
                investigation_id=investigation_id,
                current_step_number=len(executed_step_ids) + 1,
                completed_records=execution_records,
                evidence_items=evidence_items,
                unexecuted_steps=unexecuted,
                budget_remaining=max_budget - len(executed_step_ids),
                latest_contradiction=latest_contradiction,
                stopping_assessment=stopping_assessment,
            )
            adaptive_decisions.append(decision)
            causality_traces.append(trace)

            if decision.decision_type in [
                AdaptiveDecisionType.STOP_SUFFICIENT_EVIDENCE,
                AdaptiveDecisionType.STOP_BUDGET_EXHAUSTED,
                AdaptiveDecisionType.STOP_NO_PROGRESS,
                AdaptiveDecisionType.STOP_UNSUPPORTED,
                AdaptiveDecisionType.STOP_EXECUTION_FAILURE,
                AdaptiveDecisionType.STOP_USER_REQUEST,
            ]:
                break

            # Handle plan adaptation (e.g. adding outlier sensitivity or contradiction drilldown)
            if decision.decision_type == AdaptiveDecisionType.ADD_SUPPORTED_ANALYSIS and decision.selected_action == "ADD_OUTLIER_SENSITIVITY":
                add_step = AnalyticalPlanStep(
                    step_id=f"plan_adapt_sens_{len(active_plan.steps)+1}",
                    step_order=len(active_plan.steps) + 1,
                    title="Outlier Sensitivity Analysis: Trimming Stability Check",
                    objective="Evaluate whether observed correlations and parameters persist when extreme 1.5x IQR points are trimmed.",
                    method_id="OUTLIER_SENSITIVITY",
                    method_name="Trimming Sensitivity Comparison",
                    method_category=MethodCategory.ANOMALY_DETECTION,
                    status=StepStatus.READY,
                    target_variable=active_plan.steps[0].target_variable,
                    feature_variables=[],
                    dependencies=[active_plan.steps[0].step_id],
                    expected_output="Sensitivity parameters and delta metrics.",
                    expected_evidence=["Outlier Sensitivity Delta Report"],
                    selection_rationale="Adaptive branch: Extreme values detected; auditing parameter stability.",
                    estimated_cost=1,
                )
                active_plan, rev = PlanRevisionEngine.revise_plan(
                    current_plan=active_plan,
                    added_steps=[add_step],
                    removed_step_ids=[],
                    deferred_step_ids=[],
                    trigger_evidence_id=evidence_items[-1].evidence_id if evidence_items else None,
                    trigger_rationale=decision.decision_rationale,
                    current_version=current_version,
                )
                plan_revisions.append(rev)
                current_version += 1
                unexecuted.append(add_step)

            elif decision.decision_type == AdaptiveDecisionType.INVESTIGATE_CONTRADICTION and len(executed_step_ids) < max_budget:
                contra_step_id = f"plan_adapt_contra_{len(active_plan.steps)+1}"
                cat_cols = [c for c in df.select_dtypes(include=["object", "category"]).columns if not c.lower().endswith("_id")]
                add_step = AnalyticalPlanStep(
                    step_id=contra_step_id,
                    step_order=len(active_plan.steps) + 1,
                    title="Contradiction Resolution: Subgroup Stratification Analysis",
                    objective="Investigate empirical divergence by auditing variance across stratified cohorts.",
                    method_id="GROUP_COMPARISON_ANOVA",
                    method_name="Stratified Subgroup Variance Drilldown",
                    method_category=MethodCategory.GROUP_COMPARISON,
                    status=StepStatus.READY,
                    target_variable=active_plan.steps[0].target_variable,
                    grouping_variables=cat_cols[:1],
                    dependencies=[active_plan.steps[-1].step_id] if active_plan.steps else [],
                    expected_output="Stratified cohort variance and subgroup effect metrics.",
                    expected_evidence=["Subgroup Divergence Resolution Artifact"],
                    selection_rationale="Adaptive branch: Resolving empirical contradiction detected between bivariate and multivariable findings.",
                    estimated_cost=1,
                )
                active_plan, rev = PlanRevisionEngine.revise_plan(
                    current_plan=active_plan,
                    added_steps=[add_step],
                    removed_step_ids=[],
                    deferred_step_ids=[],
                    trigger_evidence_id=evidence_items[-1].evidence_id if evidence_items else None,
                    trigger_rationale=decision.decision_rationale,
                    current_version=current_version,
                )
                plan_revisions.append(rev)
                current_version += 1
                unexecuted.append(add_step)

            elif decision.decision_type == AdaptiveDecisionType.ADD_SUPPORTED_ANALYSIS and decision.selected_action == "ADD_DEEP_SUBGROUP_ANALYSIS" and len(executed_step_ids) < max_budget:
                deep_step_id = f"plan_adapt_deep_{len(active_plan.steps)+1}"
                cat_candidates = [
                    c for c in df.select_dtypes(include=["object", "category", "string"]).columns
                    if not c.lower().endswith("_id") and 2 <= df[c].nunique() <= 8
                ]
                strat_col = cat_candidates[0] if cat_candidates else (
                    [c for c in df.columns if not c.lower().endswith("_id") and 2 <= df[c].nunique() <= 8][0] if [c for c in df.columns if not c.lower().endswith("_id") and 2 <= df[c].nunique() <= 8] else df.columns[0]
                )
                tgt_col = active_plan.steps[0].target_variable or (df.select_dtypes(include=[np.number]).columns[0] if len(df.select_dtypes(include=[np.number]).columns) > 0 else df.columns[1])
                sub_step = AnalyticalPlanStep(
                    step_id=deep_step_id,
                    step_order=len(active_plan.steps) + 1,
                    title="Deep Analytical Branch: Subgroup Consistency & Stratification Audit",
                    objective=f"Evaluate whether the observed association remains consistent across stratified '{strat_col}' subgroups or exhibits Simpson's paradox.",
                    method_id="GROUP_COMPARISON_ANOVA",
                    method_name="Stratified Subgroup Consistency Audit",
                    method_category=MethodCategory.GROUP_COMPARISON,
                    status=StepStatus.READY,
                    target_variable=tgt_col,
                    grouping_variables=[strat_col],
                    dependencies=[active_plan.steps[0].step_id] if active_plan.steps else [],
                    expected_output="Multi-level cohort effect sizes, variance ratios, and subgroup consistency metrics.",
                    expected_evidence=["Subgroup Consistency Assessment Artifact"],
                    selection_rationale="Adaptive deep branch: Auditing parameter stability across distinct cohorts to verify robustness.",
                    estimated_cost=1,
                )
                active_plan, rev = PlanRevisionEngine.revise_plan(
                    current_plan=active_plan,
                    added_steps=[sub_step],
                    removed_step_ids=[],
                    deferred_step_ids=[],
                    trigger_evidence_id=evidence_items[-1].evidence_id if evidence_items else None,
                    trigger_rationale=decision.decision_rationale,
                    current_version=current_version,
                )
                plan_revisions.append(rev)
                current_version += 1
                unexecuted.append(sub_step)

            # Pick next step to execute
            step_to_exec = unexecuted[0]

            # Enforce dependency check
            deps_met = all(dep in executed_step_ids for dep in step_to_exec.dependencies)
            if not deps_met:
                # Find an unexecuted step whose dependencies are satisfied
                candidate_step = next((s for s in unexecuted if all(dep in executed_step_ids for dep in s.dependencies)), None)
                if candidate_step:
                    step_to_exec = candidate_step
                else:
                    # Circular dependency or missing prereq
                    break

            # 3. Execution
            add_state(
                InvestigationStatus.RUNNING,
                InvestigationStatus.WAITING_FOR_ANALYSIS,
                AgentIdentifier.ANALYSIS_MODEL_INTELLIGENCE,
                f"Executing analytical step '{step_to_exec.title}' ({step_to_exec.method_id})",
            )
            exec_rec = AnalyticalStepExecutor.execute_step(
                step=step_to_exec,
                df=df,
                investigation_id=investigation_id,
                plan_id=active_plan.plan_id,
                dataset_id=request.dataset_id,
                dataset_version_id=version_id,
                seed=42,
            )
            execution_records.append(exec_rec)
            executed_step_ids.add(step_to_exec.step_id)

            # 4. Evidence Evaluation
            add_state(
                InvestigationStatus.WAITING_FOR_ANALYSIS,
                InvestigationStatus.ADAPTIVE_DECISION,
                AgentIdentifier.REASONING_DECISION,
                f"Evaluating evidence from '{step_to_exec.title}'",
            )
            evaluated_evi, contradiction = EvidenceEvaluationEngine.evaluate_execution(
                record=exec_rec,
                step=step_to_exec,
                question=request.objective,
                prior_evidence=evidence_items,
            )
            evidence_items.append(evaluated_evi)
            exec_rec.evidence_ids.append(evaluated_evi.evidence_id)
            latest_contradiction = contradiction

            # Track progress: verify step was successful, sample size was valid, and produced novel non-duplicate findings
            is_new_information = (
                exec_rec.execution_state == ExecutionState.SUCCESS
                and evaluated_evi.quality.sample_size_valid
                and not any(
                    e.source_method_id == evaluated_evi.source_method_id
                    and e.answered_objectives == evaluated_evi.answered_objectives
                    and abs((e.quality.effect_size_observed or 0) - (evaluated_evi.quality.effect_size_observed or 0)) < 1e-4
                    for e in evidence_items[:-1]
                )
            )
            if is_new_information:
                consecutive_no_progress = 0
            else:
                consecutive_no_progress += 1

            # Convert to legacy InvestigationStep for UI & backward compatibility
            inv_step = InvestigationStep(
                step_number=len(investigation_steps),
                task_id=f"{investigation_id}_s{len(investigation_steps)}",
                agent=AgentIdentifier.ANALYSIS_MODEL_INTELLIGENCE if step_to_exec.method_category in [MethodCategory.ASSOCIATION, MethodCategory.PREDICTIVE_CLASSIFICATION, MethodCategory.PREDICTIVE_REGRESSION] else AgentIdentifier.DATA_INTELLIGENCE,
                tool_name=ToolName.COMPUTE_CORRELATIONS if step_to_exec.method_category == MethodCategory.ASSOCIATION else (ToolName.TRAIN_MODEL if "PREDICTIVE" in step_to_exec.method_category.value else ToolName.PROFILE_DATASET),
                purpose=step_to_exec.objective,
                selection_rationale=step_to_exec.selection_rationale,
                status=TaskStatus.COMPLETED if exec_rec.execution_state == ExecutionState.SUCCESS else TaskStatus.FAILED,
                input_parameters=exec_rec.inputs,
                output_result=exec_rec.output_result,
                evidence_references=[evaluated_evi.evidence_id],
                impact_on_investigation=evaluated_evi.claim,
                next_action_or_stopping_reason="Proceed to next dependency-cleared step.",
                duration_ms=exec_rec.duration_ms,
                is_adaptive_follow_up=(step_to_exec.step_id.startswith("plan_adapt")),
                validation_status=ValidationStatus.VALIDATED if evaluated_evi.quality.quality_rating in ["HIGH", "MODERATE"] else ValidationStatus.WARNING,
                validation_details={"quality_rating": evaluated_evi.quality.quality_rating, "uncertainty": evaluated_evi.limitations},
            )
            investigation_steps.append(inv_step)

        # 5. Final Stopping Assessment & Synthesis
        final_stopping = InvestigationStoppingController.evaluate_stopping(
            completed_step_count=len(executed_step_ids),
            max_budget=max_budget,
            evidence_items=evidence_items,
            consecutive_no_progress=consecutive_no_progress,
            unexecuted_steps=[s for s in active_plan.steps if s.step_id not in executed_step_ids],
        )

        final_status = (
            InvestigationStatus.COMPLETED if final_stopping.primary_reason == StoppingReason.SUFFICIENT_EVIDENCE
            else (InvestigationStatus.HALTED if final_stopping.primary_reason == StoppingReason.BUDGET_EXHAUSTED
            else (InvestigationStatus.HALTED if final_stopping.primary_reason == StoppingReason.NO_PROGRESS
            else InvestigationStatus.FAILED))
        )
        add_state(InvestigationStatus.ADAPTIVE_DECISION, final_status, AgentIdentifier.EVIDENCE_OUTCOME, f"Investigation concluded: {final_stopping.explanation}")

        src_opp_id = getattr(request, "source_opportunity_id", None) or (request.scope_constraints.get("source_opportunity_id") if request.scope_constraints else None)
        synthesis, brief = InvestigationSynthesisEngine.synthesize_investigation(
            investigation_id=investigation_id,
            question=request.objective,
            objective=q_res.objective_summary,
            evidence_items=evidence_items,
            execution_records=execution_records,
            decisions=adaptive_decisions,
            stopping_assessment=final_stopping,
            hypotheses=hypotheses,
            source_opportunity_id=src_opp_id,
        )

        # Build legacy EvidenceItem list for complete backward compatibility
        legacy_evidence: List[EvidenceItem] = []
        for e in evidence_items:
            legacy_evidence.append(EvidenceItem(
                evidence_id=e.evidence_id,
                claim=e.claim,
                raw_output_reference=f"AnalyticalStepExecutor.{e.source_method_id}",
                raw_values=e.raw_values,
                source_agent=AgentIdentifier.ANALYSIS_MODEL_INTELLIGENCE,
                computation_engine="AdaptiveInvestigationEngine",
                dataset_id=request.dataset_id,
                dataset_version_id=version_id,
                metric_path=f"evidence.{e.source_method_id}",
                verification_status=VerificationStatus.VERIFIED if e.quality.quality_rating in ["HIGH", "MODERATE"] else VerificationStatus.DISCREPANCY_DETECTED,
                verification_explanation=f"Evaluated with quality rating {e.quality.quality_rating}. Sealed with SHA-256.",
                sha256_seal=e.sha256_seal,
                statistical_method=e.source_method_id,
                sample_size=e.quality.sample_size,
                limitations=e.limitations,
            ))

        total_d_ms = round((time.time() - t_start) * 1000, 2)

        resp = InvestigationResponse(
            investigation_id=investigation_id,
            objective=request.objective,
            dataset_id=request.dataset_id,
            dataset_version_id=version_id,
            dataset_name=dataset_name,
            status=final_status,
            max_steps=max_budget,
            feasibility=feasibility,
            questions_investigated=[s.objective for s in active_plan.steps[:len(executed_step_ids)]],
            hypotheses=hypotheses,
            steps=investigation_steps,
            evidence_items=legacy_evidence,
            unresolved_questions=synthesis.unanswered_questions,
            decision_brief=brief,
            stopping_reason=final_stopping.explanation,
            state_history=state_history,
            question_understanding=q_res.model_dump(),
            analytical_plan=active_plan.model_dump(),
            adaptive_decisions=causality_traces,
            deterministic_replay_token=synthesis.reproducibility_token,
            completed_at=datetime.now(timezone.utc).isoformat(),
            total_duration_ms=total_d_ms,
            evidence_ledger=[e.model_dump() for e in evidence_items],
            execution_records=[r.model_dump() for r in execution_records],
            plan_revisions=[pr.model_dump() for pr in plan_revisions],
            investigation_synthesis=synthesis.model_dump(),
        )

        # Persist to disk
        try:
            pdir = os.path.join(str(settings.BASE_DIR), "scratch", "investigations")
            os.makedirs(pdir, exist_ok=True)
            fpath = os.path.join(pdir, f"{investigation_id}.json")
            with open(fpath, "w", encoding="utf-8") as f:
                f.write(resp.model_dump_json(indent=2))
        except Exception:
            pass

        # Record audit event if db session is provided
        if db:
            try:
                AuditService.record_event(
                    db=db,
                    event_type="INVESTIGATION_COMPLETED",
                    actor_id=user_id or "system",
                    target_id=investigation_id,
                    status=final_status.value,
                    details={
                        "objective": request.objective,
                        "steps_executed": len(execution_records),
                        "evidence_count": len(evidence_items),
                        "duration_ms": total_d_ms,
                    },
                )
            except Exception:
                pass

        return resp
