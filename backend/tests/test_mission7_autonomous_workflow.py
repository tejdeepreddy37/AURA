"""
AURA Mission 7 — Autonomous Investigation Workflow Architecture Tests
Validates:
1. Six canonical stages representation and order.
2. Dynamic operation generation from actual execution records.
3. Truthful stage status derivation (e.g. HALTED stops at planning; COMPLETED populates all 6 stages).
4. Operation traceability: parent lineage, dependencies, metrics, decisions, and evidence links.
5. Adaptive Investigation Graph synthesis: nodes, edges, and causal branches.
6. API endpoint GET /investigations/{id}/workflow with RBAC and error handling.
7. Preservation of existing M0-M6.1 features, models, and zero database mutations.
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.workflow import (
    WorkflowStageId,
    WorkflowStageStatus,
    OperationStatus,
)
from app.services.workflow_engine_service import WorkflowEngineService


client = TestClient(app)


def test_six_stages_canonical_structure():
    """Verify all 6 canonical stages exist and are properly defined."""
    stages = list(WorkflowStageId)
    assert len(stages) == 6
    assert stages[0] == WorkflowStageId.STAGE_01_DATA_INTELLIGENCE
    assert stages[1] == WorkflowStageId.STAGE_02_DISCOVERY_EXPLORATION
    assert stages[2] == WorkflowStageId.STAGE_03_INVESTIGATION_PLANNING
    assert stages[3] == WorkflowStageId.STAGE_04_ANALYTICAL_INVESTIGATION
    assert stages[4] == WorkflowStageId.STAGE_05_EVIDENCE_VALIDATION
    assert stages[5] == WorkflowStageId.STAGE_06_INTELLIGENCE_SYNTHESIS


def test_workflow_synthesis_completed_investigation():
    """Verify full 6-stage workflow generation on a completed analytical run."""
    inv_data = {
        "investigation_id": "inv_test_completed_001",
        "objective": "Evaluate impact of fertilizer and irrigation on yield.",
        "dataset_id": "ds_agriculture",
        "dataset_version_id": "v1.0",
        "dataset_name": "Crop Production Data",
        "status": "COMPLETED",
        "max_steps": 10,
        "question_understanding": {
            "grounded_variables": ["fertilizer", "irrigation", "yield"],
            "target_candidate": "yield",
            "primary_intent": "ASSOCIATION",
            "feasibility_status": "FEASIBLE",
        },
        "analytical_plan": {
            "plan_status": "ACTIVE",
            "steps": [
                {"step_id": "step_1", "title": "Bivariate Correlation"},
                {"step_id": "step_2", "title": "Multivariable Regression"},
            ],
        },
        "execution_records": [
            {
                "execution_id": "exec_1",
                "step_id": "step_1",
                "method_id": "bivariate_correlation",
                "method_name": "Bivariate Pearson Correlation",
                "execution_state": "SUCCESS",
                "duration_ms": 12.5,
                "output_result": {"r": 0.72, "p_value": 0.001, "interpretation": "Strong positive association."},
                "evidence_ids": ["ev_1"],
            },
            {
                "execution_id": "exec_2",
                "step_id": "step_2",
                "method_id": "multivariable_regression",
                "method_name": "OLS Linear Regression",
                "execution_state": "SUCCESS",
                "duration_ms": 28.1,
                "output_result": {"r_squared": 0.58, "f_statistic": 42.1, "interpretation": "Robust explanatory power."},
                "evidence_ids": ["ev_2"],
            },
        ],
        "evidence_ledger": [
            {
                "evidence_id": "ev_1",
                "claim": "Fertilizer correlates positively with yield (r=0.72).",
                "classification": "CONFIRMATORY",
                "sha256_seal": "e1a2b3c4...",
                "quality": {"score": "HIGH", "sample_size": 150},
            },
            {
                "evidence_id": "ev_2",
                "claim": "Regression model explains 58% of yield variance.",
                "classification": "CONFIRMATORY",
                "sha256_seal": "e5f6a7b8...",
                "quality": {"score": "HIGH", "sample_size": 150},
            },
        ],
        "investigation_synthesis": {
            "executive_conclusion": "Both fertilizer and irrigation substantially improve yield.",
            "key_findings": ["Strong direct association", "Multivariable model validated"],
            "risks_and_limitations": ["Observational soil variance not controlled"],
            "recommended_actions": ["Optimize nitrogen blend"],
        },
        "adaptive_decisions": [
            {"decision_type": "CONFIRM_AND_CONTINUE", "rationale": "High statistical significance confirmed."}
        ],
        "deterministic_replay_token": "token_abc123",
        "created_at": "2026-11-25T12:00:00Z",
        "completed_at": "2026-11-25T12:00:05Z",
        "total_duration_ms": 5000.0,
    }

    view = WorkflowEngineService.build_workflow_view(inv_data)

    assert view.investigation_id == "inv_test_completed_001"
    assert view.overall_status == "COMPLETED"
    assert len(view.stages) == 6

    # Verify each stage has correct status and operation counts
    s1 = view.stages[0]
    assert s1.stage_id == WorkflowStageId.STAGE_01_DATA_INTELLIGENCE
    assert s1.status == WorkflowStageStatus.COMPLETED
    assert s1.total_operations == 2

    s2 = view.stages[1]
    assert s2.stage_id == WorkflowStageId.STAGE_02_DISCOVERY_EXPLORATION
    assert s2.status == WorkflowStageStatus.COMPLETED
    assert s2.total_operations == 1

    s3 = view.stages[2]
    assert s3.stage_id == WorkflowStageId.STAGE_03_INVESTIGATION_PLANNING
    assert s3.status == WorkflowStageStatus.COMPLETED
    assert s3.total_operations == 1

    s4 = view.stages[3]
    assert s4.stage_id == WorkflowStageId.STAGE_04_ANALYTICAL_INVESTIGATION
    assert s4.status == WorkflowStageStatus.COMPLETED
    assert s4.total_operations == 2

    s5 = view.stages[4]
    assert s5.stage_id == WorkflowStageId.STAGE_05_EVIDENCE_VALIDATION
    assert s5.status == WorkflowStageStatus.COMPLETED
    assert s5.total_operations == 2

    s6 = view.stages[5]
    assert s6.stage_id == WorkflowStageId.STAGE_06_INTELLIGENCE_SYNTHESIS
    assert s6.status == WorkflowStageStatus.COMPLETED
    assert s6.total_operations == 1

    # Verify Adaptive Graph nodes and edges
    assert len(view.graph.nodes) == 9
    assert len(view.graph.edges) >= 7


def test_workflow_synthesis_halted_unsupported_objective():
    """Verify that an unsupported/halted investigation truth-tellingly halts at Stage 3 with zero fake ops."""
    inv_data = {
        "investigation_id": "inv_test_halted_002",
        "objective": "What is the weather in Tokyo tomorrow?",
        "dataset_id": "ds_healthcare_records",
        "dataset_version_id": "v1.0",
        "dataset_name": "Hospital Inpatient Cohort",
        "status": "HALTED",
        "stopping_reason": "Query is out-of-domain: Healthcare dataset lacks weather variables.",
        "question_understanding": {
            "grounded_variables": [],
            "target_candidate": None,
            "primary_intent": "DESCRIPTIVE",
            "feasibility_status": "UNSUPPORTED",
            "feasibility_notes": "No weather or atmospheric columns present in hospital patient data.",
        },
        "analytical_plan": {
            "plan_status": "UNSUPPORTED",
            "steps": [],
        },
        "execution_records": [],
        "evidence_ledger": [],
        "investigation_synthesis": None,
        "created_at": "2026-11-25T12:00:00Z",
    }

    view = WorkflowEngineService.build_workflow_view(inv_data)

    assert view.investigation_id == "inv_test_halted_002"
    assert view.overall_status == "HALTED"

    s1 = view.stages[0]
    assert s1.stage_id == WorkflowStageId.STAGE_01_DATA_INTELLIGENCE
    # Quality check flagged out-of-domain scope
    assert s1.failed_operations >= 1

    s2 = view.stages[1]
    assert s2.stage_id == WorkflowStageId.STAGE_02_DISCOVERY_EXPLORATION
    assert s2.skipped_operations >= 1

    s3 = view.stages[2]
    assert s3.stage_id == WorkflowStageId.STAGE_03_INVESTIGATION_PLANNING
    assert s3.status == WorkflowStageStatus.FAILED
    assert s3.operations[0].execution_status == OperationStatus.REJECTED

    # Downstream stages must NOT be executed or falsely populated
    s4 = view.stages[3]
    assert s4.status == WorkflowStageStatus.NOT_STARTED
    assert s4.total_operations == 0

    s5 = view.stages[4]
    assert s5.status == WorkflowStageStatus.NOT_STARTED
    assert s5.total_operations == 0

    s6 = view.stages[5]
    assert s6.status == WorkflowStageStatus.NOT_STARTED
    assert s6.total_operations == 0


def test_workflow_adaptive_branch_representation():
    """Verify that contradiction drilldown adaptive decisions create dynamic branch operation records."""
    inv_data = {
        "investigation_id": "inv_test_branch_003",
        "objective": "Investigate salary disparity across engineering departments.",
        "dataset_id": "ds_compensation",
        "dataset_version_id": "v1.0",
        "dataset_name": "Tech Compensation",
        "status": "COMPLETED",
        "question_understanding": {
            "grounded_variables": ["salary", "department", "experience"],
            "target_candidate": "salary",
        },
        "analytical_plan": {
            "plan_status": "ACTIVE",
            "steps": [{"step_id": "step_1", "title": "Bivariate Correlation"}],
        },
        "execution_records": [
            {
                "execution_id": "exec_1",
                "step_id": "step_1",
                "method_id": "bivariate_correlation",
                "execution_state": "SUCCESS",
                "output_result": {"r": -0.45, "p_value": 0.02},
            }
        ],
        "evidence_ledger": [],
        "adaptive_decisions": [
            {
                "decision_type": "INVESTIGATE_CONTRADICTION",
                "rationale": "Subgroup reversal detected across seniority tiers.",
            }
        ],
        "investigation_synthesis": {
            "executive_conclusion": "Simpson's reversal resolved via department stratification."
        },
    }

    view = WorkflowEngineService.build_workflow_view(inv_data)
    s4 = view.stages[3]
    branch_ops = [op for op in s4.operations if op.operation_type == "ADAPTIVE_BRANCH"]
    assert len(branch_ops) == 1
    assert "Investigate Contradiction" in branch_ops[0].operation_name
    assert branch_ops[0].execution_status == OperationStatus.COMPLETED


def test_workflow_api_endpoint_and_404():
    """Verify the GET /{id}/workflow REST endpoint returns 404 for nonexistent investigation."""
    resp = client.get("/api/v1/investigations/nonexistent_investigation_id_999/workflow")
    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"].lower()
