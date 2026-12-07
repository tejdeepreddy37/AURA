import pytest
from app.services.agents.evidence_outcome_agent import EvidenceOutcomeAgent
from app.schemas.agent_execution import AgentIdentifier

def test_evidence_verification_true_claims():
    agent = EvidenceOutcomeAgent()
    assert agent.identifier == AgentIdentifier.EVIDENCE_OUTCOME

    raw_data = {
        "aggregations": {
            "total_sales": 150000.0,
            "avg_margin": 0.28,
            "record_count": 1200
        }
    }
    claims = [
        "Total sales reached 150000.0.",
        "Average margin is 0.28."
    ]
    verification = agent.verify_claims(claims=claims, raw_evidence=raw_data)
    assert verification["verified"] is True
    assert len(verification["passed_claims"]) == 2
    assert len(verification["flagged_claims"]) == 0
    assert "sha256_seal" in verification
    assert len(verification["sha256_seal"]) == 64

def test_evidence_verification_tolerance():
    agent = EvidenceOutcomeAgent()
    raw_data = {
        "aggregations": {
            "total_sales": 10000.0
        }
    }
    # Within 0.5% tolerance (e.g., 10020 is within 0.2% of 10000)
    claims = ["Total sales is 10020.0"]
    verification = agent.verify_claims(claims=claims, raw_evidence=raw_data)
    assert verification["verified"] is True
    assert len(verification["passed_claims"]) == 1

def test_evidence_verification_hallucination_detection():
    agent = EvidenceOutcomeAgent()
    raw_data = {
        "aggregations": {
            "total_sales": 50000.0
        }
    }
    # Completely false number: 999999.0
    claims = [
        "Total sales reached 999999.0."
    ]
    verification = agent.verify_claims(claims=claims, raw_evidence=raw_data)
    assert verification["verified"] is False
    assert len(verification["flagged_claims"]) == 1
    assert verification["flagged_claims"][0]["claim"] == claims[0]
    assert "discrepancy" in verification["flagged_claims"][0]
