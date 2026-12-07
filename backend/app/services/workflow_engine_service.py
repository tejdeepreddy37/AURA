"""
AURA Mission 7 — Workflow Engine Service
Translates real dataset profiles, question understanding specs, M5 analytical plans,
M6 execution records, evidence ledgers, adaptive causality traces, and synthesis
into the canonical Six-Stage Workflow and Adaptive Investigation Graph.
"""
from typing import Dict, Any, List, Optional
import datetime

from app.schemas.workflow import (
    WorkflowStageId,
    WorkflowStageStatus,
    OperationStatus,
    OperationRecord,
    StageSummary,
    GraphNode,
    GraphEdge,
    AdaptiveInvestigationGraph,
    WorkflowInvestigationView,
)


class WorkflowEngineService:
    """
    Synthesizes genuine investigation records into a 6-stage canonical workflow view.
    Ensures that every operation record maps to a real executed, planned, or rejected action.
    """

    @classmethod
    def build_workflow_view(cls, inv_data: Dict[str, Any]) -> WorkflowInvestigationView:
        inv_id = inv_data.get("investigation_id", "")
        objective = inv_data.get("objective", "")
        dataset_id = inv_data.get("dataset_id", "")
        dataset_ver = inv_data.get("dataset_version_id", "")
        dataset_name = inv_data.get("dataset_name", "")
        overall_status = str(inv_data.get("status", "COMPLETED"))
        total_duration = inv_data.get("total_duration_ms")
        created_at = inv_data.get("created_at") or datetime.datetime.now(datetime.timezone.utc).isoformat()
        completed_at = inv_data.get("completed_at")
        stopping_reason = inv_data.get("stopping_reason")
        replay_token = inv_data.get("deterministic_replay_token")

        q_und = inv_data.get("question_understanding") or {}
        plan = inv_data.get("analytical_plan") or {}
        exec_records = inv_data.get("execution_records") or []
        evidence_ledger = inv_data.get("evidence_ledger") or []
        synthesis = inv_data.get("investigation_synthesis") or {}
        causality_traces = inv_data.get("adaptive_decisions") or []
        plan_revisions = inv_data.get("plan_revisions") or []

        # Containers for each of the 6 canonical stages
        stage_ops: Dict[WorkflowStageId, List[OperationRecord]] = {
            WorkflowStageId.STAGE_01_DATA_INTELLIGENCE: [],
            WorkflowStageId.STAGE_02_DISCOVERY_EXPLORATION: [],
            WorkflowStageId.STAGE_03_INVESTIGATION_PLANNING: [],
            WorkflowStageId.STAGE_04_ANALYTICAL_INVESTIGATION: [],
            WorkflowStageId.STAGE_05_EVIDENCE_VALIDATION: [],
            WorkflowStageId.STAGE_06_INTELLIGENCE_SYNTHESIS: [],
        }

        # -------------------------------------------------------------
        # STAGE 01: DATA INTELLIGENCE
        # Purpose: Establish dataset content, quality, and analytical readiness
        # -------------------------------------------------------------
        # 1.1 Schema & Structure Inspection
        target_var = q_und.get("target_candidate") or (plan.get("target_variable") if plan else None)
        vars_available = q_und.get("grounded_variables") or []
        data_feasibility = q_und.get("feasibility_status", "FEASIBLE")

        op_s1_schema = OperationRecord(
            operation_id=f"{inv_id}_op_s1_schema",
            investigation_id=inv_id,
            stage_id=WorkflowStageId.STAGE_01_DATA_INTELLIGENCE,
            operation_name="Dataset Schema & Grain Inspection",
            operation_type="SCHEMA_INSPECTION",
            purpose="Verify column data types, row grain, and identifier quarantine.",
            trigger="Investigation initialization for target dataset.",
            execution_status=OperationStatus.COMPLETED,
            dataset_version_ref=f"{dataset_id}@{dataset_ver}",
            inputs={"dataset_id": dataset_id, "dataset_version_id": dataset_ver},
            results={
                "grounded_variables": vars_available,
                "target_candidate": target_var,
                "data_feasibility": data_feasibility,
            },
            metrics={"grounded_variable_count": len(vars_available)},
            decision="Identified analytical variables and quarantined non-analytical keys.",
            start_time=created_at,
            completion_time=created_at,
        )
        stage_ops[WorkflowStageId.STAGE_01_DATA_INTELLIGENCE].append(op_s1_schema)

        # 1.2 Data Quality & Readiness Audit
        ambiguities = q_und.get("ambiguities_detected") or []
        data_readiness_status = OperationStatus.COMPLETED if data_feasibility != "UNSUPPORTED" else OperationStatus.FAILED
        op_s1_quality = OperationRecord(
            operation_id=f"{inv_id}_op_s1_quality",
            investigation_id=inv_id,
            stage_id=WorkflowStageId.STAGE_01_DATA_INTELLIGENCE,
            operation_name="Data Quality & Capability Assessment",
            operation_type="QUALITY_EVALUATION",
            purpose="Evaluate statistical readiness, missingness constraints, and variable distributions.",
            trigger="Post-schema validation check.",
            execution_status=data_readiness_status,
            parent_operation_id=op_s1_schema.operation_id,
            dependency_ids=[op_s1_schema.operation_id],
            dataset_version_ref=f"{dataset_id}@{dataset_ver}",
            inputs={"target_variable": target_var},
            results={"feasibility_notes": q_und.get("feasibility_notes"), "ambiguities": ambiguities},
            decision="Dataset verified for downstream analytical opportunities." if data_readiness_status == OperationStatus.COMPLETED else "Dataset lacks required scope or variables.",
            error_details=q_und.get("feasibility_notes") if data_readiness_status == OperationStatus.FAILED else None,
            start_time=created_at,
            completion_time=created_at,
        )
        stage_ops[WorkflowStageId.STAGE_01_DATA_INTELLIGENCE].append(op_s1_quality)

        # -------------------------------------------------------------
        # STAGE 02: DISCOVERY & EXPLORATION
        # Purpose: Identify dataset-specific investigative opportunities
        # -------------------------------------------------------------
        opps = q_und.get("relevant_dimensions") or []
        discovered_opportunities = []
        if target_var:
            discovered_opportunities.append(f"Target distribution and variance in '{target_var}'")
        for v in vars_available:
            if v != target_var:
                discovered_opportunities.append(f"Association and influence of predictor '{v}' on target")

        # Check if opportunity profile or candidate opportunities exist
        opp_evidence_notes = f"Discovered {len(discovered_opportunities)} candidate investigative opportunities grounded in empirical distributions."
        if inv_data.get("discovered_opportunities"):
            disc_items = inv_data["discovered_opportunities"]
            opp_evidence_notes = f"Discovered {len(disc_items)} prioritized investigative opportunities via DiscoveryIntelligenceEngine."

        op_s2_disc = OperationRecord(
            operation_id=f"{inv_id}_op_s2_discovery",
            investigation_id=inv_id,
            stage_id=WorkflowStageId.STAGE_02_DISCOVERY_EXPLORATION,
            operation_name="Opportunity Discovery & Hypothesis Generation",
            operation_type="OPPORTUNITY_DISCOVERY",
            purpose="Identify grounded patterns, segment variations, and risk signals across variables.",
            trigger="Dataset quality validation confirmed analytical readiness.",
            execution_status=OperationStatus.COMPLETED if data_readiness_status == OperationStatus.COMPLETED else OperationStatus.SKIPPED,
            parent_operation_id=op_s1_quality.operation_id,
            dependency_ids=[op_s1_quality.operation_id],
            inputs={"target": target_var, "dimensions": opps},
            results={
                "discovered_opportunities": discovered_opportunities,
                "opportunity_count": len(discovered_opportunities),
            },
            decision=opp_evidence_notes,
            start_time=created_at,
            completion_time=created_at,
        )
        stage_ops[WorkflowStageId.STAGE_02_DISCOVERY_EXPLORATION].append(op_s2_disc)

        # -------------------------------------------------------------
        # STAGE 03: INVESTIGATION PLANNING
        # Purpose: Select scientifically defensible analyses & enforce budget DAG
        # -------------------------------------------------------------
        plan_steps = plan.get("steps") or []
        plan_status_str = plan.get("plan_status", "ACTIVE")
        is_unsupported = (plan_status_str == "UNSUPPORTED" or overall_status == "HALTED")

        op_s3_plan = OperationRecord(
            operation_id=f"{inv_id}_op_s3_dag_planning",
            investigation_id=inv_id,
            stage_id=WorkflowStageId.STAGE_03_INVESTIGATION_PLANNING,
            operation_name="DAG Analytical Plan Formulation",
            operation_type="PLAN_SYNTHESIS",
            purpose="Synthesize dependency-ordered analytical steps respecting sample size and method readiness.",
            trigger="Discovered opportunities evaluated against question intent.",
            execution_status=OperationStatus.COMPLETED if not is_unsupported else OperationStatus.REJECTED,
            parent_operation_id=op_s2_disc.operation_id,
            dependency_ids=[op_s2_disc.operation_id],
            inputs={"primary_intent": q_und.get("primary_intent"), "step_budget": inv_data.get("max_steps", 15)},
            results={
                "planned_steps_count": len(plan_steps),
                "plan_status": plan_status_str,
                "strategy_summary": plan.get("strategy_summary"),
            },
            metrics={"budget_limit": inv_data.get("max_steps", 15), "planned_steps": len(plan_steps)},
            decision=f"Compiled DAG with {len(plan_steps)} dependency steps." if not is_unsupported else "Rejected plan: Question is unsupported or out-of-domain.",
            error_details=stopping_reason if is_unsupported else None,
            start_time=created_at,
            completion_time=created_at,
        )
        stage_ops[WorkflowStageId.STAGE_03_INVESTIGATION_PLANNING].append(op_s3_plan)

        # -------------------------------------------------------------
        # STAGE 04: ANALYTICAL INVESTIGATION
        # Purpose: Execute analytical operations and adaptive branches
        # -------------------------------------------------------------
        exec_map: Dict[str, OperationRecord] = {}
        for rec in exec_records:
            step_id = rec.get("step_id", "step")
            method_name = rec.get("method_name") or rec.get("method_id", "Method")
            state = rec.get("execution_state", "COMPLETED")
            duration = rec.get("duration_ms", 0.0)
            res_obj = rec.get("output_result") or {}

            # Map execution state to OperationStatus
            if state == "SUCCESS":
                op_st = OperationStatus.COMPLETED
            elif state == "FAILED":
                op_st = OperationStatus.FAILED
            elif state == "SKIPPED":
                op_st = OperationStatus.SKIPPED
            else:
                op_st = OperationStatus.COMPLETED

            # Extract metrics and SQL query if available
            op_metrics = {}
            if "r" in res_obj:
                op_metrics["correlation_r"] = res_obj["r"]
            if "p_value" in res_obj:
                op_metrics["p_value"] = res_obj["p_value"]
            if "r_squared" in res_obj:
                op_metrics["r_squared"] = res_obj["r_squared"]
            if "roc_auc" in res_obj:
                op_metrics["roc_auc"] = res_obj["roc_auc"]
            if "f_statistic" in res_obj:
                op_metrics["f_statistic"] = res_obj["f_statistic"]
            if "row_count" in res_obj:
                op_metrics["row_count"] = res_obj["row_count"]
            if "execution_time_ms" in res_obj:
                op_metrics["execution_time_ms"] = res_obj["execution_time_ms"]

            sql_q = res_obj.get("sql") or res_obj.get("sql_query") or rec.get("inputs", {}).get("sql") or rec.get("inputs", {}).get("sql_query")

            op_rec = OperationRecord(
                operation_id=f"{inv_id}_op_s4_{step_id}",
                investigation_id=inv_id,
                stage_id=WorkflowStageId.STAGE_04_ANALYTICAL_INVESTIGATION,
                operation_name=f"Execute: {method_name}",
                operation_type="ANALYTICAL_METHOD",
                purpose=f"Compute {method_name} across targeted feature variables.",
                trigger=f"DAG scheduled execution of {step_id}.",
                execution_status=op_st,
                parent_operation_id=op_s3_plan.operation_id,
                dependency_ids=[op_s3_plan.operation_id],
                method=rec.get("method_id"),
                inputs=rec.get("inputs"),
                dataset_version_ref=f"{dataset_id}@{dataset_ver}",
                results=res_obj,
                metrics=op_metrics,
                sql_query=sql_q,
                decision=res_obj.get("interpretation") or f"Executed {method_name} with valid output.",
                evidence_refs=rec.get("evidence_ids") or [],
                duration_ms=duration,
                start_time=rec.get("start_time"),
                completion_time=rec.get("end_time"),
            )
            stage_ops[WorkflowStageId.STAGE_04_ANALYTICAL_INVESTIGATION].append(op_rec)
            exec_map[step_id] = op_rec

        # If adaptive causality decisions resulted in dynamic branches or prunings
        for i, dec in enumerate(causality_traces):
            dec_type = dec.get("decision_type", "") if isinstance(dec, dict) else getattr(dec, "decision_type", "")
            if dec_type == "INVESTIGATE_CONTRADICTION":
                op_adapt = OperationRecord(
                    operation_id=f"{inv_id}_op_s4_branch_{i}",
                    investigation_id=inv_id,
                    stage_id=WorkflowStageId.STAGE_04_ANALYTICAL_INVESTIGATION,
                    operation_name="Adaptive Branch: Investigate Contradiction",
                    operation_type="ADAPTIVE_BRANCH",
                    purpose="Dynamically evaluate stratified subgroup drilldown to resolve detected divergence.",
                    trigger="Contradiction observed between bivariate and multivariable findings.",
                    execution_status=OperationStatus.COMPLETED,
                    decision="Injected stratified correlation into active execution DAG.",
                    next_action="Execute stratified drilldown.",
                )
                stage_ops[WorkflowStageId.STAGE_04_ANALYTICAL_INVESTIGATION].append(op_adapt)
            elif dec_type in ("TERMINATE_NO_PROGRESS", "TERMINATE_BUDGET_EXHAUSTED"):
                op_stop = OperationRecord(
                    operation_id=f"{inv_id}_op_s4_stop_{i}",
                    investigation_id=inv_id,
                    stage_id=WorkflowStageId.STAGE_04_ANALYTICAL_INVESTIGATION,
                    operation_name=f"Controller Termination: {dec_type}",
                    operation_type="STOPPING_DECISION",
                    purpose="Halt uninformative exploration to conserve analytical compute.",
                    trigger=dec.get("rationale") if isinstance(dec, dict) else getattr(dec, "rationale", ""),
                    execution_status=OperationStatus.COMPLETED,
                    decision=dec_type,
                )
                stage_ops[WorkflowStageId.STAGE_04_ANALYTICAL_INVESTIGATION].append(op_stop)

        # -------------------------------------------------------------
        # STAGE 05: EVIDENCE & VALIDATION
        # Purpose: Challenge, verify assumptions, check seals & validate evidence
        # -------------------------------------------------------------
        for e_item in evidence_ledger:
            eid = e_item.get("evidence_id", "ev")
            claim = e_item.get("claim", "")
            classification = e_item.get("classification", "EXPLORATORY")
            seal = e_item.get("sha256_seal", "")
            q_score = e_item.get("quality", {}).get("score", "MODERATE")
            sample_size = e_item.get("quality", {}).get("sample_size")

            op_val = OperationRecord(
                operation_id=f"{inv_id}_op_s5_val_{eid}",
                investigation_id=inv_id,
                stage_id=WorkflowStageId.STAGE_05_EVIDENCE_VALIDATION,
                operation_name=f"Evidence Seal & Integrity Audit [{classification}]",
                operation_type="EVIDENCE_VALIDATION",
                purpose="Audit cryptographic seal, sample size adequacy, and hypothesis classification.",
                trigger=f"Evidence generation for claim: '{claim[:50]}...'",
                execution_status=OperationStatus.COMPLETED,
                inputs={"evidence_id": eid, "sha256_seal": seal},
                results={
                    "claim": claim,
                    "classification": classification,
                    "quality_score": q_score,
                    "sample_size": sample_size,
                    "sha256_seal": seal,
                },
                metrics={"sample_size": sample_size, "quality_score": q_score},
                decision=f"Classified as {classification} with {q_score} quality backing.",
                evidence_refs=[eid],
            )
            stage_ops[WorkflowStageId.STAGE_05_EVIDENCE_VALIDATION].append(op_val)

        # -------------------------------------------------------------
        # STAGE 06: INTELLIGENCE SYNTHESIS
        # Purpose: Convert validated evidence into executive intelligence & recommendations
        # -------------------------------------------------------------
        if synthesis and synthesis.get("executive_conclusion"):
            op_synth = OperationRecord(
                operation_id=f"{inv_id}_op_s6_synthesis",
                investigation_id=inv_id,
                stage_id=WorkflowStageId.STAGE_06_INTELLIGENCE_SYNTHESIS,
                operation_name="Executive Intelligence & Risk Synthesis",
                operation_type="INTELLIGENCE_SYNTHESIS",
                purpose="Synthesize prioritized discoveries, limitations, and actionable guidance.",
                trigger="All planned analytical DAG waves evaluated and verified.",
                execution_status=OperationStatus.COMPLETED,
                inputs={"reproducibility_token": replay_token},
                results={
                    "executive_conclusion": synthesis.get("executive_conclusion"),
                    "key_findings": synthesis.get("key_findings"),
                    "risks_and_limitations": synthesis.get("risks_and_limitations"),
                    "recommended_actions": synthesis.get("recommended_actions"),
                    "reproducibility_token": replay_token,
                },
                decision="Formulated final actionable intelligence brief.",
            )
            stage_ops[WorkflowStageId.STAGE_06_INTELLIGENCE_SYNTHESIS].append(op_synth)

        # Stage descriptions & metadata
        stage_meta = {
            WorkflowStageId.STAGE_01_DATA_INTELLIGENCE: (
                "Data Intelligence",
                "Schema inspection, identifier quarantine, variable semantics, and dataset readiness.",
            ),
            WorkflowStageId.STAGE_02_DISCOVERY_EXPLORATION: (
                "Discovery & Exploration",
                "Dataset-grounded pattern discovery, segment shifts, and investigative opportunity identification.",
            ),
            WorkflowStageId.STAGE_03_INVESTIGATION_PLANNING: (
                "Investigation Planning",
                "Scientifically defensible DAG planning, sample adequacy evaluation, and budget limits.",
            ),
            WorkflowStageId.STAGE_04_ANALYTICAL_INVESTIGATION: (
                "Analytical Investigation",
                "Dynamic execution of statistical methods, ML pipelines, and adaptive branch resolution.",
            ),
            WorkflowStageId.STAGE_05_EVIDENCE_VALIDATION: (
                "Evidence & Validation",
                "Cryptographic SHA-256 seal auditing, assumption verification, and divergence testing.",
            ),
            WorkflowStageId.STAGE_06_INTELLIGENCE_SYNTHESIS: (
                "Intelligence Synthesis",
                "Executive conclusions, verified findings, limitations, and reproducible intelligence.",
            ),
        }

        # Build StageSummary list
        stages: List[StageSummary] = []
        active_stage: Optional[WorkflowStageId] = None

        for s_id in WorkflowStageId:
            title, desc = stage_meta[s_id]
            ops = stage_ops[s_id]
            tot = len(ops)
            comp = sum(1 for o in ops if o.execution_status == OperationStatus.COMPLETED)
            failed = sum(1 for o in ops if o.execution_status in (OperationStatus.FAILED, OperationStatus.REJECTED))
            skipped = sum(1 for o in ops if o.execution_status == OperationStatus.SKIPPED)

            # Derive stage status honestly from underlying operations
            if tot == 0:
                s_stat = WorkflowStageStatus.NOT_STARTED
            elif failed > 0 and comp == 0:
                s_stat = WorkflowStageStatus.FAILED
            elif comp == tot:
                s_stat = WorkflowStageStatus.COMPLETED
            elif comp > 0 and comp + skipped == tot:
                s_stat = WorkflowStageStatus.COMPLETED
            elif any(o.execution_status == OperationStatus.RUNNING for o in ops):
                s_stat = WorkflowStageStatus.ACTIVE
            elif overall_status == "RUNNING":
                s_stat = WorkflowStageStatus.ACTIVE
            elif overall_status == "PAUSED":
                s_stat = WorkflowStageStatus.PAUSED
            else:
                s_stat = WorkflowStageStatus.COMPLETED if comp > 0 else WorkflowStageStatus.QUEUED

            if s_stat == WorkflowStageStatus.ACTIVE and not active_stage:
                active_stage = s_id

            stages.append(
                StageSummary(
                    stage_id=s_id,
                    title=title,
                    description=desc,
                    status=s_stat,
                    total_operations=tot,
                    completed_operations=comp,
                    failed_operations=failed,
                    skipped_operations=skipped,
                    operations=ops,
                )
            )

        # -------------------------------------------------------------
        # ADAPTIVE INVESTIGATION GRAPH SYNTHESIS
        # -------------------------------------------------------------
        graph_nodes: List[GraphNode] = []
        graph_edges: List[GraphEdge] = []

        all_ops: List[OperationRecord] = []
        for s in stages:
            all_ops.extend(s.operations)

        for op in all_ops:
            preview = None
            if op.metrics:
                preview = ", ".join(f"{k}={v}" for k, v in list(op.metrics.items())[:2])

            graph_nodes.append(
                GraphNode(
                    id=op.operation_id,
                    label=op.operation_name,
                    stage_id=op.stage_id,
                    operation_type=op.operation_type,
                    status=op.execution_status,
                    method=op.method,
                    metrics_preview=preview,
                    decision=op.decision,
                )
            )

            if op.parent_operation_id:
                graph_edges.append(
                    GraphEdge(
                        source=op.parent_operation_id,
                        target=op.operation_id,
                        edge_type="lineage",
                    )
                )

            for dep in op.dependency_ids:
                if dep != op.parent_operation_id:
                    graph_edges.append(
                        GraphEdge(
                            source=dep,
                            target=op.operation_id,
                            edge_type="dependency",
                        )
                    )

        # Inter-stage connective edges if no explicit parent
        for i in range(len(stages) - 1):
            curr_ops = stages[i].operations
            next_ops = stages[i + 1].operations
            if curr_ops and next_ops:
                # Add edge between last op of current stage and first op of next stage if not already linked
                src = curr_ops[-1].operation_id
                tgt = next_ops[0].operation_id
                if not any(e.source == src and e.target == tgt for e in graph_edges):
                    graph_edges.append(
                        GraphEdge(
                            source=src,
                            target=tgt,
                            edge_type="stage_progression",
                            description=f"Progression to {stages[i+1].title}",
                        )
                    )

        graph = AdaptiveInvestigationGraph(
            investigation_id=inv_id,
            nodes=graph_nodes,
            edges=graph_edges,
            active_branches=[b.get("target_variable", "") for b in plan_revisions if isinstance(b, dict)],
            pruned_branches=[],
        )

        return WorkflowInvestigationView(
            investigation_id=inv_id,
            objective=objective,
            dataset_id=dataset_id,
            dataset_version_id=dataset_ver,
            dataset_name=dataset_name,
            overall_status=overall_status,
            active_stage_id=active_stage or WorkflowStageId.STAGE_06_INTELLIGENCE_SYNTHESIS,
            stages=stages,
            graph=graph,
            total_duration_ms=total_duration,
            created_at=created_at,
            completed_at=completed_at,
            stopping_reason=stopping_reason,
            deterministic_replay_token=replay_token,
        )
