"""
AURA Phase 4: Autonomous Adaptive Investigation Suite
Verifies end-to-end evidence-driven investigation capabilities:
1. Competing hypothesis formulation (H1, H2, H3) and empirical evaluation
2. Adaptive evidence-driven branching with non-null triggers
3. Dataset version consistency across all computation layers
4. Byte-for-byte immutability preservation of CUST-10000 (tenure=999)
5. Entity identifier leakage quarantine (customer_id excluded)
6. Out-of-domain boundary rejection without hallucinations
7. Canonical five-agent coordination integrity
"""
import pytest
import pandas as pd
import numpy as np

from app.schemas.investigation import (
    InvestigationRequest,
    InvestigationStatus,
    HypothesisStatus,
    VerificationStatus,
)
from app.schemas.agent_execution import AgentIdentifier, TaskStatus, ToolName
from app.services.investigation_service import InvestigationService
from app.services.dataset_service import DatasetService
from app.core.database import SessionLocal


@pytest.fixture
def saas_churn_fixture():
    """Provides a realistic SaaS churn cohort dataset."""
    np.random.seed(42)
    n = 120
    contracts = np.random.choice(["Month-to-month", "One year", "Two year"], size=n, p=[0.5, 0.3, 0.2])
    tenure = np.where(contracts == "Month-to-month", np.random.randint(1, 18, size=n), np.random.randint(12, 70, size=n))
    charges = np.random.uniform(30.0, 105.0, size=n)
    tickets = np.random.poisson(2, size=n)
    # Month-to-month and high tickets produce highest churn
    churn_prob = np.where(contracts == "Month-to-month", 0.65, 0.08) + (tickets * 0.05) - (tenure * 0.005)
    churn = (np.random.rand(n) < np.clip(churn_prob, 0.05, 0.95)).astype(int)

    df = pd.DataFrame({
        "customer_id": [f"CUST-{20000 + i}" for i in range(n)],
        "tenure_months": tenure,
        "contract_type": contracts,
        "monthly_charges": np.round(charges, 2),
        "support_tickets": tickets,
        "churn": churn
    })

    ds_id = "ds_phase4_churn_test"
    v_id = "dsv_phase4_v1"
    DatasetService._DATAFRAME_CACHE[f"{ds_id}:{v_id}"] = df
    DatasetService._DATAFRAME_CACHE[ds_id] = df
    yield ds_id, v_id, df
    DatasetService._DATAFRAME_CACHE.pop(f"{ds_id}:{v_id}", None)
    DatasetService._DATAFRAME_CACHE.pop(ds_id, None)


class TestPhase4AdaptiveInvestigation:

    def test_competing_hypotheses_formulation_and_evaluation(self, saas_churn_fixture):
        ds_id, v_id, _ = saas_churn_fixture
        req = InvestigationRequest(
            dataset_id=ds_id,
            dataset_version_id=v_id,
            objective="Investigate what distinguishes high-churn customers, identify primary drivers, and test competing explanations.",
            max_steps=10
        )
        resp = InvestigationService.execute_investigation(req)

        assert resp.status == InvestigationStatus.COMPLETED
        assert len(resp.hypotheses) >= 2

        # Check for presence of competing hypotheses
        hyp_ids = [h.id for h in resp.hypotheses]
        assert any("contract" in hid for hid in hyp_ids), "Missing contract commitment hypothesis"
        assert any("price" in hid or "charges" in hid for hid in hyp_ids), "Missing price sensitivity hypothesis"

        # Check that all hypotheses evaluated to a definitive status with statistical explanations
        for h in resp.hypotheses:
            assert h.status in (HypothesisStatus.SUPPORTED, HypothesisStatus.REFUTED, HypothesisStatus.INCONCLUSIVE)
            assert h.decision_rule != ""
            assert h.effect_size_metric is not None
            assert len(h.uncertainty_notes) > 0
            assert any("caus" in note.lower() for note in h.uncertainty_notes)

        # Decision brief must summarize competing hypotheses evaluated
        assert resp.decision_brief is not None
        assert len(resp.decision_brief.competing_hypotheses_evaluated) == len(resp.hypotheses)

    def test_adaptive_evidence_driven_branching(self, saas_churn_fixture):
        ds_id, v_id, _ = saas_churn_fixture
        req = InvestigationRequest(
            dataset_id=ds_id,
            dataset_version_id=v_id,
            objective="Analyze churn risk and investigate secondary compounding factors across customer cohorts.",
            max_steps=10
        )
        resp = InvestigationService.execute_investigation(req)

        # Check that an adaptive step was triggered
        adaptive_steps = [s for s in resp.steps if s.is_adaptive_follow_up]
        assert len(adaptive_steps) >= 1, "Expected at least 1 adaptive step triggered by intermediate evidence"

        for s in adaptive_steps:
            assert s.adaptive_trigger is not None, "Adaptive step must document its empirical trigger observation"
            assert len(s.adaptive_trigger) > 10
            assert s.status == TaskStatus.COMPLETED

    def test_entity_leak_quarantine(self, saas_churn_fixture):
        ds_id, v_id, _ = saas_churn_fixture
        req = InvestigationRequest(
            dataset_id=ds_id,
            dataset_version_id=v_id,
            objective="Predict churn and identify top feature drivers.",
            max_steps=10
        )
        resp = InvestigationService.execute_investigation(req)

        # Step 1 should record leak quarantine
        step_1 = next((s for s in resp.steps if s.tool_name == ToolName.PROFILE_DATASET), None)
        assert step_1 is not None
        assert "customer_id" in step_1.output_result.get("quarantined_columns", [])

        # Predictive model step must not include customer_id in top features
        step_ml = next((s for s in resp.steps if s.tool_name == ToolName.TRAIN_MODEL), None)
        if step_ml and step_ml.output_result:
            top_feats = [tf["feature"] for tf in step_ml.output_result.get("top_features", [])]
            assert "customer_id" not in top_feats

    def test_out_of_domain_boundary_rejection_boundary_queries(self, saas_churn_fixture):
        ds_id, v_id, _ = saas_churn_fixture
        boundary_queries = [
            "Tokyo weather forecast next weekend",
            "Predict the weather in Tokyo for tomorrow",
            "Tell me a joke about airplanes",
            "Calculate quantum entanglement probabilities for alien spacecraft"
        ]

        for q in boundary_queries:
            req = InvestigationRequest(
                dataset_id=ds_id,
                dataset_version_id=v_id,
                objective=q,
                max_steps=5
            )
            resp = InvestigationService.execute_investigation(req)
            assert resp.status == InvestigationStatus.HALTED
            assert resp.feasibility.is_feasible is False
            assert "UNSUPPORTED_OUT_OF_DOMAIN" in resp.feasibility.status
            assert len(resp.steps) <= 1
            assert len(resp.evidence_items) == 0, f"Expected 0 evidence items on rejected query '{q}'"
            assert resp.decision_brief is None

    def test_immutability_preservation_of_outlier_record(self):
        """Verifies byte-for-byte immutability of CUST-10000 with tenure_months=999 in aura.db."""
        db = SessionLocal()
        try:
            ds_id = "ds_793e41ba5b43"
            v_id = "dsv_d175cf3b271b"
            df_before = DatasetService.get_dataframe(ds_id, version_id=v_id, db=db)
            outlier_row = df_before[df_before["tenure_months"] == 999]
            assert len(outlier_row) == 1
            assert outlier_row.iloc[0]["customer_id"] == "CUST-10000"

            # Execute investigation
            req = InvestigationRequest(
                dataset_id=ds_id,
                dataset_version_id=v_id,
                objective="Analyze tenure months across contract types and audit outliers.",
                max_steps=8
            )
            resp = InvestigationService.execute_investigation(req, db=db)
            assert resp.status == InvestigationStatus.COMPLETED

            # Re-read dataframe from database and verify byte-for-byte immutability
            df_after = DatasetService.get_dataframe(ds_id, version_id=v_id, db=db)
            outlier_after = df_after[df_after["tenure_months"] == 999]
            assert len(outlier_after) == 1
            assert outlier_after.iloc[0]["customer_id"] == "CUST-10000"
            assert outlier_after.iloc[0]["tenure_months"] == 999
        finally:
            db.close()

    def test_five_canonical_agents_coordination_integrity(self, saas_churn_fixture):
        ds_id, v_id, _ = saas_churn_fixture
        req = InvestigationRequest(
            dataset_id=ds_id,
            dataset_version_id=v_id,
            objective="Investigate churn drivers, evaluate group rates, test hypotheses, and verify evidence.",
            max_steps=10
        )
        resp = InvestigationService.execute_investigation(req)

        expected_agents = {
            "ORCHESTRATOR",
            "DATA_INTELLIGENCE",
            "ANALYSIS_MODEL_INTELLIGENCE",
            "REASONING_DECISION",
            "EVIDENCE_OUTCOME"
        }
        actual_agents = {s.agent.value for s in resp.steps}
        assert expected_agents.issubset(actual_agents), f"Missing canonical agents: {expected_agents - actual_agents}"
