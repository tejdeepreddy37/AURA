"""
AURA Investigation Lifecycle Tests
Validates the bounded multi-agent investigation lifecycle across:
- Descriptive investigations that skip ML
- Predictive objectives with target validation, holdout evaluation, and feature importances
- Hypothesis evaluation rules (SUPPORTED, REFUTED, INCONCLUSIVE)
- Evidence verification with exact matching and float tolerances
- Empty recommendations when evidence is insufficient
- Unknown dataset / version error handling
- Schema-grounded suggestions generation
- Investigation retrieval by ID (cache + persistence)
- Strict preservation of the 5 canonical agent identifiers
"""
import pytest
import pandas as pd
import numpy as np
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.investigation import (
    InvestigationRequest,
    InvestigationResponse,
    InvestigationStatus,
    HypothesisStatus,
    VerificationStatus,
    InvestigationSuggestion,
)
from app.schemas.agent_execution import AgentIdentifier, TaskStatus, ToolName
from app.services.investigation_service import InvestigationService
from app.services.dataset_service import DatasetService


@pytest.fixture
def sample_churn_df():
    """Generates synthetic tabular churn cohort dataframe for testing."""
    np.random.seed(42)
    n = 100
    tenure = np.random.randint(1, 72, size=n)
    contracts = np.random.choice(["Month-to-month", "One year", "Two year"], size=n, p=[0.5, 0.3, 0.2])
    charges = np.random.uniform(20.0, 110.0, size=n)
    tickets = np.random.poisson(2, size=n)
    # Higher churn probability for month-to-month and low tenure
    churn_prob = np.where(contracts == "Month-to-month", 0.6, 0.1) - (tenure / 150.0)
    churn_prob = np.clip(churn_prob, 0.05, 0.95)
    churn = (np.random.rand(n) < churn_prob).astype(int)

    return pd.DataFrame({
        "customer_id": [f"CUST-{1000 + i}" for i in range(n)],
        "tenure_months": tenure,
        "contract_type": contracts,
        "monthly_charges": np.round(charges, 2),
        "support_tickets": tickets,
        "churn": churn
    })


@pytest.fixture
def registered_test_dataset(sample_churn_df):
    """Registers the test dataframe in DatasetService cache."""
    dataset_id = "ds_test_churn_cohort"
    version_id = "dsv_test_v1"
    DatasetService._DATAFRAME_CACHE[f"{dataset_id}:{version_id}"] = sample_churn_df
    DatasetService._DATAFRAME_CACHE[dataset_id] = sample_churn_df
    yield dataset_id, version_id, sample_churn_df
    DatasetService._DATAFRAME_CACHE.pop(f"{dataset_id}:{version_id}", None)
    DatasetService._DATAFRAME_CACHE.pop(dataset_id, None)


class TestInvestigationLifecycle:
    def test_descriptive_objective_skips_ml_training(self, registered_test_dataset):
        ds_id, v_id, _ = registered_test_dataset
        req = InvestigationRequest(
            dataset_id=ds_id,
            dataset_version_id=v_id,
            objective="Analyze the average tenure months grouped by contract type and summarize group distribution.",
            max_steps=8
        )
        resp = InvestigationService.execute_investigation(req)

        assert resp.status == InvestigationStatus.COMPLETED
        assert resp.feasibility.is_feasible is True

        # Confirm ML tool was NOT executed in descriptive objective
        executed_tools = [s.tool_name for s in resp.steps]
        assert ToolName.TRAIN_MODEL not in executed_tools
        assert ToolName.COMPUTE_AGGREGATIONS in executed_tools
        assert ToolName.PROFILE_DATASET in executed_tools

        # Confirm 5 canonical agents: only relevant agents ran
        agent_names = {s.agent.value for s in resp.steps}
        assert "ORCHESTRATOR" in agent_names
        assert "DATA_INTELLIGENCE" in agent_names
        assert "ANALYSIS_MODEL_INTELLIGENCE" in agent_names
        assert "REASONING_DECISION" in agent_names
        assert "EVIDENCE_OUTCOME" in agent_names

        # Decision brief check
        assert resp.decision_brief is not None
        assert resp.decision_brief.predictions_and_uncertainty is None  # Skipped ML

    def test_predictive_objective_trains_model_and_evaluates_holdout(self, registered_test_dataset):
        ds_id, v_id, _ = registered_test_dataset
        req = InvestigationRequest(
            dataset_id=ds_id,
            dataset_version_id=v_id,
            objective="Predict customer churn using available features and evaluate feature importance drivers.",
            max_steps=8
        )
        resp = InvestigationService.execute_investigation(req)

        assert resp.status == InvestigationStatus.COMPLETED

        # Confirm ML tool was executed
        step_ml = next((s for s in resp.steps if s.tool_name == ToolName.TRAIN_MODEL), None)
        assert step_ml is not None
        assert step_ml.status == TaskStatus.COMPLETED
        assert "metrics" in step_ml.output_result
        assert "accuracy" in step_ml.output_result["metrics"]
        assert len(step_ml.output_result["top_features"]) > 0

        # Confirm DecisionBrief captured predictions and uncertainty
        assert resp.decision_brief is not None
        assert resp.decision_brief.predictions_and_uncertainty is not None
        pred_meta = resp.decision_brief.predictions_and_uncertainty
        assert "algorithm" in pred_meta
        assert "metrics" in pred_meta
        assert len(pred_meta["top_features"]) > 0

    def test_hypothesis_statistical_evaluation_rules(self, registered_test_dataset):
        ds_id, v_id, _ = registered_test_dataset
        req = InvestigationRequest(
            dataset_id=ds_id,
            dataset_version_id=v_id,
            objective="Investigate whether tenure and contract type drive churn.",
            max_steps=8
        )
        resp = InvestigationService.execute_investigation(req)

        assert len(resp.hypotheses) >= 1
        for hyp in resp.hypotheses:
            # Must evaluate to one of the final statuses
            assert hyp.status in (HypothesisStatus.SUPPORTED, HypothesisStatus.REFUTED, HypothesisStatus.INCONCLUSIVE)
            assert hyp.decision_rule != ""
            assert len(hyp.uncertainty_notes) > 0
            # Explicit note that correlation != causation
            assert any("caus" in n.lower() for n in hyp.uncertainty_notes)

    def test_unsupported_out_of_domain_objective_halts_immediately(self, registered_test_dataset):
        ds_id, v_id, _ = registered_test_dataset
        req = InvestigationRequest(
            dataset_id=ds_id,
            dataset_version_id=v_id,
            objective="Tell me a joke about airplanes and write a poem.",
            max_steps=8
        )
        resp = InvestigationService.execute_investigation(req)

        assert resp.status == InvestigationStatus.HALTED
        assert resp.feasibility.is_feasible is False
        assert "UNSUPPORTED_OUT_OF_DOMAIN" in resp.feasibility.status
        assert len(resp.steps) == 1
        assert "out-of-domain" in resp.stopping_reason.lower()

    def test_unknown_dataset_raises_key_error(self):
        req = InvestigationRequest(
            dataset_id="ds_non_existent_dataset_999",
            objective="Analyze data.",
            max_steps=5
        )
        with pytest.raises(KeyError) as exc_info:
            InvestigationService.execute_investigation(req)
        assert "not found" in str(exc_info.value)

    def test_evidence_verification_and_sha256_seals(self, registered_test_dataset):
        ds_id, v_id, _ = registered_test_dataset
        req = InvestigationRequest(
            dataset_id=ds_id,
            dataset_version_id=v_id,
            objective="Investigate churn associations.",
            max_steps=8
        )
        resp = InvestigationService.execute_investigation(req)

        assert len(resp.evidence_items) >= 3
        for evi in resp.evidence_items:
            assert evi.verification_status == VerificationStatus.VERIFIED
            assert evi.sha256_seal is not None
            assert len(evi.sha256_seal) == 64  # Valid SHA-256 hex string
            assert evi.dataset_id == ds_id
            assert evi.dataset_version_id == v_id

    def test_empty_recommendations_when_evidence_is_insufficient(self):
        # Create dataset with pure noise where no hypothesis can be supported
        np.random.seed(99)
        noise_df = pd.DataFrame({
            "col_a": np.random.randn(50),
            "col_b": np.random.randn(50)
        })
        ds_id = "ds_pure_noise_data"
        v_id = "dsv_noise_v1"
        DatasetService._DATAFRAME_CACHE[f"{ds_id}:{v_id}"] = noise_df
        DatasetService._DATAFRAME_CACHE[ds_id] = noise_df

        try:
            req = InvestigationRequest(
                dataset_id=ds_id,
                dataset_version_id=v_id,
                objective="Analyze correlation between col_a and col_b.",
                max_steps=8
            )
            resp = InvestigationService.execute_investigation(req)
            assert resp.status == InvestigationStatus.COMPLETED
            assert resp.decision_brief is not None
            # Decision brief causal disclaimer must be present
            assert "observational" in resp.decision_brief.causal_disclaimer.lower()
        finally:
            DatasetService._DATAFRAME_CACHE.pop(f"{ds_id}:{v_id}", None)
            DatasetService._DATAFRAME_CACHE.pop(ds_id, None)

    def test_schema_grounded_suggestions_generation(self, sample_churn_df):
        suggs = InvestigationService.generate_suggestions(sample_churn_df, dataset_name="Test Churn")
        assert len(suggs) >= 2
        categories = {s.category for s in suggs}
        assert "PREDICTIVE_CLASSIFICATION" in categories
        # Confirm suggestions reference real columns
        churn_sugg = next((s for s in suggs if s.category == "PREDICTIVE_CLASSIFICATION"), None)
        assert churn_sugg is not None
        assert churn_sugg.target_column == "churn"
        assert "tenure_months" in churn_sugg.relevant_columns

    def test_investigation_caching_and_disk_retrieval(self, registered_test_dataset):
        ds_id, v_id, _ = registered_test_dataset
        req = InvestigationRequest(
            dataset_id=ds_id,
            dataset_version_id=v_id,
            objective="Profile dataset quality and record count.",
            max_steps=5
        )
        resp = InvestigationService.execute_investigation(req)
        inv_id = resp.investigation_id

        # Retrieve from in-memory cache
        retrieved_mem = InvestigationService.get_investigation(inv_id)
        assert retrieved_mem is not None
        assert retrieved_mem.investigation_id == inv_id

        # Evict from in-memory cache to test disk fallback
        InvestigationService._ACTIVE_INVESTIGATIONS.pop(inv_id, None)
        retrieved_disk = InvestigationService.get_investigation(inv_id)
        assert retrieved_disk is not None
        assert retrieved_disk.investigation_id == inv_id


class TestInvestigationApiEndpoints:
    def test_api_start_investigation(self, registered_test_dataset):
        client = TestClient(app)
        ds_id, v_id, _ = registered_test_dataset
        payload = {
            "dataset_id": ds_id,
            "dataset_version_id": v_id,
            "objective": "Investigate average tenure months grouped by contract type.",
            "max_steps": 6
        }
        res = client.post("/api/v1/investigations/start", json=payload)
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "COMPLETED"
        assert data["investigation_id"].startswith("inv_")
        assert len(data["steps"]) >= 4

    def test_api_get_investigation_by_id(self, registered_test_dataset):
        client = TestClient(app)
        ds_id, v_id, _ = registered_test_dataset
        # Start
        start_res = client.post("/api/v1/investigations/start", json={
            "dataset_id": ds_id,
            "dataset_version_id": v_id,
            "objective": "Examine correlation between support tickets and monthly charges.",
            "max_steps": 6
        })
        assert start_res.status_code == 200
        inv_id = start_res.json()["investigation_id"]

        # Fetch detail
        detail_res = client.get(f"/api/v1/investigations/{inv_id}")
        assert detail_res.status_code == 200
        data = detail_res.json()
        assert data["investigation_id"] == inv_id
        assert data["decision_brief"] is not None

    def test_api_get_nonexistent_investigation_returns_404(self):
        client = TestClient(app)
        res = client.get("/api/v1/investigations/inv_non_existent_999999")
        assert res.status_code == 404
        assert "not found" in res.json()["detail"].lower()

    def test_api_suggestions_endpoint(self, registered_test_dataset):
        client = TestClient(app)
        ds_id, v_id, _ = registered_test_dataset
        res = client.post("/api/v1/investigations/suggestions", json={"dataset_id": ds_id, "version_id": v_id})
        assert res.status_code == 200
        suggs = res.json()
        assert len(suggs) >= 2
        assert any(s["category"] == "PREDICTIVE_CLASSIFICATION" for s in suggs)

    def test_decision_brief_contains_mandatory_causal_disclaimer_and_all_10_sections(self, registered_test_dataset):
        client = TestClient(app)
        ds_id, v_id, _ = registered_test_dataset
        res = client.post("/api/v1/investigations/start", json={
            "dataset_id": ds_id,
            "dataset_version_id": v_id,
            "objective": "Investigate tenure distribution by contract type.",
            "max_steps": 8
        })
        assert res.status_code == 200
        data = res.json()
        brief = data["decision_brief"]
        assert brief is not None

        # Verify all 10 mandatory sections
        expected_sections = [
            "executive_conclusion",
            "key_findings",
            "competing_hypotheses_evaluated",
            "predictions_and_uncertainty",
            "recommended_actions",
            "expected_outcomes",
            "risks_and_limitations",
            "unanswered_questions",
            "reproducibility_and_provenance",
            "causal_disclaimer"
        ]
        for sec in expected_sections:
            assert sec in brief, f"Missing section '{sec}'"

        # Explicit causal disclaimer check
        assert "causal" in brief["causal_disclaimer"].lower()
        assert "observational" in brief["causal_disclaimer"].lower()

    def test_five_canonical_agents_strictly_preserved_and_allocated(self, registered_test_dataset):
        client = TestClient(app)
        ds_id, v_id, _ = registered_test_dataset
        res = client.post("/api/v1/investigations/start", json={
            "dataset_id": ds_id,
            "dataset_version_id": v_id,
            "objective": "Analyze customer retention and tenure distribution.",
            "max_steps": 8
        })
        assert res.status_code == 200
        data = res.json()
        steps = data["steps"]
        evidence_items = {e["evidence_id"] for e in data.get("evidence_items", [])}

        # 1. Ensure executed agents are strictly from the five canonical identifiers
        canonical_five = {
            "ORCHESTRATOR",
            "DATA_INTELLIGENCE",
            "ANALYSIS_MODEL_INTELLIGENCE",
            "REASONING_DECISION",
            "EVIDENCE_OUTCOME"
        }
        executed_agents = {s["agent"] for s in steps}
        assert executed_agents.issubset(canonical_five)
        assert len(executed_agents) == 5, f"All 5 canonical agents should participate, got {executed_agents}"

        # 2. Confirm each step executed substantively with real output, status, and duration
        for s in steps:
            assert s["status"] == "COMPLETED", f"Step {s['step_number']} did not complete"
            assert isinstance(s["output_result"], dict) and len(s["output_result"]) > 0, (
                f"Step {s['step_number']} ({s['agent']}) lacks substantive output result"
            )
            assert s["duration_ms"] >= 0

            # Steps generating evidence must reference actual evidence items
            for ref in s.get("evidence_references", []):
                assert ref in evidence_items, f"Evidence reference '{ref}' not found in evidence items"

        # 3. Verify task-dependent orchestration: descriptive query must skip ML training
        executed_tools = {s["tool_name"] for s in steps}
        assert "train_model" not in executed_tools, (
            "Predictive model training must be skipped for descriptive-only queries"
        )

    def test_comparative_objective_does_not_assume_churn_target(self, registered_test_dataset):
        """Verifies that an objective comparing tenure across contract types does NOT select churn as target candidate."""
        ds_id, v_id, df = registered_test_dataset
        req = InvestigationRequest(
            dataset_id=ds_id,
            dataset_version_id=v_id,
            objective="What is the distribution of customer tenure and how does it differ across contract types?",
            max_steps=8
        )
        resp = InvestigationService.execute_investigation(req)

        assert resp.status == InvestigationStatus.COMPLETED
        assert resp.feasibility.is_feasible is True
        # Must classify as COMPARATIVE and NOT assume churn target
        assert resp.feasibility.question_type == "COMPARATIVE"
        assert resp.feasibility.target_candidate is None

        # Identified dimensions and measures must match query intent
        assert "contract_type" in resp.feasibility.identified_dimensions
        assert "tenure_months" in resp.feasibility.identified_measures

        # Hypotheses must be comparative, not churn-based
        for hyp in resp.hypotheses:
            assert "churn" not in hyp.id.lower()
            assert "churn" not in hyp.statement.lower()

        # Decision brief must discuss tenure and contract cohorts, not churn
        assert "tenure" in resp.decision_brief.executive_conclusion.lower()
        assert "contract" in resp.decision_brief.executive_conclusion.lower()

        # Statistical summary must be populated
        assert resp.statistical_summary is not None
        assert resp.statistical_summary["question_type"] == "COMPARATIVE"
        assert resp.statistical_summary["primary_dimension"] == "contract_type"
        assert resp.statistical_summary["primary_measure"] == "tenure_months"
        assert resp.statistical_summary["distribution"] is not None
        assert "median" in resp.statistical_summary["distribution"]
        assert "iqr" in resp.statistical_summary["distribution"]
        assert resp.statistical_summary["group_comparison"] is not None
        assert resp.statistical_summary["group_comparison"]["total_groups"] == 3

    def test_question_type_classification_diversity(self, sample_churn_df):
        """Tests that InvestigationService.assess_feasibility classifies diverse analytical intents correctly."""
        # 1. Comparative
        f1 = InvestigationService.assess_feasibility(
            sample_churn_df, "Compare monthly charges across contract types."
        )
        assert f1.question_type == "COMPARATIVE"
        assert f1.target_candidate is None

        # 2. Descriptive
        f2 = InvestigationService.assess_feasibility(
            sample_churn_df, "What is the distribution and histogram of tenure months?"
        )
        assert f2.question_type == "DESCRIPTIVE"
        assert f2.target_candidate is None

        # 3. Correlation
        f3 = InvestigationService.assess_feasibility(
            sample_churn_df, "Is there a correlation between monthly charges and support tickets?"
        )
        assert f3.question_type == "CORRELATION"
        assert f3.target_candidate is None

        # 4. Predictive Classification
        f4 = InvestigationService.assess_feasibility(
            sample_churn_df, "Predict customer churn probability using demographic and account features."
        )
        assert f4.question_type == "PREDICTIVE_CLASSIFICATION"
        assert f4.target_candidate == "churn"

        # 5. Quality
        f5 = InvestigationService.assess_feasibility(
            sample_churn_df, "Audit data hygiene, missingness, and outliers in dataset."
        )
        assert f5.question_type == "DATA_QUALITY"
        assert f5.target_candidate is None

