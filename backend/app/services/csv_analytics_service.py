"""
AURA CSV Analytics Service

Provides structured CSV parsing, column type detection, data quality diagnostics,
statistical baseline calculation, explainable anomaly candidate discovery,
and integration with the core incident investigation workflow.
"""
import csv
import io
import math
import re
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple


class CSVAnalyticsService:
    """Analytical service processing uploaded financial and enterprise CSV datasets."""

    MAX_SAFE_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB

    @staticmethod
    def _infer_column_type(values: List[str]) -> str:
        """Infers the most specific column data type from non-empty sample values."""
        non_empty = [v.strip() for v in values if v and v.strip()]
        if not non_empty:
            return "EMPTY"

        # Check boolean
        bool_vals = {"true", "false", "yes", "no", "0", "1"}
        if all(v.lower() in bool_vals for v in non_empty):
            return "BOOLEAN"

        # Check integer
        is_int = True
        for v in non_empty:
            cleaned = v.replace(",", "")
            if not (cleaned.isdigit() or (cleaned.startswith("-") and cleaned[1:].isdigit())):
                is_int = False
                break
        if is_int:
            return "INTEGER"

        # Check float/currency
        is_float = True
        for v in non_empty:
            cleaned = v.replace("₹", "").replace("$", "").replace("€", "").replace("£", "").replace(",", "").strip()
            try:
                float(cleaned)
            except ValueError:
                is_float = False
                break
        if is_float:
            return "FLOAT"

        # Check datetime
        date_patterns = [
            r"^\d{4}-\d{2}-\d{2}",
            r"^\d{2}/\d{2}/\d{4}",
            r"^\d{2}-\d{2}-\d{4}",
            r"^\d{4}/\d{2}/\d{2}",
        ]
        if all(any(re.match(p, v) for p in date_patterns) for v in non_empty):
            return "DATETIME"

        # Categorical vs General String
        unique_count = len(set(non_empty))
        if len(non_empty) >= 10 and unique_count <= max(5, len(non_empty) * 0.2):
            return "CATEGORICAL"

        return "STRING"

    @classmethod
    def analyze_csv(cls, content_bytes: bytes, filename: str = "dataset.csv") -> Dict[str, Any]:
        """Parses CSV bytes, detects schema, computes data quality diagnostics,

        calculates statistical baselines, and generates explainable anomaly candidates.
        """
        if len(content_bytes) > cls.MAX_SAFE_FILE_SIZE_BYTES:
            raise ValueError(f"File size exceeds maximum allowed limit of {cls.MAX_SAFE_FILE_SIZE_BYTES // (1024 * 1024)}MB.")

        try:
            decoded = content_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                decoded = content_bytes.decode("utf-8")
            except UnicodeDecodeError:
                decoded = content_bytes.decode("latin-1", errors="replace")

        # Strip null bytes or control characters for safety
        decoded = decoded.replace("\x00", "")

        stream = io.StringIO(decoded)
        reader = csv.DictReader(stream)
        fieldnames = [f.strip() for f in (reader.fieldnames or []) if f and f.strip()]

        if not fieldnames:
            return {
                "filename": filename,
                "schema_info": {"columns": [], "detected_schema_type": "EMPTY_OR_INVALID"},
                "data_quality": {
                    "total_rows": 0,
                    "total_columns": 0,
                    "duplicate_rows": 0,
                    "quality_score_pct": 0.0,
                    "validation_warnings": ["The uploaded file contains no valid CSV headers or columns."]
                },
                "analytics": {"observed_facts": {}, "calculated_statistics": {}, "candidates": []},
                "candidates": [],
                "sample_records": []
            }

        rows: List[Dict[str, Any]] = []
        missing_counts: Dict[str, int] = {f: 0 for f in fieldnames}
        col_values: Dict[str, List[str]] = {f: [] for f in fieldnames}

        for raw_row in reader:
            clean_row = {}
            for k in fieldnames:
                raw_val = raw_row.get(k)
                val = str(raw_val).strip() if raw_val is not None else ""
                if not val:
                    missing_counts[k] += 1
                clean_row[k] = val
                col_values[k].append(val)
            rows.append(clean_row)

        total_rows = len(rows)
        total_cols = len(fieldnames)

        # 1. Column Profiles & Type Detection
        column_profiles = {}
        for col in fieldnames:
            col_type = cls._infer_column_type(col_values[col])
            m_count = missing_counts[col]
            m_pct = round((m_count / max(1, total_rows)) * 100.0, 1)
            column_profiles[col] = {
                "type": col_type,
                "missing_count": m_count,
                "missing_pct": m_pct,
                "unique_values_count": len(set(col_values[col])),
                "sample_values": [v for v in col_values[col] if v][:3]
            }

        # 2. Schema Classification
        lowercase_fields = [f.lower() for f in fieldnames]
        has_amount = any("amount" in f or "value" in f or "balance" in f or "debit" in f or "credit" in f for f in lowercase_fields)
        has_txn_id = any("transaction" in f or "txn" in f or "reference" in f for f in lowercase_fields)
        has_timestamp = any("time" in f or "date" in f for f in lowercase_fields)
        has_beneficiary = any("beneficiary" in f or "merchant" in f or "receiver" in f or "destination" in f or "to" in f for f in lowercase_fields)
        has_account = any("account" in f or "acc" in f or "user" in f or "customer" in f for f in lowercase_fields)
        has_status = any("status" in f or "flag" in f or "state" in f or "result" in f for f in lowercase_fields)

        if has_amount and (has_txn_id or has_account or has_beneficiary):
            schema_type = "FINANCIAL_TRANSACTIONS"
        elif any("ip" in f or "event" in f or "log" in f or "action" in f for f in lowercase_fields):
            schema_type = "SECURITY_AUDIT_LOG"
        else:
            schema_type = "GENERIC_DATASET"

        amount_col = next((f for f in fieldnames if any(k in f.lower() for k in ("amount", "value", "debit", "sum"))), None)
        timestamp_col = next((f for f in fieldnames if any(k in f.lower() for k in ("time", "date", "timestamp"))), None)
        status_col = next((f for f in fieldnames if any(k in f.lower() for k in ("status", "flag", "label", "state", "result", "risk", "score"))), None)
        beneficiary_col = next((f for f in fieldnames if any(k in f.lower() for k in ("beneficiary", "merchant", "destination", "receiver"))), None)
        account_col = next((f for f in fieldnames if any(k in f.lower() for k in ("account", "acc", "user", "customer", "entity", "ip"))), None)
        id_col = next((f for f in fieldnames if any(k in f.lower() for k in ("id", "transaction", "txn", "reference"))), None)

        schema_info = {
            "columns": fieldnames,
            "detected_schema_type": schema_type,
            "column_profiles": column_profiles,
            "inferred_columns": {col: profile["type"] for col, profile in column_profiles.items()},
            "primary_key_column": id_col,
            "amount_column": amount_col,
            "entity_column": account_col,
            "timestamp_column": timestamp_col,
            "has_amount": has_amount,
            "has_timestamp": has_timestamp,
            "has_beneficiary": has_beneficiary,
            "has_account": has_account,
            "has_status": has_status
        }

        # 3. Data Quality Diagnostics & Warnings
        seen_rows = set()
        duplicate_count = 0
        for r in rows:
            row_tuple = tuple(sorted(r.items()))
            if row_tuple in seen_rows:
                duplicate_count += 1
            else:
                seen_rows.add(row_tuple)

        validation_warnings: List[str] = []
        if total_rows == 0:
            validation_warnings.append("Dataset contains headers but 0 data rows.")
        if duplicate_count > 0:
            validation_warnings.append(f"Detected {duplicate_count} duplicate record(s) ({round(duplicate_count/max(1, total_rows)*100, 1)}% of dataset).")

        high_missing_cols = [col for col, m_cnt in missing_counts.items() if (m_cnt / max(1, total_rows)) > 0.25]
        if high_missing_cols:
            validation_warnings.append(f"High missing values (>25%) in columns: {', '.join(high_missing_cols)}.")

        if not has_timestamp:
            validation_warnings.append("No timestamp field detected; temporal velocity and trend analysis are unavailable.")
        if not has_amount and schema_type == "FINANCIAL_TRANSACTIONS":
            validation_warnings.append("No numeric transaction amount column identified.")

        total_cells = max(1, total_rows * total_cols)
        total_missing = sum(missing_counts.values())
        quality_score = max(0.0, round(100.0 - (total_missing / total_cells * 100.0) - (duplicate_count / max(1, total_rows) * 10.0), 1))

        data_quality = {
            "total_rows": total_rows,
            "total_columns": total_cols,
            "duplicate_rows": duplicate_count,
            "duplicate_records_count": duplicate_count,
            "duplicate_rate_pct": round((duplicate_count / max(1, total_rows)) * 100.0, 1),
            "missing_values_per_column": missing_counts,
            "quality_score_pct": quality_score,
            "validation_warnings": validation_warnings
        }

        # 4. Statistical Baseline Computation

        amounts: List[float] = []
        amount_by_row: Dict[int, float] = {}

        for idx, r in enumerate(rows):
            if amount_col and r.get(amount_col):
                clean_str = r[amount_col].replace("₹", "").replace("$", "").replace("€", "").replace("£", "").replace(",", "").strip()
                try:
                    val = float(clean_str)
                    amounts.append(val)
                    amount_by_row[idx] = val
                except ValueError:
                    pass

        # Calculate robust statistics
        total_volume = sum(amounts) if amounts else 0.0
        mean_amount = total_volume / len(amounts) if amounts else 0.0
        max_amount = max(amounts) if amounts else 0.0
        min_amount = min(amounts) if amounts else 0.0

        std_dev = 0.0
        q1 = 0.0
        median = 0.0
        q3 = 0.0
        iqr = 0.0

        if len(amounts) >= 2:
            variance = sum((x - mean_amount) ** 2 for x in amounts) / (len(amounts) - 1)
            std_dev = math.sqrt(variance)
            sorted_amounts = sorted(amounts)
            n = len(sorted_amounts)
            median = sorted_amounts[n // 2]
            q1 = sorted_amounts[n // 4]
            q3 = sorted_amounts[(3 * n) // 4]
            iqr = q3 - q1

        # Temporal aggregations
        volume_over_time: Dict[str, float] = {}
        events_over_time: Dict[str, int] = {}
        if timestamp_col:
            for idx, r in enumerate(rows):
                raw_ts = r.get(timestamp_col, "")
                if raw_ts:
                    day_key = raw_ts[:10]  # YYYY-MM-DD
                    events_over_time[day_key] = events_over_time.get(day_key, 0) + 1
                    if idx in amount_by_row:
                        volume_over_time[day_key] = volume_over_time.get(day_key, 0.0) + amount_by_row[idx]

        # Categorical breakdown
        top_entities: List[Dict[str, Any]] = []
        target_group_col = beneficiary_col or account_col
        if target_group_col:
            entity_counts: Dict[str, int] = {}
            entity_volumes: Dict[str, float] = {}
            for idx, r in enumerate(rows):
                ent = r.get(target_group_col, "").strip()
                if ent:
                    entity_counts[ent] = entity_counts.get(ent, 0) + 1
                    if idx in amount_by_row:
                        entity_volumes[ent] = entity_volumes.get(ent, 0.0) + amount_by_row[idx]

            top_entities = sorted(
                [
                    {
                        "name": k,
                        "count": entity_counts[k],
                        "total_volume": round(entity_volumes.get(k, 0.0), 2)
                    }
                    for k in entity_counts
                ],
                key=lambda x: x["count"],
                reverse=True
            )[:5]

        # 5. Explainable Suspicious Candidate Discovery
        candidates: List[Dict[str, Any]] = []
        risk_keywords = {"suspicious", "unauthorized", "fraud", "malicious", "compromised", "failed", "blocked", "anomaly", "high_risk"}

        for idx, r in enumerate(rows):
            reasons = []
            score = 0.0
            row_amt = amount_by_row.get(idx)

            # Heuristic 1: Statistical amount outlier
            if row_amt is not None and len(amounts) >= 3 and std_dev > 0:
                z_score = (row_amt - mean_amount) / std_dev
                outlier_threshold = q3 + (1.5 * iqr) if iqr > 0 else (mean_amount + (2.0 * std_dev))
                if z_score >= 2.0 or (iqr > 0 and row_amt > outlier_threshold):
                    score += min(0.70, 0.45 + (0.1 * max(0.0, z_score - 1.5)))
                    reasons.append(
                        f"Amount of ₹{row_amt:,.2f} is a statistical outlier ({z_score:.1f}σ above mean of ₹{mean_amount:,.2f}; Q3 threshold: ₹{outlier_threshold:,.2f})"
                    )

            # Heuristic 2: Explicit risk status flag or numeric risk score
            if status_col and r.get(status_col):
                val_lower = r[status_col].lower()
                matched_kw = next((kw for kw in risk_keywords if kw in val_lower), None)
                is_high_num = False
                try:
                    num_val = float(r[status_col])
                    if num_val >= 0.7:
                        is_high_num = True
                except ValueError:
                    pass

                if matched_kw or is_high_num or val_lower in ("1", "true", "yes", "high", "critical"):
                    score += 0.40
                    reasons.append(f"Record explicitly tagged with elevated risk metric '{r[status_col]}'")

            # Heuristic 3: Duplicate transaction / high frequency entity
            entity_val = r.get(account_col or beneficiary_col, "")
            if entity_val and target_group_col and entity_counts.get(entity_val, 0) >= 3 and row_amt and row_amt >= mean_amount:
                score += 0.15
                reasons.append(f"Entity '{entity_val}' involved in multiple high-value activities ({entity_counts[entity_val]} occurrences)")

            if reasons:
                final_score = min(0.99, max(0.30, round(score, 2)))
                cand_id = f"CAND-{len(candidates) + 1:03d}"
                primary_id = r.get(id_col) if id_col and r.get(id_col) else f"ROW-{idx + 1}"
                affected_entity = r.get(account_col) or r.get(beneficiary_col) or "Unknown Entity"

                suggested_sev = "CRITICAL" if final_score >= 0.85 else ("HIGH" if final_score >= 0.65 else "MEDIUM")

                candidates.append({
                    "candidate_id": cand_id,
                    "row_index": idx + 1,  # 1-indexed for human readability
                    "primary_identifier": primary_id,
                    "affected_entity": affected_entity,
                    "amount": round(row_amt, 2) if row_amt is not None else None,
                    "timestamp": r.get(timestamp_col) if timestamp_col else None,
                    "anomaly_score": final_score,
                    "suggested_severity": suggested_sev,
                    "detection_reasons": reasons,
                    "supporting_records": [r],
                    "analysis_method": "STATISTICAL_ZSCORE_AND_HEURISTIC_CORRELATION",
                    "uncertainty_note": "Anomaly score reflects statistical deviation and rule triggering, not verified malice. Requires analyst confirmation."
                })

        # Sort candidates by anomaly score descending
        candidates.sort(key=lambda c: c["anomaly_score"], reverse=True)
        top_candidates = candidates[:10]

        # 6. Formulate Clear Operational Facts vs AI Interpretations
        observed_facts = {
            "total_records": total_rows,
            "total_rows": total_rows,
            "total_columns": total_cols,
            "analyzed_fields": fieldnames,
            "total_numeric_volume": round(total_volume, 2) if amounts else None,
            "observed_min_value": round(min_amount, 2) if amounts else None,
            "observed_max_value": round(max_amount, 2) if amounts else None,
            "observed_time_range": {
                "start": min(events_over_time.keys()) if events_over_time else None,
                "end": max(events_over_time.keys()) if events_over_time else None
            } if events_over_time else None
        }

        calculated_statistics = {
            "mean_value": round(mean_amount, 2) if amounts else None,
            "median_value": round(median, 2) if amounts else None,
            "standard_deviation": round(std_dev, 2) if amounts else None,
            "interquartile_range": round(iqr, 2) if amounts else None,
            "outlier_count": len(candidates)
        }

        ai_interpretations = {
            "pattern_summary": (
                f"Identified {len(candidates)} anomaly candidates within {total_rows} records based on statistical baselines and domain heuristics."
                if candidates else
                f"No significant statistical anomalies detected across {total_rows} records within baseline deviation thresholds."
            ),
            "investigation_recommendation": (
                "Review flagged candidate rows and verify underlying authorization before linking to an incident."
                if candidates else
                "Dataset appears healthy according to evaluated columns."
            ),
            "disclaimer": "Automated anomaly scores are probabilistic indicators and do not constitute confirmed security incidents."
        }

        analytics = {
            "observed_facts": observed_facts,
            "calculated_statistics": calculated_statistics,
            "ai_interpretations": ai_interpretations,
            "top_entities": top_entities,
            "volume_over_time": [{"date": k, "volume": round(v, 2)} for k, v in sorted(volume_over_time.items())[:10]],
            "events_over_time": [{"date": k, "count": v} for k, v in sorted(events_over_time.items())[:10]],
            "candidates_count": len(candidates),
            "kpis": {
                "total_transactions": total_rows,
                "total_volume": round(total_volume, 2),
                "flagged_count": len(candidates)
            },
            "high_value_anomalies_count": len(candidates)
        }

        return {
            "filename": filename,
            "schema_info": schema_info,
            "data_quality": data_quality,
            "analytics": analytics,
            "candidates": top_candidates,
            "sample_records": rows[:10]
        }

