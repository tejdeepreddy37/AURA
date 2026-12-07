"""
Agent 4: REASONING_DECISION
Translates natural-language requests into structured queries, interprets computed results,
and formulates evidence-backed business recommendations with uncertainty bounds.
"""
from typing import Dict, Any, List, Optional
import numpy as np
import pandas as pd
from app.services.analytics_service import AnalyticsService
from app.schemas.agent_execution import AgentIdentifier


class ReasoningDecisionAgent:
    name: str = AgentIdentifier.REASONING_DECISION.value
    description: str = "Interprets natural language queries, analyzes computed findings, and synthesizes recommendations."

    def interpret_query(self, query: str, columns: List[str]) -> Dict[str, Any]:
        """Translates user natural language into structured analytical intentions."""
        import re
        q_lower = query.lower()
        words = set(re.findall(r"\b[a-zA-Z_0-9]+\b", q_lower))
        matched_cols = [c for c in columns if c.lower() in q_lower or c.lower() in words]

        intent = "GENERAL_SUMMARY"
        agg_func = "sum"
        target_col = None
        group_col = None

        if any(w in words for w in ["predict", "forecast", "model", "train", "classification", "regression"]):
            intent = "PREDICTIVE_MODELING"
            # Target is likely the matched column or the last noun
            if matched_cols:
                target_col = matched_cols[0]

        elif any(w in words for w in ["trend", "month", "year", "date"]) or "over time" in q_lower:
            intent = "TREND_ANALYSIS"
            agg_func = "sum"

        elif any(w in words for w in ["highest", "top", "most", "maximum", "best", "leading"]):
            intent = "TOP_RANKING"
            agg_func = "sum"

        elif any(w in words for w in ["average", "avg", "mean"]):
            intent = "AVERAGE_COMPARISON"
            agg_func = "mean"

        elif any(w in words for w in ["compare", "breakdown", "distribution", "share"]) or " by " in f" {q_lower} ":
            intent = "GROUP_BREAKDOWN"

        analytical_terms = {
            "profile", "quality", "clean", "summary", "stats", "statistics", "kpi", "metric",
            "data", "report", "overview", "describe", "table", "dataset", "column", "row", "rows",
            "predict", "model", "forecast", "average", "avg", "mean", "sum", "count", "trend",
            "distribution", "highest", "lowest", "top", "breakdown", "correlation", "outlier"
        }
        is_supported = bool(matched_cols or bool(words.intersection(analytical_terms)))

        if not is_supported:
            intent = "UNSUPPORTED_OUT_OF_DOMAIN"

        # Column assignment heuristics
        if matched_cols:
            if len(matched_cols) == 1:
                group_col = matched_cols[0]
            else:
                group_col = matched_cols[0]
                target_col = matched_cols[1]

        # Mission 4 Question Understanding Integration
        qu_dict = None
        try:
            from app.services.question_understanding_service import QuestionUnderstandingService
            import pandas as pd
            df_dummy = pd.DataFrame(columns=columns)
            qu_res = QuestionUnderstandingService.understand_question(
                question=query,
                dataset_id="ds_transient",
                df=df_dummy
            )
            qu_dict = qu_res.model_dump() if hasattr(qu_res, "model_dump") else qu_res.dict()
        except Exception:
            qu_dict = None

        return {
            "intent": intent,
            "is_supported": is_supported,
            "aggregation_function": agg_func,
            "group_column": group_col,
            "metric_column": target_col,
            "matched_columns": matched_cols,
            "question_understanding": qu_dict,
        }

    def synthesize_answer(
        self,
        query: str,
        computed_data: Dict[str, Any],
        profile: Optional[Dict[str, Any]] = None,
        model_result: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Formulates an evidence-grounded natural language explanation with uncertainty caveats."""
        if computed_data.get("is_supported") is False:
            return {
                "answer": "This request is outside the scope of analytical data intelligence for this dataset. AURA operates strictly on empirical dataset columns, statistical aggregations, predictive modeling, and data quality audits.",
                "data_points": {},
                "recommendations": ["Rephrase the question to focus on available dataset metrics, columns, segments, or predictive targets."],
                "caveats": ["Unsupported external non-analytical request."],
                "provenance": "Out-of-domain query guardrail",
            }

        data_points = {}
        narrative_parts = []
        caveats = []
        recommendations = []

        if "data" in computed_data:
            records = computed_data["data"]
            if records:
                top_record = records[0]
                x_val = top_record["x"]
                y_val = top_record["y"]
                data_points["top_entity"] = x_val
                data_points["top_value"] = y_val
                data_points["aggregation"] = computed_data.get("aggregation", "count")

                narrative_parts.append(
                    f"Based on the computed data across {computed_data.get('filtered_rows', 'all')} records, "
                    f"**{x_val}** leads with an aggregated value of **{y_val:,.2f}** "
                    f"({computed_data.get('aggregation', 'sum').upper()} of {computed_data.get('y_column', 'count')})."
                )

                if len(records) > 1:
                    second = records[1]
                    diff = y_val - second["y"]
                    narrative_parts.append(
                        f"This exceeds the second-highest ({second['x']}: {second['y']:,.2f}) by {diff:,.2f}."
                    )
                    recommendations.append(
                        f"Focus optimization and resource allocation on top driver '{x_val}' while monitoring performance in '{second['x']}'."
                    )
            else:
                narrative_parts.append("No records met the requested analytical filtering criteria.")

        if model_result:
            m = model_result.get("metrics", {})
            acc = m.get("accuracy") or m.get("r2_score")
            algo = model_result.get("algorithm", "Model")
            target = model_result.get("target_column")
            data_points["model_performance"] = acc
            narrative_parts.append(
                f"Trained **{algo}** to predict `{target}` with a test score of **{acc}**."
            )
            top_feats = model_result.get("feature_importances", [])[:3]
            if top_feats:
                feat_str = ", ".join([f"{f['feature']} ({f['importance_pct']}%)" for f in top_feats])
                narrative_parts.append(f"The primary predictive drivers are: {feat_str}.")
                recommendations.append(f"Drive interventions targeting key feature `{top_feats[0]['feature']}`.")

        caveats.append("Analysis is based on historical observational data; external unobserved factors may influence performance.")

        return {
            "answer": " ".join(narrative_parts),
            "data_points": data_points,
            "recommendations": recommendations,
            "caveats": caveats,
            "provenance": computed_data.get("provenance", "Computed from verified dataset slice"),
        }

    def evaluate_plan_feasibility(self, plan: Any) -> Dict[str, Any]:
        """Evaluates whether an analytical plan is sufficient to answer the core research question."""
        status = getattr(plan, "plan_status", "UNKNOWN")
        readiness = getattr(plan, "execution_readiness", "UNKNOWN")
        return {
            "plan_id": getattr(plan, "plan_id", str(plan)),
            "status": str(status.value if hasattr(status, "value") else status),
            "readiness": str(readiness.value if hasattr(readiness, "value") else readiness),
            "is_actionable": str(status.value if hasattr(status, "value") else status) in ["READY", "READY_WITH_WARNINGS"],
            "steps_count": len(getattr(plan, "steps", []))
        }

    def evaluate_evidence(self, execution_record: Any, step: Any, question: str) -> Dict[str, Any]:
        """Mission 6: Evaluates empirical method output validity, quality, and research relevance."""
        from app.services.adaptive_investigation_engine import EvidenceEvaluationEngine
        evaluated, contradiction = EvidenceEvaluationEngine.evaluate_execution(
            record=execution_record,
            step=step,
            question=question,
            prior_evidence=[]
        )
        return {
            "evidence_item": evaluated.model_dump(),
            "contradiction_detected": contradiction
        }

    def decide_adaptive_action(
        self,
        investigation_id: str,
        current_step_number: int,
        completed_records: List[Any],
        evidence_items: List[Any],
        unexecuted_steps: List[Any],
        budget_remaining: int,
    ) -> Dict[str, Any]:
        """Mission 6: Decides next justified analytical action based on collected evidence."""
        from app.services.adaptive_investigation_engine import AdaptiveDecisionEngine
        decision, trace = AdaptiveDecisionEngine.decide_next_action(
            investigation_id=investigation_id,
            current_step_number=current_step_number,
            completed_records=completed_records,
            evidence_items=evidence_items,
            unexecuted_steps=unexecuted_steps,
            budget_remaining=budget_remaining
        )
        return {
            "decision": decision.model_dump(),
            "trace": trace.model_dump()
        }
