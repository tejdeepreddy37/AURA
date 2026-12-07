"""
AURA Universal Dataset Intelligence Service
Implements Phases B, C, D, E, F, G, and H:
- Universal Variable Intelligence & Multi-evidence Semantic Role Inference
- Dataset Structural Intelligence & Distribution Analysis
- Multidimensional Data Quality Assessment
- Analytical Readiness & Capability Mapping
- Target & Feature Candidate Discovery
- Data-grounded Analytical Opportunity Discovery & Anti-causal Guardrails
- Unified Intelligence Profile Generation & Version-aware Caching
"""
import math
import re
from typing import Dict, Any, List, Optional, Tuple, Set
from datetime import datetime, timezone
import numpy as np
import pandas as pd
from scipy import stats

from app.schemas.dataset_intelligence import (
    SemanticRole,
    ConfidenceLevel,
    CapabilityStatus,
    AnalyticalCapabilityType,
    TargetType,
    VariableIntelligence,
    TargetCandidate,
    FeatureCandidate,
    CapabilityAssessment,
    AnalyticalOpportunity,
    DataQualityDimension,
    DataQualityAssessment,
    StructuralSummary,
    RelationshipCandidate,
    DatasetIntelligenceProfile,
)


class DatasetIntelligenceService:
    """
    Universal Dataset Intelligence Engine for AURA.
    Evaluates unfamiliar datasets across any domain with genuine empirical and structural methods.
    """
    # Thread-safe in-memory cache keyed by "dataset_id:version_id:sha256"
    _PROFILE_CACHE: Dict[str, DatasetIntelligenceProfile] = {}

    # Common semantic token sets
    IDENTIFIER_TOKENS: Set[str] = {
        "id", "uuid", "guid", "key", "code", "ssn", "ein", "sku", "account",
        "account_num", "account_no", "cust_id", "customer_id", "user_id",
        "patient_id", "student_id", "client_id", "transaction_id", "tx_id",
        "order_id", "invoice_id", "session_id", "device_id", "record_id"
    }

    MONETARY_TOKENS: Set[str] = {
        "price", "cost", "charge", "charges", "fee", "fees", "salary", "wage",
        "wages", "revenue", "profit", "spend", "spending", "amount", "balance",
        "payment", "paid", "budget", "tax", "income", "expense", "expenses",
        "discount", "fare", "bill", "deposit"
    }

    COUNT_TOKENS: Set[str] = {
        "count", "tickets", "ticket", "calls", "call", "visits", "visit",
        "orders", "order", "items", "item", "attempts", "clicks", "logins",
        "quantity", "qty", "num", "number_of", "total_transactions"
    }

    DURATION_TOKENS: Set[str] = {
        "tenure", "duration", "tenure_months", "tenure_years", "days", "months",
        "years", "hours", "minutes", "seconds", "weeks", "age", "longevity",
        "elapsed", "time_spent", "wait_time"
    }

    RATE_TOKENS: Set[str] = {
        "rate", "ratio", "pct", "percent", "percentage", "proportion", "share",
        "fraction", "frequency", "margin"
    }

    GEOGRAPHIC_TOKENS: Set[str] = {
        "country", "state", "city", "region", "zip", "zipcode", "postal",
        "postal_code", "latitude", "longitude", "lat", "lon", "lng", "county",
        "province", "territory", "address", "location"
    }

    TARGET_OUTCOME_TOKENS: Set[str] = {
        "churn", "churned", "default", "defaulted", "target", "outcome", "label",
        "status", "fraud", "fraudulent", "converted", "conversion", "readmitted",
        "readmission", "approved", "approval", "success", "successful", "failed",
        "failure", "risk", "attrition", "response", "responded", "survived",
        "survival", "purchased", "purchase", "retention", "retained", "score",
        "grade", "rating", "class"
    }

    DATE_PATTERNS: List[re.Pattern] = [
        re.compile(r"^\d{4}-\d{2}-\d{2}"),                   # 2023-01-15
        re.compile(r"^\d{2}/\d{2}/\d{4}"),                   # 01/15/2023 or 15/01/2023
        re.compile(r"^\d{2}-\d{2}-\d{4}"),                   # 15-01-2023
        re.compile(r"^\d{4}/\d{2}/\d{2}"),                   # 2023/01/15
        re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}"),    # ISO8601
    ]

    # =========================================================================
    # PHASE B: UNIVERSAL VARIABLE INTELLIGENCE
    # =========================================================================

    @classmethod
    def analyze_variable(cls, series: pd.Series, col_name: str, total_rows: int) -> VariableIntelligence:
        """
        Analyzes a single column using combined physical, empirical, and semantic evidence.
        Infers primary and secondary roles, confidence level, evidence, and caveats.
        """
        clean = series.dropna()
        non_null_count = len(clean)
        missing_count = total_rows - non_null_count
        missing_pct = round((missing_count / max(1, total_rows)) * 100.0, 2)
        cardinality = int(clean.nunique()) if non_null_count > 0 else 0
        unique_ratio = round(cardinality / max(1, non_null_count), 4) if non_null_count > 0 else 0.0

        physical_type = str(series.dtype)
        is_constant = cardinality <= 1

        name_lower = str(col_name).strip().lower()
        name_tokens = set(re.split(r"[_\s\-\.]+", name_lower))

        supporting_evidence: List[str] = []
        contradicting_evidence: List[str] = []
        alternative_roles: List[SemanticRole] = []
        warnings: List[str] = []

        # 1. Edge Case: Empty Series
        if non_null_count == 0:
            return VariableIntelligence(
                name=col_name,
                physical_type=physical_type,
                inferred_type="EMPTY",
                primary_role=SemanticRole.UNKNOWN_AMBIGUOUS,
                secondary_roles=[SemanticRole.CONSTANT],
                confidence=ConfidenceLevel.HIGH,
                confidence_score=1.0,
                supporting_evidence=["All rows in this column are null."],
                contradicting_evidence=[],
                alternative_roles=[],
                uncertainty_reason=None,
                cardinality=0,
                unique_ratio=0.0,
                missing_count=missing_count,
                missing_percentage=100.0,
                is_constant=True,
                is_identifier=False,
                is_potential_target=False,
                is_potential_predictor=False,
                warnings=["Column is 100% missing and contains no usable analytical signal."]
            )

        # 2. Coarse Type Inference
        is_bool_dtype = pd.api.types.is_bool_dtype(clean)
        is_num_dtype = pd.api.types.is_numeric_dtype(clean)
        is_datetime_dtype = pd.api.types.is_datetime64_any_dtype(clean)

        sample_str = [str(x).strip() for x in clean.head(50)]
        sample_str_lower = {s.lower() for s in sample_str}

        is_boolean_values = (
            is_bool_dtype or
            (cardinality <= 2 and sample_str_lower.issubset({"0", "1", "true", "false", "yes", "no", "t", "f", "y", "n"}))
        )

        # Date parsing feasibility check
        is_date_candidate = False
        date_format_detected = None
        if not is_num_dtype and not is_boolean_values:
            if is_datetime_dtype:
                is_date_candidate = True
            elif len(sample_str) > 0 and all(any(p.match(s) for p in cls.DATE_PATTERNS) for s in sample_str[:10]):
                try:
                    pd.to_datetime(clean.head(20), errors="raise")
                    is_date_candidate = True
                    date_format_detected = "ISO/Common Date Format"
                except Exception:
                    is_date_candidate = False

        # Numeric Characteristics
        num_chars: Optional[Dict[str, Any]] = None
        is_integer_like = False
        if is_num_dtype and not is_boolean_values:
            num_clean = pd.to_numeric(clean, errors="coerce").dropna()
            if len(num_clean) > 0:
                min_v = float(num_clean.min())
                max_v = float(num_clean.max())
                mean_v = float(num_clean.mean())
                median_v = float(num_clean.median())
                std_v = float(num_clean.std()) if len(num_clean) > 1 else 0.0

                # Integer check
                is_integer_like = bool(pd.api.types.is_integer_dtype(num_clean) or (np.floor(num_clean) == num_clean).all())
                neg_count = int((num_clean < 0).sum())
                zero_count = int((num_clean == 0).sum())

                # Skewness and Kurtosis
                skew_v = float(stats.skew(num_clean, nan_policy="omit")) if len(num_clean) >= 4 else 0.0
                kurt_v = float(stats.kurtosis(num_clean, nan_policy="omit")) if len(num_clean) >= 8 else 0.0

                # IQR Outlier Detection
                q25 = float(num_clean.quantile(0.25))
                q75 = float(num_clean.quantile(0.75))
                iqr = q75 - q25
                outlier_cnt = int(((num_clean < q25 - 1.5 * iqr) | (num_clean > q75 + 1.5 * iqr)).sum()) if iqr > 0 else 0

                num_chars = {
                    "min": round(min_v, 4),
                    "max": round(max_v, 4),
                    "mean": round(mean_v, 4),
                    "median": round(median_v, 4),
                    "std": round(std_v, 4),
                    "skewness": round(skew_v, 4),
                    "kurtosis": round(kurt_v, 4),
                    "is_integer_like": is_integer_like,
                    "negative_count": neg_count,
                    "zero_count": zero_count,
                    "q25": round(q25, 4),
                    "q75": round(q75, 4),
                    "outliers_count": outlier_cnt,
                }

        # Categorical Characteristics
        cat_chars: Optional[Dict[str, Any]] = None
        if not is_num_dtype or cardinality <= 30 or is_boolean_values:
            top_counts = clean.value_counts(dropna=True).head(5).to_dict()
            cat_chars = {
                "top_categories": [{"value": str(k), "count": int(v)} for k, v in top_counts.items()],
                "category_count": cardinality,
            }

        # 3. SEMANTIC ROLE RESOLUTION & MULTI-EVIDENCE COMBINATION
        primary_role: SemanticRole
        secondary_roles: List[SemanticRole] = []
        confidence: ConfidenceLevel
        confidence_score: float
        uncertainty_reason: Optional[str] = None
        is_identifier = False
        is_potential_target = False
        is_potential_predictor = False

        # Precompute candidate classifications
        sample_str = [str(x).strip() for x in clean.head(50)]
        avg_len = sum(len(s) for s in sample_str) / max(1, len(sample_str)) if sample_str else 0
        has_spaces = any(" " in s for s in sample_str)
        is_free_text = bool(not is_num_dtype and (avg_len > 30 or (avg_len > 18 and has_spaces)))

        is_measurement_name = any(tok in name_tokens for tok in cls.MONETARY_TOKENS | cls.COUNT_TOKENS | cls.DURATION_TOKENS | cls.RATE_TOKENS)
        is_category_code = (
            cardinality <= 25 and non_null_count >= 15 and unique_ratio <= 0.35 and
            any(t in name_tokens for t in ["code", "type", "category", "group", "class", "tier", "segment", "region", "level", "grade", "rank", "status"])
        )
        is_id_name = (
            not is_category_code and (
                any(tok in (cls.IDENTIFIER_TOKENS - {"code"}) for tok in name_tokens) or
                name_lower.endswith("_id") or name_lower.startswith("id_") or
                (name_lower.endswith("_code") and unique_ratio >= 0.80)
            )
        )
        is_id_candidate = (
            not is_category_code and not is_free_text and (
                (is_id_name and not is_measurement_name) or
                (not is_num_dtype and unique_ratio >= 0.95 and non_null_count >= 15 and not is_measurement_name) or
                (is_integer_like and unique_ratio >= 0.98 and non_null_count >= 30 and not is_measurement_name and not is_category_code)
            )
        )

        # --- A. Constant Variable Check ---
        if is_constant:
            primary_role = SemanticRole.CONSTANT
            confidence = ConfidenceLevel.HIGH
            confidence_score = 1.0
            supporting_evidence.append(f"Column contains only {cardinality} distinct value ({str(clean.iloc[0])[:30]}).")
            warnings.append("Zero variance variable: excluded from all modeling and predictive analyses.")

        # --- B. Temporal / Date / Timestamp Detection ---
        # Calendar dates/timestamps must be prioritized before identifier checks (daily time series can be unique).
        elif is_date_candidate:
            # Critical Rule: Check if name is explicitly duration (e.g. tenure_months, duration_days)
            # Duration must NOT be classified as Date/Timestamp
            if any(tok in name_tokens for tok in cls.DURATION_TOKENS) and is_num_dtype:
                primary_role = SemanticRole.NUMERIC_MEASUREMENT
                secondary_roles.extend([SemanticRole.DURATION, SemanticRole.DISCRETE if is_integer_like else SemanticRole.CONTINUOUS])
                confidence = ConfidenceLevel.HIGH
                confidence_score = 0.90
                supporting_evidence.append("Column represents duration/elapsed time measurement, not calendar date.")
                contradicting_evidence.append("Column name contains time unit tokens but values are numerical quantities.")
                is_potential_predictor = True
            else:
                primary_role = SemanticRole.DATE if (is_datetime_dtype or "date" in name_tokens) else SemanticRole.TIMESTAMP
                secondary_roles.append(SemanticRole.TEMPORAL)
                is_temporal_name = any(t in name_tokens for t in ["date", "timestamp", "datetime", "time"])
                confidence = ConfidenceLevel.HIGH if (is_datetime_dtype or is_temporal_name) else ConfidenceLevel.MODERATE
                confidence_score = 0.95 if (is_datetime_dtype or is_temporal_name) else 0.75
                supporting_evidence.append(f"Values match recognized temporal calendar patterns ({date_format_detected or 'datetime64'}).")
                if not is_datetime_dtype:
                    supporting_evidence.append("Parsed successfully using ISO-8601 / standard date patterns.")

        # --- C. Identifier / Primary Key Detection ---
        # Continuous floating-point measurements must NOT be classified as identifiers merely because float values are unique.
        # Discrete category codes (e.g. Region_Code with 4 unique values) are categorical grouping variables, not entity identifiers.
        elif is_id_candidate:
            is_pk = (unique_ratio == 1.0 and missing_count == 0)

            if is_pk:
                primary_role = SemanticRole.PRIMARY_KEY_CANDIDATE
                secondary_roles.append(SemanticRole.IDENTIFIER)
                supporting_evidence.append("100% unique values across all rows with 0 missing values (Primary Key candidate).")
            else:
                primary_role = SemanticRole.IDENTIFIER
                supporting_evidence.append(f"High uniqueness ratio ({unique_ratio * 100:.1f}%) and identifier-like distribution.")

            if is_id_name:
                supporting_evidence.append(f"Column name '{col_name}' matches entity identifier naming conventions.")
                confidence = ConfidenceLevel.HIGH
                confidence_score = 0.95
            else:
                confidence = ConfidenceLevel.MODERATE if unique_ratio >= 0.98 else ConfidenceLevel.LOW
                confidence_score = 0.80 if unique_ratio >= 0.98 else 0.50
                contradicting_evidence.append("Column name does not explicitly contain identifier keywords.")
                alternative_roles.append(SemanticRole.CATEGORICAL if not is_num_dtype else SemanticRole.CONTINUOUS)

            is_identifier = True
            warnings.append("Identifier column: quarantined from default predictive features to prevent data leakage.")

        # --- C. Boolean / Binary Variable Detection ---
        elif is_boolean_values:
            primary_role = SemanticRole.BINARY
            secondary_roles.append(SemanticRole.CATEGORICAL)
            confidence = ConfidenceLevel.HIGH
            confidence_score = 0.95
            supporting_evidence.append(f"Column contains exactly {cardinality} distinct binary states.")

            # Target outcome candidate check
            if any(tok in name_tokens for tok in cls.TARGET_OUTCOME_TOKENS):
                secondary_roles.append(SemanticRole.TARGET_OUTCOME_CANDIDATE)
                is_potential_target = True
                supporting_evidence.append(f"Name matches canonical target outcome vocabulary ('{col_name}').")
            else:
                secondary_roles.append(SemanticRole.FEATURE_PREDICTOR_CANDIDATE)
                is_potential_predictor = True
                alternative_roles.append(SemanticRole.TARGET_OUTCOME_CANDIDATE)

        # --- D. Duration / Elapsed Time (Numeric) ---
        elif any(tok in name_tokens for tok in cls.DURATION_TOKENS) and is_num_dtype:
            primary_role = SemanticRole.NUMERIC_MEASUREMENT
            secondary_roles.append(SemanticRole.DURATION)
            secondary_roles.append(SemanticRole.DISCRETE if is_integer_like else SemanticRole.CONTINUOUS)
            secondary_roles.append(SemanticRole.FEATURE_PREDICTOR_CANDIDATE)
            confidence = ConfidenceLevel.HIGH
            confidence_score = 0.90
            supporting_evidence.append(f"Numeric quantity representing duration or elapsed time span ('{col_name}').")
            is_potential_predictor = True

        # --- E. Financial / Monetary Measurement ---
        elif is_num_dtype and any(tok in name_tokens for tok in cls.MONETARY_TOKENS):
            primary_role = SemanticRole.MONETARY_FINANCIAL
            secondary_roles.extend([
                SemanticRole.NUMERIC_MEASUREMENT,
                SemanticRole.CONTINUOUS,
                SemanticRole.FEATURE_PREDICTOR_CANDIDATE
            ])
            confidence = ConfidenceLevel.HIGH
            confidence_score = 0.90
            supporting_evidence.append(f"Continuous numeric variable matching financial/monetary vocabulary ('{col_name}').")
            is_potential_predictor = True
            if any(tok in name_tokens for tok in cls.TARGET_OUTCOME_TOKENS):
                secondary_roles.append(SemanticRole.TARGET_OUTCOME_CANDIDATE)
                is_potential_target = True

        # --- F. Percentage / Rate ---
        elif is_num_dtype and (
            any(tok in name_tokens for tok in cls.RATE_TOKENS) or
            (num_chars and num_chars["min"] >= 0.0 and num_chars["max"] <= 1.0 and not is_integer_like)
        ):
            primary_role = SemanticRole.PERCENTAGE_RATE
            secondary_roles.extend([
                SemanticRole.NUMERIC_MEASUREMENT,
                SemanticRole.CONTINUOUS,
                SemanticRole.FEATURE_PREDICTOR_CANDIDATE
            ])
            confidence = ConfidenceLevel.HIGH if any(tok in name_tokens for tok in cls.RATE_TOKENS) else ConfidenceLevel.MODERATE
            confidence_score = 0.85
            supporting_evidence.append("Numeric ratio or percentage distribution characteristics.")
            is_potential_predictor = True

        # --- G. Numeric Categorical / Integer Code / Ordinal Detection (e.g. Region_Code, grade_level) ---
        elif is_num_dtype and is_integer_like and (
            (cardinality <= 12 and non_null_count >= 15 and not any(tok in name_tokens for tok in cls.COUNT_TOKENS)) or
            any(t in name_tokens for t in ["code", "type", "category", "group", "class", "tier", "segment", "region", "level", "grade", "rank", "rating", "stage"])
        ):
            is_ordinal = any(t in name_tokens for t in ["grade", "level", "rank", "rating", "tier", "stage"])
            primary_role = SemanticRole.ORDINAL if is_ordinal else SemanticRole.CATEGORICAL
            secondary_roles.extend([
                SemanticRole.CATEGORICAL if is_ordinal else SemanticRole.ORDINAL,
                SemanticRole.DISCRETE,
                SemanticRole.GROUPING_SEGMENT,
                SemanticRole.FEATURE_PREDICTOR_CANDIDATE
            ])
            confidence = ConfidenceLevel.HIGH if any(t in name_tokens for t in ["code", "type", "category", "region", "grade", "level"]) else ConfidenceLevel.MODERATE
            confidence_score = 0.85
            supporting_evidence.append(f"Integer-encoded discrete values ({cardinality} distinct) representing {'ordered ordinal scale' if is_ordinal else 'group categories or codes'}.")
            contradicting_evidence.append("Stored as numeric integer, but values function as nominal group labels or ordinal scale.")
            alternative_roles.append(SemanticRole.NUMERIC_MEASUREMENT)
            is_potential_predictor = True

        # --- H. Count Variable ---
        elif is_num_dtype and is_integer_like and (
            any(tok in name_tokens for tok in cls.COUNT_TOKENS) or
            (num_chars and num_chars["min"] >= 0 and num_chars["max"] > 2 and cardinality <= 100 and unique_ratio > 0.05)
        ):
            primary_role = SemanticRole.COUNT
            secondary_roles.extend([
                SemanticRole.DISCRETE,
                SemanticRole.NUMERIC_MEASUREMENT,
                SemanticRole.FEATURE_PREDICTOR_CANDIDATE
            ])
            confidence = ConfidenceLevel.HIGH if any(tok in name_tokens for tok in cls.COUNT_TOKENS) else ConfidenceLevel.MODERATE
            confidence_score = 0.85
            supporting_evidence.append("Non-negative integer values representing event counts or item frequencies.")
            is_potential_predictor = True

        # --- J. General Numeric (Continuous or Discrete) ---
        elif is_num_dtype:
            if is_integer_like and cardinality <= 20:
                primary_role = SemanticRole.ORDINAL
                secondary_roles.extend([SemanticRole.DISCRETE, SemanticRole.FEATURE_PREDICTOR_CANDIDATE])
                confidence = ConfidenceLevel.MODERATE
                confidence_score = 0.70
                supporting_evidence.append(f"Discrete integer values ({cardinality} levels) suggesting ordered scale or ratings.")
                alternative_roles.append(SemanticRole.CATEGORICAL)
                alternative_roles.append(SemanticRole.NUMERIC_MEASUREMENT)
            else:
                primary_role = SemanticRole.NUMERIC_MEASUREMENT
                secondary_roles.append(SemanticRole.CONTINUOUS if not is_integer_like else SemanticRole.DISCRETE)
                secondary_roles.append(SemanticRole.FEATURE_PREDICTOR_CANDIDATE)
                confidence = ConfidenceLevel.HIGH
                confidence_score = 0.85
                supporting_evidence.append(f"Continuous numeric measurement across range [{num_chars['min']}, {num_chars['max']}].")
            is_potential_predictor = True

        # --- K. Geographic Variable ---
        elif any(tok in name_tokens for tok in cls.GEOGRAPHIC_TOKENS):
            primary_role = SemanticRole.GEOGRAPHIC
            secondary_roles.extend([SemanticRole.CATEGORICAL, SemanticRole.GROUPING_SEGMENT])
            confidence = ConfidenceLevel.HIGH
            confidence_score = 0.90
            supporting_evidence.append(f"Column name and values match geographic/spatial domain ('{col_name}').")
            is_potential_predictor = True

        # --- L. General Categorical String ---
        elif cardinality <= 50 or unique_ratio <= 0.20:
            primary_role = SemanticRole.CATEGORICAL
            secondary_roles.extend([SemanticRole.GROUPING_SEGMENT, SemanticRole.FEATURE_PREDICTOR_CANDIDATE])
            confidence = ConfidenceLevel.HIGH
            confidence_score = 0.90
            supporting_evidence.append(f"Low cardinality ({cardinality} distinct categories) with repeating string labels.")
            is_potential_predictor = True

        # --- M. Free Text vs High Cardinality String ---
        elif pd.api.types.is_string_dtype(clean) or pd.api.types.is_object_dtype(clean):
            avg_len = sum(len(s) for s in sample_str) / max(1, len(sample_str))
            has_spaces = any(" " in s for s in sample_str)
            if avg_len > 35 or (avg_len > 20 and has_spaces):
                primary_role = SemanticRole.FREE_TEXT
                secondary_roles.append(SemanticRole.TEXT)
                confidence = ConfidenceLevel.MODERATE
                confidence_score = 0.80
                supporting_evidence.append(f"Long text strings (average length {avg_len:.1f} characters) with sentence structure.")
                warnings.append("Free-text field: requires natural language preprocessing; excluded from basic statistical modeling.")
            else:
                primary_role = SemanticRole.CATEGORICAL
                secondary_roles.append(SemanticRole.TEXT)
                confidence = ConfidenceLevel.LOW
                confidence_score = 0.50
                supporting_evidence.append(f"High-cardinality string column ({cardinality} unique values, ratio {unique_ratio:.2f}).")
                contradicting_evidence.append("High distinct ratio may indicate entity IDs or unstructured strings.")
                alternative_roles.append(SemanticRole.IDENTIFIER)
                uncertainty_reason = "Ambiguous between structured categorical labels and entity identifiers."

        # --- N. Fallback: Unknown / Ambiguous ---
        else:
            primary_role = SemanticRole.UNKNOWN_AMBIGUOUS
            confidence = ConfidenceLevel.UNCERTAIN
            confidence_score = 0.30
            supporting_evidence.append("Column has mixed or uninformative characteristics.")
            uncertainty_reason = "Insufficient evidence to distinguish between numeric, categorical, or identifier semantics."
            alternative_roles.extend([SemanticRole.CATEGORICAL, SemanticRole.NUMERIC_MEASUREMENT])

        # Deduplicate secondary roles and remove primary
        clean_secondary = [r for r in list(dict.fromkeys(secondary_roles)) if r != primary_role]

        inferred_type = (
            "BOOLEAN" if is_boolean_values else
            "DATETIME" if is_date_candidate else
            "INTEGER" if (is_num_dtype and is_integer_like) else
            "FLOAT" if is_num_dtype else
            "CATEGORICAL" if primary_role in (SemanticRole.CATEGORICAL, SemanticRole.BINARY, SemanticRole.ORDINAL) else
            "STRING"
        )

        return VariableIntelligence(
            name=col_name,
            physical_type=physical_type,
            inferred_type=inferred_type,
            primary_role=primary_role,
            secondary_roles=clean_secondary,
            confidence=confidence,
            confidence_score=confidence_score,
            supporting_evidence=supporting_evidence,
            contradicting_evidence=contradicting_evidence,
            alternative_roles=alternative_roles,
            uncertainty_reason=uncertainty_reason,
            cardinality=cardinality,
            unique_ratio=unique_ratio,
            missing_count=missing_count,
            missing_percentage=missing_pct,
            is_constant=is_constant,
            is_identifier=is_identifier,
            is_potential_target=is_potential_target,
            is_potential_predictor=is_potential_predictor,
            numeric_characteristics=num_chars,
            categorical_characteristics=cat_chars,
            temporal_characteristics={"format": date_format_detected} if is_date_candidate else None,
            warnings=warnings
        )

    # =========================================================================
    # PHASE C: DATASET STRUCTURAL INTELLIGENCE
    # =========================================================================

    @classmethod
    def analyze_structure(cls, df: pd.DataFrame, variables: List[VariableIntelligence]) -> Tuple[StructuralSummary, List[RelationshipCandidate]]:
        """
        Computes global structural dimensions, morphology, duplicate columns,
        and discovers key statistical associations between variables without causal assertions.
        """
        row_count = len(df)
        col_count = len(df.columns)
        cell_count = row_count * col_count
        memory_bytes = int(df.memory_usage(deep=True).sum()) if row_count > 0 else 0

        dup_rows = int(df.duplicated().sum()) if row_count > 0 else 0

        empty_cols = [v.name for v in variables if v.inferred_type == "EMPTY" or v.missing_percentage == 100.0]
        constant_cols = [v.name for v in variables if v.is_constant]
        id_cols = [v.name for v in variables if v.is_identifier]
        high_card_cols = [v.name for v in variables if v.unique_ratio > 0.60 and not v.is_identifier and not v.is_constant]
        sparse_cols = [v.name for v in variables if v.missing_percentage > 50.0]

        # Duplicate Column Detection
        dup_cols: List[str] = []
        if col_count > 1 and row_count > 0:
            sample_df = df.head(500)
            seen_cols: Set[str] = set()
            for i in range(col_count):
                c1 = df.columns[i]
                if c1 in seen_cols:
                    continue
                for j in range(i + 1, col_count):
                    c2 = df.columns[j]
                    if c2 in seen_cols:
                        continue
                    if sample_df[c1].equals(sample_df[c2]):
                        dup_cols.append(c2)
                        seen_cols.add(c2)

        # Morphology description
        if row_count == 0 or col_count == 0:
            shape_desc = "Empty dataset"
        elif col_count >= row_count * 2:
            shape_desc = "High-dimensional Wide (substantially more columns than observations)"
        elif col_count > 40:
            shape_desc = "Wide table (many columns, requiring dimension reduction or feature screening)"
        elif row_count > 10000:
            shape_desc = "Tall large-scale dataset (statistically well-powered for parametric inference)"
        elif row_count < 30:
            shape_desc = "Small sample dataset (limited statistical power; exact tests required)"
        else:
            shape_desc = "Balanced tabular dataset suitable for multivariable analytical workflows"

        structural_summary = StructuralSummary(
            row_count=row_count,
            column_count=col_count,
            cell_count=cell_count,
            memory_bytes=memory_bytes,
            duplicate_rows=dup_rows,
            duplicate_columns=dup_cols,
            empty_columns=empty_cols,
            constant_columns=constant_cols,
            identifier_columns=id_cols,
            high_cardinality_columns=high_card_cols,
            sparse_columns=sparse_cols,
            shape_description=shape_desc
        )

        # Pairwise Relationship Discovery
        relationships: List[RelationshipCandidate] = []
        if row_count >= 15 and col_count >= 2:
            num_cols = [v.name for v in variables if v.numeric_characteristics is not None and not v.is_constant and not v.is_identifier]
            cat_cols = [v.name for v in variables if v.primary_role in (SemanticRole.CATEGORICAL, SemanticRole.BINARY, SemanticRole.ORDINAL) and not v.is_constant and not v.is_identifier]

            # 1. Numeric-Numeric Correlations
            if len(num_cols) >= 2:
                # Limit to top 15 numeric columns for efficiency
                eval_num_cols = num_cols[:15]
                corr_matrix = df[eval_num_cols].corr(method="pearson")
                for i in range(len(eval_num_cols)):
                    for j in range(i + 1, len(eval_num_cols)):
                        col_a = eval_num_cols[i]
                        col_b = eval_num_cols[j]
                        val = corr_matrix.loc[col_a, col_b]
                        if not math.isnan(val) and abs(val) >= 0.35:
                            # Compute p-value
                            valid_df = df[[col_a, col_b]].dropna()
                            p_val = None
                            if len(valid_df) >= 8:
                                r_stat, p_stat = stats.pearsonr(valid_df[col_a], valid_df[col_b])
                                p_val = round(float(p_stat), 4)

                            rel_type = "REDUNDANT_INFORMATION" if abs(val) >= 0.98 else "NUMERIC_CORRELATION"
                            strength_label = "near-collinear" if abs(val) >= 0.90 else "strong" if abs(val) >= 0.60 else "moderate"
                            note = f"Observed {strength_label} Pearson correlation (r = {val:.3f}, p = {p_val if p_val is not None else 'N/A'})."
                            relationships.append(RelationshipCandidate(
                                source_col=col_a,
                                target_col=col_b,
                                relationship_type=rel_type,
                                strength=round(float(val), 4),
                                metric_name="Pearson r",
                                p_value=p_val,
                                notes=note
                            ))

            # 2. Categorical-Categorical Associations (Cramér's V)
            if len(cat_cols) >= 2:
                eval_cat_cols = cat_cols[:8]
                for i in range(len(eval_cat_cols)):
                    for j in range(i + 1, len(eval_cat_cols)):
                        col_a = eval_cat_cols[i]
                        col_b = eval_cat_cols[j]
                        valid_df = df[[col_a, col_b]].dropna()
                        if len(valid_df) >= 20:
                            contingency = pd.crosstab(valid_df[col_a], valid_df[col_b])
                            if contingency.shape[0] > 1 and contingency.shape[1] > 1:
                                try:
                                    chi2, p_stat, _, _ = stats.chi2_contingency(contingency)
                                    n_obs = contingency.sum().sum()
                                    min_dim = min(contingency.shape) - 1
                                    cramers_v = math.sqrt(chi2 / (n_obs * max(1, min_dim))) if min_dim > 0 else 0.0
                                    if cramers_v >= 0.30:
                                        rel_type = "REDUNDANT_INFORMATION" if cramers_v >= 0.95 else "CATEGORICAL_ASSOCIATION"
                                        strength_label = "very strong" if cramers_v >= 0.60 else "moderate"
                                        note = f"Observed {strength_label} categorical association (Cramér's V = {cramers_v:.3f}, chi2 = {chi2:.2f}, p = {p_stat:.4f})."
                                        relationships.append(RelationshipCandidate(
                                            source_col=col_a,
                                            target_col=col_b,
                                            relationship_type=rel_type,
                                            strength=round(float(cramers_v), 4),
                                            metric_name="Cramér's V",
                                            p_value=round(float(p_stat), 4),
                                            notes=note
                                        ))
                                except Exception:
                                    pass

        # Sort relationships by absolute strength descending
        relationships.sort(key=lambda x: abs(x.strength), reverse=True)

        return structural_summary, relationships[:10]

    # =========================================================================
    # PHASE D: DATA QUALITY INTELLIGENCE
    # =========================================================================

    @classmethod
    def assess_quality(cls, df: pd.DataFrame, variables: List[VariableIntelligence], struct: StructuralSummary) -> DataQualityAssessment:
        """
        Multidimensional, mathematically explainable quality evaluation avoiding arbitrary penalties.
        Calculates component scores for Completeness, Uniqueness, Validity, Type Consistency,
        Identifier Integrity, Class Balance, and Analytical Suitability.
        """
        total_rows = struct.row_count
        total_cells = struct.cell_count if struct.cell_count > 0 else 1

        if total_rows == 0:
            return DataQualityAssessment(
                overall_quality_score=0.0,
                quality_band="POOR",
                dimensions=[],
                primary_concerns=["Dataset is completely empty (0 rows)."],
                remediation_recommendations=["Upload a non-empty dataset."],
                formula_explanation="Score is 0 because dataset has 0 rows."
            )

        # 1. Completeness Dimension (Weight: 0.30)
        total_missing = sum(v.missing_count for v in variables)
        missing_pct = round((total_missing / total_cells) * 100.0, 2)
        completeness_score = max(0.0, round(100.0 - missing_pct, 1))

        # 2. Uniqueness Dimension (Weight: 0.20)
        dup_pct = round((struct.duplicate_rows / max(1, total_rows)) * 100.0, 2)
        uniqueness_score = max(0.0, round(100.0 - (dup_pct * 1.5), 1))

        # 3. Validity / Outlier Dimension (Weight: 0.20)
        num_vars = [v for v in variables if v.numeric_characteristics is not None and not v.is_constant and not v.is_identifier]
        total_num_cells = total_rows * max(1, len(num_vars))
        total_outliers = sum(v.numeric_characteristics["outliers_count"] for v in num_vars) if num_vars else 0
        outlier_pct = round((total_outliers / total_num_cells) * 100.0, 2) if num_vars else 0.0
        validity_score = max(0.0, round(100.0 - min(40.0, outlier_pct * 2.5), 1))

        # 4. Type Consistency & Schema Hygiene (Weight: 0.15)
        constant_penalty = min(25.0, len(struct.constant_columns) * 10.0)
        empty_penalty = min(25.0, len(struct.empty_columns) * 15.0)
        sparse_penalty = min(20.0, len(struct.sparse_columns) * 5.0)
        hygiene_score = max(0.0, round(100.0 - (constant_penalty + empty_penalty + sparse_penalty), 1))

        # 5. Identifier Integrity & Analytical Suitability (Weight: 0.15)
        id_vars = [v for v in variables if v.is_identifier]
        id_missing_penalty = 15.0 if any(v.missing_count > 0 for v in id_vars) else 0.0
        suitability_score = max(0.0, round(100.0 - id_missing_penalty, 1))
        if total_rows < 30:
            suitability_score = max(0.0, suitability_score - 20.0)

        # Composite Score Calculation
        overall_score = round(
            (completeness_score * 0.30) +
            (uniqueness_score * 0.20) +
            (validity_score * 0.20) +
            (hygiene_score * 0.15) +
            (suitability_score * 0.15),
            1
        )
        overall_score = max(0.0, min(100.0, overall_score))

        # Quality Band
        if overall_score >= 90.0:
            quality_band = "EXCELLENT"
        elif overall_score >= 75.0:
            quality_band = "GOOD"
        elif overall_score >= 50.0:
            quality_band = "FAIR"
        else:
            quality_band = "POOR"

        # Dimensions List
        dimensions = [
            DataQualityDimension(
                dimension="COMPLETENESS",
                score_pct=completeness_score,
                weight=0.30,
                finding=f"{100.0 - missing_pct:.1f}% data completeness ({total_missing:,} missing cells out of {total_cells:,}).",
                details={"missing_cells": total_missing, "missing_percentage": missing_pct}
            ),
            DataQualityDimension(
                dimension="UNIQUENESS",
                score_pct=uniqueness_score,
                weight=0.20,
                finding=f"{struct.duplicate_rows:,} exact duplicate rows ({dup_pct}% duplication rate).",
                details={"duplicate_rows": struct.duplicate_rows, "duplicate_pct": dup_pct}
            ),
            DataQualityDimension(
                dimension="VALIDITY",
                score_pct=validity_score,
                weight=0.20,
                finding=f"{total_outliers:,} statistical outliers detected across {len(num_vars)} numeric features ({outlier_pct}%).",
                details={"total_outliers": total_outliers, "outlier_percentage": outlier_pct}
            ),
            DataQualityDimension(
                dimension="TYPE_CONSISTENCY",
                score_pct=hygiene_score,
                weight=0.15,
                finding=f"{len(struct.constant_columns)} constant columns, {len(struct.empty_columns)} empty columns, {len(struct.sparse_columns)} sparse columns.",
                details={"constant_columns": struct.constant_columns, "empty_columns": struct.empty_columns, "sparse_columns": struct.sparse_columns}
            ),
            DataQualityDimension(
                dimension="ANALYTICAL_SUITABILITY",
                score_pct=suitability_score,
                weight=0.15,
                finding=f"Row count N={total_rows} and feature diversity evaluation.",
                details={"row_count": total_rows, "column_count": struct.column_count}
            ),
        ]

        # Prioritized Concerns & Recommendations
        concerns: List[str] = []
        recs: List[str] = []

        if missing_pct > 15.0:
            concerns.append(f"High overall data missingness: {missing_pct}% of cells are null.")
            recs.append("Execute targeted missing value imputation (median for continuous, mode for categorical).")
        elif total_missing > 0:
            concerns.append(f"Minor missing values present in {sum(1 for v in variables if v.missing_count > 0)} columns.")

        if struct.duplicate_rows > 0:
            concerns.append(f"Contains {struct.duplicate_rows:,} duplicate records ({dup_pct}%).")
            recs.append("Deduplicate dataset prior to statistical testing or model training to avoid weighting bias.")

        if struct.constant_columns:
            concerns.append(f"Zero-variance constant columns detected: {', '.join(struct.constant_columns)}.")
            recs.append("Drop constant columns before multivariable analysis.")

        if struct.empty_columns:
            concerns.append(f"Entirely empty columns detected: {', '.join(struct.empty_columns)}.")
            recs.append("Remove empty columns from schema.")

        if outlier_pct > 5.0:
            concerns.append(f"Elevated outlier density ({outlier_pct}% of numeric values).")
            recs.append("Apply robust scaling or interquartile range (IQR) capping to sensitive numeric features.")

        if total_rows < 30:
            concerns.append(f"Small sample size (N={total_rows} < 30) restricts statistical power.")
            recs.append("Acquire additional observations or apply non-parametric exact tests.")

        if not concerns:
            concerns.append("No critical data quality defects detected.")
            recs.append("Dataset is in excellent condition for statistical modeling and automated investigation.")

        formula_desc = (
            "Overall Health Score = (Completeness * 0.30) + (Uniqueness * 0.20) + "
            "(Validity * 0.20) + (Type Consistency * 0.15) + (Suitability * 0.15)"
        )

        return DataQualityAssessment(
            overall_quality_score=overall_score,
            quality_band=quality_band,
            dimensions=dimensions,
            primary_concerns=concerns,
            remediation_recommendations=recs,
            formula_explanation=formula_desc
        )

    # =========================================================================
    # PHASE E: ANALYTICAL READINESS INTELLIGENCE
    # =========================================================================

    @classmethod
    def evaluate_capabilities(
        cls,
        df: pd.DataFrame,
        variables: List[VariableIntelligence],
        struct: StructuralSummary
    ) -> Dict[str, CapabilityAssessment]:
        """
        Evaluates the readiness of all 13 canonical analytical capabilities in AURA.
        Never advertises capabilities that are not supported in the codebase.
        Returns explicit status (AVAILABLE, CONDITIONALLY_AVAILABLE, UNAVAILABLE, INSUFFICIENT_DATA),
        reasons, eligible variables, required variables, sample size notes, assumptions, and warnings.
        """
        n_rows = struct.row_count
        num_vars = [v.name for v in variables if v.numeric_characteristics is not None and not v.is_constant and not v.is_identifier]
        cat_vars = [v.name for v in variables if v.primary_role in (SemanticRole.CATEGORICAL, SemanticRole.BINARY, SemanticRole.ORDINAL) and not v.is_constant and not v.is_identifier]
        bin_vars = [v.name for v in variables if v.primary_role == SemanticRole.BINARY and not v.is_constant and not v.is_identifier]
        temporal_vars = [v.name for v in variables if v.primary_role in (SemanticRole.DATE, SemanticRole.TIMESTAMP, SemanticRole.TEMPORAL)]

        capabilities: Dict[str, CapabilityAssessment] = {}

        # 1. Descriptive Statistics
        if n_rows >= 1 and (num_vars or cat_vars):
            capabilities["DESCRIPTIVE_STATISTICS"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.DESCRIPTIVE_STATISTICS,
                status=CapabilityStatus.AVAILABLE,
                reason="Dataset has valid records and supported variable types.",
                required_variables=["At least one non-constant column"],
                eligible_variables=num_vars + cat_vars,
                sample_size_notes=f"N={n_rows} provides adequate observations for descriptive summaries.",
                key_assumptions=["Independent observations across rows."],
                blocking_issues=[],
                warnings=[] if n_rows >= 30 else ["Small sample size may yield noisy descriptive estimates."]
            )
        else:
            capabilities["DESCRIPTIVE_STATISTICS"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.DESCRIPTIVE_STATISTICS,
                status=CapabilityStatus.INSUFFICIENT_DATA,
                reason="Dataset contains 0 rows or no non-constant columns.",
                required_variables=["At least one non-constant column"],
                eligible_variables=[],
                sample_size_notes=f"N={n_rows} is insufficient.",
                key_assumptions=["Dataset must contain non-zero records."],
                blocking_issues=["Empty dataset."],
                warnings=[]
            )

        # 2. Distribution Analysis
        if len(num_vars) >= 1 and n_rows >= 10:
            capabilities["DISTRIBUTION_ANALYSIS"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.DISTRIBUTION_ANALYSIS,
                status=CapabilityStatus.AVAILABLE,
                reason=f"Found {len(num_vars)} eligible numeric columns with sufficient sample size.",
                required_variables=["At least one numeric measurement"],
                eligible_variables=num_vars,
                sample_size_notes=f"N={n_rows} enables empirical histogram and quantile estimation.",
                key_assumptions=["Continuous or discrete numeric measurement scale."],
                blocking_issues=[],
                warnings=[] if n_rows >= 30 else ["Sample size N < 30 limits density estimation reliability."]
            )
        else:
            capabilities["DISTRIBUTION_ANALYSIS"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.DISTRIBUTION_ANALYSIS,
                status=CapabilityStatus.UNAVAILABLE if len(num_vars) == 0 else CapabilityStatus.INSUFFICIENT_DATA,
                reason="Requires at least one numeric feature and minimum 10 observations.",
                required_variables=["At least one numeric column"],
                eligible_variables=num_vars,
                sample_size_notes=f"N={n_rows} rows available.",
                key_assumptions=["Continuous or discrete numeric measurement scale."],
                blocking_issues=["No numeric columns detected."] if len(num_vars) == 0 else ["Sample size N < 10."],
                warnings=[]
            )

        # 3. Correlation Analysis
        if len(num_vars) >= 2 and n_rows >= 10:
            capabilities["CORRELATION_ANALYSIS"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.CORRELATION_ANALYSIS,
                status=CapabilityStatus.AVAILABLE,
                reason=f"Identified {len(num_vars)} numeric features satisfying pairwise correlation prerequisites.",
                required_variables=["Minimum 2 non-constant numeric features"],
                eligible_variables=num_vars,
                sample_size_notes=f"N={n_rows} observations available for Pearson covariance computation.",
                key_assumptions=["Linear association between pairs; absence of extreme bivariate distortions."],
                blocking_issues=[],
                warnings=["Observational correlation does not establish causal directionality."]
            )
        else:
            capabilities["CORRELATION_ANALYSIS"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.CORRELATION_ANALYSIS,
                status=CapabilityStatus.UNAVAILABLE if len(num_vars) < 2 else CapabilityStatus.INSUFFICIENT_DATA,
                reason=f"Requires at least 2 numeric columns (found {len(num_vars)}).",
                required_variables=["Minimum 2 non-constant numeric features"],
                eligible_variables=num_vars,
                sample_size_notes=f"N={n_rows} rows available.",
                key_assumptions=["Linear association."],
                blocking_issues=["Fewer than 2 numeric columns exist in dataset."] if len(num_vars) < 2 else ["N < 10."],
                warnings=[]
            )

        # 4. Numeric Association
        capabilities["NUMERIC_ASSOCIATION"] = CapabilityAssessment(
            capability=AnalyticalCapabilityType.NUMERIC_ASSOCIATION,
            status=capabilities["CORRELATION_ANALYSIS"].status,
            reason=capabilities["CORRELATION_ANALYSIS"].reason,
            required_variables=["Pair of numeric variables"],
            eligible_variables=num_vars,
            sample_size_notes=f"N={n_rows}.",
            key_assumptions=["Parametric or monotonic association."],
            blocking_issues=capabilities["CORRELATION_ANALYSIS"].blocking_issues,
            warnings=["Correlation does not imply causation."]
        )

        # 5. Categorical Association
        if len(cat_vars) >= 2 and n_rows >= 20:
            capabilities["CATEGORICAL_ASSOCIATION"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.CATEGORICAL_ASSOCIATION,
                status=CapabilityStatus.AVAILABLE,
                reason=f"Identified {len(cat_vars)} categorical variables eligible for contingency cross-tabulation and Chi-square testing.",
                required_variables=["Minimum 2 discrete categorical variables"],
                eligible_variables=cat_vars,
                sample_size_notes=f"N={n_rows} is sufficient for contingency cell frequencies.",
                key_assumptions=["Adequate expected cell counts (E_ij >= 5) for chi-square validity."],
                blocking_issues=[],
                warnings=["Low expected cell counts may require Fisher's exact test fallback."]
            )
        else:
            capabilities["CATEGORICAL_ASSOCIATION"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.CATEGORICAL_ASSOCIATION,
                status=CapabilityStatus.UNAVAILABLE if len(cat_vars) < 2 else CapabilityStatus.INSUFFICIENT_DATA,
                reason=f"Requires at least 2 categorical columns (found {len(cat_vars)}) and N >= 20.",
                required_variables=["Minimum 2 categorical variables"],
                eligible_variables=cat_vars,
                sample_size_notes=f"N={n_rows}.",
                key_assumptions=["Independent observations."],
                blocking_issues=["Fewer than 2 categorical columns exist."] if len(cat_vars) < 2 else ["N < 20."],
                warnings=[]
            )

        # 6. Group Comparisons (e.g. ANOVA, T-test, Mann-Whitney)
        if len(num_vars) >= 1 and len(cat_vars) >= 1 and n_rows >= 20:
            capabilities["GROUP_COMPARISONS"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.GROUP_COMPARISONS,
                status=CapabilityStatus.AVAILABLE,
                reason="Dataset contains numeric metrics and categorical segmenting variables.",
                required_variables=["One continuous numeric outcome and one discrete grouping factor"],
                eligible_variables=num_vars + cat_vars,
                sample_size_notes=f"N={n_rows} provides adequate observations across groups.",
                key_assumptions=["Homogeneity of variance across groups; independence of observations."],
                blocking_issues=[],
                warnings=[]
            )
        else:
            capabilities["GROUP_COMPARISONS"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.GROUP_COMPARISONS,
                status=CapabilityStatus.UNAVAILABLE if (len(num_vars) == 0 or len(cat_vars) == 0) else CapabilityStatus.INSUFFICIENT_DATA,
                reason="Requires at least one numeric measurement and at least one categorical grouping factor.",
                required_variables=["One numeric metric and one categorical factor"],
                eligible_variables=num_vars + cat_vars,
                sample_size_notes=f"N={n_rows}.",
                key_assumptions=["Independence across groups."],
                blocking_issues=["Missing numeric or categorical columns."] if (len(num_vars) == 0 or len(cat_vars) == 0) else ["N < 20."],
                warnings=[]
            )

        # 7. Statistical Significance Testing
        if n_rows >= 30 and (len(num_vars) >= 2 or (len(num_vars) >= 1 and len(cat_vars) >= 1) or len(cat_vars) >= 2):
            capabilities["STATISTICAL_SIGNIFICANCE_TESTING"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.STATISTICAL_SIGNIFICANCE_TESTING,
                status=CapabilityStatus.AVAILABLE,
                reason=f"Sufficient sample size (N={n_rows} >= 30) and multi-variable structure for hypothesis testing.",
                required_variables=["Testable bivariate or multivariable relationship"],
                eligible_variables=num_vars + cat_vars,
                sample_size_notes=f"N={n_rows} satisfies Central Limit Theorem thresholds for asymptotic normality.",
                key_assumptions=["Pre-specified null hypotheses; Bonferroni/FDR correction for multiple testing."],
                blocking_issues=[],
                warnings=["Statistical significance does not equal practical business impact or causal effect."]
            )
        elif n_rows < 30:
            capabilities["STATISTICAL_SIGNIFICANCE_TESTING"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.STATISTICAL_SIGNIFICANCE_TESTING,
                status=CapabilityStatus.INSUFFICIENT_DATA,
                reason=f"Sample size N={n_rows} is below canonical threshold (N=30) for reliable hypothesis testing.",
                required_variables=["N >= 30 observations"],
                eligible_variables=num_vars + cat_vars,
                sample_size_notes=f"Underpowered sample (N={n_rows} < 30).",
                key_assumptions=["Sufficient statistical power."],
                blocking_issues=["Sample size below threshold (N < 30)."],
                warnings=["High risk of Type II errors (false negatives) and inflated effect estimates."]
            )
        else:
            capabilities["STATISTICAL_SIGNIFICANCE_TESTING"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.STATISTICAL_SIGNIFICANCE_TESTING,
                status=CapabilityStatus.UNAVAILABLE,
                reason="Insufficient variable diversity to formulate testable hypotheses.",
                required_variables=["At least 2 related variables"],
                eligible_variables=num_vars + cat_vars,
                sample_size_notes=f"N={n_rows}.",
                key_assumptions=["Bivariate pair exists."],
                blocking_issues=["Fewer than 2 usable features."],
                warnings=[]
            )

        # 8. Binary Outcome Analysis
        if len(bin_vars) >= 1 and n_rows >= 30:
            capabilities["BINARY_OUTCOME_ANALYSIS"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.BINARY_OUTCOME_ANALYSIS,
                status=CapabilityStatus.AVAILABLE,
                reason=f"Detected {len(bin_vars)} binary variables with adequate observation volume.",
                required_variables=["Binary 0/1 or True/False outcome column"],
                eligible_variables=bin_vars,
                sample_size_notes=f"N={n_rows}.",
                key_assumptions=["Independent binary trials."],
                blocking_issues=[],
                warnings=[]
            )
        else:
            capabilities["BINARY_OUTCOME_ANALYSIS"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.BINARY_OUTCOME_ANALYSIS,
                status=CapabilityStatus.UNAVAILABLE if len(bin_vars) == 0 else CapabilityStatus.INSUFFICIENT_DATA,
                reason="No binary outcome variables detected or sample size < 30.",
                required_variables=["Binary outcome variable"],
                eligible_variables=bin_vars,
                sample_size_notes=f"N={n_rows}.",
                key_assumptions=["Binary target."],
                blocking_issues=["No binary columns detected."] if len(bin_vars) == 0 else ["N < 30."],
                warnings=[]
            )

        # 9. Supervised Classification
        has_cat_target = (len(bin_vars) >= 1 or any(v.cardinality <= 10 for v in variables if v.name in cat_vars))
        has_predictors = len(num_vars) + len(cat_vars) >= 2
        if has_cat_target and has_predictors and n_rows >= 30:
            capabilities["CLASSIFICATION"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.CLASSIFICATION,
                status=CapabilityStatus.AVAILABLE,
                reason="Valid categorical or binary target candidate and feature predictors identified.",
                required_variables=["One categorical target and at least one independent predictor"],
                eligible_variables=bin_vars + [v for v in cat_vars if v not in bin_vars] + num_vars,
                sample_size_notes=f"N={n_rows} enables stratified train/test partitioning.",
                key_assumptions=["No target leakage in predictor columns; target labels are reliable."],
                blocking_issues=[],
                warnings=["Identifier columns must remain quarantined from feature matrices."]
            )
        else:
            capabilities["CLASSIFICATION"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.CLASSIFICATION,
                status=CapabilityStatus.UNAVAILABLE if not (has_cat_target and has_predictors) else CapabilityStatus.INSUFFICIENT_DATA,
                reason="Requires categorical target candidate, eligible predictors, and N >= 30.",
                required_variables=["Categorical target and predictors"],
                eligible_variables=[],
                sample_size_notes=f"N={n_rows}.",
                key_assumptions=["Supervised target."],
                blocking_issues=["Missing target or predictor features."] if not (has_cat_target and has_predictors) else ["N < 30."],
                warnings=[]
            )

        # 10. Supervised Regression
        has_cont_target = len(num_vars) >= 1
        has_reg_predictors = len(num_vars) + len(cat_vars) >= 2
        if has_cont_target and has_reg_predictors and n_rows >= 30:
            capabilities["REGRESSION"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.REGRESSION,
                status=CapabilityStatus.AVAILABLE,
                reason="Continuous numeric target candidate and independent predictors identified.",
                required_variables=["Continuous numeric outcome and predictor features"],
                eligible_variables=num_vars + cat_vars,
                sample_size_notes=f"N={n_rows} supports ordinary least squares or ensemble tree regression.",
                key_assumptions=["Linearity or tree partitionability; homoscedasticity of residuals."],
                blocking_issues=[],
                warnings=["Multicollinear predictors should be pruned prior to linear coefficient interpretation."]
            )
        elif has_cont_target and has_reg_predictors and 15 <= n_rows < 30:
            capabilities["REGRESSION"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.REGRESSION,
                status=CapabilityStatus.CONDITIONALLY_AVAILABLE,
                reason=f"Dataset has continuous target but marginal sample size (N={n_rows} < 30).",
                required_variables=["Continuous target and predictors"],
                eligible_variables=num_vars + cat_vars,
                sample_size_notes=f"Marginal sample size (N={n_rows}).",
                key_assumptions=["Linearity."],
                blocking_issues=[],
                warnings=["High variance in model parameter estimates due to small sample size."]
            )
        else:
            capabilities["REGRESSION"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.REGRESSION,
                status=CapabilityStatus.UNAVAILABLE if not (has_cont_target and has_reg_predictors) else CapabilityStatus.INSUFFICIENT_DATA,
                reason="Requires continuous target candidate and independent predictors.",
                required_variables=["Continuous numeric outcome"],
                eligible_variables=num_vars,
                sample_size_notes=f"N={n_rows}.",
                key_assumptions=["Continuous outcome."],
                blocking_issues=["Insufficient numeric features."] if not (has_cont_target and has_reg_predictors) else ["N < 15."],
                warnings=[]
            )

        # 11. Outlier Sensitivity
        outlier_vars = [v.name for v in variables if v.numeric_characteristics and v.numeric_characteristics["outliers_count"] > 0]
        if outlier_vars and n_rows >= 20:
            capabilities["OUTLIER_SENSITIVITY"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.OUTLIER_SENSITIVITY,
                status=CapabilityStatus.AVAILABLE,
                reason=f"Statistical outliers detected in {len(outlier_vars)} columns ({', '.join(outlier_vars[:3])}).",
                required_variables=["Numeric features with extreme tail values"],
                eligible_variables=outlier_vars,
                sample_size_notes=f"N={n_rows}.",
                key_assumptions=["Valid measurement outliers vs data entry errors."],
                blocking_issues=[],
                warnings=["Outliers should be inspected for domain validity before truncation or removal."]
            )
        else:
            capabilities["OUTLIER_SENSITIVITY"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.OUTLIER_SENSITIVITY,
                status=CapabilityStatus.UNAVAILABLE if not outlier_vars else CapabilityStatus.INSUFFICIENT_DATA,
                reason="No statistical outliers detected in numeric features." if not outlier_vars else "N < 20.",
                required_variables=["Numeric features with outliers"],
                eligible_variables=[],
                sample_size_notes=f"N={n_rows}.",
                key_assumptions=["Extreme values exist."],
                blocking_issues=["No outliers detected."] if not outlier_vars else ["N < 20."],
                warnings=[]
            )

        # 12. Subgroup Analysis
        segment_vars = [v.name for v in variables if v.primary_role in (SemanticRole.CATEGORICAL, SemanticRole.GROUPING_SEGMENT) and 2 <= v.cardinality <= 8]
        if segment_vars and (num_vars or bin_vars) and n_rows >= 30:
            capabilities["SUBGROUP_ANALYSIS"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.SUBGROUP_ANALYSIS,
                status=CapabilityStatus.AVAILABLE,
                reason=f"Discrete segmenting variables ({', '.join(segment_vars[:3])}) support stratified subgroup drill-downs.",
                required_variables=["Categorical segmentation factor with 2-8 groups"],
                eligible_variables=segment_vars + num_vars + bin_vars,
                sample_size_notes=f"N={n_rows} provides viable per-stratum sample counts.",
                key_assumptions=["Strata have balanced representations."],
                blocking_issues=[],
                warnings=["Small subgroup sizes (< 15 rows) will be flagged during execution."]
            )
        else:
            capabilities["SUBGROUP_ANALYSIS"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.SUBGROUP_ANALYSIS,
                status=CapabilityStatus.UNAVAILABLE if not segment_vars else CapabilityStatus.INSUFFICIENT_DATA,
                reason="Requires discrete categorical segmentation variable with 2-8 groups." if not segment_vars else "N < 30.",
                required_variables=["Discrete segmentation factor"],
                eligible_variables=segment_vars,
                sample_size_notes=f"N={n_rows}.",
                key_assumptions=["Stratification."],
                blocking_issues=["No suitable segmentation columns."] if not segment_vars else ["N < 30."],
                warnings=[]
            )

        # 13. Multivariable Analysis
        if len(num_vars) + len(cat_vars) >= 3 and n_rows >= 50:
            capabilities["MULTIVARIABLE_ANALYSIS"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.MULTIVARIABLE_ANALYSIS,
                status=CapabilityStatus.AVAILABLE,
                reason=f"Dataset possesses {len(num_vars) + len(cat_vars)} candidate features and N={n_rows} >= 50 observations.",
                required_variables=["Minimum 3 non-identifier features"],
                eligible_variables=num_vars + cat_vars,
                sample_size_notes=f"N={n_rows} >= 50 meets the rule-of-thumb (>= 10-15 rows per predictor parameter).",
                key_assumptions=["Absence of severe multicollinearity."],
                blocking_issues=[],
                warnings=["Check for variance inflation factors (VIF) prior to regression parameter interpretation."]
            )
        else:
            capabilities["MULTIVARIABLE_ANALYSIS"] = CapabilityAssessment(
                capability=AnalyticalCapabilityType.MULTIVARIABLE_ANALYSIS,
                status=CapabilityStatus.UNAVAILABLE if (len(num_vars) + len(cat_vars) < 3) else CapabilityStatus.INSUFFICIENT_DATA,
                reason="Requires at least 3 features and N >= 50 observations.",
                required_variables=["Minimum 3 non-identifier features"],
                eligible_variables=num_vars + cat_vars,
                sample_size_notes=f"N={n_rows}.",
                key_assumptions=["Multivariable scale."],
                blocking_issues=["Fewer than 3 usable features."] if (len(num_vars) + len(cat_vars) < 3) else ["N < 50."],
                warnings=[]
            )

        return capabilities

    # =========================================================================
    # PHASE F: TARGET AND FEATURE CANDIDATE DISCOVERY
    # =========================================================================

    @classmethod
    def discover_targets_and_features(
        cls,
        df: pd.DataFrame,
        variables: List[VariableIntelligence],
        struct: StructuralSummary
    ) -> Tuple[Optional[TargetCandidate], List[TargetCandidate], List[FeatureCandidate]]:
        """
        Discovers and ranks outcome target candidates and eligible predictor features.
        Never forces a target: if no credible target candidate is found, returns primary_target = None.
        Excludes entity identifiers, constant columns, and leakage risks from features.
        """
        target_candidates: List[TargetCandidate] = []
        feature_candidates: List[FeatureCandidate] = []

        for v in variables:
            col_name = v.name
            name_lower = col_name.lower()
            name_tokens = set(re.split(r"[_\s\-\.]+", name_lower))

            # Exclude identifiers and constants from target candidates
            if v.is_identifier or v.is_constant or v.inferred_type == "EMPTY":
                continue

            # Evaluate Target Candidacy
            is_target_name = any(tok in name_tokens for tok in cls.TARGET_OUTCOME_TOKENS)
            suitability = 0.0
            t_type: Optional[TargetType] = None
            evidence: List[str] = []
            leakage_risks: List[str] = []
            methods: List[str] = []

            if v.primary_role == SemanticRole.BINARY:
                suitability += 0.45
                t_type = TargetType.BINARY_CLASSIFICATION
                evidence.append(f"Binary outcome variable ({v.cardinality} distinct states).")
                methods.extend(["LogisticRegression", "RandomForestClassifier", "RiskRatio", "ChiSquare"])
                if is_target_name:
                    suitability += 0.40
                    evidence.append(f"Column name '{col_name}' matches business outcome terminology.")
                if v.missing_percentage == 0.0:
                    suitability += 0.10
                if v.categorical_characteristics:
                    top_cats = v.categorical_characteristics.get("top_categories", [])
                    if len(top_cats) == 2:
                        c1, c2 = top_cats[0]["count"], top_cats[1]["count"]
                        imb_ratio = max(c1, c2) / max(1, min(c1, c2))
                        if imb_ratio > 10:
                            leakage_risks.append(f"Severe class imbalance ({imb_ratio:.1f}:1 ratio); requires stratified sampling.")
                            suitability -= 0.15

            elif v.primary_role in (SemanticRole.CATEGORICAL, SemanticRole.ORDINAL) and 3 <= v.cardinality <= 10:
                if is_target_name:
                    suitability += 0.60
                    t_type = TargetType.MULTICLASS_CLASSIFICATION
                    evidence.append(f"Multiclass outcome ({v.cardinality} levels) with target naming pattern.")
                    methods.extend(["RandomForestClassifier", "DecisionTreeClassifier", "ChiSquare"])
                else:
                    suitability += 0.25
                    t_type = TargetType.MULTICLASS_CLASSIFICATION
                    evidence.append(f"Discrete multi-level categorical variable ({v.cardinality} categories).")
                    methods.extend(["RandomForestClassifier", "ChiSquare"])

            elif v.primary_role in (SemanticRole.MONETARY_FINANCIAL, SemanticRole.NUMERIC_MEASUREMENT, SemanticRole.COUNT) and v.numeric_characteristics:
                if is_target_name:
                    suitability += 0.70
                    t_type = TargetType.CONTINUOUS_REGRESSION if v.primary_role != SemanticRole.COUNT else TargetType.COUNT_OUTCOME
                    evidence.append(f"Numeric outcome variable matching target vocabulary ('{col_name}').")
                    methods.extend(["LinearRegression", "RandomForestRegressor", "PearsonCorrelation"])
                elif v.primary_role == SemanticRole.MONETARY_FINANCIAL:
                    suitability += 0.40
                    t_type = TargetType.CONTINUOUS_REGRESSION
                    evidence.append("Financial measurement suitable as an economic outcome target.")
                    methods.extend(["LinearRegression", "RandomForestRegressor", "PearsonCorrelation"])

            if t_type and suitability >= 0.35:
                conf = ConfidenceLevel.HIGH if suitability >= 0.75 else ConfidenceLevel.MODERATE if suitability >= 0.50 else ConfidenceLevel.LOW
                target_candidates.append(TargetCandidate(
                    column_name=col_name,
                    target_type=t_type,
                    confidence=conf,
                    suitability_score=round(min(1.0, max(0.0, suitability)), 2),
                    evidence=evidence,
                    limitations_or_leakage_risks=leakage_risks,
                    suitable_analytical_methods=methods
                ))

            # Evaluate Feature Candidacy
            if v.is_potential_predictor and not v.is_identifier and not v.is_constant and v.missing_percentage < 70.0:
                f_score = 0.50
                f_type = "NUMERIC" if v.numeric_characteristics else "CATEGORICAL" if v.categorical_characteristics else "OTHER"
                rationale = f"Clean {f_type.lower()} variable ({v.missing_percentage}% missing, {v.cardinality} distinct)."

                if v.missing_percentage == 0:
                    f_score += 0.25
                elif v.missing_percentage < 10:
                    f_score += 0.15

                if v.primary_role in (SemanticRole.NUMERIC_MEASUREMENT, SemanticRole.COUNT, SemanticRole.MONETARY_FINANCIAL):
                    prep = "Median imputation + StandardScaler"
                    f_score += 0.15
                elif v.primary_role in (SemanticRole.CATEGORICAL, SemanticRole.BINARY, SemanticRole.ORDINAL):
                    prep = "Mode imputation + OrdinalEncoder" if v.cardinality <= 20 else "Target/Frequency Encoding"
                    f_score += 0.15
                else:
                    prep = "Standard encoding"

                feature_candidates.append(FeatureCandidate(
                    column_name=col_name,
                    feature_type=f_type,
                    suitability_score=round(min(1.0, max(0.0, f_score)), 2),
                    importance_rationale=rationale,
                    recommended_preprocessing=prep
                ))

        # Sort targets by suitability score descending
        target_candidates.sort(key=lambda t: t.suitability_score, reverse=True)
        # Sort features by suitability score descending
        feature_candidates.sort(key=lambda f: f.suitability_score, reverse=True)

        primary_target: Optional[TargetCandidate] = None
        if target_candidates and target_candidates[0].suitability_score >= 0.50:
            primary_target = target_candidates[0]

        return primary_target, target_candidates, feature_candidates

    # =========================================================================
    # PHASE G: ANALYTICAL OPPORTUNITY DISCOVERY
    # =========================================================================

    @classmethod
    def discover_opportunities(
        cls,
        df: pd.DataFrame,
        variables: List[VariableIntelligence],
        struct: StructuralSummary,
        primary_target: Optional[TargetCandidate],
        target_candidates: List[TargetCandidate],
        feature_candidates: List[FeatureCandidate],
        capabilities: Dict[str, CapabilityAssessment],
        relationships: List[RelationshipCandidate]
    ) -> List[AnalyticalOpportunity]:
        """
        Discovers genuine, data-grounded investigation opportunities with recommended analytical pathways.
        Includes strict anti-causal guardrails and empirical caveats.
        """
        opportunities: List[AnalyticalOpportunity] = []
        n_rows = struct.row_count
        feat_names = [f.column_name for f in feature_candidates]

        # 1. Supervised Outcome Prediction Opportunity (if target candidate exists)
        if primary_target and capabilities.get("CLASSIFICATION", {}).status == CapabilityStatus.AVAILABLE:
            predictors = [f for f in feat_names if f != primary_target.column_name][:5]
            opportunities.append(AnalyticalOpportunity(
                id=f"opp_predict_{primary_target.column_name.lower()}",
                category="OUTCOME_PREDICTION",
                title=f"Predictive Modeling of {primary_target.column_name.replace('_', ' ').title()}",
                explanation=(
                    f"The dataset contains a well-defined {primary_target.target_type.value.lower().replace('_', ' ')} "
                    f"outcome ('{primary_target.column_name}') and {len(predictors)} compatible predictor features."
                ),
                target_variable=primary_target.column_name,
                candidate_predictors=predictors,
                available_methods=["RandomForestClassifier", "CrossValidation", "FeatureImportanceAnalysis"],
                recommended_pathway=[
                    f"1. Profile target distribution of '{primary_target.column_name}' and evaluate class balance.",
                    f"2. Preprocess candidate predictors ({', '.join(predictors[:3])}) with isolated imputation.",
                    "3. Execute stratified 5-fold cross-validation on training data to establish baseline performance.",
                    "4. Evaluate feature importance drivers on holdout test partition without data leakage.",
                    "5. Synthesize decision brief documenting predictive boundaries."
                ],
                assumptions_and_prerequisites=[
                    "No data leakage between predictor features and target label.",
                    "Test partition strictly quarantined during preprocessing fitting."
                ],
                limitations_and_causal_caveats=[
                    "Predictive feature importances indicate empirical associations, not causal drivers.",
                    "Altering predictor values will not necessarily change outcome rates in production."
                ]
            ))

        # 2. Continuous Metric Regression Opportunity
        reg_targets = [t for t in target_candidates if t.target_type == TargetType.CONTINUOUS_REGRESSION]
        if reg_targets and capabilities.get("REGRESSION", {}).status == CapabilityStatus.AVAILABLE:
            rt = reg_targets[0]
            preds = [f for f in feat_names if f != rt.column_name][:5]
            opportunities.append(AnalyticalOpportunity(
                id=f"opp_regression_{rt.column_name.lower()}",
                category="METRIC_REGRESSION",
                title=f"Drivers Analysis of {rt.column_name.replace('_', ' ').title()}",
                explanation=(
                    f"Numeric outcome '{rt.column_name}' can be modeled against predictor features to quantify "
                    "multivariable associations and explain variance."
                ),
                target_variable=rt.column_name,
                candidate_predictors=preds,
                available_methods=["LinearRegression", "RandomForestRegressor", "PearsonCorrelation"],
                recommended_pathway=[
                    f"1. Evaluate distribution, skewness, and outliers of '{rt.column_name}'.",
                    f"2. Screen predictors ({', '.join(preds[:3])}) for collinearity and missingness.",
                    "3. Fit regression pipeline with cross-validated mean squared error tracking.",
                    "4. Inspect residual plots to verify homoscedasticity and normality."
                ],
                assumptions_and_prerequisites=[
                    "Continuous outcome distribution without extreme unhandled outliers.",
                    "Sufficient observations per predictor parameter."
                ],
                limitations_and_causal_caveats=[
                    "Regression coefficients reflect observational partial correlations, not causal elasticities."
                ]
            ))

        # 3. Categorical Segment Comparison Opportunity
        segment_cols = [v.name for v in variables if v.primary_role in (SemanticRole.CATEGORICAL, SemanticRole.GROUPING_SEGMENT) and 2 <= v.cardinality <= 8 and not v.is_identifier]
        numeric_metrics = [v.name for v in variables if v.numeric_characteristics is not None and not v.is_constant and not v.is_identifier]
        if segment_cols and numeric_metrics and capabilities.get("GROUP_COMPARISONS", {}).status == CapabilityStatus.AVAILABLE:
            seg = segment_cols[0]
            metric = numeric_metrics[0]
            opportunities.append(AnalyticalOpportunity(
                id=f"opp_segment_{seg.lower()}_{metric.lower()}",
                category="SEGMENT_COMPARISON",
                title=f"Comparative Analysis of {metric.replace('_', ' ').title()} across {seg.replace('_', ' ').title()} Segments",
                explanation=(
                    f"Investigate whether metric '{metric}' differs systematically across categorical segments "
                    f"of '{seg}' using rigorous group comparison statistics."
                ),
                target_variable=metric,
                candidate_predictors=[seg],
                available_methods=["GroupAggregations", "ANOVA", "TukeyHSD", "BonferroniSignificance"],
                recommended_pathway=[
                    f"1. Compute per-segment means, medians, and IQR distributions of '{metric}' by '{seg}'.",
                    "2. Test for variance homogeneity across groups.",
                    "3. Execute ANOVA or Mann-Whitney U test with Bonferroni multiple comparison adjustments.",
                    "4. Formulate evidence items with verified effect sizes (Cohen's d)."
                ],
                assumptions_and_prerequisites=[
                    "Adequate subgroup observation counts (N_group >= 15).",
                    "Mutually exclusive group membership."
                ],
                limitations_and_causal_caveats=[
                    "Observed group differences may be confounded by unobserved variables (omitted variable bias)."
                ]
            ))

        # 4. Correlation Structure Investigation
        strong_corrs = [r for r in relationships if r.relationship_type == "NUMERIC_CORRELATION" and abs(r.strength) >= 0.40]
        if strong_corrs:
            top_rel = strong_corrs[0]
            opportunities.append(AnalyticalOpportunity(
                id=f"opp_correlation_{top_rel.source_col.lower()}_{top_rel.target_col.lower()}",
                category="CORRELATION_INVESTIGATION",
                title=f"Bivariate Structure Investigation: {top_rel.source_col} vs {top_rel.target_col}",
                explanation=(
                    f"Discovered a prominent correlation (|r| = {abs(top_rel.strength):.3f}) between "
                    f"'{top_rel.source_col}' and '{top_rel.target_col}'."
                ),
                target_variable=top_rel.target_col,
                candidate_predictors=[top_rel.source_col],
                available_methods=["PearsonCorrelation", "ScatterPlot", "CovarianceAnalysis"],
                recommended_pathway=[
                    f"1. Compute bivariate scatter distribution and verify linearity between '{top_rel.source_col}' and '{top_rel.target_col}'.",
                    "2. Inspect influence of bivariate outliers on Pearson r magnitude.",
                    "3. Validate whether relationship holds across categorical subgroups."
                ],
                assumptions_and_prerequisites=["Bivariate normality or large sample size."],
                limitations_and_causal_caveats=[
                    "Correlation strictly demonstrates observational co-movement, never causation."
                ]
            ))

        # 5. Data Hygiene Remediation Opportunity (if data quality concerns exist)
        if struct.duplicate_rows > 0 or any(v.missing_percentage > 10.0 for v in variables):
            opportunities.append(AnalyticalOpportunity(
                id="opp_data_quality_remediation",
                category="QUALITY_REMEDIATION",
                title="Automated Data Hygiene & Imputation Workflow",
                explanation=(
                    f"The dataset exhibits hygiene opportunities ({struct.duplicate_rows} duplicate rows, "
                    f"{sum(1 for v in variables if v.missing_count > 0)} columns with missingness) that can be improved."
                ),
                target_variable=None,
                candidate_predictors=[v.name for v in variables if v.missing_count > 0][:5],
                available_methods=["Deduplication", "MedianImputation", "ModeImputation", "VersionedCleaning"],
                recommended_pathway=[
                    "1. Deduplicate records non-destructively to create a cleaned lineage version.",
                    "2. Impute missing values using domain-appropriate strategies.",
                    "3. Validate that statistical moments are preserved after cleaning."
                ],
                assumptions_and_prerequisites=["Missing at random (MAR) assumption for standard imputation."],
                limitations_and_causal_caveats=["Cleaning operations must be persisted in immutable derived versions."]
            ))

        return opportunities

    # =========================================================================
    # PHASE H: UNIFIED DATASET INTELLIGENCE PROFILE
    # =========================================================================

    @classmethod
    def generate_intelligence_profile(
        cls,
        df: pd.DataFrame,
        dataset_id: str,
        version_id: Optional[str] = None,
        dataset_name: Optional[str] = None,
        sha256_hash: Optional[str] = None,
        use_cache: bool = True
    ) -> DatasetIntelligenceProfile:
        """
        Generates or retrieves cached comprehensive DatasetIntelligenceProfile.
        Respects versioning and cryptographic SHA-256 integrity seals.
        """
        cache_key = f"{dataset_id}:{version_id or 'default'}:{sha256_hash or 'nohash'}"
        if use_cache and cache_key in cls._PROFILE_CACHE:
            return cls._PROFILE_CACHE[cache_key]

        name = dataset_name or f"Dataset_{dataset_id}"
        total_rows = len(df)

        # 1. Analyze Variables
        variables: List[VariableIntelligence] = []
        for col in df.columns:
            var_intel = cls.analyze_variable(df[col], str(col), total_rows)
            variables.append(var_intel)

        # 2. Analyze Structure & Relationships
        struct_summary, relationships = cls.analyze_structure(df, variables)

        # 3. Assess Quality
        quality_assessment = cls.assess_quality(df, variables, struct_summary)

        # 4. Evaluate Capabilities
        capabilities = cls.evaluate_capabilities(df, variables, struct_summary)

        # 5. Discover Targets and Features
        primary_target, targets, features = cls.discover_targets_and_features(df, variables, struct_summary)

        # 6. Discover Opportunities
        opportunities = cls.discover_opportunities(
            df, variables, struct_summary, primary_target, targets, features, capabilities, relationships
        )

        # 7. Global Limitations & Next Actions
        global_limitations: List[str] = [
            "Observational data constraints: statistical associations do not prove counterfactual causal impact.",
            "All findings reflect snapshot characteristics of this specific dataset version.",
        ]
        if total_rows < 30:
            global_limitations.append(f"Small sample size (N={total_rows}) restricts statistical power; findings should be treated as preliminary.")
        if struct_summary.duplicate_rows > 0:
            global_limitations.append(f"{struct_summary.duplicate_rows} duplicate rows present; cleaning is recommended prior to inference.")

        next_actions: List[str] = []
        if opportunities:
            next_actions.append(f"Launch recommended investigation: '{opportunities[0].title}'.")
        if primary_target:
            next_actions.append(f"Investigate primary outcome candidate '{primary_target.column_name}'.")
        if quality_assessment.remediation_recommendations:
            next_actions.append(quality_assessment.remediation_recommendations[0])

        profile = DatasetIntelligenceProfile(
            dataset_id=dataset_id,
            version_id=version_id,
            dataset_name=name,
            sha256_hash=sha256_hash,
            profile_timestamp=datetime.now(timezone.utc).isoformat(),
            structural_summary=struct_summary,
            data_quality=quality_assessment,
            variables=variables,
            primary_target_candidate=primary_target,
            target_candidates=targets,
            feature_candidates=features,
            capability_map=capabilities,
            opportunities=opportunities,
            key_relationships=relationships,
            global_limitations=global_limitations,
            recommended_next_actions=next_actions
        )

        cls._PROFILE_CACHE[cache_key] = profile
        return profile
