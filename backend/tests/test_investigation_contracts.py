"""
AURA Investigation Contract Tests
Validates typed Pydantic models for the investigation-first workflow:
- Investigation lifecycle & status transitions
- Hypothesis representation, decision rules, and statistical caveats
- Investigation step serialization and duration validation
- Evidence items, granular verification statuses, and SHA-256 integrity seal semantics
- 10-section Decision Brief completeness and causal disclaimer enforcement
- Boundary conditions and malformed identifier rejection
"""
import pytest
from datetime import datetime, timezone
from pydantic import ValidationError

from app.schemas.investigation import (
    InvestigationStatus,
    HypothesisStatus,
    VerificationStatus,
    HypothesisMethod,
    Hypothesis,
    InvestigationStep,
    EvidenceItem,
    FindingClaim,
    DecisionBrief,
    InvestigationRequest,
    InvestigationFeasibility,
    InvestigationResponse,
    InvestigationSuggestion,
)
from app.schemas.agent_execution import AgentIdentifier, TaskStatus, ToolName


class TestInvestigationEnums:
    def test_investigation_status_values(self):
        expected = {"QUEUED", "RUNNING", "COMPLETED", "FAILED", "BLOCKED"}
        assert expected.issubset({s.value for s in InvestigationStatus})

    def test_hypothesis_status_values(self):
        expected = {"PROPOSED", "TESTING", "SUPPORTED", "REFUTED", "INCONCLUSIVE"}
        assert {s.value for s in HypothesisStatus} == expected

    def test_verification_status_values(self):
        expected = {"VERIFIED", "DISCREPANCY_DETECTED", "UNVERIFIABLE", "PENDING_VERIFICATION"}
        assert {s.value for s in VerificationStatus} == expected

    def test_hypothesis_methods(self):
        expected = {
            "BIVARIATE_CORRELATION",
            "GROUP_RATE_DIFFERENCE",
            "FEATURE_IMPORTANCE",
            "DISTRIBUTION_COMPARISON",
            "DATA_QUALITY_ASSESSMENT",
        }
        assert {m.value for m in HypothesisMethod} == expected


class TestHypothesisContract:
    def test_valid_hypothesis_serialization(self):
        hyp = Hypothesis(
            id="hyp_churn_tenure",
            statement="Customers with short tenure (<= 12 months) exhibit substantially higher churn probability.",
            method=HypothesisMethod.GROUP_RATE_DIFFERENCE,
            status=HypothesisStatus.SUPPORTED,
            target_variable="churn",
            predictor_variables=["tenure_months"],
            decision_rule="Supported if month-to-month or low tenure (< 12 mo) churn rate is > 15 percentage points higher than high tenure (> 24 mo) with N >= 30.",
            effect_size_metric="Churn rate difference: +28.5% (Low tenure 42.1% vs High tenure 13.6%)",
            p_value_or_ci="p < 0.0001, 95% CI [+21.2%, +35.8%]",
            statistical_explanation="Evaluated on 600 records. Group sizes (N=319 vs N=159 vs N=122) provide sufficient statistical power.",
            uncertainty_notes=[
                "Observational finding within historical snapshot.",
                "Correlation does not imply causation; underlying pricing or onboarding factors may confound the relationship."
            ],
            evidence_citations=["evi_tenure_churn_agg", "evi_rf_importance_tenure"]
        )
        data = hyp.model_dump()
        assert data["id"] == "hyp_churn_tenure"
        assert data["status"] == "SUPPORTED"
        assert len(data["evidence_citations"]) == 2
        # Roundtrip JSON
        json_str = hyp.model_dump_json()
        restored = Hypothesis.model_validate_json(json_str)
        assert restored.id == hyp.id
        assert restored.status == hyp.status

    def test_invalid_hypothesis_id_format(self):
        with pytest.raises(ValidationError) as exc_info:
            Hypothesis(
                id="invalid_id_format",  # Missing 'hyp_' prefix
                statement="Short tenure leads to churn.",
                decision_rule="Supported if delta > 10%"
            )
        assert "Hypothesis ID" in str(exc_info.value)

    def test_hypothesis_short_statement_rejected(self):
        with pytest.raises(ValidationError):
            Hypothesis(
                id="hyp_1",
                statement="bad",  # Too short (< 5 chars)
                decision_rule="Rule"
            )


class TestInvestigationStepContract:
    def test_valid_step_serialization(self):
        step = InvestigationStep(
            step_number=1,
            task_id="task_profile_01",
            agent=AgentIdentifier.DATA_INTELLIGENCE,
            tool_name=ToolName.PROFILE_DATASET,
            purpose="Inspect column distributions, missing values, and data anomalies.",
            selection_rationale="Objective requires assessing churn predictors; verifying data hygiene is prerequisite.",
            status=TaskStatus.COMPLETED,
            input_parameters={"dataset_id": "ds_4cf9af8724c7", "version_id": "dsv_3468988eb355"},
            output_result={"total_rows": 600, "total_columns": 8, "quality_score_pct": 100.0},
            evidence_references=["evi_profile_01"],
            impact_on_investigation="Confirmed zero missing values in churn and tenure_months; validated dataset integrity.",
            next_action_or_stopping_reason="Proceed to compute bivariate correlations on cleaned numerical and categorical features.",
            duration_ms=45.2
        )
        data = step.model_dump()
        assert data["step_number"] == 1
        assert data["agent"] == "DATA_INTELLIGENCE"
        assert data["tool_name"] == "profile_dataset"
        assert data["duration_ms"] == 45.2

    def test_negative_duration_rejected(self):
        with pytest.raises(ValidationError):
            InvestigationStep(
                step_number=0,
                task_id="t_0",
                agent=AgentIdentifier.ORCHESTRATOR,
                tool_name=ToolName.PLAN_WORKFLOW,
                purpose="Plan investigation workflow.",
                selection_rationale="Initial setup.",
                impact_on_investigation="Plan formed.",
                next_action_or_stopping_reason="Execute step 1.",
                duration_ms=-10.0  # Cannot be negative
            )


class TestEvidenceItemContract:
    def test_valid_evidence_item_serialization(self):
        evi = EvidenceItem(
            evidence_id="evi_corr_tenure_churn",
            claim="Tenure months is negatively associated with churn risk (r = -0.352).",
            raw_output_reference="AnalyticsService.compute_correlations",
            raw_values={"correlation_coefficient": -0.352, "sample_size": 600, "method": "pearson"},
            source_agent=AgentIdentifier.ANALYSIS_MODEL_INTELLIGENCE,
            computation_engine="StatisticalAnalyticsEngine",
            dataset_id="ds_4cf9af8724c7",
            dataset_version_id="dsv_3468988eb355",
            metric_path="correlations.tenure_months.churn",
            verification_status=VerificationStatus.VERIFIED,
            verification_explanation="Claimed coefficient -0.352 exactly matches computed Pearson correlation within floating-point tolerance.",
            tolerance_rule="Exact float matching (delta < 0.001)",
            sha256_seal="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        )
        data = evi.model_dump()
        assert data["evidence_id"] == "evi_corr_tenure_churn"
        assert data["dataset_id"] == "ds_4cf9af8724c7"
        assert data["dataset_version_id"] == "dsv_3468988eb355"
        assert data["verification_status"] == "VERIFIED"

    def test_unverifiable_evidence_represented_truthfully(self):
        evi = EvidenceItem(
            evidence_id="evi_external_claim",
            claim="Competitor price cuts increased churn by 15%.",
            raw_output_reference="ExternalMarketReport",
            raw_values={},
            source_agent=AgentIdentifier.REASONING_DECISION,
            computation_engine="ExternalCitationEngine",
            dataset_id="ds_4cf9af8724c7",
            dataset_version_id="dsv_3468988eb355",
            metric_path="external.market.pricing",
            verification_status=VerificationStatus.UNVERIFIABLE,
            verification_explanation="No ground truth data available in dataset snapshot to verify external competitor claims.",
            tolerance_rule="Requires empirical dataset column provenance",
            sha256_seal=None
        )
        assert evi.verification_status == VerificationStatus.UNVERIFIABLE
        assert evi.sha256_seal is None

    def test_invalid_evidence_id_rejected(self):
        with pytest.raises(ValidationError):
            EvidenceItem(
                evidence_id="bad_evidence",  # Missing 'evi_' prefix
                claim="Claim text.",
                raw_output_reference="Engine.method",
                raw_values={},
                source_agent=AgentIdentifier.DATA_INTELLIGENCE,
                computation_engine="Engine",
                dataset_id="ds_123",
                dataset_version_id="dsv_123",
                metric_path="col.path",
                verification_explanation="Verified."
            )

    def test_invalid_dataset_id_rejected(self):
        with pytest.raises(ValidationError):
            EvidenceItem(
                evidence_id="evi_123",
                claim="Claim text.",
                raw_output_reference="Engine.method",
                raw_values={},
                source_agent=AgentIdentifier.DATA_INTELLIGENCE,
                computation_engine="Engine",
                dataset_id="invalid_dataset_id",  # Must start with ds_
                dataset_version_id="dsv_123",
                metric_path="col.path",
                verification_explanation="Verified."
            )

    def test_invalid_version_id_rejected(self):
        with pytest.raises(ValidationError):
            EvidenceItem(
                evidence_id="evi_123",
                claim="Claim text.",
                raw_output_reference="Engine.method",
                raw_values={},
                source_agent=AgentIdentifier.DATA_INTELLIGENCE,
                computation_engine="Engine",
                dataset_id="ds_123",
                dataset_version_id="invalid_version_id",  # Must start with dsv_
                metric_path="col.path",
                verification_explanation="Verified."
            )


class TestDecisionBriefContract:
    def test_complete_ten_section_decision_brief(self):
        hyp = Hypothesis(
            id="hyp_contract_churn",
            statement="Month-to-month contracts exhibit significantly higher churn rates than one/two year contracts.",
            method=HypothesisMethod.GROUP_RATE_DIFFERENCE,
            status=HypothesisStatus.SUPPORTED,
            decision_rule="Supported if month-to-month churn rate > 2x multi-year churn rate.",
            effect_size_metric="Month-to-month: 42.6% vs Two-year: 2.8%",
            uncertainty_notes=["Customer self-selection into contract type may confound effect."]
        )
        brief = DecisionBrief(
            executive_conclusion="Customer tenure and contract structure are the predominant empirical factors associated with churn in this 600-customer cohort.",
            key_findings=[
                FindingClaim(
                    finding_id="f_1",
                    assertion="Customers on month-to-month contracts have a 42.6% churn rate compared to 2.8% on two-year contracts.",
                    evidence_ids=["evi_contract_churn"],
                    confidence_level="HIGH"
                ),
                FindingClaim(
                    finding_id="f_2",
                    assertion="Random Forest Classifier achieved 0.812 holdout accuracy predicting churn with tenure and contract type as top features.",
                    evidence_ids=["evi_rf_model"],
                    confidence_level="HIGH"
                )
            ],
            competing_hypotheses_evaluated=[hyp],
            predictions_and_uncertainty={
                "algorithm": "RandomForestClassifier",
                "task_type": "CLASSIFICATION",
                "test_sample_size": 120,
                "holdout_accuracy": 0.8125,
                "cv_score_mean": 0.8042,
                "top_features": [
                    {"feature": "tenure_months", "importance_pct": 34.2},
                    {"feature": "contract_type", "importance_pct": 28.5}
                ]
            },
            recommended_actions=[
                "Introduce incentives (e.g. annual discount) to transition high-risk month-to-month accounts to 1-year contracts.",
                "Implement proactive onboarding check-ins during the first 6 months of customer tenure."
            ],
            expected_outcomes=[
                "Qualifying accounts transitioning to longer commitments are associated with lower baseline churn risk.",
                "Actual churn reduction magnitude depends on elasticity and adoption rates not modeled in this dataset."
            ],
            risks_and_limitations=[
                "Findings are based on historical observational data; unobserved customer satisfaction or external competitive factors are not captured.",
                "Model predictions provide risk rankings, not causal guarantees."
            ],
            unanswered_questions=[
                "Customer exit survey feedback or primary cancellation reasons are not recorded in this dataset.",
                "Feature usage telemetry (logins, active seats) is absent."
            ],
            reproducibility_and_provenance={
                "dataset_id": "ds_4cf9af8724c7",
                "dataset_version_id": "dsv_3468988eb355",
                "source_sha256": "1d557b6b8dbc170300cd7a1dde846b466b7a2f5dbbe8767e5335c0edc98e34a9",
                "sealed_report_id": "rep_decision_brief_01",
                "sealed_at": datetime.now(timezone.utc).isoformat()
            },
            causal_disclaimer="All identified patterns, correlations, and feature importances reflect empirical observational associations within this dataset version snapshot. They do not constitute proof of causal influence or guarantee counterfactual outcomes."
        )

        data = brief.model_dump()
        assert len(data["key_findings"]) == 2
        assert len(data["competing_hypotheses_evaluated"]) == 1
        assert len(data["recommended_actions"]) == 2
        assert "causal_disclaimer" in data
        assert data["reproducibility_and_provenance"]["dataset_id"] == "ds_4cf9af8724c7"

    def test_empty_recommended_actions_allowed_for_insufficient_evidence(self):
        hyp = Hypothesis(
            id="hyp_test",
            statement="Statement text.",
            decision_rule="Rule text."
        )
        # Empty recommended_actions and expected_outcomes allowed when evidence is insufficient
        brief = DecisionBrief(
            executive_conclusion="Insufficient statistical evidence exists to substantiate actionable intervention.",
            key_findings=[FindingClaim(finding_id="f1", assertion="No statistically significant relationship detected.")],
            competing_hypotheses_evaluated=[hyp],
            recommended_actions=[],  # Empty list allowed for honest abstention
            expected_outcomes=[],
            risks_and_limitations=["Sample size or feature variance is insufficient for decision making."],
            reproducibility_and_provenance={"dataset_id": "ds_1", "version_id": "dsv_1"}
        )
        assert brief.recommended_actions == []
        assert brief.expected_outcomes == []


class TestInvestigationRequestAndResponse:
    def test_valid_investigation_request(self):
        req = InvestigationRequest(
            dataset_id="ds_4cf9af8724c7",
            dataset_version_id="dsv_3468988eb355",
            objective="Investigate what distinguishes high-churn customers and identify top drivers.",
            max_steps=8
        )
        assert req.dataset_id == "ds_4cf9af8724c7"
        assert req.max_steps == 8

    def test_invalid_max_steps_bounds(self):
        with pytest.raises(ValidationError):
            InvestigationRequest(
                dataset_id="ds_123",
                objective="Valid objective text.",
                max_steps=0  # Out of bounds (< 1)
            )

        with pytest.raises(ValidationError):
            InvestigationRequest(
                dataset_id="ds_123",
                objective="Valid objective text.",
                max_steps=50  # Out of bounds (> 20)
            )

    def test_valid_investigation_response(self):
        resp = InvestigationResponse(
            investigation_id="inv_test_e2e_01",
            objective="Investigate churn drivers and tenure patterns.",
            dataset_id="ds_4cf9af8724c7",
            dataset_version_id="dsv_3468988eb355",
            dataset_name="Saas Customer Churn Realistic",
            status=InvestigationStatus.COMPLETED,
            feasibility=InvestigationFeasibility(
                is_feasible=True,
                status="FEASIBLE",
                target_candidate="churn",
                identified_dimensions=["contract_type", "payment_method"],
                identified_measures=["tenure_months", "monthly_charges"],
                feasibility_notes="Dataset contains target 'churn' and 7 predictive/explanatory features across 600 records."
            ),
            questions_investigated=[
                "Is tenure negatively associated with churn?",
                "Do month-to-month contracts have higher churn rates than annual contracts?"
            ],
            hypotheses=[
                Hypothesis(
                    id="hyp_1",
                    statement="Tenure is negatively correlated with churn.",
                    decision_rule="Supported if Pearson r < -0.20",
                    status=HypothesisStatus.SUPPORTED
                )
            ],
            steps=[
                InvestigationStep(
                    step_number=0,
                    task_id="t_0",
                    agent=AgentIdentifier.ORCHESTRATOR,
                    tool_name=ToolName.PLAN_WORKFLOW,
                    purpose="Decompose objective into analytical hypotheses and execute plan.",
                    selection_rationale="Initial orchestration step.",
                    impact_on_investigation="Workflow bounded to 4 steps.",
                    next_action_or_stopping_reason="Execute profile_dataset.",
                    status=TaskStatus.COMPLETED,
                    duration_ms=12.5
                )
            ],
            evidence_items=[
                EvidenceItem(
                    evidence_id="evi_1",
                    claim="Tenure correlation is r = -0.352.",
                    raw_output_reference="AnalyticsService.compute_correlations",
                    raw_values={"r": -0.352},
                    source_agent=AgentIdentifier.ANALYSIS_MODEL_INTELLIGENCE,
                    computation_engine="StatisticalAnalyticsEngine",
                    dataset_id="ds_4cf9af8724c7",
                    dataset_version_id="dsv_3468988eb355",
                    metric_path="correlations.tenure.churn",
                    verification_status=VerificationStatus.VERIFIED,
                    verification_explanation="Exact numerical match.",
                    sha256_seal="seal_abc"
                )
            ],
            stopping_reason="Objective answered: all hypotheses evaluated against holdout model and correlation evidence.",
            total_duration_ms=1250.0
        )
        data = resp.model_dump()
        assert data["investigation_id"] == "inv_test_e2e_01"
        assert data["status"] == "COMPLETED"
        assert data["feasibility"]["is_feasible"] is True
        assert len(data["steps"]) == 1
        assert len(data["evidence_items"]) == 1

    def test_malformed_investigation_id_rejected(self):
        with pytest.raises(ValidationError):
            InvestigationResponse(
                investigation_id="bad_inv_id",  # Missing 'inv_' prefix
                objective="Objective text here.",
                dataset_id="ds_123",
                dataset_version_id="dsv_123",
                dataset_name="Test",
                feasibility=InvestigationFeasibility(
                    is_feasible=True,
                    feasibility_notes="Feasible."
                )
            )


class TestInvestigationSuggestions:
    def test_suggestion_serialization(self):
        sugg = InvestigationSuggestion(
            title="Investigate Churn Drivers & Contract Retention",
            objective="Investigate what distinguishes high-churn customers, identify the strongest measurable drivers, test whether the patterns are statistically meaningful, and recommend actions supported by this dataset.",
            category="PREDICTIVE_CLASSIFICATION",
            target_column="churn",
            relevant_columns=["tenure_months", "contract_type", "monthly_charges", "support_tickets"],
            feasibility_rationale="Target column 'churn' exists with binary balance (26.8% churn rate), suitable for classification and correlation analysis."
        )
        assert sugg.category == "PREDICTIVE_CLASSIFICATION"
        assert sugg.target_column == "churn"
        assert len(sugg.relevant_columns) == 4
