"""
AURA Result Validation Service
Provides independent, defensive analytical reliability validation for all computational outputs.
Ensures no mathematical impossibilities, unhandled NaNs/Infs, or violated statistical rules
(e.g., Cochran's rule for chi-square tests, correlation bounds [-1, 1], probability bounds [0, 1])
flow into evidence or decision briefs without explicit qualification.
"""
from typing import Dict, Any, List, Optional, Tuple, Union
import math
import logging
from app.schemas.investigation import ValidationStatus

logger = logging.getLogger("aura.result_validation")


class ResultValidationService:
    """
    Validates computational engine outputs against statistical and mathematical soundness criteria.
    Classifies outputs as:
      - VALIDATED: Mathematically sound, all rules satisfied.
      - WARNING: Computationally valid but with statistical caveats (e.g. Cochran's rule, small samples).
      - INVALID: Mathematically or logically impossible (e.g. correlation > 1, NaN, negative variance).
      - UNAVAILABLE: Tool computation failed or output is missing.
      - NOT_APPLICABLE: Non-numerical or purely metadata operations.
    """

    @classmethod
    def validate_operation_output(
        cls,
        operation_type: str,
        output: Optional[Dict[str, Any]],
        parameters: Optional[Dict[str, Any]] = None
    ) -> Tuple[ValidationStatus, Dict[str, Any]]:
        """
        Main entry point for evaluating analytical output validity.
        Returns (ValidationStatus, validation_details_dict).
        """
        if output is None:
            return ValidationStatus.UNAVAILABLE, {
                "is_valid": False,
                "status": ValidationStatus.UNAVAILABLE.value,
                "issues": ["Output payload is null or missing"],
                "warnings": []
            }

        issues: List[str] = []
        warnings: List[str] = []

        # 1. Recursive finiteness and impossible values check
        cls._check_finiteness_and_bounds(output, "", issues, warnings)

        # 2. Domain-specific validator based on operation type
        op_norm = operation_type.upper().replace("-", "_").replace(" ", "_")
        
        if "CHI_SQUARE" in op_norm or "CATEGORICAL_ASSOCIATION" in op_norm:
            cls._validate_chi_square(output, issues, warnings)
        elif "OUTLIER" in op_norm and "SENSITIVITY" in op_norm:
            cls._validate_outlier_sensitivity(output, issues, warnings)
        elif "OUTLIER" in op_norm or "TUKEY" in op_norm:
            cls._validate_outliers(output, issues, warnings)
        elif "BIVARIATE" in op_norm or "CORRELATION" in op_norm or "POINT_BISERIAL" in op_norm:
            cls._validate_correlations(output, issues, warnings)
        elif "SUBGROUP" in op_norm or "DRILLDOWN" in op_norm or "INTERACTION" in op_norm:
            cls._validate_subgroups(output, issues, warnings)
        elif "MODEL" in op_norm or "PREDICTIVE" in op_norm or "TRAIN" in op_norm:
            cls._validate_model_metrics(output, issues, warnings)

        # Determine overall status
        if issues:
            status = ValidationStatus.INVALID
            is_valid = False
        elif warnings:
            status = ValidationStatus.WARNING
            is_valid = True
        else:
            status = ValidationStatus.VALIDATED
            is_valid = True

        details = {
            "is_valid": is_valid,
            "status": status.value,
            "issues": issues,
            "warnings": warnings,
            "operation_type": operation_type
        }
        return status, details

    @classmethod
    def _check_finiteness_and_bounds(
        cls,
        data: Any,
        prefix: str,
        issues: List[str],
        warnings: List[str]
    ) -> None:
        """
        Recursively checks data structures for NaN, Inf, -Inf, and bounded metric violations.
        """
        if isinstance(data, dict):
            for k, v in data.items():
                p = f"{prefix}.{k}" if prefix else str(k)
                cls._check_finiteness_and_bounds(v, p, issues, warnings)
        elif isinstance(data, list):
            for i, v in enumerate(data):
                p = f"{prefix}[{i}]"
                cls._check_finiteness_and_bounds(v, p, issues, warnings)
        elif isinstance(data, float):
            if math.isnan(data):
                issues.append(f"Non-finite value at '{prefix}': NaN detected")
            elif math.isinf(data):
                issues.append(f"Non-finite value at '{prefix}': Infinity detected")
            else:
                k_lower = prefix.lower()
                # Correlation bounds check [-1.0, 1.0]
                if any(term in k_lower for term in ["correlation", "pearson_r", "spearman_rho", "point_biserial"]):
                    if not (-1.0001 <= data <= 1.0001):
                        issues.append(f"Impossible correlation at '{prefix}': {data} not in [-1.0, 1.0]")
                # Probability / p-value bounds check [0.0, 1.0]
                elif any(term in k_lower for term in ["p_value", "pvalue", "probability", "roc_auc", "accuracy", "f1_score"]):
                    if not (-0.0001 <= data <= 1.0001):
                        issues.append(f"Impossible probability/rate at '{prefix}': {data} not in [0.0, 1.0]")
                # Sample count non-negativity
                elif any(term in k_lower for term in ["count", "sample_size", "n_observations", "dof"]):
                    if data < 0:
                        issues.append(f"Impossible negative count at '{prefix}': {data} < 0")

    @classmethod
    def _validate_chi_square(
        cls,
        output: Dict[str, Any],
        issues: List[str],
        warnings: List[str]
    ) -> None:
        """
        Validates chi-square test metrics and Cochran's rule (min expected frequency >= 5).
        """
        p_val = output.get("p_value")
        if p_val is not None and isinstance(p_val, (int, float)):
            if not (0.0 <= p_val <= 1.0):
                issues.append(f"Chi-square p_value {p_val} out of bounds [0, 1]")

        cramers_v = output.get("cramers_v")
        if cramers_v is not None and isinstance(cramers_v, (int, float)):
            if not (0.0 <= cramers_v <= 1.0001):
                issues.append(f"Cramer's V {cramers_v} out of bounds [0, 1]")

        dof = output.get("degrees_of_freedom") or output.get("dof")
        if dof is not None and isinstance(dof, (int, float)):
            if dof < 1:
                issues.append(f"Degrees of freedom {dof} must be >= 1")

        # Cochran's rule check: minimum expected cell frequency >= 5
        min_expected = output.get("min_expected_frequency") or output.get("min_expected_count")
        expected_matrix = output.get("expected_frequencies") or output.get("expected_counts")

        if min_expected is not None and isinstance(min_expected, (int, float)):
            if min_expected < 5.0:
                warnings.append(
                    f"Cochran's rule warning: Minimum expected frequency {min_expected:.2f} is < 5.0. "
                    "Chi-square approximation may be inaccurate; interpret with caution."
                )
        elif expected_matrix and isinstance(expected_matrix, list):
            flat_expected = []
            for row in expected_matrix:
                if isinstance(row, list):
                    flat_expected.extend([x for x in row if isinstance(x, (int, float))])
                elif isinstance(row, (int, float)):
                    flat_expected.append(row)
            if flat_expected:
                min_cell = min(flat_expected)
                if min_cell < 5.0:
                    warnings.append(
                        f"Cochran's rule warning: Minimum expected cell count {min_cell:.2f} is < 5.0."
                    )

    @classmethod
    def _validate_outliers(
        cls,
        output: Dict[str, Any],
        issues: List[str],
        warnings: List[str]
    ) -> None:
        """
        Validates Tukey's fences / IQR bounds and outlier detection outputs.
        """
        iqr = output.get("iqr")
        if iqr is not None and isinstance(iqr, (int, float)):
            if iqr < 0:
                issues.append(f"Interquartile range (IQR) cannot be negative: {iqr}")

        lower_fence = output.get("lower_fence")
        upper_fence = output.get("upper_fence")
        if lower_fence is not None and upper_fence is not None:
            if isinstance(lower_fence, (int, float)) and isinstance(upper_fence, (int, float)):
                if lower_fence > upper_fence:
                    issues.append(f"Invalid outlier fences: lower fence ({lower_fence}) > upper fence ({upper_fence})")

        outlier_count = output.get("outlier_count")
        sample_size = output.get("sample_size") or output.get("total_count")
        if outlier_count is not None and sample_size is not None:
            if isinstance(outlier_count, (int, float)) and isinstance(sample_size, (int, float)):
                if outlier_count > sample_size:
                    issues.append(f"Outlier count ({outlier_count}) exceeds total sample size ({sample_size})")

    @classmethod
    def _validate_outlier_sensitivity(
        cls,
        output: Dict[str, Any],
        issues: List[str],
        warnings: List[str]
    ) -> None:
        """
        Validates non-destructive outlier sensitivity comparisons (full vs trimmed).
        """
        full_n = output.get("full_sample_size")
        trimmed_n = output.get("trimmed_sample_size")
        if full_n is not None and trimmed_n is not None:
            if isinstance(full_n, (int, float)) and isinstance(trimmed_n, (int, float)):
                if trimmed_n > full_n:
                    issues.append(f"Trimmed sample size ({trimmed_n}) exceeds full sample size ({full_n})")

        full_mean = output.get("full_mean")
        trimmed_mean = output.get("trimmed_mean")
        mean_shift = output.get("mean_shift")
        if full_mean is not None and trimmed_mean is not None and mean_shift is not None:
            if all(isinstance(x, (int, float)) for x in [full_mean, trimmed_mean, mean_shift]):
                expected_shift = abs(full_mean - trimmed_mean)
                if abs(expected_shift - abs(mean_shift)) > 0.05:
                    warnings.append(
                        f"Mean shift discrepancy: reported {mean_shift}, computed |full - trimmed| = {expected_shift:.4f}"
                    )

    @classmethod
    def _validate_correlations(
        cls,
        output: Dict[str, Any],
        issues: List[str],
        warnings: List[str]
    ) -> None:
        """
        Validates correlation matrices, point-biserial tests, and p-values.
        """
        r = output.get("correlation") or output.get("point_biserial_r") or output.get("r")
        if r is not None and isinstance(r, (int, float)):
            if not (-1.0001 <= r <= 1.0001):
                issues.append(f"Correlation coefficient {r} outside valid boundary [-1.0, 1.0]")
            if abs(r) < 0.05:
                warnings.append(f"Extremely weak correlation observed (|r| = {abs(r):.4f} < 0.05)")

        sample_size = output.get("sample_size") or output.get("n")
        if sample_size is not None and isinstance(sample_size, (int, float)):
            if sample_size < 30:
                warnings.append(f"Small sample size for correlation analysis: N = {sample_size} < 30")

    @classmethod
    def _validate_subgroups(
        cls,
        output: Dict[str, Any],
        issues: List[str],
        warnings: List[str]
    ) -> None:
        """
        Validates subgroup drilldown breakdowns and cell frequencies.
        """
        groups = output.get("subgroups") or output.get("groups") or []
        if isinstance(groups, list):
            for i, g in enumerate(groups):
                if isinstance(g, dict):
                    count = g.get("count") or g.get("n")
                    if count is not None and isinstance(count, (int, float)):
                        if count < 10:
                            warnings.append(f"Subgroup '{g.get('name', f'group_{i}')}' has small cell count (N = {count} < 10)")
                    rate = g.get("rate") or g.get("proportion")
                    if rate is not None and isinstance(rate, (int, float)):
                        if not (0.0 <= rate <= 1.0001):
                            issues.append(f"Subgroup rate out of bounds [0, 1]: {rate}")

    @classmethod
    def _validate_model_metrics(
        cls,
        output: Dict[str, Any],
        issues: List[str],
        warnings: List[str]
    ) -> None:
        """
        Validates ML model metrics, CV scores, and feature importances.
        """
        cv_scores = output.get("cross_validation_scores") or []
        if isinstance(cv_scores, list) and cv_scores:
            for s in cv_scores:
                if isinstance(s, (int, float)) and not (0.0 <= s <= 1.0):
                    issues.append(f"Cross-validation metric {s} out of bounds [0, 1]")

        test_acc = output.get("test_accuracy") or output.get("accuracy")
        if test_acc is not None and isinstance(test_acc, (int, float)):
            if not (0.0 <= test_acc <= 1.0):
                issues.append(f"Accuracy {test_acc} out of bounds [0, 1]")

    @classmethod
    def validate_claim_semantic_alignment(
        cls,
        claim_text: str,
        structured_values: Dict[str, Any]
    ) -> Tuple[bool, List[str]]:
        """
        Validates natural language and semi-structured claims against ground-truth computational outputs.
        Detects contradictions in:
          - Statistical significance claims vs actual p-value.
          - Claimed p-value thresholds (e.g. 'p < 0.001') vs actual p-value.
          - Relative Risk / Odds Ratio significance claims when CI spans 1.0.
          - Claimed association direction (positive/negative) vs computed sign.
          - Claimed sample size (e.g. 'N=600') vs actual evaluated sample size (e.g. N=60).
          - 'Confirmed' or 'proven' assertions when calculation is UNAVAILABLE or missing.
        Returns:
            (is_valid, list_of_contradictions)
        """
        import re
        contradictions: List[str] = []
        if not claim_text or not structured_values:
            return True, contradictions

        claim_lower = claim_text.lower()

        # 1. Check p-value contradictions
        actual_p = (
            structured_values.get("p_value")
            if structured_values.get("p_value") is not None
            else structured_values.get("p_val")
        )
        if actual_p is None:
            actual_p = structured_values.get("p_value_welch_t")
        if actual_p is None:
            actual_p = structured_values.get("p_value_mann_whitney")

        if actual_p is not None and isinstance(actual_p, (int, float)):
            if "p < 0.0001" in claim_lower and actual_p >= 0.0001:
                contradictions.append(
                    f"Contradiction: Claim asserts 'p < 0.0001' but actual computed p-value is {actual_p:.4f}."
                )
            elif "p < 0.001" in claim_lower and actual_p >= 0.001:
                contradictions.append(
                    f"Contradiction: Claim asserts 'p < 0.001' but actual computed p-value is {actual_p:.4f}."
                )
            elif "p < 0.01" in claim_lower and actual_p >= 0.01:
                contradictions.append(
                    f"Contradiction: Claim asserts 'p < 0.01' but actual computed p-value is {actual_p:.4f}."
                )

            is_claimed_sig = any(term in claim_lower for term in [
                "statistically significant", "significant association", "confirmed association", "significant relationship"
            ])
            # Only trigger contradiction if claim asserts significance without qualifying 'not'
            is_negated = any(neg in claim_lower for neg in ["not statistically significant", "did not establish", "no significant", "not significant"])
            if is_claimed_sig and not is_negated and actual_p >= 0.05:
                contradictions.append(
                    f"Contradiction: Claim asserts statistical significance but actual computed p-value is {actual_p:.4f} >= 0.05."
                )

        # 2. Check Relative Risk / Odds Ratio confidence interval spanning 1.0
        ci_rr = structured_values.get("risk_ratio_95_ci") or structured_values.get("ci")
        rr_val = structured_values.get("risk_ratio") or structured_values.get("rr")
        if ci_rr and isinstance(ci_rr, (list, tuple)) and len(ci_rr) == 2:
            ci_low, ci_high = ci_rr[0], ci_rr[1]
            if isinstance(ci_low, (int, float)) and isinstance(ci_high, (int, float)):
                ci_spans_one = (ci_low <= 1.0 <= ci_high)
                is_claimed_sig_risk = ("significant risk" in claim_lower or ("statistically significant" in claim_lower and "rr" in claim_lower))
                is_negated_risk = any(neg in claim_lower for neg in ["not statistically significant", "not significant", "spans 1.0", "spans the null"])
                if ci_spans_one and is_claimed_sig_risk and not is_negated_risk:
                    contradictions.append(
                        f"Contradiction: Claim asserts statistically significant risk, but 95% CI [{ci_low:.2f}, {ci_high:.2f}] spans the null value 1.0."
                    )

        # 3. Check Directional Contradictions (Positive vs Negative)
        r_val = (
            structured_values.get("coefficient")
            if structured_values.get("coefficient") is not None
            else structured_values.get("correlation")
        )
        if r_val is None:
            r_val = structured_values.get("point_biserial_r")
        if r_val is None:
            r_val = structured_values.get("full_correlation")

        if r_val is not None and isinstance(r_val, (int, float)):
            if r_val < -0.05:
                if ("positive correlation" in claim_lower or "positive association" in claim_lower) and "negative" not in claim_lower:
                    contradictions.append(
                        f"Contradiction: Claim asserts positive association, but observed correlation is negative ({r_val:.3f})."
                    )
            elif r_val > 0.05:
                if ("negative correlation" in claim_lower or "negative association" in claim_lower) and "positive" not in claim_lower:
                    contradictions.append(
                        f"Contradiction: Claim asserts negative association, but observed correlation is positive ({r_val:.3f})."
                    )

        # 4. Check Sample Size Contradictions
        actual_n = (
            structured_values.get("total_sample_size")
            if structured_values.get("total_sample_size") is not None
            else structured_values.get("sample_size")
        )
        if actual_n is None:
            actual_n = structured_values.get("total_records")

        if actual_n is not None and isinstance(actual_n, (int, float)) and actual_n > 0:
            n_matches = re.findall(r"\bn\s*=\s*(\d+)\b", claim_lower)
            for nm in n_matches:
                claimed_n = int(nm)
                if abs(claimed_n - actual_n) / actual_n > 0.10:
                    contradictions.append(
                        f"Contradiction: Claim asserts sample size N={claimed_n}, but actual computed sample size is N={int(actual_n)}."
                    )

        # 5. Check "Confirmed" assertion when calculation failed or is unavailable
        calc_status = structured_values.get("calculation_status")
        if calc_status == "UNAVAILABLE":
            if any(term in claim_lower for term in ["confirmed", "established", "demonstrated", "statistically significant"]):
                contradictions.append(
                    "Contradiction: Claim asserts confirmed/established finding, but calculation_status is 'UNAVAILABLE'."
                )

        return (len(contradictions) == 0), contradictions
