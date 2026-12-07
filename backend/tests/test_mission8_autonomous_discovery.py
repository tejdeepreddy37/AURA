"""
AURA Mission 8 — Autonomous Discovery & Investigation Opportunity Intelligence Tests
Validates:
1. Discovery engine generates dataset-specific opportunities grounded in data facts.
2. Identifiers are strictly quarantined and never recommended as predictors.
3. Unsupported / tiny datasets generate 0 opportunities gracefully.
4. Transparent multi-criteria prioritization formulation (Signal, Adequacy, Feasibility, Value).
5. Minimum sufficient discovery suppresses redundant variable investigations.
6. Integration with InvestigationService.generate_suggestions returns prioritized opportunities.
7. Dynamic status refinement based on analytical outcomes.
8. REST API endpoint POST /api/v1/investigations/discovery/opportunities works with input validation.
"""
import pytest
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.discovery import (
    OpportunityCategory,
    OpportunityStatus,
)
from app.services.dataset_intelligence_service import DatasetIntelligenceService
from app.services.discovery_intelligence_engine import DiscoveryIntelligenceEngine
from app.services.investigation_service import InvestigationService


client = TestClient(app)


def test_discovery_generates_dataset_specific_opportunities():
    """Verify that a churn dataset generates outcome association and segment opportunities."""
    np.random.seed(42)
    n = 120
    df = pd.DataFrame({
        "customer_id": [f"cust_{i}" for i in range(n)],
        "tenure_months": np.random.randint(1, 72, size=n),
        "monthly_charges": np.random.normal(70, 20, size=n),
        "contract_type": np.random.choice(["Month-to-Month", "One-Year", "Two-Year"], size=n),
        "churn": np.random.choice([0, 1], p=[0.7, 0.3], size=n),
    })

    profile = DatasetIntelligenceService.generate_intelligence_profile(df, "ds_churn_test")
    disc = DiscoveryIntelligenceEngine.generate_opportunities(df, profile, max_opportunities=5)

    assert disc.dataset_id == "ds_churn_test"
    assert len(disc.prioritized_opportunities) > 0
    assert len(disc.prioritized_opportunities) <= 5

    # Verify customer_id was NOT selected as variable or target
    for opp in disc.prioritized_opportunities:
        assert "customer_id" not in opp.variables_involved
        assert opp.target_variable != "customer_id"
        assert opp.score_breakdown.composite_priority_score >= 0.0
        assert opp.score_breakdown.composite_priority_score <= 100.0
        assert opp.priority_level in ("HIGH", "MEDIUM", "LOW")


def test_discovery_tiny_dataset_generates_zero_opportunities():
    """Verify that a dataset with insufficient records (< 5 rows) yields zero opportunities."""
    df_tiny = pd.DataFrame({
        "x": [1, 2, 3],
        "y": [10, 20, 30]
    })
    profile = DatasetIntelligenceService.generate_intelligence_profile(df_tiny, "ds_tiny")
    disc = DiscoveryIntelligenceEngine.generate_opportunities(df_tiny, profile, max_opportunities=5)

    assert disc.total_candidates_detected == 0
    assert len(disc.prioritized_opportunities) == 0
    assert "insufficient records" in disc.discovery_summary.lower()


def test_minimum_sufficient_discovery_and_redundancy_suppression():
    """Verify that multiple opportunities targeting the same variable pair are suppressed."""
    np.random.seed(42)
    n = 100
    x = np.linspace(1, 100, n)
    y = 2.5 * x + np.random.normal(0, 5, n)
    df = pd.DataFrame({"metric_a": x, "metric_b": y})

    profile = DatasetIntelligenceService.generate_intelligence_profile(df, "ds_linear")
    disc = DiscoveryIntelligenceEngine.generate_opportunities(df, profile, max_opportunities=3)

    # All prioritized opportunities must have distinct variable combinations
    seen_pairs = set()
    for opp in disc.prioritized_opportunities:
        pair_key = tuple(sorted(opp.variables_involved))
        assert pair_key not in seen_pairs
        seen_pairs.add(pair_key)


def test_investigation_suggestions_returns_m8_opportunities():
    """Verify that generate_suggestions leverages M8 Discovery Engine."""
    np.random.seed(42)
    n = 100
    df = pd.DataFrame({
        "account_id": [f"acc_{i}" for i in range(n)],
        "revenue": np.random.exponential(1000, size=n),
        "region": np.random.choice(["North", "South", "East", "West"], size=n),
    })

    sugs = InvestigationService.generate_suggestions(df, "Revenue Analysis")
    assert len(sugs) >= 1
    assert all("account_id" not in (s.relevant_columns or []) for s in sugs)
    assert sugs[0].priority_level in ("HIGH", "MEDIUM", "LOW")
    assert sugs[0].composite_priority_score is not None


def test_adaptive_opportunity_status_refinement():
    """Verify dynamic opportunity status update upon receiving analytical outcomes."""
    np.random.seed(42)
    n = 50
    df = pd.DataFrame({"x": np.random.normal(0, 1, n), "y": np.random.normal(0, 1, n)})
    profile = DatasetIntelligenceService.generate_intelligence_profile(df, "ds_test")
    disc = DiscoveryIntelligenceEngine.generate_opportunities(df, profile)

    if disc.prioritized_opportunities:
        opp = disc.prioritized_opportunities[0]
        assert opp.status == OpportunityStatus.CANDIDATE

        # 1. Successful outcome
        updated = DiscoveryIntelligenceEngine.update_opportunity_status(
            opp, {"p_value": 0.002, "decision_type": "TERMINATE_SUCCESS"}
        )
        assert updated.status == OpportunityStatus.CONFIRMED

        # 2. Contradiction outcome
        updated_rev = DiscoveryIntelligenceEngine.update_opportunity_status(
            opp, {"decision_type": "INVESTIGATE_CONTRADICTION"}
        )
        assert updated_rev.status == OpportunityStatus.REVISED


def test_discovery_api_endpoint_validation():
    """Verify POST /api/v1/investigations/discovery/opportunities endpoint."""
    resp = client.post("/api/v1/investigations/discovery/opportunities", json={})
    assert resp.status_code == 400
    assert "dataset_id" in resp.json()["detail"].lower()

    resp_404 = client.post("/api/v1/investigations/discovery/opportunities", json={"dataset_id": "nonexistent_ds_xyz"})
    assert resp_404.status_code == 404
