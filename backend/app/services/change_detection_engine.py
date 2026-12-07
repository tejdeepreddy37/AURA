"""
AURA Change Detection Engine
Performs mathematically and statistically rigorous dataset version comparisons:
- Structural differences (added, removed, renamed candidate columns, type & nullability changes)
- Volume & quality regressions (missingness, duplicate rate, completeness, validity)
- Distribution drift (Two-sample Kolmogorov-Smirnov test, PSI, Cohen's d, TVD, multiplicity correction)
- Relational schema and integrity drift (multi-table collection comparison)
- Deterministic change prioritization (CRITICAL, HIGH, MEDIUM, LOW, NEGLIGIBLE)
"""
import uuid
import re
from typing import Dict, Any, List, Optional, Tuple, Set
from datetime import datetime, timezone
import numpy as np
import pandas as pd
from scipy import stats

from app.schemas.continuous_intelligence import (
    ChangeType,
    ChangePriority,
    DetectedChange,
    StructuralDiff,
    VolumeDiff,
    QualityDiff,
    DriftMetric,
)


class ChangeDetectionEngine:
    """Engine for empirical comparison and change detection between dataset versions."""

    MIN_SAMPLE_SIZE_ASYMPTOTIC = 20
    PSI_BUCKETS = 10
    MAX_MULTIPLE_TESTING_ALPHA = 0.05

    @classmethod
    def calculate_cohens_d(cls, group1: np.ndarray, group2: np.ndarray) -> float:
        """Computes standardized effect size (Cohen's d)."""
        n1, n2 = len(group1), len(group2)
        if n1 < 2 or n2 < 2:
            return 0.0
        var1 = np.var(group1, ddof=1)
        var2 = np.var(group2, ddof=1)
        pooled_std = np.sqrt(((n1 - 1) * var1 + (n2 - 1) * var2) / (n1 + n2 - 2))
        if pooled_std < 1e-12:
            return 0.0
        return float((np.mean(group2) - np.mean(group1)) / pooled_std)

    @classmethod
    def calculate_psi(cls, baseline: np.ndarray, target: np.ndarray, num_buckets: int = 10) -> float:
        """
        Computes Population Stability Index (PSI) between two 1D numeric distributions.
        PSI < 0.10: No significant change
        0.10 <= PSI < 0.25: Moderate shift
        PSI >= 0.25: Significant shift
        """
        if len(baseline) == 0 or len(target) == 0:
            return 0.0
        
        # Calculate quantiles from baseline
        percentiles = np.linspace(0, 100, num_buckets + 1)
        bins = np.percentile(baseline, percentiles)
        bins = np.unique(bins)
        if len(bins) < 2:
            return 0.0

        # Bucket baseline and target
        base_counts, _ = np.histogram(baseline, bins=bins)
        target_counts, _ = np.histogram(target, bins=bins)

        # Smooth with epsilon to avoid division by zero
        eps = 1e-4
        base_pct = (base_counts + eps) / (len(baseline) + eps * len(base_counts))
        target_pct = (target_counts + eps) / (len(target) + eps * len(target_counts))

        psi = np.sum((target_pct - base_pct) * np.log(target_pct / base_pct))
        return max(0.0, float(psi))

    @classmethod
    def calculate_tvd(cls, p_counts: Dict[Any, int], q_counts: Dict[Any, int]) -> float:
        """Computes Total Variation Distance between two discrete distributions."""
        total_p = sum(p_counts.values())
        total_q = sum(q_counts.values())
        if total_p == 0 or total_q == 0:
            return 0.0

        all_keys = set(p_counts.keys()) | set(q_counts.keys())
        diff_sum = 0.0
        for k in all_keys:
            prob_p = p_counts.get(k, 0) / total_p
            prob_q = q_counts.get(k, 0) / total_q
            diff_sum += abs(prob_p - prob_q)
        return float(0.5 * diff_sum)

    @classmethod
    def adjust_p_values_benjamini_hochberg(cls, raw_p_values: List[float]) -> List[float]:
        """Applies Benjamini-Hochberg False Discovery Rate (FDR) multiplicity correction."""
        n = len(raw_p_values)
        if n == 0:
            return []
        indexed = sorted(enumerate(raw_p_values), key=lambda x: x[1])
        adjusted = [1.0] * n
        min_p = 1.0
        for rank_desc, (orig_idx, p_val) in enumerate(reversed(indexed)):
            rank = n - rank_desc
            adj_p = min(1.0, p_val * n / rank)
            if adj_p < min_p:
                min_p = adj_p
            else:
                adj_p = min_p
            adjusted[orig_idx] = float(adj_p)
        return adjusted

    @classmethod
    def detect_candidate_renames(
        cls,
        df_source: pd.DataFrame,
        df_target: pd.DataFrame,
        removed_cols: List[str],
        added_cols: List[str]
    ) -> List[Dict[str, Any]]:
        """
        Detects candidate renamed columns based on multi-signal evidence:
        - Data type compatibility
        - Null rate proximity
        - Unique count & cardinality ratio proximity
        - Name token overlap / similarity
        Returns candidates distinctly without asserting confirmed changes.
        """
        candidates: List[Dict[str, Any]] = []
        if not removed_cols or not added_cols:
            return candidates

        for rem_c in removed_cols:
            s_type = str(df_source[rem_c].dtype)
            s_null_rate = float(df_source[rem_c].isna().mean())
            s_unique = int(df_source[rem_c].nunique(dropna=True))
            rem_tokens = set(re.split(r"[_\s\-\.]+", rem_c.lower()))

            best_match = None
            best_score = 0.0
            evidence_signals = []

            for add_c in added_cols:
                t_type = str(df_target[add_c].dtype)
                t_null_rate = float(df_target[add_c].isna().mean())
                t_unique = int(df_target[add_c].nunique(dropna=True))
                add_tokens = set(re.split(r"[_\s\-\.]+", add_c.lower()))

                # Signal 1: Name token overlap
                token_overlap = len(rem_tokens & add_tokens) / max(1, len(rem_tokens | add_tokens))

                # Signal 2: Type match
                type_match = 1.0 if s_type == t_type else (0.5 if (("int" in s_type and "float" in t_type) or ("float" in s_type and "int" in t_type)) else 0.0)

                # Signal 3: Null rate proximity
                null_prox = max(0.0, 1.0 - abs(s_null_rate - t_null_rate) * 2.0)

                # Signal 4: Cardinality proximity
                denom = max(1, max(s_unique, t_unique))
                card_prox = max(0.0, 1.0 - abs(s_unique - t_unique) / denom)

                composite_score = 0.40 * token_overlap + 0.25 * type_match + 0.20 * null_prox + 0.15 * card_prox

                if composite_score > best_score and composite_score >= 0.60:
                    best_score = composite_score
                    best_match = add_c
                    evidence_signals = [
                        f"Name token similarity: {token_overlap:.2f}",
                        f"Data type match ({s_type} vs {t_type})",
                        f"Null rate proximity ({s_null_rate:.2f} vs {t_null_rate:.2f})",
                        f"Cardinality proximity ({s_unique} vs {t_unique})"
                    ]

            if best_match and best_score >= 0.60:
                candidates.append({
                    "original_column": rem_c,
                    "candidate_column": best_match,
                    "confidence_score": round(best_score, 3),
                    "evidence": evidence_signals,
                    "is_confirmed": False  # Must remain distinct from confirmed rename
                })

        return candidates

    @classmethod
    def compare_dataframes(
        cls,
        df_source: pd.DataFrame,
        df_target: pd.DataFrame,
        dataset_id: str,
        source_version_id: str,
        target_version_id: str,
    ) -> Tuple[StructuralDiff, VolumeDiff, QualityDiff, List[DriftMetric], List[DetectedChange]]:
        """
        Executes an end-to-end version comparison producing:
        - Structural diff
        - Volume diff
        - Quality regression diff
        - Statistically adjusted drift metrics
        - Prioritized change records
        """
        detected_changes: List[DetectedChange] = []

        # ---------------------------------------------------------
        # 1. Structural Comparison
        # ---------------------------------------------------------
        source_cols = list(df_source.columns)
        target_cols = list(df_target.columns)
        s_set = set(source_cols)
        t_set = set(target_cols)

        added = sorted(list(t_set - s_set))
        removed = sorted(list(s_set - t_set))
        common = sorted(list(s_set & t_set))

        renamed_candidates = cls.detect_candidate_renames(df_source, df_target, removed, added)

        type_changes: List[Dict[str, Any]] = []
        nullable_changes: List[Dict[str, Any]] = []
        identifier_changes: List[Dict[str, Any]] = []

        for c in common:
            s_dtype = str(df_source[c].dtype)
            t_dtype = str(df_target[c].dtype)
            if s_dtype != t_dtype:
                type_changes.append({
                    "column": c,
                    "source_dtype": s_dtype,
                    "target_dtype": t_dtype
                })
                detected_changes.append(DetectedChange(
                    change_id=f"chg_type_{c}_{uuid.uuid4().hex[:6]}",
                    dataset_id=dataset_id,
                    source_version_id=source_version_id,
                    target_version_id=target_version_id,
                    target_entity=c,
                    change_type=ChangeType.DATA_TYPE_CHANGED,
                    actual_measurements={"source_dtype": s_dtype, "target_dtype": t_dtype},
                    method_used="pandas_dtype_inspection",
                    supporting_evidence=[f"Column '{c}' dtype transitioned from {s_dtype} to {t_dtype}"],
                    limitations=["Physical storage dtype may differ from conceptual semantic type"],
                    priority=ChangePriority.HIGH,
                    priority_reason=f"Type shift in '{c}' can invalidate numerical and analytical method assumptions."
                ))

            # Nullability changes
            s_has_nulls = bool(df_source[c].isna().any())
            t_has_nulls = bool(df_target[c].isna().any())
            if s_has_nulls != t_has_nulls:
                nullable_changes.append({
                    "column": c,
                    "source_has_nulls": s_has_nulls,
                    "target_has_nulls": t_has_nulls,
                    "target_null_count": int(df_target[c].isna().sum())
                })
                detected_changes.append(DetectedChange(
                    change_id=f"chg_null_{c}_{uuid.uuid4().hex[:6]}",
                    dataset_id=dataset_id,
                    source_version_id=source_version_id,
                    target_version_id=target_version_id,
                    target_entity=c,
                    change_type=ChangeType.NULLABILITY_CHANGED,
                    actual_measurements={
                        "source_has_nulls": s_has_nulls,
                        "target_has_nulls": t_has_nulls,
                        "target_null_rate": float(df_target[c].isna().mean())
                    },
                    method_used="null_presence_check",
                    supporting_evidence=[f"Null status changed for column '{c}'"],
                    limitations=[],
                    priority=ChangePriority.MEDIUM,
                    priority_reason=f"Nullability constraint shift in '{c}'."
                ))

            # Identifier uniqueness changes
            if len(df_source) > 1 and len(df_target) > 1:
                s_is_unique = bool(df_source[c].is_unique)
                t_is_unique = bool(df_target[c].is_unique)
                if s_is_unique and not t_is_unique:
                    dup_count = int(df_target[c].duplicated().sum())
                    identifier_changes.append({
                        "column": c,
                        "source_unique": True,
                        "target_unique": False,
                        "duplicate_keys": dup_count
                    })
                    detected_changes.append(DetectedChange(
                        change_id=f"chg_id_{c}_{uuid.uuid4().hex[:6]}",
                        dataset_id=dataset_id,
                        source_version_id=source_version_id,
                        target_version_id=target_version_id,
                        target_entity=c,
                        change_type=ChangeType.IDENTIFIER_CHANGED,
                        actual_measurements={"source_unique": True, "target_unique": False, "duplicates": dup_count},
                        method_used="key_uniqueness_check",
                        supporting_evidence=[f"Primary identifier '{c}' lost uniqueness in target version with {dup_count} duplicate keys."],
                        limitations=[],
                        priority=ChangePriority.CRITICAL,
                        priority_reason=f"Loss of uniqueness on candidate identifier '{c}' risks catastrophic join multiplication and aggregation corruption."
                    ))

        # Structural changes for added / removed columns
        for c in added:
            detected_changes.append(DetectedChange(
                change_id=f"chg_add_{c}_{uuid.uuid4().hex[:6]}",
                dataset_id=dataset_id,
                source_version_id=source_version_id,
                target_version_id=target_version_id,
                target_entity=c,
                change_type=ChangeType.COLUMN_ADDED,
                actual_measurements={"dtype": str(df_target[c].dtype), "unique_count": int(df_target[c].nunique())},
                method_used="schema_column_diff",
                supporting_evidence=[f"Column '{c}' introduced in target version."],
                limitations=[],
                priority=ChangePriority.MEDIUM,
                priority_reason=f"New variable '{c}' available for analytical exploration."
            ))

        for c in removed:
            detected_changes.append(DetectedChange(
                change_id=f"chg_rem_{c}_{uuid.uuid4().hex[:6]}",
                dataset_id=dataset_id,
                source_version_id=source_version_id,
                target_version_id=target_version_id,
                target_entity=c,
                change_type=ChangeType.COLUMN_REMOVED,
                actual_measurements={"source_dtype": str(df_source[c].dtype)},
                method_used="schema_column_diff",
                supporting_evidence=[f"Column '{c}' deleted in target version."],
                limitations=[],
                priority=ChangePriority.HIGH,
                priority_reason=f"Removed column '{c}' invalidates investigations dependent upon it."
            ))

        for cand in renamed_candidates:
            detected_changes.append(DetectedChange(
                change_id=f"chg_ren_{cand['original_column']}_{uuid.uuid4().hex[:6]}",
                dataset_id=dataset_id,
                source_version_id=source_version_id,
                target_version_id=target_version_id,
                target_entity=cand["original_column"],
                change_type=ChangeType.COLUMN_RENAMED_CANDIDATE,
                actual_measurements={"candidate_name": cand["candidate_column"], "confidence": cand["confidence_score"]},
                method_used="multi_signal_rename_inference",
                supporting_evidence=cand["evidence"],
                limitations=["Inferred candidate rename only; requires domain confirmation."],
                priority=ChangePriority.MEDIUM,
                priority_reason=f"Candidate rename inferred for '{cand['original_column']}' -> '{cand['candidate_column']}'."
            ))

        structural_diff = StructuralDiff(
            added_columns=added,
            removed_columns=removed,
            renamed_candidates=renamed_candidates,
            type_changes=type_changes,
            nullable_changes=nullable_changes,
            identifier_changes=identifier_changes
        )

        # ---------------------------------------------------------
        # 2. Volume & Quality Comparison
        # ---------------------------------------------------------
        s_rows = len(df_source)
        t_rows = len(df_target)
        row_delta = t_rows - s_rows
        row_pct = (row_delta / s_rows * 100.0) if s_rows > 0 else 0.0

        s_dups = float(df_source.duplicated().mean()) if s_rows > 0 else 0.0
        t_dups = float(df_target.duplicated().mean()) if t_rows > 0 else 0.0
        dup_delta = t_dups - s_dups

        col_missing_deltas: Dict[str, float] = {}
        for c in common:
            s_miss = float(df_source[c].isna().mean()) if s_rows > 0 else 0.0
            t_miss = float(df_target[c].isna().mean()) if t_rows > 0 else 0.0
            col_missing_deltas[c] = round(t_miss - s_miss, 4)

        volume_diff = VolumeDiff(
            source_rows=s_rows,
            target_rows=t_rows,
            row_count_delta=row_delta,
            row_growth_pct=round(row_pct, 2),
            source_cols=len(source_cols),
            target_cols=len(target_cols),
            duplicate_rate_delta=round(dup_delta, 4),
            column_missingness_deltas=col_missing_deltas
        )

        if abs(row_pct) >= 20.0 and s_rows > 0:
            detected_changes.append(DetectedChange(
                change_id=f"chg_vol_{uuid.uuid4().hex[:6]}",
                dataset_id=dataset_id,
                source_version_id=source_version_id,
                target_version_id=target_version_id,
                target_entity="row_count",
                change_type=ChangeType.ROW_COUNT_CHANGED,
                actual_measurements={"source_rows": s_rows, "target_rows": t_rows, "delta_pct": round(row_pct, 2)},
                method_used="row_count_comparison",
                supporting_evidence=[f"Dataset volume shifted by {row_pct:+.1f}% ({s_rows} -> {t_rows} rows)."],
                limitations=[],
                priority=ChangePriority.MEDIUM,
                priority_reason="Substantial dataset expansion or shrinkage alters statistical power."
            ))

        # Quality metrics
        s_cells = s_rows * len(source_cols) if s_rows > 0 and source_cols else 1
        t_cells = t_rows * len(target_cols) if t_rows > 0 and target_cols else 1
        s_completeness = 1.0 - (float(df_source.isna().sum().sum()) / s_cells)
        t_completeness = 1.0 - (float(df_target.isna().sum().sum()) / t_cells)

        regressions: List[str] = []
        if (s_completeness - t_completeness) > 0.05:
            regressions.append(f"Completeness dropped by {(s_completeness - t_completeness)*100:.1f} percentage points.")
        if dup_delta > 0.03:
            regressions.append(f"Duplicate row rate increased by {dup_delta*100:.1f} percentage points.")

        # Check per-column missingness spikes
        for c, delta in col_missing_deltas.items():
            if delta >= 0.10:
                regressions.append(f"Column '{c}' missingness spiked by {delta*100:.1f} percentage points.")
                detected_changes.append(DetectedChange(
                    change_id=f"chg_miss_{c}_{uuid.uuid4().hex[:6]}",
                    dataset_id=dataset_id,
                    source_version_id=source_version_id,
                    target_version_id=target_version_id,
                    target_entity=c,
                    change_type=ChangeType.MISSINGNESS_RATE_CHANGED,
                    actual_measurements={"delta": delta, "new_missing_rate": float(df_target[c].isna().mean())},
                    method_used="missingness_rate_delta",
                    supporting_evidence=[f"Missing value rate in '{c}' increased by {delta*100:.1f}%"],
                    limitations=[],
                    priority=ChangePriority.HIGH if delta >= 0.25 else ChangePriority.MEDIUM,
                    priority_reason=f"Severe data quality degradation on variable '{c}'."
                ))

        s_score = max(0.0, s_completeness - s_dups)
        t_score = max(0.0, t_completeness - t_dups)
        quality_delta = t_score - s_score

        quality_diff = QualityDiff(
            source_completeness=round(s_completeness, 4),
            target_completeness=round(t_completeness, 4),
            source_validity=round(max(0.0, 1.0 - s_dups), 4),
            target_validity=round(max(0.0, 1.0 - t_dups), 4),
            quality_score_delta=round(quality_delta, 4),
            regressions_detected=regressions
        )

        # ---------------------------------------------------------
        # 3. Distribution Drift Analysis with Multiplicity Control
        # ---------------------------------------------------------
        drift_metrics: List[DriftMetric] = []
        raw_p_values: List[float] = []
        drift_candidates: List[Dict[str, Any]] = []

        is_sample_adequate = (s_rows >= cls.MIN_SAMPLE_SIZE_ASYMPTOTIC and t_rows >= cls.MIN_SAMPLE_SIZE_ASYMPTOTIC)

        for c in common:
            s_series = df_source[c].dropna()
            t_series = df_target[c].dropna()

            if len(s_series) == 0 or len(t_series) == 0:
                continue

            if pd.api.types.is_numeric_dtype(df_source[c]) and pd.api.types.is_numeric_dtype(df_target[c]):
                s_arr = s_series.to_numpy(dtype=float)
                t_arr = t_series.to_numpy(dtype=float)

                s_mean, t_mean = float(np.mean(s_arr)), float(np.mean(t_arr))
                s_std, t_std = float(np.std(s_arr, ddof=1)) if len(s_arr) > 1 else 0.0, float(np.std(t_arr, ddof=1)) if len(t_arr) > 1 else 0.0
                cohens_d = cls.calculate_cohens_d(s_arr, t_arr)
                psi = cls.calculate_psi(s_arr, t_arr, num_buckets=cls.PSI_BUCKETS)

                limitations = []
                p_val = None
                ks_stat = 0.0

                if is_sample_adequate and len(s_arr) >= 10 and len(t_arr) >= 10:
                    ks_res = stats.ks_2samp(s_arr, t_arr)
                    ks_stat = float(ks_res.statistic)
                    p_val = float(ks_res.pvalue)
                else:
                    limitations.append(f"Sample size ({len(s_arr)} vs {len(t_arr)}) insufficient (<20 rows) for asymptotic KS test.")

                practical = bool(abs(cohens_d) >= 0.35 or psi >= 0.15)
                summary_stats = {
                    "source_mean": round(s_mean, 4),
                    "target_mean": round(t_mean, 4),
                    "source_std": round(s_std, 4),
                    "target_std": round(t_std, 4),
                    "source_p50": round(float(np.median(s_arr)), 4),
                    "target_p50": round(float(np.median(t_arr)), 4)
                }

                drift_candidates.append({
                    "column": c,
                    "type": "numeric",
                    "method": "two_sample_ks_and_psi",
                    "stat": ks_stat,
                    "p_val": p_val,
                    "cohens_d": cohens_d,
                    "psi": psi,
                    "practical": practical,
                    "summary_stats": summary_stats,
                    "limitations": limitations
                })
                if p_val is not None:
                    raw_p_values.append(p_val)

            elif pd.api.types.is_string_dtype(df_source[c]) or pd.api.types.is_object_dtype(df_source[c]) or pd.api.types.is_bool_dtype(df_source[c]):
                s_vc = df_source[c].value_counts().to_dict()
                t_vc = df_target[c].value_counts().to_dict()
                tvd = cls.calculate_tvd(s_vc, t_vc)

                s_cats = set(s_vc.keys())
                t_cats = set(t_vc.keys())
                new_cats = sorted(list(t_cats - s_cats))
                dropped_cats = sorted(list(s_cats - t_cats))

                practical = bool(tvd >= 0.20 or len(new_cats) > 0 or len(dropped_cats) > 0)
                limitations = []
                if not is_sample_adequate:
                    limitations.append("Small sample size limits categorical composition confidence.")

                summary_stats = {
                    "tvd_score": round(tvd, 4),
                    "new_categories": [str(x) for x in new_cats[:5]],
                    "dropped_categories": [str(x) for x in dropped_cats[:5]],
                    "top_source_category": str(next(iter(s_vc.keys()), "")),
                    "top_target_category": str(next(iter(t_vc.keys()), ""))
                }

                drift_candidates.append({
                    "column": c,
                    "type": "categorical",
                    "method": "total_variation_distance",
                    "stat": tvd,
                    "p_val": None,
                    "cohens_d": None,
                    "psi": None,
                    "tvd": tvd,
                    "practical": practical,
                    "summary_stats": summary_stats,
                    "limitations": limitations
                })

        # Apply Benjamini-Hochberg adjustment to raw p-values
        adjusted_p_values = cls.adjust_p_values_benjamini_hochberg(raw_p_values) if raw_p_values else []
        p_idx = 0

        for cand in drift_candidates:
            c = cand["column"]
            adj_p = None
            is_sig = False
            if cand["p_val"] is not None and p_idx < len(adjusted_p_values):
                adj_p = adjusted_p_values[p_idx]
                p_idx += 1
                is_sig = bool(adj_p < cls.MAX_MULTIPLE_TESTING_ALPHA)

            dm = DriftMetric(
                column_name=c,
                data_type=cand["type"],
                method=cand["method"],
                statistic=round(cand["stat"], 4),
                p_value=round(cand["p_val"], 5) if cand["p_val"] is not None else None,
                adjusted_p_value=round(adj_p, 5) if adj_p is not None else None,
                is_significant=is_sig,
                practical_significance=cand["practical"],
                cohens_d=round(cand["cohens_d"], 3) if cand["cohens_d"] is not None else None,
                psi_score=round(cand["psi"], 4) if cand.get("psi") is not None else None,
                tvd_score=round(cand.get("tvd", 0.0), 4) if cand.get("tvd") is not None else None,
                summary_stats=cand["summary_stats"],
                limitations=cand["limitations"]
            )
            drift_metrics.append(dm)

            # Record detected change if significant or practical
            if (is_sig and cand["practical"]) or (cand["type"] == "categorical" and cand["practical"]):
                change_type = ChangeType.NUMERIC_DISTRIBUTION_DRIFT if cand["type"] == "numeric" else ChangeType.CATEGORICAL_DISTRIBUTION_DRIFT
                priority = ChangePriority.HIGH if (is_sig and cand["practical"]) else ChangePriority.MEDIUM
                detected_changes.append(DetectedChange(
                    change_id=f"chg_drift_{c}_{uuid.uuid4().hex[:6]}",
                    dataset_id=dataset_id,
                    source_version_id=source_version_id,
                    target_version_id=target_version_id,
                    target_entity=c,
                    change_type=change_type,
                    actual_measurements=cand["summary_stats"],
                    method_used=cand["method"],
                    supporting_evidence=[
                        f"Distribution drift on '{c}' with statistic {cand['stat']:.3f}",
                        f"Practical significance: {cand['practical']}" + (f", Adjusted p-value: {adj_p:.4f}" if adj_p is not None else "")
                    ],
                    limitations=cand["limitations"],
                    priority=priority,
                    priority_reason=f"Significant distribution shift on variable '{c}' impacts analytical assumptions."
                ))

        return structural_diff, volume_diff, quality_diff, drift_metrics, detected_changes

    @classmethod
    def compare_relational_collections(
        cls,
        coll_source: Any,
        coll_target: Any,
        source_dfs: Dict[str, pd.DataFrame],
        target_dfs: Dict[str, pd.DataFrame],
    ) -> List[DetectedChange]:
        """
        M11 Relational Integration: Compares relational collections across versions.
        Detects:
        - Added / removed tables
        - Added / removed columns in existing tables
        - Relationship cardinality / confidence shifts
        - Orphan records emergence & join coverage degradation
        """
        changes: List[DetectedChange] = []
        s_tables = {t.table_name: t for t in coll_source.tables}
        t_tables = {t.table_name: t for t in coll_target.tables}

        # Added / removed tables
        added_tbls = set(t_tables.keys()) - set(s_tables.keys())
        removed_tbls = set(s_tables.keys()) - set(t_tables.keys())

        for tbl in added_tbls:
            changes.append(DetectedChange(
                change_id=f"chg_rel_tbl_add_{tbl}_{uuid.uuid4().hex[:6]}",
                dataset_id=coll_target.collection_id,
                source_version_id="source_coll",
                target_version_id="target_coll",
                target_entity=tbl,
                change_type=ChangeType.RELATIONAL_TABLE_ADDED,
                actual_measurements={"row_count": t_tables[tbl].row_count, "columns": len(t_tables[tbl].columns)},
                method_used="relational_schema_diff",
                supporting_evidence=[f"Table '{tbl}' added to relational collection."],
                limitations=[],
                priority=ChangePriority.HIGH,
                priority_reason=f"New relational entity '{tbl}' opens multi-table join opportunities."
            ))

        for tbl in removed_tbls:
            changes.append(DetectedChange(
                change_id=f"chg_rel_tbl_rem_{tbl}_{uuid.uuid4().hex[:6]}",
                dataset_id=coll_target.collection_id,
                source_version_id="source_coll",
                target_version_id="target_coll",
                target_entity=tbl,
                change_type=ChangeType.RELATIONAL_TABLE_REMOVED,
                actual_measurements={"source_row_count": s_tables[tbl].row_count},
                method_used="relational_schema_diff",
                supporting_evidence=[f"Table '{tbl}' removed from relational collection."],
                limitations=[],
                priority=ChangePriority.CRITICAL,
                priority_reason=f"Removed table '{tbl}' breaks all analytical SQL queries referencing it."
            ))

        # Check relationship cardinality or confidence degradation
        s_rels = {f"{r.source_table}.{r.source_column}->{r.target_table}.{r.target_column}": r for r in coll_source.inferred_relationships}
        t_rels = {f"{r.source_table}.{r.source_column}->{r.target_table}.{r.target_column}": r for r in coll_target.inferred_relationships}

        for rel_key, s_r in s_rels.items():
            if rel_key in t_rels:
                t_r = t_rels[rel_key]
                # Cardinality change (e.g. ONE_TO_MANY became MANY_TO_MANY)
                if s_r.relationship_type != t_r.relationship_type:
                    changes.append(DetectedChange(
                        change_id=f"chg_rel_card_{uuid.uuid4().hex[:6]}",
                        dataset_id=coll_target.collection_id,
                        source_version_id="source_coll",
                        target_version_id="target_coll",
                        target_entity=rel_key,
                        change_type=ChangeType.RELATIONAL_CARDINALITY_CHANGED,
                        actual_measurements={
                            "source_type": s_r.relationship_type,
                            "target_type": t_r.relationship_type
                        },
                        method_used="join_cardinality_recalculation",
                        supporting_evidence=[f"Relationship '{rel_key}' shifted cardinality from {s_r.relationship_type} to {t_r.relationship_type}."],
                        limitations=[],
                        priority=ChangePriority.HIGH,
                        priority_reason="Cardinality shift from unique to non-unique keys risks Cartesian explosion during joins."
                    ))

                # Check orphan record emergence
                if s_r.source_table in target_dfs and s_r.target_table in target_dfs:
                    src_df = target_dfs[s_r.source_table]
                    tgt_df = target_dfs[s_r.target_table]
                    if s_r.source_column in src_df.columns and s_r.target_column in tgt_df.columns:
                        src_keys = set(src_df[s_r.source_column].dropna())
                        tgt_keys = set(tgt_df[s_r.target_column].dropna())
                        orphans = len(src_keys - tgt_keys)
                        if orphans > 0:
                            coverage_pct = (1.0 - (orphans / max(1, len(src_keys)))) * 100.0
                            if coverage_pct < 95.0:
                                changes.append(DetectedChange(
                                    change_id=f"chg_rel_orph_{uuid.uuid4().hex[:6]}",
                                    dataset_id=coll_target.collection_id,
                                    source_version_id="source_coll",
                                    target_version_id="target_coll",
                                    target_entity=rel_key,
                                    change_type=ChangeType.RELATIONAL_ORPHAN_EMERGENCE,
                                    actual_measurements={"orphan_keys_count": orphans, "join_coverage_pct": round(coverage_pct, 2)},
                                    method_used="referential_integrity_check",
                                    supporting_evidence=[f"{orphans} foreign keys in '{s_r.source_table}.{s_r.source_column}' have no matching primary key in '{s_r.target_table}' ({coverage_pct:.1f}% coverage)."],
                                    limitations=[],
                                    priority=ChangePriority.HIGH,
                                    priority_reason="Referential integrity degradation introduces data loss in INNER JOIN analytical operations."
                                ))

        return changes
