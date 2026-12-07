"""
AURA Statistical Interpretation Service
Reusable, evidence-grounded statistical interpretation utilities.
Prevents fabricated claims, hardcoded p-values, and unwarranted significance assertions.
"""
from typing import Dict, Any, Optional, List, Tuple
import math


class StatisticalInterpretationService:
    """
    Centralized, deterministic statistical interpretation utility.
    Translates computational metrics (p-values, effect sizes, confidence intervals, sample sizes)
    into truthful, rigorous scientific statements.
    """

    @staticmethod
    def format_p_value(p: Optional[float]) -> str:
        """Formats a p-value with appropriate precision without false precision."""
        if p is None or math.isnan(p):
            return "p = UNAVAILABLE"
        if p < 0.0001:
            return "p < 0.0001"
        if p < 0.001:
            return f"p = {p:.4f}"
        if p < 0.01:
            return f"p = {p:.3f}"
        return f"p = {p:.4f}"

    @staticmethod
    def evaluate_significance(
        p_value: Optional[float],
        alpha: float = 0.05,
        adjusted_alpha: Optional[float] = None,
        confidence_interval: Optional[Tuple[float, float]] = None,
        null_value: float = 0.0,
    ) -> Dict[str, Any]:
        """
        Determines statistical significance against nominal and adjusted alpha thresholds.
        Also checks whether confidence intervals include the null value.
        """
        effective_alpha = adjusted_alpha if adjusted_alpha is not None else alpha

        if p_value is None or math.isnan(p_value):
            return {
                "is_significant": False,
                "p_value": None,
                "nominal_alpha": alpha,
                "effective_alpha": effective_alpha,
                "ci_excludes_null": None,
                "verdict": "UNAVAILABLE",
                "narrative": "Statistical significance cannot be determined: p-value is unavailable or non-finite."
            }

        is_p_sig = p_value < effective_alpha

        ci_excludes_null = None
        if confidence_interval is not None and len(confidence_interval) == 2:
            low, high = confidence_interval
            if not (math.isnan(low) or math.isnan(high)):
                ci_excludes_null = (low > null_value) or (high < null_value)

        # Joint decision: p-value must meet alpha, and if CI is available, CI must not contradict
        if is_p_sig:
            if ci_excludes_null is False:
                # Contradiction or marginal case
                verdict = "MARGINAL_OR_UNRESOLVED"
                narrative = (
                    f"p-value ({StatisticalInterpretationService.format_p_value(p_value)}) falls below alpha ({effective_alpha:.4f}), "
                    f"but confidence interval [{confidence_interval[0]:.2f}, {confidence_interval[1]:.2f}] spans the null value ({null_value})."
                )
            else:
                verdict = "STATISTICALLY_SIGNIFICANT"
                threshold_note = f"adjusted alpha = {effective_alpha:.4f}" if adjusted_alpha is not None else f"alpha = {alpha:.2f}"
                narrative = f"Statistically significant ({StatisticalInterpretationService.format_p_value(p_value)} vs {threshold_note})."
        else:
            verdict = "NOT_STATISTICALLY_SIGNIFICANT"
            threshold_note = f"threshold = {effective_alpha:.4f}" if adjusted_alpha is not None else f"alpha = {alpha:.2f}"
            narrative = f"Not statistically significant ({StatisticalInterpretationService.format_p_value(p_value)} >= {threshold_note}). Fail to reject null hypothesis."

        return {
            "is_significant": (verdict == "STATISTICALLY_SIGNIFICANT"),
            "p_value": p_value,
            "nominal_alpha": alpha,
            "effective_alpha": effective_alpha,
            "ci_excludes_null": ci_excludes_null,
            "verdict": verdict,
            "narrative": narrative
        }

    @staticmethod
    def interpret_cramers_v(v: Optional[float]) -> str:
        """Standard Cohen qualitative benchmarks for Cramér's V (df=1 or df>1)."""
        if v is None or math.isnan(v):
            return "Unavailable"
        abs_v = abs(v)
        if abs_v < 0.10:
            return "Negligible effect"
        if abs_v < 0.30:
            return "Small effect"
        if abs_v < 0.50:
            return "Moderate effect"
        return "Strong effect"

    @staticmethod
    def interpret_cohens_d(d: Optional[float]) -> str:
        """Standard Cohen's d qualitative effect sizes."""
        if d is None or math.isnan(d):
            return "Unavailable"
        abs_d = abs(d)
        if abs_d < 0.20:
            return "Negligible"
        if abs_d < 0.50:
            return "Small"
        if abs_d < 0.80:
            return "Medium"
        return "Large"

    @staticmethod
    def interpret_pearson_r(r: Optional[float]) -> str:
        """Standard Pearson correlation qualitative benchmarks."""
        if r is None or math.isnan(r):
            return "Unavailable"
        abs_r = abs(r)
        if abs_r < 0.10:
            return "Negligible linear relationship"
        if abs_r < 0.30:
            return "Weak linear relationship"
        if abs_r < 0.50:
            return "Moderate linear relationship"
        return "Strong linear relationship"

    @classmethod
    def generate_bivariate_categorical_claim(
        cls,
        cat_col: str,
        target_col: str,
        chi2_res: Dict[str, Any],
        adjusted_alpha: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Generates evidence-grounded claim text for Chi-square and Relative Risk analysis.
        Strictly prevents claiming statistical significance when p >= alpha.
        """
        p_val = chi2_res.get("p_value")
        chi2_val = chi2_res.get("chi2_statistic", 0.0)
        cramers_v = chi2_res.get("cramers_v", 0.0)
        sample_size = chi2_res.get("total_sample_size", 0)
        delta_pp = chi2_res.get("rate_delta_pp", 0.0)
        rr_val = chi2_res.get("risk_ratio")
        ci_list = chi2_res.get("risk_ratio_95_ci") or [0.0, 0.0]

        ci_tuple = (ci_list[0], ci_list[1]) if len(ci_list) == 2 and rr_val is not None else None
        sig_eval = cls.evaluate_significance(
            p_val,
            alpha=0.05,
            adjusted_alpha=adjusted_alpha,
            confidence_interval=ci_tuple,
            null_value=1.0  # Relative risk null is 1.0
        )

        p_str = cls.format_p_value(p_val)
        v_qual = cls.interpret_cramers_v(cramers_v)

        rr_str = f"RR = {rr_val:.2f}x [95% CI: {ci_list[0]:.2f}, {ci_list[1]:.2f}]" if rr_val is not None else "RR = N/A"

        if sig_eval["is_significant"]:
            significance_phrase = f"Statistically significant ({sig_eval['narrative']})"
            finding_text = (
                f"Formal categorical test establishes a statistically significant association between '{cat_col}' and '{target_col}' "
                f"(chi2 = {chi2_val:.2f}, {p_str}, Cramér's V = {cramers_v:.3f} [{v_qual}], {rr_str}, N = {sample_size})."
            )
        else:
            significance_phrase = f"Not statistically significant ({sig_eval['narrative']})"
            finding_text = (
                f"Categorical test evaluated '{cat_col}' against '{target_col}' but did NOT establish statistical significance "
                f"(chi2 = {chi2_val:.2f}, {p_str}, Cramér's V = {cramers_v:.3f} [{v_qual}], {rr_str}, N = {sample_size}). "
                f"Data do not warrant rejecting the null hypothesis of independence."
            )

        impact_msg = (
            f"Chi-square test of independence for '{cat_col}' vs '{target_col}': chi2 = {chi2_val:.2f}, "
            f"{p_str}, Cramér's V = {cramers_v:.3f}, delta = {delta_pp:.1f} pp, {rr_str}. {significance_phrase}"
        )

        return {
            "claim": impact_msg,
            "finding_text": finding_text,
            "is_significant": sig_eval["is_significant"],
            "p_value_formatted": p_str,
            "significance_eval": sig_eval,
            "cramers_v_qualitative": v_qual,
            "sample_size": sample_size,
        }
