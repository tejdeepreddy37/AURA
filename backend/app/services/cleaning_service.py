"""
AURA Data Cleaning Service
Provides transformation recipes, previewing, and non-destructive application.
"""
import numpy as np
import pandas as pd
from typing import Dict, Any, List, Optional, Tuple


class CleaningService:

    @classmethod
    def recommend_cleaning_operations(cls, profile: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generates intelligent cleaning recommendations based on profile diagnostics."""
        recs = []

        if profile.get("duplicate_rows", 0) > 0:
            recs.append({
                "operation": "DROP_DUPLICATES",
                "target_column": None,
                "description": f"Remove {profile['duplicate_rows']} duplicate row(s)",
                "default": True,
            })

        for col_info in profile.get("columns", []):
            col = col_info["name"]
            missing_pct = col_info.get("missing_percentage", 0.0)
            sem_type = col_info.get("semantic_type")

            if missing_pct > 0:
                if missing_pct > 60:
                    recs.append({
                        "operation": "DROP_COLUMN",
                        "target_column": col,
                        "description": f"Drop '{col}' due to high missing rate ({missing_pct}%)",
                        "default": False,
                    })
                elif sem_type in ("INTEGER", "FLOAT"):
                    recs.append({
                        "operation": "IMPUTE_MEDIAN",
                        "target_column": col,
                        "description": f"Impute missing values in '{col}' with median",
                        "default": True,
                    })
                elif sem_type == "CATEGORICAL":
                    recs.append({
                        "operation": "IMPUTE_MODE",
                        "target_column": col,
                        "description": f"Impute missing values in '{col}' with most frequent category",
                        "default": True,
                    })

            # Outliers
            outliers = col_info.get("stats", {}).get("outliers_count", 0)
            if outliers > 0:
                recs.append({
                    "operation": "CAP_OUTLIERS_IQR",
                    "target_column": col,
                    "description": f"Cap {outliers} outlier(s) in '{col}' using IQR bounds",
                    "default": False,
                })

        return recs

    @classmethod
    def apply_operations(
        cls, df_source: pd.DataFrame, operations: List[Dict[str, Any]]
    ) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """Applies a list of cleaning operations non-destructively to a DataFrame copy."""
        df = df_source.copy(deep=True)
        audit_log = []

        initial_rows = len(df)
        initial_cols = len(df.columns)

        for op in operations:
            op_type = op.get("operation")
            target_col = op.get("target_column")

            if op_type == "DROP_DUPLICATES":
                dups_before = int(df.duplicated().sum())
                df = df.drop_duplicates()
                audit_log.append({
                    "operation": op_type,
                    "effect": f"Removed {dups_before} duplicate rows",
                })

            elif op_type == "DROP_COLUMN" and target_col in df.columns:
                df = df.drop(columns=[target_col])
                audit_log.append({
                    "operation": op_type,
                    "column": target_col,
                    "effect": f"Dropped column '{target_col}'",
                })

            elif op_type == "IMPUTE_MEAN" and target_col in df.columns:
                val = float(pd.to_numeric(df[target_col], errors="coerce").mean())
                missing_cnt = int(df[target_col].isna().sum())
                df[target_col] = df[target_col].fillna(val)
                audit_log.append({
                    "operation": op_type,
                    "column": target_col,
                    "imputed_value": round(val, 4),
                    "imputed_rows": missing_cnt,
                })

            elif op_type == "IMPUTE_MEDIAN" and target_col in df.columns:
                val = float(pd.to_numeric(df[target_col], errors="coerce").median())
                missing_cnt = int(df[target_col].isna().sum())
                df[target_col] = df[target_col].fillna(val)
                audit_log.append({
                    "operation": op_type,
                    "column": target_col,
                    "imputed_value": round(val, 4),
                    "imputed_rows": missing_cnt,
                })

            elif op_type == "IMPUTE_MODE" and target_col in df.columns:
                mode_series = df[target_col].mode()
                if len(mode_series) > 0:
                    val = mode_series[0]
                    missing_cnt = int(df[target_col].isna().sum())
                    df[target_col] = df[target_col].fillna(val)
                    audit_log.append({
                        "operation": op_type,
                        "column": target_col,
                        "imputed_value": str(val),
                        "imputed_rows": missing_cnt,
                    })

            elif op_type == "CAP_OUTLIERS_IQR" and target_col in df.columns:
                num_series = pd.to_numeric(df[target_col], errors="coerce")
                q25 = num_series.quantile(0.25)
                q75 = num_series.quantile(0.75)
                iqr = q75 - q25
                lower = q25 - 1.5 * iqr
                upper = q75 + 1.5 * iqr
                capped = num_series.clip(lower=lower, upper=upper)
                capped_cnt = int(((num_series < lower) | (num_series > upper)).sum())
                df[target_col] = capped
                audit_log.append({
                    "operation": op_type,
                    "column": target_col,
                    "lower_bound": round(float(lower), 4),
                    "upper_bound": round(float(upper), 4),
                    "capped_rows": capped_cnt,
                })

        summary = {
            "initial_rows": initial_rows,
            "final_rows": len(df),
            "initial_columns": initial_cols,
            "final_columns": len(df.columns),
            "applied_operations": audit_log,
        }
        return df, summary

    @classmethod
    def preview_cleaning(
        cls, df_source: pd.DataFrame, operations: List[Dict[str, Any]], sample_size: int = 10
    ) -> Dict[str, Any]:
        """Provides before-and-after sample rows for UI preview."""
        df_clean, summary = cls.apply_operations(df_source, operations)
        return {
            "summary": summary,
            "before_sample": df_source.head(sample_size).to_dict(orient="records"),
            "after_sample": df_clean.head(sample_size).to_dict(orient="records"),
        }
