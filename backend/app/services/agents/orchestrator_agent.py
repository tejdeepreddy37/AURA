"""
Agent 1: ORCHESTRATOR
Meta-cognitive coordinator that decomposes user objectives into dependency-aware DAG execution plans,
coordinates the other 4 agents, skips unnecessary tasks, and compiles the final unified response.
"""
import uuid
import time
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
import pandas as pd

from app.schemas.agent_execution import (
    AgentIdentifier,
    TaskStatus,
    ToolName,
    AgentTaskStep,
    ExecutionPlan,
    QueryResponse,
)
from app.services.agents.data_intelligence_agent import DataIntelligenceAgent
from app.services.agents.analysis_model_intelligence_agent import AnalysisModelIntelligenceAgent
from app.services.agents.reasoning_decision_agent import ReasoningDecisionAgent
from app.services.agents.evidence_outcome_agent import EvidenceOutcomeAgent


class OrchestratorAgent:
    name: str = AgentIdentifier.ORCHESTRATOR.value
    description: str = "Autonomously coordinates analytical workflows across specialist agents."

    def __init__(self):
        self.data_intel = DataIntelligenceAgent()
        self.analysis_intel = AnalysisModelIntelligenceAgent()
        self.reasoning = ReasoningDecisionAgent()
        self.evidence = EvidenceOutcomeAgent()

    def build_execution_plan(
        self,
        objective: str,
        dataset_id: str,
        version_id: str,
        columns: List[str],
        auto_all: bool = False,
    ) -> ExecutionPlan:
        """Constructs a dependency-aware plan dynamically based on the user's objective."""
        exec_id = f"exec_{uuid.uuid4().hex[:12]}"
        interpreted = self.reasoning.interpret_query(objective, columns)
        intent = interpreted["intent"]

        steps: List[AgentTaskStep] = []

        # Step 0: ORCHESTRATOR analyzes objective, determines intent, and plans specialist agent DAG
        steps.append(
            AgentTaskStep(
                task_id=f"{exec_id}_step_0",
                agent=AgentIdentifier.ORCHESTRATOR,
                tool_name=ToolName.PLAN_WORKFLOW,
                purpose="Analyze natural language request, classify analytical intent, and construct specialist agent DAG.",
                dependencies=[],
                input_parameters={"objective": objective, "intent": intent},
            )
        )

        # Step 1: DATA_INTELLIGENCE profiles the data (needed for all analytical tasks)
        steps.append(
            AgentTaskStep(
                task_id=f"{exec_id}_step_1",
                agent=AgentIdentifier.DATA_INTELLIGENCE,
                tool_name=ToolName.PROFILE_DATASET,
                purpose="Profile dataset topology, column data types, missing values, and quality diagnostics.",
                dependencies=[f"{exec_id}_step_0"],
                input_parameters={"dataset_id": dataset_id, "version_id": version_id},
            )
        )

        if intent == "UNSUPPORTED_OUT_OF_DOMAIN":
            steps.append(
                AgentTaskStep(
                    task_id=f"{exec_id}_step_5",
                    agent=AgentIdentifier.REASONING_DECISION,
                    tool_name=ToolName.QUERY_DATASET,
                    purpose="Analyze query feasibility and return honest boundary notification for out-of-domain requests.",
                    dependencies=[f"{exec_id}_step_1"],
                    input_parameters={"query": objective, "is_supported": False},
                )
            )
            steps.append(
                AgentTaskStep(
                    task_id=f"{exec_id}_step_6",
                    agent=AgentIdentifier.EVIDENCE_OUTCOME,
                    tool_name=ToolName.VERIFY_CLAIMS,
                    purpose="Audit boundary guardrail execution and seal governance outcome.",
                    dependencies=[f"{exec_id}_step_5"],
                    input_parameters={},
                )
            )
            return ExecutionPlan(
                execution_id=exec_id,
                objective=objective,
                dataset_id=dataset_id,
                dataset_version_id=version_id,
                created_at=datetime.now(timezone.utc).isoformat(),
                steps=steps,
                summary="Unsupported query identified: out-of-domain request handled with honest boundary explanation.",
            )

        # Step 2: DATA_INTELLIGENCE cleaning check if auto_all or data quality is explicitly requested
        if auto_all or "clean" in objective.lower() or "quality" in objective.lower():
            steps.append(
                AgentTaskStep(
                    task_id=f"{exec_id}_step_2",
                    agent=AgentIdentifier.DATA_INTELLIGENCE,
                    tool_name=ToolName.AUDIT_DATA_QUALITY,
                    purpose="Audit data hygiene and formulate non-destructive cleaning recommendations.",
                    dependencies=[f"{exec_id}_step_1"],
                    input_parameters={"dataset_id": dataset_id},
                )
            )

        # Step 3: ANALYSIS_MODEL_INTELLIGENCE computes the specific analytical aggregation or KPIs
        if intent != "PREDICTIVE_MODELING" or auto_all:
            agg_col = interpreted.get("metric_column") or (columns[0] if columns else "COUNT")
            grp_col = interpreted.get("group_column") or (columns[1] if len(columns) > 1 else columns[0])
            steps.append(
                AgentTaskStep(
                    task_id=f"{exec_id}_step_3",
                    agent=AgentIdentifier.ANALYSIS_MODEL_INTELLIGENCE,
                    tool_name=ToolName.COMPUTE_AGGREGATIONS,
                    purpose=f"Compute {interpreted.get('aggregation_function', 'sum')} of {agg_col} grouped by {grp_col}.",
                    dependencies=[f"{exec_id}_step_1"],
                    input_parameters={
                        "x_column": grp_col,
                        "y_column": agg_col,
                        "aggregation": interpreted.get("aggregation_function", "sum"),
                    },
                )
            )

        # Step 4: ANALYSIS_MODEL_INTELLIGENCE trains predictive model ONLY when requested by query intent
        is_modeling_requested = (
            intent == "PREDICTIVE_MODELING"
            or any(w in objective.lower() for w in ["predict", "model", "train", "classification", "regression", "forecast"])
        )
        if is_modeling_requested:
            target_candidate = interpreted.get("metric_column") or (columns[-1] if columns else "target")
            steps.append(
                AgentTaskStep(
                    task_id=f"{exec_id}_step_4",
                    agent=AgentIdentifier.ANALYSIS_MODEL_INTELLIGENCE,
                    tool_name=ToolName.TRAIN_MODEL,
                    purpose=f"Train predictive model to forecast '{target_candidate}' and extract feature importances.",
                    dependencies=[f"{exec_id}_step_1"],
                    input_parameters={"target_column": target_candidate, "algorithm": "auto"},
                )
            )

        # Step 5: REASONING_DECISION interprets findings and formulates business recommendations
        dep_list = [f"{exec_id}_step_1"]
        if any(s.tool_name == ToolName.COMPUTE_AGGREGATIONS for s in steps):
            dep_list.append(f"{exec_id}_step_3")
        if any(s.tool_name == ToolName.TRAIN_MODEL for s in steps):
            dep_list.append(f"{exec_id}_step_4")

        steps.append(
            AgentTaskStep(
                task_id=f"{exec_id}_step_5",
                agent=AgentIdentifier.REASONING_DECISION,
                tool_name=ToolName.QUERY_DATASET,
                purpose="Synthesize computed data into evidence-grounded insights and business recommendations.",
                dependencies=dep_list,
                input_parameters={"query": objective},
            )
        )

        # Step 6: EVIDENCE_OUTCOME independently validates all claims and seals executive report
        steps.append(
            AgentTaskStep(
                task_id=f"{exec_id}_step_6",
                agent=AgentIdentifier.EVIDENCE_OUTCOME,
                tool_name=ToolName.VERIFY_CLAIMS,
                purpose="Audit numerical parity (±0.5% tolerance) against raw outputs and seal report with SHA-256 hash.",
                dependencies=[f"{exec_id}_step_5"],
                input_parameters={},
            )
        )

        return ExecutionPlan(
            execution_id=exec_id,
            objective=objective,
            dataset_id=dataset_id,
            dataset_version_id=version_id,
            created_at=datetime.now(timezone.utc).isoformat(),
            status=TaskStatus.PENDING,
            steps=steps,
        )

    def execute_workflow(
        self,
        df: pd.DataFrame,
        objective: str,
        dataset_id: str,
        version_id: str,
        dataset_name: str = "Dataset",
        auto_all: bool = False,
    ) -> QueryResponse:
        """Executes the complete multi-agent workflow deterministically."""
        plan = self.build_execution_plan(
            objective, dataset_id, version_id, df.columns.tolist(), auto_all=auto_all
        )
        plan.status = TaskStatus.RUNNING

        profile_res = {}
        quality_res = []
        agg_res = {}
        model_res = None
        synthesis_res = {}
        verification_res = {}
        report_res = {}

        for step in plan.steps:
            t0 = time.time()
            step.status = TaskStatus.RUNNING
            step.start_time = datetime.now(timezone.utc).isoformat()

            try:
                if step.tool_name == ToolName.PLAN_WORKFLOW:
                    step.output_result = {
                        "intent": step.input_parameters.get("intent", "GENERAL_SUMMARY"),
                        "objective": objective,
                        "specialist_agents_allocated": [
                            s.agent.value for s in plan.steps if s.agent != AgentIdentifier.ORCHESTRATOR
                        ],
                    }
                    step.status = TaskStatus.COMPLETED

                elif step.tool_name == ToolName.PROFILE_DATASET:
                    profile_res = self.data_intel.profile_data(df)
                    step.output_result = {
                        "total_rows": profile_res["total_rows"],
                        "total_columns": profile_res["total_columns"],
                        "quality_score_pct": profile_res["quality_score_pct"],
                    }
                    step.evidence_references = [f"profile_{dataset_id}"]

                elif step.tool_name == ToolName.AUDIT_DATA_QUALITY:
                    quality_res = self.data_intel.recommend_cleaning(profile_res)
                    step.output_result = {"recommended_cleaning_operations": quality_res}

                elif step.tool_name == ToolName.COMPUTE_AGGREGATIONS:
                    x_col = step.input_parameters.get("x_column")
                    y_col = step.input_parameters.get("y_column")
                    agg = step.input_parameters.get("aggregation", "sum")
                    agg_res = self.analysis_intel.calculate_aggregation(df, x_col, y_col, agg_func=agg)
                    step.output_result = {
                        "x_column": agg_res["x_column"],
                        "y_column": agg_res["y_column"],
                        "aggregation": agg_res["aggregation"],
                        "top_records": agg_res["data"][:5],
                    }
                    step.evidence_references = [f"agg_{x_col}_{y_col}"]

                elif step.tool_name == ToolName.TRAIN_MODEL:
                    target = step.input_parameters.get("target_column")
                    model_res = self.analysis_intel.train_model(df, target)
                    step.output_result = {
                        "algorithm": model_res["algorithm"],
                        "task_type": model_res["task_type"],
                        "metrics": model_res["metrics"],
                        "top_features": model_res["feature_importances"][:3],
                    }
                    step.evidence_references = [f"model_{target}"]

                elif step.tool_name == ToolName.QUERY_DATASET:
                    input_agg = agg_res if step.input_parameters.get("is_supported", True) else {"is_supported": False}
                    synthesis_res = self.reasoning.synthesize_answer(
                        objective, input_agg, profile=profile_res, model_result=model_res
                    )
                    step.output_result = {
                        "answer_preview": synthesis_res["answer"][:120] + "...",
                        "recommendations_count": len(synthesis_res["recommendations"]),
                    }

                elif step.tool_name == ToolName.VERIFY_CLAIMS:
                    comp_map = {"data": agg_res.get("data", [])}
                    if model_res:
                        comp_map["model"] = model_res
                    verification_res = self.evidence.validate_answer_claims(
                        synthesis_res.get("data_points", {}), comp_map
                    )
                    kpis = self.analysis_intel.calculate_kpis(df)
                    report_res = self.evidence.assemble_executive_report(
                        dataset_name=dataset_name,
                        objective=objective,
                        profile_summary=profile_res,
                        key_kpis=kpis,
                        analysis_findings=agg_res,
                        model_results=model_res,
                        recommendations=synthesis_res.get("recommendations", []),
                    )
                    step.output_result = {
                        "validation_receipt": verification_res["receipt_id"],
                        "validation_status": verification_res["validation_status"],
                        "report_id": report_res["report_id"],
                        "document_sha256_seal": report_res["document_sha256_seal"],
                    }
                    step.artifact_references = [report_res["report_id"]]

                step.status = TaskStatus.COMPLETED
                step.validation_status = "PASSED"
            except Exception as e:
                step.status = TaskStatus.FAILED
                step.error_message = str(e)
                plan.status = TaskStatus.FAILED
                break
            finally:
                t1 = time.time()
                step.end_time = datetime.now(timezone.utc).isoformat()
                step.duration_ms = round((t1 - t0) * 1000, 2)

        if plan.status != TaskStatus.FAILED:
            plan.status = TaskStatus.COMPLETED

        chart_spec = None
        if agg_res.get("data"):
            chart_spec = {
                "chart_type": "BAR",
                "x_column": agg_res.get("x_column"),
                "y_column": agg_res.get("y_column"),
                "data": agg_res.get("data"),
            }

        return QueryResponse(
            execution_id=plan.execution_id,
            objective=objective,
            dataset_id=dataset_id,
            dataset_version_id=version_id,
            answer=synthesis_res.get("answer", "Analysis completed."),
            data_points=synthesis_res.get("data_points", {}),
            chart_specification=chart_spec,
            model_summary=model_res,
            plan=plan,
            evidence_verification=verification_res,
            report_artifact_id=report_res.get("report_id"),
        )
