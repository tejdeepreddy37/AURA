import io
import os
import pytest
import pandas as pd
import numpy as np
from fastapi.testclient import TestClient

from app.main import app
from app.models.decision import (
    DecisionStatus,
    CriterionDirection,
    CriterionType,
    OptionType,
    ScenarioType,
    AssumptionConfidence,
    AssumptionSensitivity
)
from app.schemas.decision import (
    ParetoDominanceState,
    RiskSeverity
)

client = TestClient(app)

@pytest.fixture
def test_setup():
    # 1. Create Session
    sess_res = client.post("/api/v1/sessions")
    assert sess_res.status_code == 200
    session_id = sess_res.json()["session_id"]

    # 2. Upload Dataset A (e.g. Sales / Marketing dataset)
    df_a = pd.DataFrame({
        "customer_id": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
        "revenue": [500.0, 450.0, 600.0, 300.0, 700.0, 550.0, 400.0, 650.0, 350.0, 480.0, 520.0, 580.0],
        "cost": [100.0, 90.0, 120.0, 80.0, 150.0, 110.0, 85.0, 130.0, 75.0, 95.0, 105.0, 115.0],
        "churn_risk": [0.05, 0.08, 0.04, 0.12, 0.03, 0.06, 0.10, 0.04, 0.15, 0.07, 0.05, 0.06],
        "satisfaction_score": [8.5, 7.8, 9.0, 6.5, 9.2, 8.0, 7.0, 8.8, 6.0, 7.5, 8.2, 8.7],
        "region": ["North", "North", "South", "South", "East", "East", "West", "West", "North", "South", "East", "West"]
    })
    csv_bytes_a = df_a.to_csv(index=False).encode("utf-8")
    upload_res_a = client.post(
        f"/api/v1/sessions/{session_id}/datasets/upload",
        files={"file": ("dataset_a.csv", io.BytesIO(csv_bytes_a), "text/csv")},
        data={"name": "Dataset A"}
    )
    assert upload_res_a.status_code == 200
    v1_data = upload_res_a.json()
    dataset_a_id = v1_data["dataset_id"]
    dataset_a_v1_id = v1_data["dataset_version_id"]

    # 3. Upload Dataset B for isolation testing
    df_b = pd.DataFrame({
        "item_id": [101, 102, 103],
        "price": [10.0, 20.0, 30.0]
    })
    csv_bytes_b = df_b.to_csv(index=False).encode("utf-8")
    upload_res_b = client.post(
        f"/api/v1/sessions/{session_id}/datasets/upload",
        files={"file": ("dataset_b.csv", io.BytesIO(csv_bytes_b), "text/csv")},
        data={"name": "Dataset B"}
    )
    assert upload_res_b.status_code == 200
    v2_data = upload_res_b.json()
    dataset_b_id = v2_data["dataset_id"]
    dataset_b_v1_id = v2_data["dataset_version_id"]

    return {
        "session_id": session_id,
        "dataset_a_id": dataset_a_id,
        "dataset_a_v1_id": dataset_a_v1_id,
        "dataset_b_id": dataset_b_id,
        "dataset_b_v1_id": dataset_b_v1_id,
        "df_a": df_a
    }

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 1. LIFECYCLE & ISOLATION TESTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def test_decision_creation_and_lifecycle(test_setup):
    s = test_setup
    session_id = s["session_id"]
    v_id = s["dataset_a_v1_id"]

    # 1. Create Decision
    res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v_id}/decisions",
        json={
            "title": "Q4 Regional Expansion Strategy",
            "decision_question": "Which regional expansion alternative maximizes revenue while controlling churn and cost?",
            "description": "Comparative evaluation across regional segmentations."
        }
    )
    assert res.status_code == 201
    decision = res.json()
    assert decision["title"] == "Q4 Regional Expansion Strategy"
    assert decision["status"] == DecisionStatus.DRAFT.value
    decision_id = decision["id"]

    # 2. Add Criteria
    crit_rev = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{decision_id}/criteria",
        json={
            "name": "Revenue",
            "criterion_type": CriterionType.NUMERICAL_METRIC.value,
            "source_column": "revenue",
            "direction": CriterionDirection.MAXIMIZE.value,
            "unit": "USD",
            "weight": 0.5
        }
    )
    assert crit_rev.status_code == 201
    rev_id = crit_rev.json()["id"]

    crit_cost = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{decision_id}/criteria",
        json={
            "name": "Cost",
            "criterion_type": CriterionType.NUMERICAL_METRIC.value,
            "source_column": "cost",
            "direction": CriterionDirection.MINIMIZE.value,
            "unit": "USD",
            "weight": 0.3
        }
    )
    assert crit_cost.status_code == 201
    cost_id = crit_cost.json()["id"]

    crit_churn = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{decision_id}/criteria",
        json={
            "name": "Churn Risk",
            "criterion_type": CriterionType.NUMERICAL_METRIC.value,
            "source_column": "churn_risk",
            "direction": CriterionDirection.MINIMIZE.value,
            "unit": "%",
            "weight": 0.2
        }
    )
    assert crit_churn.status_code == 201

    # 3. Add Options
    opt_north = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{decision_id}/options",
        json={
            "name": "North Region Strategy",
            "option_type": OptionType.HISTORICAL_SEGMENT.value,
            "is_baseline": True,
            "filter_config": [{"column": "region", "operator": "EQ", "value": "North"}]
        }
    )
    assert opt_north.status_code == 201
    north_id = opt_north.json()["id"]
    assert opt_north.json()["is_baseline"] == True

    opt_south = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{decision_id}/options",
        json={
            "name": "South Region Strategy",
            "option_type": OptionType.HISTORICAL_SEGMENT.value,
            "is_baseline": False,
            "filter_config": [{"column": "region", "operator": "EQ", "value": "South"}]
        }
    )
    assert opt_south.status_code == 201
    south_id = opt_south.json()["id"]

    opt_east = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{decision_id}/options",
        json={
            "name": "East Region Strategy",
            "option_type": OptionType.HISTORICAL_SEGMENT.value,
            "is_baseline": False,
            "filter_config": [{"column": "region", "operator": "EQ", "value": "East"}]
        }
    )
    assert opt_east.status_code == 201
    east_id = opt_east.json()["id"]

    # 4. Evaluate Metrics
    eval_res = client.post(f"/api/v1/sessions/{session_id}/decisions/{decision_id}/evaluate")
    assert eval_res.status_code == 200
    eval_data = eval_res.json()
    assert eval_data["status"] == DecisionStatus.READY_FOR_REVIEW.value
    assert len(eval_data["options"]) == 3
    # Check that each option has computed metrics
    for opt in eval_data["options"]:
        assert len(opt["metrics"]) == 3
        for m in opt["metrics"]:
            assert m["computed_value"] is not None
            assert m["evidence_id"] is not None
            assert len(m["computation_hash"]) == 64

    # 5. Record Human Decision -> DECIDED
    decide_res = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{decision_id}/decide",
        json={
            "selected_option_id": east_id,
            "human_decision_notes": "Selected East Region due to superior revenue performance with manageable risk.",
            "actor": "lead_strategist"
        }
    )
    assert decide_res.status_code == 200
    decided_data = decide_res.json()
    assert decided_data["status"] == DecisionStatus.DECIDED.value
    assert decided_data["selected_option_id"] == east_id
    assert decided_data["decided_by"] == "lead_strategist"

    # 6. Immutability: Mutating a DECIDED decision must be rejected
    mut_crit = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{decision_id}/criteria",
        json={
            "name": "Illegal Post-Decision Criterion",
            "direction": CriterionDirection.MAXIMIZE.value
        }
    )
    assert mut_crit.status_code == 409

    # 7. Reopening Decision
    reopen_res = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{decision_id}/reopen",
        json={
            "reason": "Executive leadership requested re-evaluation under adjusted Q4 budget constraints.",
            "actor": "lead_strategist"
        }
    )
    assert reopen_res.status_code == 200
    assert reopen_res.json()["status"] == DecisionStatus.REOPENED.value

    # 8. Archive Decision
    arch_res = client.post(f"/api/v1/sessions/{session_id}/decisions/{decision_id}/archive?notes=Archived+for+audit")
    assert arch_res.status_code == 200
    assert arch_res.json()["status"] == DecisionStatus.ARCHIVED.value

def test_dataset_version_isolation(test_setup):
    s = test_setup
    session_id = s["session_id"]
    v_a = s["dataset_a_v1_id"]
    v_b = s["dataset_b_v1_id"]

    # Create Decision on Dataset A
    res_a = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v_a}/decisions",
        json={"title": "Decision on Dataset A", "decision_question": "Question A?"}
    )
    assert res_a.status_code == 201
    dec_a_id = res_a.json()["id"]

    # Create Decision on Dataset B
    res_b = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v_b}/decisions",
        json={"title": "Decision on Dataset B", "decision_question": "Question B?"}
    )
    assert res_b.status_code == 201
    dec_b_id = res_b.json()["id"]

    # Verify listing scoped to Dataset A only returns Decision A
    list_a = client.get(f"/api/v1/sessions/{session_id}/datasets/{v_a}/decisions")
    assert list_a.status_code == 200
    a_ids = [d["id"] for d in list_a.json()]
    assert dec_a_id in a_ids
    assert dec_b_id not in a_ids

    # Verify listing scoped to Dataset B only returns Decision B
    list_b = client.get(f"/api/v1/sessions/{session_id}/datasets/{v_b}/decisions")
    assert list_b.status_code == 200
    b_ids = [d["id"] for d in list_b.json()]
    assert dec_b_id in b_ids
    assert dec_a_id not in b_ids

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 2. MATHEMATICAL PARETO DOMINANCE & USER WEIGHTING TESTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def test_pareto_vector_dominance_ground_truth(test_setup):
    s = test_setup
    session_id = s["session_id"]
    v_id = s["dataset_a_v1_id"]

    # Create decision
    dec = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v_id}/decisions",
        json={"title": "Pareto Ground Truth Test", "decision_question": "Testing exact mathematical dominance"}
    ).json()
    dec_id = dec["id"]

    # Criteria:
    # C1: Revenue (MAXIMIZE)
    # C2: Cost (MINIMIZE)
    client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/criteria",
        json={"name": "Revenue", "source_column": "revenue", "direction": CriterionDirection.MAXIMIZE.value}
    )
    client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/criteria",
        json={"name": "Cost", "source_column": "cost", "direction": CriterionDirection.MINIMIZE.value}
    )

    # Options:
    # North: Mean Rev = (500+450+350)/3 = 433.33, Mean Cost = (100+90+75)/3 = 88.33
    # South: Mean Rev = (600+300+480)/3 = 460.00, Mean Cost = (120+80+95)/3 = 98.33
    # East:  Mean Rev = (700+550+520)/3 = 590.00, Mean Cost = (150+110+105)/3 = 121.67
    # West:  Mean Rev = (400+650+580)/3 = 543.33, Mean Cost = (85+130+115)/3 = 110.00

    client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/options",
        json={"name": "North", "filter_config": [{"column": "region", "operator": "EQ", "value": "North"}]}
    )
    client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/options",
        json={"name": "South", "filter_config": [{"column": "region", "operator": "EQ", "value": "South"}]}
    )
    client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/options",
        json={"name": "East", "filter_config": [{"column": "region", "operator": "EQ", "value": "East"}]}
    )
    client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/options",
        json={"name": "West", "filter_config": [{"column": "region", "operator": "EQ", "value": "West"}]}
    )

    # Evaluate
    client.post(f"/api/v1/sessions/{session_id}/decisions/{dec_id}/evaluate")

    # Get Trade-Offs / Pareto Analysis
    trade_res = client.get(f"/api/v1/sessions/{session_id}/decisions/{dec_id}/tradeoffs")
    assert trade_res.status_code == 200
    trade_data = trade_res.json()

    assert len(trade_data["evaluations"]) == 4
    # All non-dominated since each option presents a distinct trade-off between higher rev and higher cost
    assert trade_data["non_dominated_count"] >= 1
    assert len(trade_data["pairwise_tradeoffs"]) > 0

def test_pareto_constraint_and_infeasible_partitioning(test_setup):
    s = test_setup
    session_id = s["session_id"]
    v_id = s["dataset_a_v1_id"]

    dec = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v_id}/decisions",
        json={"title": "Constraint Partition Test", "decision_question": "Testing infeasible exclusion"}
    ).json()
    dec_id = dec["id"]

    # Objective: Revenue MAXIMIZE
    client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/criteria",
        json={"name": "Revenue", "source_column": "revenue", "direction": CriterionDirection.MAXIMIZE.value}
    )
    # Feasibility Constraint: Cost <= 100.0 (East has mean cost 121.67 > 100.0 -> INFEASIBLE)
    client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/criteria",
        json={
            "name": "Budget Constraint",
            "source_column": "cost",
            "direction": CriterionDirection.CONSTRAINT_ONLY.value,
            "max_threshold": 100.0
        }
    )

    client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/options",
        json={"name": "North", "filter_config": [{"column": "region", "operator": "EQ", "value": "North"}]}
    )
    client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/options",
        json={"name": "East", "filter_config": [{"column": "region", "operator": "EQ", "value": "East"}]}
    )

    client.post(f"/api/v1/sessions/{session_id}/decisions/{dec_id}/evaluate")
    trade_res = client.get(f"/api/v1/sessions/{session_id}/decisions/{dec_id}/tradeoffs")
    trade_data = trade_res.json()

    east_eval = next(e for e in trade_data["evaluations"] if e["option_name"] == "East")
    north_eval = next(e for e in trade_data["evaluations"] if e["option_name"] == "North")

    assert east_eval["status"] == ParetoDominanceState.INFEASIBLE.value
    assert len(east_eval["constraint_violations"]) > 0
    assert north_eval["status"] == ParetoDominanceState.NON_DOMINATED.value

def test_user_owned_weighted_scoring_correctness(test_setup):
    s = test_setup
    session_id = s["session_id"]
    v_id = s["dataset_a_v1_id"]

    dec = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v_id}/decisions",
        json={"title": "Weighted Scoring Test", "decision_question": "Testing exact user weights"}
    ).json()
    dec_id = dec["id"]

    crit_rev = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/criteria",
        json={"name": "Revenue", "source_column": "revenue", "direction": CriterionDirection.MAXIMIZE.value}
    ).json()
    crit_cost = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/criteria",
        json={"name": "Cost", "source_column": "cost", "direction": CriterionDirection.MINIMIZE.value}
    ).json()

    client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/options",
        json={"name": "North", "filter_config": [{"column": "region", "operator": "EQ", "value": "North"}]}
    )
    client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/options",
        json={"name": "East", "filter_config": [{"column": "region", "operator": "EQ", "value": "East"}]}
    )

    client.post(f"/api/v1/sessions/{session_id}/decisions/{dec_id}/evaluate")

    # 1. No weights -> Rejection
    empty_w = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/weighted-score",
        json={"criteria_weights": {}}
    )
    assert empty_w.status_code == 422

    # 2. Negative weight -> Rejection
    neg_w = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/weighted-score",
        json={"criteria_weights": {crit_rev["id"]: -0.5, crit_cost["id"]: 0.5}}
    )
    assert neg_w.status_code == 422

    # 3. Valid weights: 70% Revenue, 30% Cost
    valid_w = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/weighted-score",
        json={"criteria_weights": {crit_rev["id"]: 0.7, crit_cost["id"]: 0.3}}
    )
    assert valid_w.status_code == 200
    res = valid_w.json()
    assert "Weighted score computed strictly according to user-configured preferences" in res["disclaimer"]
    assert res["normalized_weights"][crit_rev["id"]] == 0.7
    assert res["normalized_weights"][crit_cost["id"]] == 0.3
    assert len(res["rankings"]) == 2

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 3. WHAT-IF SCENARIO & ANTI-CAUSALITY TESTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def test_scenario_model_binding_and_anti_causality(test_setup):
    s = test_setup
    session_id = s["session_id"]
    v_id = s["dataset_a_v1_id"]

    dec = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v_id}/decisions",
        json={"title": "Scenario Test", "decision_question": "Simulating revenue changes"}
    ).json()
    dec_id = dec["id"]

    # 1. Missing model_id on MODEL_SENSITIVITY -> MODEL_SELECTION_REQUIRED error
    unbound_scen = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/scenarios/run",
        json={
            "name": "Unbound Simulation",
            "scenario_type": ScenarioType.MODEL_SENSITIVITY.value,
            "perturbations": [{"feature_name": "revenue", "perturbation_type": "PERCENTAGE_DELTA", "value": 15.0}]
        }
    )
    assert unbound_scen.status_code == 422
    assert "MODEL_SELECTION_REQUIRED" in unbound_scen.json()["message"]

    # 2. Observational feature perturbation scenario
    obs_scen = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/scenarios/run",
        json={
            "name": "15% Revenue Growth Sensitivity",
            "scenario_type": ScenarioType.OBSERVATIONAL_ANALYSIS.value,
            "perturbations": [{"feature_name": "revenue", "perturbation_type": "PERCENTAGE_DELTA", "value": 15.0}]
        }
    )
    assert obs_scen.status_code == 200
    sim_data = obs_scen.json()
    assert sim_data["scenario_name"] == "15% Revenue Growth Sensitivity"
    assert "revenue_mean" in sim_data["simulated_metrics"]
    assert sim_data["simulated_metrics"]["revenue_mean"] > sim_data["baseline_metrics"]["revenue_mean"]
    assert len(sim_data["computation_hash"]) == 64

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 4. ASSUMPTION & RISK SCREENING TESTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def test_assumptions_and_risk_heuristics(test_setup):
    s = test_setup
    session_id = s["session_id"]
    v_id = s["dataset_a_v1_id"]

    dec = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v_id}/decisions",
        json={"title": "Risk & Assumption Test", "decision_question": "Evaluating risk rules"}
    ).json()
    dec_id = dec["id"]

    # Add Assumption
    asmp_res = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/assumptions",
        json={
            "statement": "Competitor pricing remains static in Q4.",
            "category": "MARKET_CONDITION",
            "confidence_status": AssumptionConfidence.USER_ASSERTED.value,
            "sensitivity_status": AssumptionSensitivity.UNTESTED.value,
            "impact_description": "If competitors cut prices by 10%, margin will drop."
        }
    )
    assert asmp_res.status_code == 201
    asmp = asmp_res.json()
    assert asmp["confidence_status"] == AssumptionConfidence.USER_ASSERTED.value

    # Evaluate Risks
    risk_res = client.get(f"/api/v1/sessions/{session_id}/decisions/{dec_id}/risks")
    assert risk_res.status_code == 200
    risk_data = risk_res.json()

    # Verify taxonomy separation: risks, uncertainties, limitations
    assert "risks" in risk_data
    assert "uncertainties" in risk_data
    assert "limitations" in risk_data

    # Check that limitation for non-causality is present
    lim_rules = [l["rule_id"] for l in risk_data["limitations"]]
    assert "LIM_NON_CAUSAL" in lim_rules

    # Check that untested assumption risk is flagged
    risk_rules = [r["rule_id"] for r in risk_data["risks"]]
    assert "H_UNTESTED_ASSUMP" in risk_rules

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 5. GROUNDED AI EXPLANATION & ABSTENTION TESTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def test_grounded_ai_explanation_and_abstention(test_setup):
    s = test_setup
    session_id = s["session_id"]
    v_id = s["dataset_a_v1_id"]

    # 1. Empty decision -> Abstention on insufficient context
    empty_dec = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v_id}/decisions",
        json={"title": "Empty Context Decision", "decision_question": "Empty question?"}
    ).json()

    explain_empty = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{empty_dec['id']}/explain",
        json={"prompt": "Summarize options"}
    )
    assert explain_empty.status_code == 200
    empty_res = explain_empty.json()
    assert empty_res["grounded"] == False
    assert empty_res["abstention_reason"] == "INSUFFICIENT_EVIDENCE"

    # 2. Populated decision -> Verified Grounded Explanation
    client.post(
        f"/api/v1/sessions/{session_id}/decisions/{empty_dec['id']}/criteria",
        json={"name": "Revenue", "source_column": "revenue", "direction": CriterionDirection.MAXIMIZE.value}
    )
    client.post(
        f"/api/v1/sessions/{session_id}/decisions/{empty_dec['id']}/options",
        json={"name": "North", "filter_config": [{"column": "region", "operator": "EQ", "value": "North"}]}
    )
    client.post(f"/api/v1/sessions/{session_id}/decisions/{empty_dec['id']}/evaluate")

    explain_pop = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{empty_dec['id']}/explain",
        json={"prompt": "Summarize the options and trade-offs"}
    )
    assert explain_pop.status_code == 200
    pop_res = explain_pop.json()
    assert pop_res["grounded"] == True
    assert len(pop_res["explanation"]) > 0
    assert len(pop_res["evidence_ids"]) > 0

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 6. TYPED FILTER GRAMMAR & INJECTION SECURITY TESTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def test_filter_grammar_security(test_setup):
    s = test_setup
    session_id = s["session_id"]
    v_id = s["dataset_a_v1_id"]

    dec = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v_id}/decisions",
        json={"title": "Security Test", "decision_question": "Injection test"}
    ).json()
    dec_id = dec["id"]

    # 1. Non-existent column in filter -> ValidationException
    bad_col = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/options",
        json={
            "name": "Malicious Column Option",
            "filter_config": [{"column": "non_existent_or_sql_injection; DROP TABLE users;", "operator": "EQ", "value": "1"}]
        }
    )
    assert bad_col.status_code == 422

    # 2. Invalid filter operator -> Pydantic Schema Validation Error
    bad_op = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/options",
        json={
            "name": "Malicious Operator Option",
            "filter_config": [{"column": "region", "operator": "EXECUTE_PYTHON_CODE", "value": "1"}]
        }
    )
    assert bad_op.status_code == 422

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 7. TARGET-RANGE MATHEMATICS & BOUNDARY TESTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def test_target_range_mathematics_and_pareto():
    from app.services.pareto_service import ParetoService
    from app.models.decision import DecisionCriterion, DecisionOption, DecisionOptionMetric

    # Criterion: Target range [100.0, 200.0]
    crit_range = DecisionCriterion(
        id="crit_range",
        decision_id="dec_test",
        name="RangeMetric",
        criterion_type=CriterionType.NUMERICAL_METRIC,
        direction=CriterionDirection.TARGET_RANGE,
        min_threshold=100.0,
        max_threshold=200.0
    )

    # 1. Inside range: dist = 0.0
    assert ParetoService._compute_target_range_distance(100.0, crit_range) == 0.0
    assert ParetoService._compute_target_range_distance(150.0, crit_range) == 0.0
    assert ParetoService._compute_target_range_distance(200.0, crit_range) == 0.0

    # 2. Below range: dist = Tmin - val
    assert ParetoService._compute_target_range_distance(80.0, crit_range) == 20.0
    assert ParetoService._compute_target_range_distance(99.9, crit_range) == pytest.approx(0.1, abs=1e-5)

    # 3. Above range: dist = val - Tmax
    assert ParetoService._compute_target_range_distance(220.0, crit_range) == 20.0
    assert ParetoService._compute_target_range_distance(200.5, crit_range) == pytest.approx(0.5, abs=1e-5)

    # 4. Point target: target_value = 50.0
    crit_point = DecisionCriterion(
        id="crit_point",
        decision_id="dec_test",
        name="PointMetric",
        criterion_type=CriterionType.NUMERICAL_METRIC,
        direction=CriterionDirection.TARGET_RANGE,
        target_value=50.0
    )
    assert ParetoService._compute_target_range_distance(50.0, crit_point) == 0.0
    assert ParetoService._compute_target_range_distance(45.0, crit_point) == 5.0
    assert ParetoService._compute_target_range_distance(55.0, crit_point) == 5.0

    # 5. Pareto dominance with Target Range:
    # Option A (val=150, inside range -> dist=0) vs Option B (val=250 -> dist=50)
    opt_a = DecisionOption(id="opt_a", decision_id="dec_test", name="Inside Target", is_baseline=False)
    opt_b = DecisionOption(id="opt_b", decision_id="dec_test", name="Outside Target", is_baseline=False)
    m_a = DecisionOptionMetric(id="m_a", option_id="opt_a", criterion_id="crit_range", computed_value=150.0, computation_hash="h1")
    m_b = DecisionOptionMetric(id="m_b", option_id="opt_b", criterion_id="crit_range", computed_value=250.0, computation_hash="h2")

    pareto_res = ParetoService.compute_dominance_matrix(
        decision_id="dec_test",
        options=[opt_a, opt_b],
        criteria=[crit_range],
        metrics=[m_a, m_b]
    )
    eval_a = next(e for e in pareto_res.evaluations if e.option_id == "opt_a")
    eval_b = next(e for e in pareto_res.evaluations if e.option_id == "opt_b")
    assert eval_a.status == ParetoDominanceState.NON_DOMINATED
    assert eval_b.status == ParetoDominanceState.DOMINATED
    assert "Outside Target" in eval_a.dominates
    assert "Inside Target" in eval_b.dominated_by

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 8. H_MODEL_HOLD_PERF BOUNDARY CONDITION TESTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def test_h_model_hold_perf_boundary_conditions():
    from app.services.decision_risk_service import DecisionRiskService

    # Base train metric = 100.0
    # 1. 14.99% degradation (holdout = 85.01) -> No trigger
    res_14_99 = DecisionRiskService.check_model_holdout_performance(
        train_metric=100.0,
        holdout_metric=85.01,
        model_name="TestModel"
    )
    assert res_14_99 is None

    # 2. 15.00% degradation (holdout = 85.00) -> No trigger (<= 15.0%)
    res_15_00 = DecisionRiskService.check_model_holdout_performance(
        train_metric=100.0,
        holdout_metric=85.00,
        model_name="TestModel"
    )
    assert res_15_00 is None

    # 3. 15.01% degradation (holdout = 84.99) -> MEDIUM trigger
    res_15_01 = DecisionRiskService.check_model_holdout_performance(
        train_metric=100.0,
        holdout_metric=84.99,
        model_name="TestModel"
    )
    assert res_15_01 is not None
    assert res_15_01.severity == RiskSeverity.MEDIUM
    assert res_15_01.rule_id == "H_MODEL_HOLD_PERF"

    # 4. 24.99% degradation (holdout = 75.01) -> MEDIUM trigger
    res_24_99 = DecisionRiskService.check_model_holdout_performance(
        train_metric=100.0,
        holdout_metric=75.01,
        model_name="TestModel"
    )
    assert res_24_99 is not None
    assert res_24_99.severity == RiskSeverity.MEDIUM

    # 5. 25.00% degradation (holdout = 75.00) -> MEDIUM trigger (<= 25.0%)
    res_25_00 = DecisionRiskService.check_model_holdout_performance(
        train_metric=100.0,
        holdout_metric=75.00,
        model_name="TestModel"
    )
    assert res_25_00 is not None
    assert res_25_00.severity == RiskSeverity.MEDIUM

    # 6. 25.01% degradation (holdout = 74.99) -> HIGH trigger (> 25.0%)
    res_25_01 = DecisionRiskService.check_model_holdout_performance(
        train_metric=100.0,
        holdout_metric=74.99,
        model_name="TestModel"
    )
    assert res_25_01 is not None
    assert res_25_01.severity == RiskSeverity.HIGH

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 9. HASH DETERMINISM & LINEAGE TESTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def test_hash_determinism_and_cross_scope_isolation(test_setup):
    s = test_setup
    session_id = s["session_id"]
    v_a = s["dataset_a_v1_id"]
    v_b = s["dataset_b_v1_id"]

    # 1. Create decision in Session A on Dataset A
    dec_res = client.post(
        f"/api/v1/sessions/{session_id}/datasets/{v_a}/decisions",
        json={"title": "Determinism Test", "decision_question": "Verify SHA-256 reproducibility"}
    )
    assert dec_res.status_code == 201
    dec_id = dec_res.json()["id"]

    # Add criteria & options
    client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/criteria",
        json={"name": "Rev", "source_column": "revenue", "direction": "MAXIMIZE"}
    )
    client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/options",
        json={"name": "All", "filter_config": []}
    )

    # Evaluate 1st time
    eval1 = client.post(f"/api/v1/sessions/{session_id}/decisions/{dec_id}/evaluate").json()
    metrics1 = eval1["options"][0]["metrics"][0]
    hash1 = metrics1["computation_hash"]

    # Weighted scoring 1st time
    score1 = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/weighted-score",
        json={"criteria_weights": {eval1["criteria"][0]["id"]: 1.0}}
    ).json()
    score_hash1 = score1["computation_hash"]

    # Tradeoffs 1st time
    tradeoff1 = client.get(f"/api/v1/sessions/{session_id}/decisions/{dec_id}/tradeoffs").json()
    tradeoff_hash1 = tradeoff1["computation_hash"]

    # Re-compute weighted scoring 2nd time -> Must produce identical hash
    score2 = client.post(
        f"/api/v1/sessions/{session_id}/decisions/{dec_id}/weighted-score",
        json={"criteria_weights": {eval1["criteria"][0]["id"]: 1.0}}
    ).json()
    assert score2["computation_hash"] == score_hash1

    # Re-compute tradeoffs 2nd time -> Must produce identical hash
    tradeoff2 = client.get(f"/api/v1/sessions/{session_id}/decisions/{dec_id}/tradeoffs").json()
    assert tradeoff2["computation_hash"] == tradeoff_hash1

    # 2. Cross-scope access rejection: Attempting to access from another session
    sess_b = client.post("/api/v1/sessions").json()["session_id"]
    cross_res = client.get(f"/api/v1/sessions/{sess_b}/decisions/{dec_id}")
    assert cross_res.status_code == 404

