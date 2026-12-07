"""
AURA Profiler Service
Computes semantic column types, data quality diagnostics, health scores, and statistical baselines.
"""
import re
import numpy as np
import pandas as pd
from typing import Dict, Any, List, Optional
from app.services.dataset_intelligence_service import DatasetIntelligenceService


class ProfilerService:

    @staticmethod
    def infer_semantic_type(series: pd.Series) -> str:
        """Infers the semantic data type of a Pandas series."""
        clean = series.dropna()
        if len(clean) == 0:
            return "EMPTY"

        # Check boolean
        if pd.api.types.is_bool_dtype(clean):
            return "BOOLEAN"
        unique_lower = {str(x).strip().lower() for x in clean.head(100)}
        if unique_lower.issubset({"true", "false", "yes", "no", "0", "1", "t", "f"}):
            return "BOOLEAN"

        # Check datetime
        if pd.api.types.is_datetime64_any_dtype(clean):
            return "DATETIME"
        if pd.api.types.is_string_dtype(clean) or pd.api.types.is_object_dtype(clean):
            sample = [str(x).strip() for x in clean.head(20)]
            date_patterns = [
                r"^\d{4}-\d{2}-\d{2}",
                r"^\d{2}/\d{2}/\d{4}",
                r"^\d{2}-\d{2}-\d{4}",
            ]
            if len(sample) > 0 and all(any(re.match(p, s) for p in date_patterns) for s in sample):
                try:
                    pd.to_datetime(clean.head(20))
                    return "DATETIME"
                except Exception:
                    pass

        # Check numeric
        if pd.api.types.is_integer_dtype(clean):
            # If unique count is very small, could be categorical ID or integer
            if clean.nunique() <= 5 and len(clean) > 20:
                return "CATEGORICAL"
            return "INTEGER"
        if pd.api.types.is_float_dtype(clean):
            return "FLOAT"

        # Categorical vs string
        unique_ratio = clean.nunique() / max(1, len(clean))
        if clean.nunique() <= 30 or unique_ratio <= 0.15:
            return "CATEGORICAL"

        return "STRING"

    @classmethod
    def profile_dataframe(cls, df: pd.DataFrame) -> Dict[str, Any]:
        """Runs full deterministic profiling on a DataFrame with explicit quality breakdown."""
        total_rows = len(df)
        total_cols = len(df.columns)

        # Edge case: completely empty DataFrame
        if total_rows == 0 or total_cols == 0:
            cols_profile = []
            if total_cols > 0:
                for col in df.columns:
                    cols_profile.append({
                        "name": col,
                        "semantic_type": "STRING",
                        "missing_count": 0,
                        "missing_percentage": 0.0,
                        "missing_pct": 0.0,
                        "unique_count": 0,
                        "outlier_count": 0,
                        "min_value": None,
                        "max_value": None,
                        "mean_value": None,
                        "median_value": None,
                        "std_value": None,
                        "top_categories": [],
                    })
            return {
                "total_rows": total_rows,
                "total_columns": total_cols,
                "duplicate_rows": 0,
                "duplicate_percentage": 0.0,
                "missing_cells_total": 0,
                "missing_cells_percentage": 0.0,
                "quality_score_pct": 100.0,
                "quality_score_breakdown": {
                    "completeness_pct": 100.0,
                    "uniqueness_pct": 100.0,
                    "validity_pct": 100.0,
                    "outlier_cells_pct": 0.0,
                    "formula": "100.0 - (missing_cells_pct * 0.40 + dup_rows_pct * 0.30 + min(15.0, outlier_cells_pct * 0.30))",
                },
                "numeric_columns": [],
                "categorical_columns": [],
                "datetime_columns": [],
                "columns": cols_profile,
                "validation_warnings": ["Dataset contains zero rows."] if total_rows == 0 else ["Dataset has no columns."],
                "warnings": ["Dataset contains zero rows."] if total_rows == 0 else ["Dataset has no columns."],
            }

        columns_profile = []
        numeric_cols = []
        categorical_cols = []
        datetime_cols = []

        total_missing_cells = 0
        total_cells = total_rows * total_cols if total_rows * total_cols > 0 else 1

        for col in df.columns:
            series = df[col]
            sem_type = cls.infer_semantic_type(series)
            missing = int(series.isna().sum())
            missing_pct = round((missing / max(1, total_rows)) * 100, 2)
            total_missing_cells += missing
            unique_cnt = int(series.nunique(dropna=True))

            # Analyze universal semantic variable intelligence
            var_intel = DatasetIntelligenceService.analyze_variable(series, col, total_rows)

            col_data: Dict[str, Any] = {
                "name": col,
                "semantic_type": sem_type,
                "semantic_role": var_intel.primary_role.value,
                "secondary_roles": [r.value for r in var_intel.secondary_roles],
                "confidence": var_intel.confidence.value,
                "confidence_score": var_intel.confidence_score,
                "is_identifier": var_intel.is_identifier,
                "is_potential_target": var_intel.is_potential_target,
                "is_potential_predictor": var_intel.is_potential_predictor,
                "supporting_evidence": var_intel.supporting_evidence,
                "contradicting_evidence": var_intel.contradicting_evidence,
                "alternative_roles": [r.value for r in var_intel.alternative_roles],
                "uncertainty_reason": var_intel.uncertainty_reason,
                "warnings": var_intel.warnings,
                "missing_count": missing,
                "missing_percentage": missing_pct,
                "missing_pct": missing_pct,
                "unique_count": unique_cnt,
                "outlier_count": 0,
                "min_value": None,
                "max_value": None,
                "mean_value": None,
                "median_value": None,
                "std_value": None,
                "top_categories": [],
            }

            if sem_type in ("INTEGER", "FLOAT") and series.dropna().count() > 0:
                numeric_cols.append(col)
                num_series = pd.to_numeric(series.dropna(), errors="coerce").dropna()
                if len(num_series) > 0:
                    # Never classify binary or discrete boolean indicator columns as outliers
                    unique_vals = set(num_series.unique())
                    is_binary_or_indicator = unique_vals.issubset({0, 1, 0.0, 1.0}) or len(unique_vals) <= 2

                    if is_binary_or_indicator:
                        outliers = 0
                        q25 = float(num_series.quantile(0.25))
                        q75 = float(num_series.quantile(0.75))
                    else:
                        q25 = float(num_series.quantile(0.25))
                        q75 = float(num_series.quantile(0.75))
                        iqr = q75 - q25
                        lower_bound = q25 - 1.5 * iqr
                        upper_bound = q75 + 1.5 * iqr
                        outliers = int(((num_series < lower_bound) | (num_series > upper_bound)).sum())

                    min_v = round(float(num_series.min()), 4)
                    max_v = round(float(num_series.max()), 4)
                    mean_v = round(float(num_series.mean()), 4)
                    median_v = round(float(num_series.median()), 4)
                    std_v = round(float(num_series.std()), 4) if len(num_series) > 1 else 0.0

                    col_data["outlier_count"] = outliers
                    col_data["min_value"] = min_v
                    col_data["max_value"] = max_v
                    col_data["mean_value"] = mean_v
                    col_data["median_value"] = median_v
                    col_data["std_value"] = std_v
                    col_data["stats"] = {
                        "min": min_v,
                        "max": max_v,
                        "mean": mean_v,
                        "median": median_v,
                        "std": std_v,
                        "q25": round(q25, 4),
                        "q75": round(q75, 4),
                        "outliers_count": outliers,
                    }
            elif sem_type == "CATEGORICAL":
                categorical_cols.append(col)
                top_vals = series.value_counts(dropna=True).head(5).to_dict()
                col_data["top_categories"] = [{"value": str(k), "count": int(v)} for k, v in top_vals.items()]
                col_data["stats"] = {
                    "top_categories": {str(k): int(v) for k, v in top_vals.items()}
                }
            elif sem_type == "DATETIME":
                datetime_cols.append(col)

            columns_profile.append(col_data)

        # Quality diagnostics
        dup_rows = int(df.duplicated().sum())
        dup_pct = round((dup_rows / max(1, total_rows)) * 100, 2)
        missing_cells_pct = round((total_missing_cells / total_cells) * 100, 2)

        # Total outliers across all numeric columns
        total_outliers = sum(cp.get("outlier_count", 0) for cp in columns_profile)
        total_num_cells = total_rows * max(1, len(numeric_cols))
        outlier_cells_pct = round((total_outliers / total_num_cells) * 100, 2) if numeric_cols else 0.0

        # Dimension scores (0-100)
        completeness_pct = round(max(0.0, 100.0 - missing_cells_pct), 1)
        uniqueness_pct = round(max(0.0, 100.0 - dup_pct), 1)
        validity_pct = round(max(0.0, 100.0 - min(100.0, outlier_cells_pct * 2.0)), 1)

        # Quality Health Score formula:
        # Completeness penalty: missing_cells_pct * 0.40
        # Uniqueness penalty: dup_pct * 0.30
        # Validity (outlier) penalty: min(15.0, outlier_cells_pct * 0.30)
        outlier_penalty = min(15.0, round(outlier_cells_pct * 0.3, 2))
        penalty = (missing_cells_pct * 0.4) + (dup_pct * 0.3) + outlier_penalty
        quality_score = max(0.0, min(100.0, round(100.0 - penalty, 1)))

        warnings = []
        if dup_rows > 0:
            warnings.append(f"Found {dup_rows} duplicate rows ({dup_pct}%).")
        for cp in columns_profile:
            if cp["missing_pct"] > 20:
                warnings.append(f"Column '{cp['name']}' has {cp['missing_pct']}% missing values.")
            if cp.get("outlier_count", 0) > 0:
                warnings.append(f"Column '{cp['name']}' contains {cp['outlier_count']} statistical outliers.")

        result = {
            "total_rows": total_rows,
            "total_columns": total_cols,
            "duplicate_rows": dup_rows,
            "duplicate_percentage": dup_pct,
            "missing_cells_total": total_missing_cells,
            "missing_cells_percentage": missing_cells_pct,
            "quality_score_pct": quality_score,
            "quality_score_breakdown": {
                "completeness_pct": completeness_pct,
                "uniqueness_pct": uniqueness_pct,
                "validity_pct": validity_pct,
                "outlier_cells_pct": outlier_cells_pct,
                "formula": "100.0 - (missing_cells_pct * 0.40 + dup_rows_pct * 0.30 + min(15.0, outlier_cells_pct * 0.30))",
            },
            "numeric_columns": numeric_cols,
            "categorical_columns": categorical_cols,
            "datetime_columns": datetime_cols,
            "columns": columns_profile,
            "validation_warnings": warnings,
            "warnings": warnings,
        }

        # Attach comprehensive dataset intelligence profile
        if total_rows > 0 and total_cols > 0:
            try:
                intel_profile = DatasetIntelligenceService.generate_intelligence_profile(
                    df=df,
                    dataset_id="ephemeral",
                    dataset_name="Current Dataset",
                    use_cache=False
                )
                result["dataset_intelligence"] = intel_profile.model_dump()
                result["analytical_readiness"] = {
                    k: v.model_dump() for k, v in intel_profile.capability_map.items()
                }
                result["analytical_opportunities"] = [
                    o.model_dump() for o in intel_profile.opportunities
                ]
            except Exception:
                pass

        return result
