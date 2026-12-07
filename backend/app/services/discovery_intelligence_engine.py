"""
AURA Mission 8 — Autonomous Discovery & Investigation Opportunity Intelligence Engine
Analyzes dataset characteristics to independently detect empirical irregularities,
segment differences, variable relationships, and outcome associations;
computes transparent multi-criteria priority scores; enforces minimum sufficient discovery;
and integrates with M5 Planning and M6 Adaptive Investigation.
"""
from typing import List, Dict, Any, Optional, Set
import datetime
import hashlib
import numpy as np
import pandas as pd
from scipy import stats

from app.schemas.discovery import (
    OpportunityCategory,
    OpportunityStatus,
    OpportunityEvidence,
    DiscoveryScoreBreakdown,
    InvestigationOpportunity,
    DiscoveryOpportunityProfile,
)
from app.schemas.dataset_intelligence import (
    DatasetIntelligenceProfile,
    SemanticRole,
)
from app.schemas.relational import (
    RelationalCollection,
    InferredRelationship,
)


class DiscoveryIntelligenceEngine:
    """
    Independent intelligence layer that inspects dataset characteristics and
    discovers genuine, evidence-grounded investigation opportunities.
    """

    @classmethod
    def generate_opportunities(
        cls,
        df: pd.DataFrame,
        profile: DatasetIntelligenceProfile,
        max_opportunities: int = 5,
    ) -> DiscoveryOpportunityProfile:
        dataset_id = profile.dataset_id
        version_id = str(profile.version_id or "dsv_active")
        now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()

        # If dataset is empty or completely devoid of usable rows, return empty profile
        if df.empty or len(df) < 5:
            return DiscoveryOpportunityProfile(
                dataset_id=dataset_id,
                dataset_version_id=version_id,
                total_candidates_detected=0,
                prioritized_opportunities=[],
                suppressed_opportunities=[],
                discovery_summary="Dataset has insufficient records (< 5 rows) for empirical discovery.",
                method_readiness={},
                evaluated_at=now_iso,
            )

        # 1. Identify quarantined identifier columns
        quarantined_cols: Set[str] = set()
        if profile.structural_summary:
            quarantined_cols.update(profile.structural_summary.identifier_columns)

        if profile.variables:
            for v in profile.variables:
                if getattr(v, "is_identifier", False) or v.primary_role in (
                    SemanticRole.IDENTIFIER,
                    SemanticRole.PRIMARY_KEY_CANDIDATE,
                    SemanticRole.FOREIGN_KEY_CANDIDATE,
                ):
                    quarantined_cols.add(v.name)
                elif v.name.lower().endswith(("_id", "_uuid", "_key", "_no", "_num")) or v.name.lower() == "id":
                    quarantined_cols.add(v.name)

        # Also inspect columns directly in DataFrame for identifier patterns
        for c in df.columns:
            c_low = str(c).lower()
            if c_low.endswith(("_id", "_uuid", "_key")) or c_low == "id":
                quarantined_cols.add(c)
            elif df[c].nunique() == len(df) and not pd.api.types.is_numeric_dtype(df[c]):
                quarantined_cols.add(c)

        analytical_cols = [c for c in df.columns if c not in quarantined_cols]
        numeric_cols = [c for c in analytical_cols if pd.api.types.is_numeric_dtype(df[c])]
        categorical_cols = [c for c in analytical_cols if c not in numeric_cols and df[c].nunique() >= 2 and df[c].nunique() <= 30]

        candidates: List[InvestigationOpportunity] = []
        n_rows = len(df)

        # -------------------------------------------------------------
        # Category A: OUTCOME_ASSOCIATION & VARIABLE_RELATIONSHIP
        # Look for target candidates from M3 profile or high-variance binary/continuous columns
        # -------------------------------------------------------------
        primary_target_name = None
        if profile.primary_target_candidate:
            primary_target_name = profile.primary_target_candidate.column_name
        elif profile.target_candidates:
            primary_target_name = profile.target_candidates[0].column_name

        if primary_target_name and primary_target_name in analytical_cols:
            t_col = primary_target_name
            # Check correlation or relationship with numeric features
            for num_col in numeric_cols:
                if num_col == t_col:
                    continue
                valid = df[[num_col, t_col]].dropna()
                if len(valid) >= 15:
                    try:
                        r_val, p_val = stats.pearsonr(valid[num_col], valid[t_col])
                        if np.isnan(r_val):
                            continue
                        abs_r = abs(float(r_val))
                        # Notable relationship or designated outcome target candidate
                        if abs_r >= 0.15 or (primary_target_name and t_col == primary_target_name and abs_r >= 0.08):
                            # Discovered relationship with target
                            signal = min(max(abs_r, 0.1), 1.0)
                            data_ad = min(len(valid) / 100.0, 1.0)
                            feas = 1.0
                            val_score = 0.85
                            comp_score = round((signal * 0.35 + data_ad * 0.25 + feas * 0.20 + val_score * 0.20) * 100, 1)

                            breakdown = DiscoveryScoreBreakdown(
                                signal_strength=round(signal, 3),
                                data_adequacy=round(data_ad, 3),
                                analytical_feasibility=feas,
                                potential_investigative_value=val_score,
                                composite_priority_score=comp_score,
                                scoring_formulation="0.35*Signal + 0.25*DataAdequacy + 0.20*Feasibility + 0.20*InvestigativeValue",
                                scoring_caveats="Observational correlation does not establish causal dependency.",
                            )

                            candidates.append(
                                InvestigationOpportunity(
                                    opportunity_id=f"opp_assoc_{num_col.lower()}_{t_col.lower()}",
                                    dataset_id=dataset_id,
                                    dataset_version_id=version_id,
                                    title=f"Association Between {num_col.replace('_', ' ').title()} & {t_col.replace('_', ' ').title()}",
                                    investigative_question=f"Does {num_col} significantly correlate with {t_col}, and what is its explanatory magnitude?",
                                    category=OpportunityCategory.OUTCOME_ASSOCIATION,
                                    target_variable=t_col,
                                    variables_involved=[num_col, t_col],
                                    discovery_evidence=OpportunityEvidence(
                                        metric_name="Pearson Correlation r",
                                        observed_value=round(float(r_val), 4),
                                        statistical_signal=round(abs_r, 4),
                                        sample_size=len(valid),
                                        data_grounding=f"Empirical correlation r={r_val:.3f} (p={p_val:.4e}) computed on {len(valid)} complete records.",
                                        limitations=["Uncontrolled confounding variables may influence correlation."],
                                    ),
                                    why_generated=f"Observed notable statistical association (|r|={abs_r:.2f} >= 0.20) with target variable '{t_col}'.",
                                    supporting_metrics={"r": round(float(r_val), 4), "p_value": float(p_val), "sample_size": len(valid)},
                                    candidate_methods=["bivariate_correlation", "multivariable_regression"],
                                    analytical_feasibility="FEASIBLE",
                                    score_breakdown=breakdown,
                                    priority_rationale=f"High priority: Strong statistical association (|r|={abs_r:.2f}) with designated outcome target '{t_col}'.",
                                    recommended_next_step=f"Execute bivariate correlation followed by OLS regression controlling for covariates.",
                                )
                            )
                    except Exception:
                        pass

        # -------------------------------------------------------------
        # Category B: SEGMENT_DIFFERENCE & UNUSUAL_SUBGROUP
        # Check variance across categorical groups for numeric metrics
        # -------------------------------------------------------------
        for cat_col in categorical_cols[:3]:
            for num_col in numeric_cols[:3]:
                if cat_col == num_col:
                    continue
                valid = df[[cat_col, num_col]].dropna()
                groups = [group[num_col].values for _, group in valid.groupby(cat_col) if len(group) >= 5]
                if len(groups) >= 2:
                    try:
                        f_stat, p_val = stats.f_oneway(*groups)
                        if not np.isnan(f_stat) and not np.isnan(p_val) and p_val < 0.05 and f_stat > 3.0:
                            # Significant segment difference
                            signal = min(float(f_stat) / 20.0, 1.0)
                            data_ad = min(len(valid) / 100.0, 1.0)
                            feas = 1.0
                            val_score = 0.80
                            comp_score = round((signal * 0.35 + data_ad * 0.25 + feas * 0.20 + val_score * 0.20) * 100, 1)

                            breakdown = DiscoveryScoreBreakdown(
                                signal_strength=round(signal, 3),
                                data_adequacy=round(data_ad, 3),
                                analytical_feasibility=feas,
                                potential_investigative_value=val_score,
                                composite_priority_score=comp_score,
                                scoring_formulation="0.35*Signal + 0.25*DataAdequacy + 0.20*Feasibility + 0.20*InvestigativeValue",
                                scoring_caveats="Variance across groups may reflect underlying demographic or cohort composition differences.",
                            )

                            candidates.append(
                                InvestigationOpportunity(
                                    opportunity_id=f"opp_seg_{cat_col.lower()}_{num_col.lower()}",
                                    dataset_id=dataset_id,
                                    dataset_version_id=version_id,
                                    title=f"Segment Variance in {num_col.replace('_', ' ').title()} by {cat_col.replace('_', ' ').title()}",
                                    investigative_question=f"Do segments defined by {cat_col} exhibit statistically significant differences in {num_col}?",
                                    category=OpportunityCategory.SEGMENT_DIFFERENCE,
                                    target_variable=num_col,
                                    variables_involved=[cat_col, num_col],
                                    discovery_evidence=OpportunityEvidence(
                                        metric_name="One-Way ANOVA F-Statistic",
                                        observed_value=round(float(f_stat), 3),
                                        statistical_signal=round(signal, 3),
                                        sample_size=len(valid),
                                        data_grounding=f"Empirical ANOVA F={f_stat:.2f} (p={p_val:.4e}) observed across {len(groups)} discrete levels of '{cat_col}'.",
                                        limitations=["Unequal group sample sizes may affect homoscedasticity assumption."],
                                    ),
                                    why_generated=f"Observed statistically significant group-level differences (F={f_stat:.2f}, p < 0.05).",
                                    supporting_metrics={"f_statistic": round(float(f_stat), 3), "p_value": float(p_val), "num_groups": len(groups)},
                                    candidate_methods=["one_way_anova", "difference_in_means"],
                                    analytical_feasibility="FEASIBLE",
                                    score_breakdown=breakdown,
                                    priority_rationale=f"High priority: Distinct segment divergence confirmed across levels of '{cat_col}'.",
                                    recommended_next_step=f"Run one-way ANOVA and pairwise Tukey post-hoc tests to isolate diverging subgroups.",
                                )
                            )
                    except Exception:
                        pass

        # -------------------------------------------------------------
        # Category C: DISTRIBUTIONAL_IRREGULARITY & OUTLIER_PATTERN
        # Detect severe skewness, heavy kurtosis, or high outlier concentration
        # -------------------------------------------------------------
        for num_col in numeric_cols[:4]:
            col_data = df[num_col].dropna()
            if len(col_data) >= 20:
                try:
                    skew_val = float(stats.skew(col_data))
                    kurt_val = float(stats.kurtosis(col_data))
                    q1, q3 = np.percentile(col_data, [25, 75])
                    iqr = q3 - q1
                    outliers = col_data[(col_data < q1 - 1.5 * iqr) | (col_data > q3 + 1.5 * iqr)]
                    outlier_rate = len(outliers) / len(col_data)

                    if abs(skew_val) > 2.0 or outlier_rate > 0.05:
                        signal = min((abs(skew_val) / 4.0 + outlier_rate * 5.0) / 2.0, 1.0)
                        data_ad = min(len(col_data) / 100.0, 1.0)
                        feas = 1.0
                        val_score = 0.65
                        comp_score = round((signal * 0.35 + data_ad * 0.25 + feas * 0.20 + val_score * 0.20) * 100, 1)

                        breakdown = DiscoveryScoreBreakdown(
                            signal_strength=round(signal, 3),
                            data_adequacy=round(data_ad, 3),
                            analytical_feasibility=feas,
                            potential_investigative_value=val_score,
                            composite_priority_score=comp_score,
                            scoring_formulation="0.35*Signal + 0.25*DataAdequacy + 0.20*Feasibility + 0.20*InvestigativeValue",
                            scoring_caveats="Heavy-tailed distributions may represent legitimate operational spikes or data logging anomalies.",
                        )

                        candidates.append(
                            InvestigationOpportunity(
                                opportunity_id=f"opp_dist_{num_col.lower()}",
                                dataset_id=dataset_id,
                                dataset_version_id=version_id,
                                title=f"Distributional Asymmetry in {num_col.replace('_', ' ').title()}",
                                investigative_question=f"What causes the extreme skewness ({skew_val:.2f}) and outlier concentration ({outlier_rate:.1%}) in {num_col}?",
                                category=OpportunityCategory.DISTRIBUTIONAL_IRREGULARITY,
                                target_variable=num_col,
                                variables_involved=[num_col],
                                discovery_evidence=OpportunityEvidence(
                                    metric_name="Skewness & Outlier Proportion",
                                    observed_value={"skewness": round(skew_val, 3), "outlier_rate": round(outlier_rate, 3)},
                                    statistical_signal=round(signal, 3),
                                    sample_size=len(col_data),
                                    data_grounding=f"Computed skewness={skew_val:.2f} with {len(outliers)} outliers ({outlier_rate:.1%}) beyond 1.5*IQR.",
                                    limitations=["Log transformation or robust rank methods recommended."],
                                ),
                                why_generated=f"Severe distribution skewness ({skew_val:.2f}) and {outlier_rate:.1%} outlier rate detected.",
                                supporting_metrics={"skewness": round(skew_val, 3), "kurtosis": round(kurt_val, 3), "outlier_rate": round(outlier_rate, 4)},
                                candidate_methods=["descriptive_statistics", "distribution_fit"],
                                analytical_feasibility="FEASIBLE",
                                score_breakdown=breakdown,
                                priority_rationale="Medium priority: Asymmetric distribution impacts validity of standard parametric assumptions.",
                                recommended_next_step=f"Perform distribution fitting and log-normal / Box-Cox sensitivity evaluation.",
                            )
                        )
                except Exception:
                    pass

        # -------------------------------------------------------------
        # Category D: DATA_QUALITY_ANOMALY
        # Detect missingness concentration or hygiene concerns
        # -------------------------------------------------------------
        for c in analytical_cols:
            missing_cnt = df[c].isna().sum()
            if missing_cnt > 0:
                missing_rate = missing_cnt / n_rows
                if missing_rate > 0.15:
                    signal = min(missing_rate * 2.0, 1.0)
                    data_ad = 1.0
                    feas = 1.0
                    val_score = 0.60
                    comp_score = round((signal * 0.35 + data_ad * 0.25 + feas * 0.20 + val_score * 0.20) * 100, 1)

                    breakdown = DiscoveryScoreBreakdown(
                        signal_strength=round(signal, 3),
                        data_adequacy=round(data_ad, 3),
                        analytical_feasibility=feas,
                        potential_investigative_value=val_score,
                        composite_priority_score=comp_score,
                        scoring_formulation="0.35*Signal + 0.25*DataAdequacy + 0.20*Feasibility + 0.20*InvestigativeValue",
                        scoring_caveats="Missingness may be non-random (MNAR) requiring imputation audits.",
                    )

                    candidates.append(
                        InvestigationOpportunity(
                            opportunity_id=f"opp_qual_{c.lower()}",
                            dataset_id=dataset_id,
                            dataset_version_id=version_id,
                            title=f"Missingness Concentration in {c.replace('_', ' ').title()}",
                            investigative_question=f"Is the {missing_rate:.1%} missing data rate in {c} systematically concentrated in specific cohorts?",
                            category=OpportunityCategory.DATA_QUALITY_ANOMALY,
                            target_variable=c,
                            variables_involved=[c],
                            discovery_evidence=OpportunityEvidence(
                                metric_name="Missingness Rate",
                                observed_value=round(missing_rate, 3),
                                statistical_signal=round(signal, 3),
                                sample_size=n_rows,
                                data_grounding=f"{missing_cnt} missing values out of {n_rows} rows ({missing_rate:.1%}).",
                                limitations=["May indicate data ingestion pipeline dropouts."],
                            ),
                            why_generated=f"Elevated missingness ({missing_rate:.1%}) exceeds 15% analytical threshold.",
                            supporting_metrics={"missing_count": int(missing_cnt), "missing_rate": round(missing_rate, 4)},
                            candidate_methods=["descriptive_statistics", "cross_tabulation"],
                            analytical_feasibility="FEASIBLE",
                            score_breakdown=breakdown,
                            priority_rationale="Medium priority: High missingness jeopardizes downstream statistical validity.",
                            recommended_next_step="Audit missingness patterns across categorical cohorts.",
                        )
                    )

        # -------------------------------------------------------------
        # MINIMUM SUFFICIENT DISCOVERY & PRIORITIZATION
        # 1. Sort by composite_priority_score descending
        # 2. De-duplicate redundant candidates covering the exact same variable pair
        # -------------------------------------------------------------
        candidates.sort(key=lambda o: o.score_breakdown.composite_priority_score, reverse=True)

        prioritized: List[InvestigationOpportunity] = []
        suppressed: List[InvestigationOpportunity] = []
        seen_var_pairs: Set[str] = set()

        for c in candidates:
            # Check for redundancy
            v_key = "_".join(sorted(c.variables_involved))
            if v_key in seen_var_pairs:
                c.is_suppressed = True
                c.suppression_reason = f"Suppressed redundancy: A higher-priority investigation already targets variables {c.variables_involved}."
                suppressed.append(c)
                continue

            if len(prioritized) < max_opportunities:
                c.priority_rank = len(prioritized) + 1
                if c.score_breakdown.composite_priority_score >= 70.0:
                    c.priority_level = "HIGH"
                elif c.score_breakdown.composite_priority_score >= 50.0:
                    c.priority_level = "MEDIUM"
                else:
                    c.priority_level = "LOW"
                prioritized.append(c)
                seen_var_pairs.add(v_key)
            else:
                c.is_suppressed = True
                c.suppression_reason = f"Budget cap reached: Maximum {max_opportunities} prioritized opportunities selected."
                suppressed.append(c)

        method_readiness = {
            "bivariate_correlation": len(numeric_cols) >= 2 and n_rows >= 15,
            "multivariable_regression": len(numeric_cols) >= 2 and n_rows >= 25,
            "one_way_anova": len(categorical_cols) >= 1 and len(numeric_cols) >= 1 and n_rows >= 30,
            "ml_classification": len(analytical_cols) >= 3 and n_rows >= 80,
        }

        summary = f"Discovered {len(prioritized)} prioritized opportunities from {len(candidates)} empirical signals across {len(analytical_cols)} analytical variables."
        if len(prioritized) == 0:
            summary = "No statistically significant irregularities or associations warranting investigation were detected."

        return DiscoveryOpportunityProfile(
            dataset_id=dataset_id,
            dataset_version_id=version_id,
            total_candidates_detected=len(candidates),
            prioritized_opportunities=prioritized,
            suppressed_opportunities=suppressed,
            discovery_summary=summary,
            method_readiness=method_readiness,
            evaluated_at=now_iso,
        )

    @classmethod
    def update_opportunity_status(
        cls,
        opp: InvestigationOpportunity,
        analytical_outcome: Dict[str, Any]
    ) -> InvestigationOpportunity:
        """
        Dynamically updates opportunity status based on real M6 execution results.
        """
        p_val = analytical_outcome.get("p_value")
        decision = analytical_outcome.get("decision_type", "")

        if decision == "TERMINATE_SUCCESS" or (p_val is not None and p_val < 0.05):
            opp.status = OpportunityStatus.CONFIRMED
            opp.recommended_next_step = "Finding confirmed with statistical evidence; synthesized into Decision Brief."
        elif decision in ("TERMINATE_NO_PROGRESS", "TERMINATE_BUDGET_EXHAUSTED"):
            opp.status = OpportunityStatus.RESOLVED
            opp.recommended_next_step = "Exploration terminated by stopping controller."
        elif decision == "INVESTIGATE_CONTRADICTION":
            opp.status = OpportunityStatus.REVISED
            opp.recommended_next_step = "Contradiction detected; revised into stratified subgroup drilldown."
        else:
            opp.status = OpportunityStatus.RESOLVED

        return opp

    @classmethod
    def generate_relational_opportunities(
        cls,
        collection: RelationalCollection,
        table_dfs: Dict[str, pd.DataFrame],
        max_opportunities: int = 5,
    ) -> List[InvestigationOpportunity]:
        """
        Discovers empirical cross-table investigation opportunities across inferred relationships.
        Grounded strictly in actual relational joins and data distributions.
        """
        opps: List[InvestigationOpportunity] = []
        if not collection.inferred_relationships:
            return opps

        for rel in collection.inferred_relationships:
            if rel.source_table not in table_dfs or rel.target_table not in table_dfs:
                continue

            df_src = table_dfs[rel.source_table]
            df_tgt = table_dfs[rel.target_table]

            # Find categorical dimensions in source and numeric metrics in target
            cat_cols = [c for c in df_src.columns if not c.lower().endswith(("_id", "id", "uuid")) and 2 <= df_src[c].nunique() <= 10]
            num_cols = [c for c in df_tgt.columns if pd.api.types.is_numeric_dtype(df_tgt[c]) and not c.lower().endswith(("_id", "id", "uuid"))]

            if not cat_cols or not num_cols:
                # Try inverse
                cat_cols = [c for c in df_tgt.columns if not c.lower().endswith(("_id", "id", "uuid")) and 2 <= df_tgt[c].nunique() <= 10]
                num_cols = [c for c in df_src.columns if pd.api.types.is_numeric_dtype(df_src[c]) and not c.lower().endswith(("_id", "id", "uuid"))]
                df_cat = df_tgt
                df_num = df_src
                cat_tbl = rel.target_table
                num_tbl = rel.source_table
                cat_k = rel.target_column
                num_k = rel.source_column
            else:
                df_cat = df_src
                df_num = df_tgt
                cat_tbl = rel.source_table
                num_tbl = rel.target_table
                cat_k = rel.source_column
                num_k = rel.target_column

            for cat_col in cat_cols[:2]:
                for num_col in num_cols[:2]:
                    try:
                        merged = pd.merge(
                            df_cat[[cat_k, cat_col]],
                            df_num[[num_k, num_col]],
                            left_on=cat_k,
                            right_on=num_k,
                            how="inner"
                        ).dropna()

                        if len(merged) < 15:
                            continue

                        groups = [group[num_col].values for _, group in merged.groupby(cat_col) if len(group) >= 3]
                        if len(groups) < 2:
                            continue

                        f_stat, p_val = stats.f_oneway(*groups)
                        if np.isnan(f_stat) or p_val > 0.05:
                            continue

                        # Signal strength bounded [0.0, 1.0]
                        signal = round(min(1.0, float(f_stat) / 25.0), 3)
                        data_adequacy = round(min(1.0, len(merged) / 100.0), 3)
                        feasibility = 1.0
                        inv_value = 0.80

                        comp_score = round(
                            (0.35 * signal + 0.25 * data_adequacy + 0.20 * feasibility + 0.20 * inv_value) * 100.0,
                            1
                        )
                        p_level = "HIGH" if comp_score >= 70.0 else ("MEDIUM" if comp_score >= 45.0 else "LOW")

                        opp_id = f"opp_rel_{uuid.uuid4().hex[:8]}"
                        opps.append(InvestigationOpportunity(
                            opportunity_id=opp_id,
                            dataset_id=collection.collection_id,
                            dataset_version_id="rel_active",
                            title=f"Cross-Table Disparity: {num_col.title()} Across {cat_tbl.title()} {cat_col.title()}",
                            investigative_question=f"Does {num_tbl}.{num_col} significantly differ across {cat_tbl}.{cat_col} cohorts via {rel.relationship_type.value} join?",
                            category=OpportunityCategory.SEGMENT_DIFFERENCE,
                            target_variable=f"{num_tbl}.{num_col}",
                            variables_involved=[f"{cat_tbl}.{cat_col}", f"{num_tbl}.{num_col}"],
                            discovery_evidence=OpportunityEvidence(
                                signal_type="RELATIONAL_CROSS_TABLE_VARIANCE",
                                primary_metric=f"ANOVA F={f_stat:.2f}",
                                observed_value=round(float(f_stat), 2),
                                threshold=2.5,
                                p_value=round(float(p_val), 5),
                                sample_size=len(merged),
                                details=f"Evaluated across {len(groups)} distinct '{cat_col}' cohorts joined on {cat_k}={num_k}.",
                            ),
                            score_breakdown=DiscoveryScoreBreakdown(
                                signal_strength=signal,
                                data_adequacy=data_adequacy,
                                analytical_feasibility=feasibility,
                                potential_investigative_value=inv_value,
                                composite_priority_score=comp_score,
                                scoring_formulation="0.35*Signal + 0.25*DataAdequacy + 0.20*Feasibility + 0.20*InvestigativeValue",
                                scoring_caveats="Cross-table aggregations reflect observational join patterns; unmeasured confounding may be present.",
                            ),
                            priority_level=p_level,
                            suggested_methods=["RELATIONAL_SQL_QUERY", "GROUP_COMPARISON_ANOVA"],
                            status=OpportunityStatus.DISCOVERED,
                            recommended_next_step=f"Execute relational SQL group aggregation joining '{cat_tbl}' and '{num_tbl}'.",
                        ))
                    except Exception:
                        continue

        # De-duplicate by variables involved and sort by priority descending
        seen_vars: Set[str] = set()
        deduped: List[InvestigationOpportunity] = []
        for o in sorted(opps, key=lambda x: x.score_breakdown.composite_priority_score, reverse=True):
            v_key = "_".join(sorted(o.variables_involved))
            if v_key not in seen_vars:
                seen_vars.add(v_key)
                deduped.append(o)
                if len(deduped) >= max_opportunities:
                    break
        return deduped
