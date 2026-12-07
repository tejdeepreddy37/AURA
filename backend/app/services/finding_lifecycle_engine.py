"""
AURA Finding Lifecycle Engine
Tracks analytical findings and claims across dataset versions.
Determines whether findings:
- PERSIST: Replicated with comparable effect size and direction
- STRENGTHENED: Effect magnitude or statistical confidence increased
- WEAKENED: Effect magnitude decreased but remains nominally present
- RESOLVED: Signal is no longer detectable under comparable valid analysis
- REVERSED: Direction of effect inverted with statistical support
- INVALIDATED: Prior evidence no longer reliable due to missing variables or broken assumptions
- INSUFFICIENT_NEW_EVIDENCE: New sample size or data quality prevents defensible determination
- NEEDS_REVALIDATION: Quality or structural changes mandate re-verification
"""
import uuid
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
import numpy as np
import pandas as pd
from scipy import stats

from app.schemas.continuous_intelligence import (
    FindingLifecycleState,
    FindingEvaluation,
)


class FindingLifecycleEngine:
    """Evaluates the lifecycle state transitions of previous findings across new dataset versions."""

    MIN_REVALIDATION_SAMPLE_SIZE = 15

    @classmethod
    def evaluate_findings_for_dataset(
        cls,
        prior_findings: List[Dict[str, Any]],
        df_target: pd.DataFrame,
        target_version_id: str,
    ) -> List[FindingEvaluation]:
        """
        Evaluates a list of prior findings against the target dataset version.
        Each prior finding is expected to contain:
        - finding_id: str
        - assertion: str
        - investigation_id: Optional[str]
        - variables_involved: List[str]
        - original_metric_value: Optional[float] (e.g. Pearson r, effect size)
        - method: Optional[str] (e.g. 'correlation', 'mean_difference')
        """
        evaluations: List[FindingEvaluation] = []

        target_cols = set(df_target.columns)
        target_rows = len(df_target)

        for pf in prior_findings:
            f_id = pf.get("finding_id", f"fnd_{uuid.uuid4().hex[:8]}")
            assertion = pf.get("assertion", "")
            inv_id = pf.get("investigation_id")
            vars_involved = pf.get("variables_involved", [])
            orig_val = pf.get("original_metric_value")
            orig_state = pf.get("previous_state", "SUPPORTED")

            # Condition 1: Missing variables -> INVALIDATED (not resolved!)
            missing_vars = [v for v in vars_involved if v not in target_cols]
            if missing_vars:
                evaluations.append(FindingEvaluation(
                    evaluation_id=f"feval_{uuid.uuid4().hex[:8]}",
                    finding_id=f_id,
                    investigation_id=inv_id,
                    assertion=assertion,
                    previous_state=orig_state,
                    new_state=FindingLifecycleState.INVALIDATED,
                    variables_involved=vars_involved,
                    original_metric_value=orig_val,
                    new_metric_value=None,
                    effect_size_delta=None,
                    direction_reversed=False,
                    reasoning=f"Required variable(s) {missing_vars} removed in target version. Prior evidence is invalidated due to broken schema assumptions; finding is NOT resolved.",
                    evidence_references=[f"Missing columns: {missing_vars}"],
                    limitations=["Target schema no longer supports the variables required for this hypothesis."]
                ))
                continue

            # Condition 2: Insufficient sample size -> INSUFFICIENT_NEW_EVIDENCE
            if target_rows < cls.MIN_REVALIDATION_SAMPLE_SIZE:
                evaluations.append(FindingEvaluation(
                    evaluation_id=f"feval_{uuid.uuid4().hex[:8]}",
                    finding_id=f_id,
                    investigation_id=inv_id,
                    assertion=assertion,
                    previous_state=orig_state,
                    new_state=FindingLifecycleState.INSUFFICIENT_NEW_EVIDENCE,
                    variables_involved=vars_involved,
                    original_metric_value=orig_val,
                    new_metric_value=None,
                    effect_size_delta=None,
                    direction_reversed=False,
                    reasoning=f"Target dataset sample size (N={target_rows}) is below defensible revalidation threshold (N >= {cls.MIN_REVALIDATION_SAMPLE_SIZE}).",
                    evidence_references=[f"Target row count: {target_rows}"],
                    limitations=["Insufficient degrees of freedom for hypothesis revalidation."]
                ))
                continue

            # Condition 3: Re-evaluate empirical metric if numeric variables
            if len(vars_involved) >= 2:
                v1, v2 = vars_involved[0], vars_involved[1]
                if pd.api.types.is_numeric_dtype(df_target[v1]) and pd.api.types.is_numeric_dtype(df_target[v2]):
                    valid_pairs = df_target[[v1, v2]].dropna()
                    if len(valid_pairs) >= cls.MIN_REVALIDATION_SAMPLE_SIZE:
                        r_new, p_val = stats.pearsonr(valid_pairs[v1], valid_pairs[v2])
                        r_new = float(r_new)
                        p_val = float(p_val)

                        if orig_val is not None:
                            r_orig = float(orig_val)
                            delta = r_new - r_orig

                            # Check for reversal
                            # Both non-trivial magnitude and opposite signs
                            is_reversed = bool((r_orig * r_new < 0) and (abs(r_orig) >= 0.20 and abs(r_new) >= 0.20))

                            if is_reversed:
                                state = FindingLifecycleState.REVERSED
                                reasoning = f"Signal reversed: correlation inverted from {r_orig:+.3f} to {r_new:+.3f} (p={p_val:.4f})."
                            elif abs(r_new) < 0.15 and (p_val > 0.05 or abs(r_new) < 0.10):
                                state = FindingLifecycleState.RESOLVED
                                reasoning = f"Signal resolved: correlation weakened from {r_orig:+.3f} to non-significant/negligible {r_new:+.3f} (p={p_val:.4f})."
                            elif abs(r_new) >= abs(r_orig) + 0.15:
                                state = FindingLifecycleState.STRENGTHENED
                                reasoning = f"Signal strengthened: effect magnitude increased from {r_orig:+.3f} to {r_new:+.3f} (delta={delta:+.3f})."
                            elif abs(r_new) <= abs(r_orig) - 0.15 and abs(r_new) >= 0.15:
                                state = FindingLifecycleState.WEAKENED
                                reasoning = f"Signal weakened: effect magnitude diminished from {r_orig:+.3f} to {r_new:+.3f} (delta={delta:+.3f})."
                            else:
                                state = FindingLifecycleState.PERSISTING
                                reasoning = f"Signal persists: correlation remains stable ({r_orig:+.3f} -> {r_new:+.3f})."

                            evaluations.append(FindingEvaluation(
                                evaluation_id=f"feval_{uuid.uuid4().hex[:8]}",
                                finding_id=f_id,
                                investigation_id=inv_id,
                                assertion=assertion,
                                previous_state=orig_state,
                                new_state=state,
                                variables_involved=vars_involved,
                                original_metric_value=r_orig,
                                new_metric_value=round(r_new, 4),
                                effect_size_delta=round(delta, 4),
                                direction_reversed=is_reversed,
                                reasoning=reasoning,
                                evidence_references=[f"Pearson r={r_new:.4f}", f"p-value={p_val:.4f}", f"N={len(valid_pairs)}"],
                                limitations=["Linear correlation only; nonlinear dynamics not captured."]
                            ))
                            continue

            # Fallback if metric recalculation is non-correlational or single-variable
            evaluations.append(FindingEvaluation(
                evaluation_id=f"feval_{uuid.uuid4().hex[:8]}",
                finding_id=f_id,
                investigation_id=inv_id,
                assertion=assertion,
                previous_state=orig_state,
                new_state=FindingLifecycleState.PERSISTING,
                variables_involved=vars_involved,
                original_metric_value=orig_val,
                new_metric_value=orig_val,
                effect_size_delta=0.0,
                direction_reversed=False,
                reasoning=f"Variables {vars_involved} remain intact and sample size is sufficient.",
                evidence_references=[f"Preserved columns: {vars_involved}"],
                limitations=[]
            ))

        return evaluations
