"""
AURA Analytics Service
Power BI-style aggregations, KPI calculations, correlations, and smart visualizer recommendations.
"""
from typing import Dict, Any, List, Optional
import numpy as np
import pandas as pd


class AnalyticsService:

    @classmethod
    def apply_filters(cls, df: pd.DataFrame, filters: Optional[Dict[str, Any]]) -> pd.DataFrame:
        """Applies global and chart-level filters to a DataFrame slice."""
        if not filters:
            return df

        filtered = df.copy()
        for col, condition in filters.items():
            if col not in filtered.columns:
                continue

            if isinstance(condition, list):
                if len(condition) > 0:
                    filtered = filtered[filtered[col].astype(str).isin([str(x) for x in condition])]
            elif isinstance(condition, dict):
                # Range filter: min / max
                if "min" in condition and condition["min"] is not None:
                    try:
                        filtered = filtered[pd.to_numeric(filtered[col], errors="coerce") >= float(condition["min"])]
                    except Exception:
                        pass
                if "max" in condition and condition["max"] is not None:
                    try:
                        filtered = filtered[pd.to_numeric(filtered[col], errors="coerce") <= float(condition["max"])]
                    except Exception:
                        pass
            elif condition is not None:
                filtered = filtered[filtered[col].astype(str) == str(condition)]

        return filtered

    @classmethod
    def compute_kpis(cls, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Calculates dynamic business KPI cards from the dataset."""
        kpis = [
            {
                "id": "kpi_total_records",
                "label": "Total Volume",
                "value": f"{len(df):,}",
                "raw_value": len(df),
                "type": "COUNT",
                "provenance": f"COUNT(*) across {len(df)} rows",
            }
        ]

        # Find continuous numeric columns
        num_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        for col in num_cols[:4]:
            series = df[col].dropna()
            if len(series) > 0:
                total_val = float(series.sum())
                mean_val = float(series.mean())

                # If values look like monetary or large sums
                if total_val > 1000 or "amount" in col.lower() or "revenue" in col.lower() or "price" in col.lower() or "sales" in col.lower():
                    kpis.append({
                        "id": f"kpi_sum_{col}",
                        "label": f"Total {col.replace('_', ' ').title()}",
                        "value": f"₹{total_val:,.2f}" if total_val < 1e7 else f"{total_val/1e6:,.2f}M",
                        "raw_value": round(total_val, 2),
                        "type": "SUM",
                        "provenance": f"SUM({col}) on {len(series)} non-null entries",
                    })

                kpis.append({
                    "id": f"kpi_avg_{col}",
                    "label": f"Avg {col.replace('_', ' ').title()}",
                    "value": f"{mean_val:,.2f}",
                    "raw_value": round(mean_val, 2),
                    "type": "AVERAGE",
                    "provenance": f"MEAN({col}) on {len(series)} entries",
                })

        # Categorical diversity
        cat_cols = df.select_dtypes(include=["object", "category", "string"]).columns.tolist()
        if cat_cols:
            top_cat = cat_cols[0]
            uniq = df[top_cat].nunique(dropna=True)
            kpis.append({
                "id": f"kpi_unique_{top_cat}",
                "label": f"Unique {top_cat.replace('_', ' ').title()}",
                "value": f"{uniq:,}",
                "raw_value": uniq,
                "type": "DISTINCT_COUNT",
                "provenance": f"COUNT(DISTINCT {top_cat})",
            })

        return kpis[:6]

    @classmethod
    def compute_aggregation(
        cls,
        df: pd.DataFrame,
        x_col: str,
        y_col: Optional[str] = None,
        agg_func: str = "sum",
        filters: Optional[Dict[str, Any]] = None,
        top_n: int = 20,
    ) -> Dict[str, Any]:
        """Calculates aggregated data for chart visualization."""
        filtered_df = cls.apply_filters(df, filters)

        if x_col not in filtered_df.columns:
            raise KeyError(f"Column '{x_col}' does not exist in dataset")

        agg_func_lower = agg_func.lower()

        # Simple Frequency Count when no y_col is specified
        if not y_col or y_col == "COUNT":
            all_counts = filtered_df[x_col].value_counts()
            total_groups = int(len(all_counts))
            dataset_total = int(len(filtered_df))
            dataset_mean = round(float(dataset_total / max(1, total_groups)), 2)

            grouped = all_counts.head(top_n).reset_index()
            grouped.columns = ["x", "y"]
            records = [{"x": str(r["x"]), "y": int(r["y"])} for r in grouped.to_dict(orient="records")]
            top_n_sum = int(grouped["y"].sum()) if not grouped.empty else 0
            top_n_avg = round(float(grouped["y"].mean()), 2) if not grouped.empty else 0.0
            prov = f"COUNT(*) GROUP BY {x_col} (Top {len(records)} of {total_groups} groups)"

            return {
                "x_column": x_col,
                "y_column": "COUNT",
                "aggregation": "count",
                "data": records,
                "provenance": prov,
                "filtered_rows": len(filtered_df),
                "total_groups": total_groups,
                "dataset_total": dataset_total,
                "dataset_mean": dataset_mean,
                "grouped_mean": dataset_mean,
                "top_n_sum": top_n_sum,
                "top_n_avg": top_n_avg,
            }

        if y_col not in filtered_df.columns:
            raise KeyError(f"Column '{y_col}' does not exist in dataset")

        num_series = pd.to_numeric(filtered_df[y_col], errors="coerce")
        temp_df = pd.DataFrame({"x": filtered_df[x_col].astype(str), "y": num_series}).dropna()

        # Compute full dataset row-level statistics before top-n truncation
        dataset_row_total = round(float(temp_df["y"].sum()), 2) if not temp_df.empty else 0.0
        dataset_row_mean = round(float(temp_df["y"].mean()), 2) if not temp_df.empty else 0.0

        if agg_func_lower == "sum":
            res = temp_df.groupby("x")["y"].sum()
        elif agg_func_lower in ("mean", "avg", "average"):
            res = temp_df.groupby("x")["y"].mean()
        elif agg_func_lower == "median":
            res = temp_df.groupby("x")["y"].median()
        elif agg_func_lower == "min":
            res = temp_df.groupby("x")["y"].min()
        elif agg_func_lower == "max":
            res = temp_df.groupby("x")["y"].max()
        else:
            res = temp_df.groupby("x")["y"].count()

        total_groups = int(len(res))
        grouped_mean = round(float(res.mean()), 2) if not res.empty else 0.0

        sorted_res = res.sort_values(ascending=False).head(top_n).reset_index()
        records = [
            {"x": str(r["x"]), "y": round(float(r["y"]), 2)} for r in sorted_res.to_dict(orient="records")
        ]
        top_n_sum = round(float(sorted_res["y"].sum()), 2) if not sorted_res.empty else 0.0
        top_n_avg = round(float(sorted_res["y"].mean()), 2) if not sorted_res.empty else 0.0
        prov = f"{agg_func.upper()}({y_col}) GROUP BY {x_col} (Top {len(records)} of {total_groups} groups)"

        # Anomaly detection & sensitivity diagnostics (preserves original records without alteration)
        anomaly_diagnostics = None
        clean_y = num_series.dropna()
        if len(clean_y) >= 5:
            q25 = float(clean_y.quantile(0.25))
            q75 = float(clean_y.quantile(0.75))
            iqr = q75 - q25
            upper_limit = q75 + 1.5 * iqr
            lower_limit = q25 - 1.5 * iqr
            outliers_mask = (clean_y > upper_limit) | (clean_y < lower_limit)
            outlier_count = int(outliers_mask.sum())
            if outlier_count > 0:
                max_val = float(clean_y.max())
                non_outliers = clean_y[~outliers_mask]
                sensitivity_mean = round(float(non_outliers.mean()), 2) if not non_outliers.empty else dataset_row_mean
                delta_val = round(abs(dataset_row_mean - sensitivity_mean), 2)
                anomaly_diagnostics = {
                    "detected": True,
                    "column": y_col,
                    "outlier_count": outlier_count,
                    "max_value": max_val,
                    "upper_bound": round(upper_limit, 2),
                    "lower_bound": round(lower_limit, 2),
                    "upper_threshold": round(upper_limit, 2),
                    "lower_threshold": round(lower_limit, 2),
                    "detection_method": "Interquartile Range (IQR 1.5x) Statistical Outlier Detection",
                    "method": "IQR_1.5",
                    "baseline_dataset_mean": dataset_row_mean,
                    "sensitivity_mean_without_outliers": sensitivity_mean,
                    "delta": delta_val,
                    "delta_mean": delta_val,
                    "record_preserved": True,
                    "data_preservation_policy": "PRESERVED_NO_MUTATION",
                    "explanation": f"Detected {outlier_count} statistical outlier(s) in '{y_col}' (max value: {max_val}). Original record is strictly preserved; sensitivity analysis demonstrates impact on metric."
                }

        return {
            "x_column": x_col,
            "y_column": y_col,
            "aggregation": agg_func_lower,
            "data": records,
            "provenance": prov,
            "filtered_rows": len(filtered_df),
            "total_groups": total_groups,
            "dataset_total": dataset_row_total,
            "dataset_mean": dataset_row_mean,
            "grouped_mean": grouped_mean,
            "top_n_sum": top_n_sum,
            "top_n_avg": top_n_avg,
            "anomaly_diagnostics": anomaly_diagnostics,
        }

    @classmethod
    def compute_correlations(cls, df: pd.DataFrame, columns: Optional[List[str]] = None) -> Dict[str, Any]:
        """Calculates Pearson correlation matrix for numeric columns with dual list and dictionary representations."""
        num_df = df.select_dtypes(include=[np.number])
        if columns:
            valid_cols = [c for c in columns if c in num_df.columns]
            num_df = num_df[valid_cols]

        if len(num_df.columns) < 2:
            return {
                "columns": [],
                "matrix": [],
                "correlation_matrix": {},
                "matrix_dict": {},
                "calculation_status": "UNAVAILABLE",
                "unavailability_reason": "Insufficient continuous numeric dimensions (< 2 numeric columns) to compute Pearson correlation matrix.",
                "provenance": "Zero or insufficient (< 2) numeric columns available for correlation analysis.",
            }

        # Limit to max 12 columns for visual clarity
        target_cols = num_df.columns.tolist()[:12]
        corr_matrix = num_df[target_cols].corr().fillna(0.0)

        # Dictionary representation: {col_name: {other_col: float_val}}
        corr_dict: Dict[str, Dict[str, float]] = {
            col_name: {c: round(float(corr_matrix.loc[col_name, c]), 3) for c in target_cols}
            for col_name in target_cols
        }

        # List/row representation for tabular visualizers and legacy backward compatibility
        matrix_rows = []
        for col_name in target_cols:
            row_vals = [round(float(corr_matrix.loc[col_name, c]), 3) for c in target_cols]
            matrix_rows.append({"column": col_name, "values": row_vals})

        return {
            "columns": target_cols,
            "matrix": matrix_rows,
            "correlation_matrix": corr_dict,
            "matrix_dict": corr_dict,
            "calculation_status": "SUCCESS",
            "provenance": f"PEARSON_CORR across {len(target_cols)} numeric columns on {len(df)} rows",
        }

    @classmethod
    def validate_visualization_suitability(
        cls, df: pd.DataFrame, x_col: str, y_col: Optional[str] = None, chart_type: str = "BAR"
    ) -> Dict[str, Any]:
        """Validates whether a requested chart type and column pairing is analytically suitable."""
        total_rows = len(df)
        if x_col not in df.columns:
            return {"is_suitable": False, "reason": f"Column '{x_col}' does not exist."}

        x_series = df[x_col]
        x_cardinality = x_series.nunique(dropna=True)
        is_id = (
            x_col.lower().endswith("_id")
            or x_col.lower() == "id"
            or (x_cardinality == total_rows and total_rows > 20)
        )

        if chart_type in ("BAR", "DONUT", "PIE"):
            if is_id:
                return {
                    "is_suitable": False,
                    "reason": f"'{x_col}' appears to be a unique identifier (cardinality {x_cardinality}/{total_rows}). Identifiers are record-level keys, not meaningful analytical categories for aggregation.",
                    "suggestion": "Select a categorical segment or view records in tabular format."
                }
            if x_cardinality > 50:
                return {
                    "is_suitable": True,
                    "has_warning": True,
                    "warning": f"Column '{x_col}' has high cardinality ({x_cardinality} distinct values). Chart will truncate to top 20 slices."
                }

        if chart_type == "HISTOGRAM":
            if not pd.api.types.is_numeric_dtype(x_series):
                return {
                    "is_suitable": False,
                    "reason": f"Histogram requires a continuous numeric variable, but '{x_col}' is categorical/text.",
                    "suggestion": "Use a Bar Chart for category frequencies."
                }

        return {"is_suitable": True, "has_warning": False}

    @classmethod
    def recommend_visualizations(cls, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Recommends Power BI-style charts tailored to dataset topology and semantic column types."""
        recs = []
        total_rows = len(df)
        
        # Identify unique identifiers to avoid recommending them as grouping keys or numerical measures
        def is_id_col(col_name: str, s: pd.Series) -> bool:
            c_low = col_name.lower()
            if (
                c_low.endswith("_id")
                or c_low == "id"
                or "identifier" in c_low
                or "guid" in c_low
                or "uuid" in c_low
                or c_low.startswith("id_")
            ):
                return True
            n_unq = s.nunique(dropna=True)
            if n_unq >= 0.8 * total_rows and total_rows > 20:
                return True
            return False

        all_num_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        num_cols = [c for c in all_num_cols if not is_id_col(c, df[c])]

        cat_cols = df.select_dtypes(include=["object", "category", "bool", "string"]).columns.tolist()
        sensible_cat_cols = [c for c in cat_cols if not is_id_col(c, df[c])]
        cat_candidates = sensible_cat_cols if sensible_cat_cols else [c for c in cat_cols if not is_id_col(c, df[c])]
        if not cat_candidates and cat_cols:
            cat_candidates = cat_cols

        # Identify genuine temporal / date columns (never treat numeric interval columns like tenure_months as date)
        date_cols = []
        for c in df.columns:
            if is_id_col(c, df[c]):
                continue
            c_low = c.lower()
            if pd.api.types.is_datetime64_any_dtype(df[c]):
                date_cols.append(c)
            elif any(t in c_low for t in ["date", "timestamp", "datetime"]):
                date_cols.append(c)
            elif c_low in ("order_date", "signup_date", "created_at", "updated_at", "trans_date", "event_time"):
                date_cols.append(c)
            elif not pd.api.types.is_numeric_dtype(df[c]) and any(t in c_low for t in ["month", "quarter", "year"]):
                date_cols.append(c)

        # 1. Time-Series Line Chart ONLY if genuine temporal date column exists and x != y
        if date_cols and num_cols:
            d_col = date_cols[0]
            meas_y = next((c for c in num_cols if c != d_col), None)
            if meas_y and d_col != meas_y:
                recs.append({
                    "chart_id": "chart_time_series",
                    "title": f"{meas_y.replace('_', ' ').title()} Trend Over Time",
                    "chart_type": "LINE",
                    "x_column": d_col,
                    "y_column": meas_y,
                    "aggregation": "mean",
                    "rationale": f"Temporal progression of {meas_y} across chronological intervals ({d_col}).",
                })

        # 2. Ranked Bar Chart: Meaningful Categorical X + Main Numeric Y (x != y)
        if cat_candidates and num_cols:
            cat_x = cat_candidates[0]
            meas_y = next((c for c in num_cols if c != cat_x), num_cols[0])
            if cat_x != meas_y:
                agg = "sum" if any(w in meas_y.lower() for w in ["amount", "revenue", "sales", "price", "charges", "spend"]) else "mean"
                recs.append({
                    "chart_id": "chart_bar_breakdown",
                    "title": f"{agg.upper()} of {meas_y.replace('_', ' ').title()} by {cat_x.replace('_', ' ').title()}",
                    "chart_type": "BAR",
                    "x_column": cat_x,
                    "y_column": meas_y,
                    "aggregation": agg,
                    "rationale": f"Evaluates segment-level differences in {meas_y} across {cat_x} categories.",
                })

        # 3. Numeric Distribution Histogram
        if num_cols:
            prim_num = num_cols[0]
            recs.append({
                "chart_id": "chart_distribution",
                "title": f"Distribution of {prim_num.replace('_', ' ').title()}",
                "chart_type": "HISTOGRAM",
                "x_column": prim_num,
                "y_column": "COUNT",
                "aggregation": "count",
                "rationale": f"Displays statistical spread, variance, and anomaly concentration for {prim_num}.",
            })

        # 4. Proportional Donut Share
        if cat_candidates:
            cat_share = cat_candidates[0]
            recs.append({
                "chart_id": "chart_category_share",
                "title": f"Volume Breakdown by {cat_share.replace('_', ' ').title()}",
                "chart_type": "DONUT",
                "x_column": cat_share,
                "y_column": "COUNT",
                "aggregation": "count",
                "rationale": f"Visualizes proportional contribution across {cat_share} segments.",
            })

        # 5. Scatter Plot: Numeric vs Numeric (strictly x != y)
        if len(num_cols) >= 2:
            x_num = num_cols[0]
            y_num = num_cols[1]
            if x_num != y_num:
                recs.append({
                    "chart_id": "chart_scatter_corr",
                    "title": f"{y_num.replace('_', ' ').title()} vs {x_num.replace('_', ' ').title()} Correlation",
                    "chart_type": "SCATTER",
                    "x_column": x_num,
                    "y_column": y_num,
                    "aggregation": "none",
                    "rationale": f"Evaluates bivariate relationship and clustering between {x_num} and {y_num}.",
                })

        return recs

    @classmethod
    def compute_distribution_metrics(cls, df: pd.DataFrame, col: str) -> Dict[str, Any]:
        """Calculates rich distribution parameters (median, IQR, std dev, skewness, histogram bins)."""
        if col not in df.columns:
            raise KeyError(f"Column '{col}' does not exist in dataset")

        series = pd.to_numeric(df[col], errors="coerce").dropna()
        if len(series) == 0:
            return {"column": col, "count": 0, "status": "EMPTY"}

        q25 = float(series.quantile(0.25))
        q75 = float(series.quantile(0.75))
        iqr = float(q75 - q25)
        mean_v = float(series.mean())
        median_v = float(series.median())
        std_v = float(series.std()) if len(series) > 1 else 0.0
        min_v = float(series.min())
        max_v = float(series.max())
        skew_v = float(series.skew()) if len(series) > 2 else 0.0

        # Histogram bins
        n_bins = min(10, max(3, series.nunique()))
        counts, bin_edges = np.histogram(series, bins=n_bins)
        bins_data = []
        for i in range(len(counts)):
            bins_data.append({
                "bin_start": round(float(bin_edges[i]), 2),
                "bin_end": round(float(bin_edges[i+1]), 2),
                "label": f"{bin_edges[i]:.1f} - {bin_edges[i+1]:.1f}",
                "count": int(counts[i])
            })

        return {
            "column": col,
            "count": int(len(series)),
            "mean": round(mean_v, 2),
            "median": round(median_v, 2),
            "std_dev": round(std_v, 2),
            "min": round(min_v, 2),
            "max": round(max_v, 2),
            "q25": round(q25, 2),
            "q75": round(q75, 2),
            "iqr": round(iqr, 2),
            "skewness": round(skew_v, 3),
            "bins": bins_data,
            "is_skewed": abs(skew_v) > 0.75
        }

    @classmethod
    def compute_group_comparison(
        cls, df: pd.DataFrame, group_col: str, metric_col: str
    ) -> Dict[str, Any]:
        """Calculates comparative group statistics including medians, means, variances, and ANOVA/effect size."""
        if group_col not in df.columns or metric_col not in df.columns:
            raise KeyError(f"Columns '{group_col}' and/or '{metric_col}' do not exist.")

        clean_df = df[[group_col, metric_col]].copy()
        clean_df[metric_col] = pd.to_numeric(clean_df[metric_col], errors="coerce")
        clean_df = clean_df.dropna()

        groups = clean_df.groupby(group_col)
        group_summaries = []
        group_arrays = []

        for name, g in groups:
            s = g[metric_col]
            if len(s) == 0:
                continue
            group_arrays.append(s.values)
            q25 = float(s.quantile(0.25))
            q75 = float(s.quantile(0.75))
            group_summaries.append({
                "group": str(name),
                "count": int(len(s)),
                "mean": round(float(s.mean()), 2),
                "median": round(float(s.median()), 2),
                "std_dev": round(float(s.std()), 2) if len(s) > 1 else 0.0,
                "q25": round(q25, 2),
                "q75": round(q75, 2),
                "iqr": round(float(q75 - q25), 2)
            })

        # Order groups by count descending
        group_summaries.sort(key=lambda x: x["count"], reverse=True)

        # Statistical test (ANOVA F-statistic if >= 2 groups)
        f_stat = None
        p_val = None
        effect_size = None
        test_method = "ANOVA_ONE_WAY"

        try:
            from scipy import stats
            if len(group_arrays) >= 2 and all(len(arr) >= 2 for arr in group_arrays):
                stat_res = stats.f_oneway(*group_arrays)
                f_stat = round(float(stat_res.statistic), 3) if not np.isnan(stat_res.statistic) else None
                p_val = round(float(stat_res.pvalue), 5) if not np.isnan(stat_res.pvalue) else None

                # Calculate Cohen's d between the two largest cohorts
                if len(group_summaries) >= 2:
                    m1 = group_summaries[0]["mean"]
                    m2 = group_summaries[1]["mean"]
                    s1 = group_summaries[0]["std_dev"]
                    s2 = group_summaries[1]["std_dev"]
                    n1 = group_summaries[0]["count"]
                    n2 = group_summaries[1]["count"]
                    pooled_sd = np.sqrt(((n1 - 1) * s1**2 + (n2 - 1) * s2**2) / max(1, n1 + n2 - 2))
                    if pooled_sd > 0:
                        effect_size = round(float(abs(m1 - m2) / pooled_sd), 3)
        except Exception:
            pass

        return {
            "group_column": group_col,
            "metric_column": metric_col,
            "total_groups": len(group_summaries),
            "groups": group_summaries,
            "f_statistic": f_stat,
            "p_value": p_val,
            "effect_size_cohen_d": effect_size,
            "test_method": test_method,
            "is_significant": p_val is not None and p_val < 0.05
        }

    @classmethod
    def detect_numerical_outliers(
        cls, df: pd.DataFrame, target_cols: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Detects genuine statistical outliers in continuous numerical columns using Tukey's 1.5x IQR rule.
        Strictly excludes binary/boolean indicator columns ({0, 1} or <= 2 unique values) and identifier columns.
        Identifies exact record IDs, values, and boundary violations.
        """
        detected: List[Dict[str, Any]] = []
        id_col = next((c for c in df.columns if c.lower() in ("customer_id", "id", "user_id")), None)

        cols_to_check = target_cols or df.select_dtypes(include=[np.number]).columns.tolist()

        for col in cols_to_check:
            if col not in df.columns:
                continue

            # Skip identifier columns
            if col.lower().endswith(("_id", "id", "uuid")):
                continue

            series = pd.to_numeric(df[col], errors="coerce").dropna()
            if len(series) < 10:
                continue

            # Strictly skip binary or indicator columns (never classify 0 or 1 as outliers)
            unique_vals = set(series.unique())
            if unique_vals.issubset({0, 1, 0.0, 1.0}) or len(unique_vals) <= 2:
                continue

            q25 = float(series.quantile(0.25))
            q75 = float(series.quantile(0.75))
            iqr = q75 - q25

            if iqr <= 0:
                continue

            lower_bound = q25 - 1.5 * iqr
            upper_bound = q75 + 1.5 * iqr

            outlier_mask = (series < lower_bound) | (series > upper_bound)
            outlier_indices = series[outlier_mask].index

            if len(outlier_indices) > 0:
                records = []
                for idx in outlier_indices[:10]:
                    rec_id = str(df.loc[idx, id_col]) if id_col and id_col in df.columns else str(idx)
                    val = float(series.loc[idx])
                    records.append({
                        "index": int(idx),
                        "record_id": rec_id,
                        "value": val,
                        "direction": "HIGH" if val > upper_bound else "LOW",
                    })

                detected.append({
                    "column": col,
                    "outlier_count": int(len(outlier_indices)),
                    "q25": round(q25, 2),
                    "q75": round(q75, 2),
                    "iqr": round(iqr, 2),
                    "lower_bound": round(lower_bound, 2),
                    "upper_bound": round(upper_bound, 2),
                    "min_outlier": round(float(series[outlier_mask].min()), 2),
                    "max_outlier": round(float(series[outlier_mask].max()), 2),
                    "outlier_records": records,
                    "sample_size": len(series)
                })

        return detected

    @classmethod
    def compute_chi_square_independence(
        cls, df: pd.DataFrame, cat_col: str, target_col: str
    ) -> Dict[str, Any]:
        """
        Computes Chi-square test of independence for categorical comparisons.
        Calculates group sample sizes, proportions, risk ratios, odds ratios, and confidence intervals.
        """
        from scipy import stats

        clean_df = df[[cat_col, target_col]].dropna()
        ct = pd.crosstab(clean_df[cat_col], clean_df[target_col])

        chi2_val, p_val, dof, expected_matrix = stats.chi2_contingency(ct)
        min_expected_freq = round(float(np.min(expected_matrix)), 4)
        cochrans_rule_satisfied = bool(min_expected_freq >= 5.0)

        # Calculate cohort breakdown
        cohorts = []
        is_binary_target = len(ct.columns) == 2
        pos_col = ct.columns[-1]  # positive class (typically 1)
        neg_col = ct.columns[0]   # negative class (typically 0)

        for cat_name, row in ct.iterrows():
            total_n = int(row.sum())
            pos_n = int(row[pos_col]) if pos_col in row else 0
            neg_n = int(row[neg_col]) if neg_col in row else (total_n - pos_n)
            rate = float(pos_n / max(1, total_n))
            cohorts.append({
                "cohort": str(cat_name),
                "total_n": total_n,
                "positive_n": pos_n,
                "negative_n": neg_n,
                "rate": round(rate, 4),
                "rate_pct": round(rate * 100, 2)
            })

        cohorts.sort(key=lambda x: x["rate"], reverse=True)

        # Exact Uncorrected & Continuity-Corrected Risk Ratio & Odds Ratio
        risk_ratio = None
        risk_ratio_95_ci = None
        odds_ratio = None
        odds_ratio_95_ci = None
        risk_ratio_continuity_corrected = None
        risk_ratio_cc_95_ci = None
        odds_ratio_continuity_corrected = None
        odds_ratio_cc_95_ci = None
        rate_delta_pp = None

        if is_binary_target and len(cohorts) >= 2:
            high_c = cohorts[0]
            low_c = cohorts[-1]
            rate_delta_pp = round((high_c["rate"] - low_c["rate"]) * 100, 2)

            a = high_c["positive_n"]
            b = high_c["negative_n"]
            c = low_c["positive_n"]
            d = low_c["negative_n"]
            n1 = high_c["total_n"]
            n2 = low_c["total_n"]

            # 1. Uncorrected Odds Ratio: (a * d) / (b * c)
            if b * c > 0:
                raw_or = (a * d) / (b * c)
                odds_ratio = round(float(raw_or), 4)
                # Woolf log-SE
                if a > 0 and b > 0 and c > 0 and d > 0:
                    se_ln_or = np.sqrt(1.0 / a + 1.0 / b + 1.0 / c + 1.0 / d)
                    or_ci_low = round(float(np.exp(np.log(raw_or) - 1.95996 * se_ln_or)), 4)
                    or_ci_high = round(float(np.exp(np.log(raw_or) + 1.95996 * se_ln_or)), 4)
                    odds_ratio_95_ci = [or_ci_low, or_ci_high]

            # 2. Uncorrected Risk Ratio: (a / n1) / (c / n2)
            if c > 0 and n1 > 0 and n2 > 0:
                raw_rr = (a / n1) / (c / n2)
                risk_ratio = round(float(raw_rr), 4)
                if a > 0 and c > 0:
                    se_ln_rr = np.sqrt(1.0 / a - 1.0 / n1 + 1.0 / c - 1.0 / n2)
                    rr_ci_low = round(float(np.exp(np.log(raw_rr) - 1.95996 * se_ln_rr)), 4)
                    rr_ci_high = round(float(np.exp(np.log(raw_rr) + 1.95996 * se_ln_rr)), 4)
                    risk_ratio_95_ci = [rr_ci_low, rr_ci_high]

            # 3. Haldane-Anscombe Continuity-Corrected Estimates (+0.5 to all cells)
            a_cc, b_cc, c_cc, d_cc = a + 0.5, b + 0.5, c + 0.5, d + 0.5
            n1_cc, n2_cc = n1 + 1.0, n2 + 1.0
            
            raw_or_cc = (a_cc * d_cc) / (b_cc * c_cc)
            odds_ratio_continuity_corrected = round(float(raw_or_cc), 4)
            se_ln_or_cc = np.sqrt(1.0 / a_cc + 1.0 / b_cc + 1.0 / c_cc + 1.0 / d_cc)
            odds_ratio_cc_95_ci = [
                round(float(np.exp(np.log(raw_or_cc) - 1.95996 * se_ln_or_cc)), 4),
                round(float(np.exp(np.log(raw_or_cc) + 1.95996 * se_ln_or_cc)), 4)
            ]

            raw_rr_cc = (a_cc / n1_cc) / (c_cc / n2_cc)
            risk_ratio_continuity_corrected = round(float(raw_rr_cc), 4)
            se_ln_rr_cc = np.sqrt(1.0 / a_cc - 1.0 / n1_cc + 1.0 / c_cc - 1.0 / n2_cc)
            risk_ratio_cc_95_ci = [
                round(float(np.exp(np.log(raw_rr_cc) - 1.95996 * se_ln_rr_cc)), 4),
                round(float(np.exp(np.log(raw_rr_cc) + 1.95996 * se_ln_rr_cc)), 4)
            ]

        # Cramer's V effect size
        n_total = len(clean_df)
        min_dim = min(ct.shape[0] - 1, ct.shape[1] - 1)
        cramers_v = round(float(np.sqrt(chi2_val / (n_total * max(1, min_dim)))), 4) if min_dim > 0 else 0.0

        return {
            "test_method": "CHI_SQUARE_INDEPENDENCE",
            "cat_column": cat_col,
            "target_column": target_col,
            "total_sample_size": n_total,
            "contingency_table": ct.to_dict(),
            "expected_frequencies": expected_matrix.tolist(),
            "min_expected_frequency": min_expected_freq,
            "cochrans_rule_satisfied": cochrans_rule_satisfied,
            "chi2_statistic": round(float(chi2_val), 4),
            "p_value": float(p_val),
            "degrees_of_freedom": int(dof),
            "cramers_v": cramers_v,
            "cohorts": cohorts,
            "rate_delta_pp": rate_delta_pp,
            "risk_ratio": risk_ratio,
            "risk_ratio_95_ci": risk_ratio_95_ci,
            "odds_ratio": odds_ratio,
            "odds_ratio_95_ci": odds_ratio_95_ci,
            "risk_ratio_continuity_corrected": risk_ratio_continuity_corrected,
            "risk_ratio_cc_95_ci": risk_ratio_cc_95_ci,
            "odds_ratio_continuity_corrected": odds_ratio_continuity_corrected,
            "odds_ratio_cc_95_ci": odds_ratio_cc_95_ci,
            "haldane_odds_ratio": odds_ratio_continuity_corrected,
            "haldane_risk_ratio": risk_ratio_continuity_corrected,
            "is_significant": bool(p_val < 0.05)
        }

    @classmethod
    def compute_bivariate_significance(
        cls, df: pd.DataFrame, num_col: str, binary_col: str
    ) -> Dict[str, Any]:
        """
        Computes point-biserial correlation, Cohen's d, Welch's t-test, and Mann-Whitney U test.
        Distinguishes statistical significance from practical effect size.
        """
        from scipy import stats

        clean_df = df[[num_col, binary_col]].dropna()
        num_s = pd.to_numeric(clean_df[num_col], errors="coerce")
        bin_s = pd.to_numeric(clean_df[binary_col], errors="coerce")
        valid_mask = num_s.notna() & bin_s.notna()
        clean_df = clean_df[valid_mask]
        num_s = num_s[valid_mask]
        bin_s = bin_s[valid_mask]

        n_total = len(clean_df)
        g1 = num_s[bin_s == 1]
        g0 = num_s[bin_s == 0]

        n1 = len(g1)
        n0 = len(g0)

        m1 = round(float(g1.mean()), 2) if n1 > 0 else 0.0
        m0 = round(float(g0.mean()), 2) if n0 > 0 else 0.0
        s1 = round(float(g1.std()), 2) if n1 > 1 else 0.0
        s0 = round(float(g0.std()), 2) if n0 > 1 else 0.0

        # Cohen's d
        pooled_sd = np.sqrt(((n1 - 1) * s1**2 + (n0 - 1) * s0**2) / max(1, n1 + n0 - 2))
        cohen_d = round(float(abs(m1 - m0) / pooled_sd), 3) if pooled_sd > 0 else 0.0

        # Point-biserial correlation
        r_pb, p_pb = stats.pointbiserialr(bin_s, num_s)
        r_pb = round(float(r_pb), 3) if not np.isnan(r_pb) else 0.0
        p_pb = float(p_pb) if not np.isnan(p_pb) else 1.0

        # Fisher z 95% Confidence Interval for correlation (clipped to avoid arctanh infinity)
        r_clipped = float(np.clip(r_pb, -0.999, 0.999))
        z = np.arctanh(r_clipped)
        se_z = 1.0 / np.sqrt(max(1, n_total - 3))
        r_ci_lower = round(float(np.tanh(z - 1.96 * se_z)), 3)
        r_ci_upper = round(float(np.tanh(z + 1.96 * se_z)), 3)

        # Welch's two-sample t-test (handles unequal variances)
        t_stat, p_t = stats.ttest_ind(g1, g0, equal_var=False)

        # Non-parametric Mann-Whitney U test (handles skewness/counts)
        u_stat_1_0, p_u = stats.mannwhitneyu(g1, g0, alternative="two-sided")
        u_stat_0_1, _ = stats.mannwhitneyu(g0, g1, alternative="two-sided")

        return {
            "test_method": "BIVARIATE_SIGNIFICANCE_BATTERY",
            "predictor_column": num_col,
            "target_column": binary_col,
            "total_sample_size": n_total,
            "group_1_count": n1,
            "group_0_count": n0,
            "group_1_mean": m1,
            "group_0_mean": m0,
            "group_1_std": s1,
            "group_0_std": s0,
            "mean_delta_1_minus_0": round(m1 - m0, 4),
            "mean_delta_0_minus_1": round(m0 - m1, 4),
            "subtraction_convention": "Primary: Group 1 (Churn=1) minus Group 0 (Churn=0); Reversed: Group 0 minus Group 1",
            "cohens_d": cohen_d,
            "point_biserial_r": r_pb,
            "point_biserial_p_value": p_pb,
            "correlation_95_ci": [r_ci_lower, r_ci_upper],
            "welch_t_statistic": round(float(t_stat), 4) if not np.isnan(t_stat) else None,
            "welch_t_statistic_reversed": round(float(-t_stat), 4) if not np.isnan(t_stat) else None,
            "welch_p_value": float(p_t) if not np.isnan(p_t) else 1.0,
            "mann_whitney_u": round(float(u_stat_1_0), 1) if not np.isnan(u_stat_1_0) else None,
            "mann_whitney_u_reversed": round(float(u_stat_0_1), 1) if not np.isnan(u_stat_0_1) else None,
            "mann_whitney_p_value": float(p_u) if not np.isnan(p_u) else 1.0,
            "is_statistically_significant": bool(p_pb < 0.05),
            "practical_significance": "STRONG" if cohen_d >= 0.8 else ("MODERATE" if cohen_d >= 0.5 else ("WEAK" if cohen_d >= 0.2 else "NEGLIGIBLE"))
        }

    @classmethod
    def compute_outlier_sensitivity(
        cls, df: pd.DataFrame, outlier_col: str, target_col: Optional[str] = None, group_col: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Conducts non-destructive outlier sensitivity analysis.
        Strictly preserves original DataFrame and compares metrics with and without identified outliers.
        """
        from scipy import stats

        outlier_info = cls.detect_numerical_outliers(df, target_cols=[outlier_col])
        if not outlier_info:
            return {"column": outlier_col, "has_outliers": False, "finding_robust": True}

        info = outlier_info[0]
        s = pd.to_numeric(df[outlier_col], errors="coerce")
        clean_mask = (s >= info["lower_bound"]) & (s <= info["upper_bound"])

        full_n = len(df)
        trimmed_n = int(clean_mask.sum())
        excluded_n = full_n - trimmed_n

        full_mean = round(float(s.mean()), 2)
        trimmed_mean = round(float(s[clean_mask].mean()), 2)
        mean_delta = round(abs(full_mean - trimmed_mean), 2)

        corr_full = None
        corr_trimmed = None
        corr_delta = None

        if target_col and target_col in df.columns:
            target_s = pd.to_numeric(df[target_col], errors="coerce")
            valid_full = s.notna() & target_s.notna()
            r_full, _ = stats.pearsonr(s[valid_full], target_s[valid_full])
            corr_full = round(float(r_full), 3)

            valid_trimmed = clean_mask & s.notna() & target_s.notna()
            r_trimmed, _ = stats.pearsonr(s[valid_trimmed], target_s[valid_trimmed])
            corr_trimmed = round(float(r_trimmed), 3)
            corr_delta = round(abs(corr_full - corr_trimmed), 3)

        # Check finding robustness: does direction or primary significance change?
        is_robust = True
        if corr_full is not None and corr_trimmed is not None:
            # If sign is preserved and displacement is within 0.25, direction of finding is robust
            is_robust = bool((np.sign(corr_full) == np.sign(corr_trimmed)) and (corr_delta < 0.25))

        return {
            "test_method": "TUKEY_IQR_OUTLIER_SENSITIVITY",
            "outlier_column": outlier_col,
            "target_column": target_col,
            "has_outliers": True,
            "total_records": full_n,
            "trimmed_records": trimmed_n,
            "excluded_count": excluded_n,
            "excluded_records": info.get("outlier_records", []),
            "iqr_bounds": {"lower": info["lower_bound"], "upper": info["upper_bound"]},
            "full_mean": full_mean,
            "trimmed_mean": trimmed_mean,
            "mean_delta": mean_delta,
            "full_correlation": corr_full,
            "trimmed_correlation": corr_trimmed,
            "correlation_delta": corr_delta,
            "finding_robust": is_robust,
            "original_dataset_preserved": True,
            "exclusion_reason": f"Values exceeded Tukey 1.5x IQR upper threshold ({info['upper_bound']})."
        }

