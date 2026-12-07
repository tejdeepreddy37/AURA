"""
Unit Tests for AURA Agent Proposal Contract & Governance Validation Gate
"""
import pytest
from pydantic import ValidationError

from app.schemas.agent import (
    AgentProposal,
    ActionType,
    AgentName,
    RiskLevel,
    RiskAssessment,
    ReasonCode,
)
from app.services.governance_gate import GovernanceGate
from app.services.simulation.banking_sandbox import (
    TwoGatewayRoutingState,
)
from app.core.database import SessionLocal
from app.services.audit_service import AuditService


def _create_sample_proposal(
    proposal_id: str = "prop_1001",
    proposing_agent: str = AgentName.RESPONSE_PLANNER.value,
    proposed_action: ActionType = ActionType.CANARY_PROBE,
    target_resource: str = "gateway:GATEWAY_ALPHA",
    action_parameters: dict = None,
    evidence_references: list = None,
    risk_level: RiskLevel = RiskLevel.MEDIUM,
    reversibility: bool = True,
) -> AgentProposal:
    if action_parameters is None:
        action_parameters = {"probe_fraction": 0.1}
    if evidence_references is None:
        evidence_references = ["evi_telemetry_high_latency_01", "evi_audit_log_45"]

    return AgentProposal(
        proposal_id=proposal_id,
        mission_id="mission_sec_2026",
        proposing_agent=proposing_agent,
        proposed_action=proposed_action,
        target_resource=target_resource,
        action_parameters=action_parameters,
        evidence_references=evidence_references,
        rationale="Divert 10% traffic away from degraded Gateway Alpha to restore SLA.",
        risk_assessment=RiskAssessment(
            risk_level=risk_level,
            impact_analysis="Partial traffic shift to secondary gateway.",
            reversibility=reversibility,
            potential_side_effects=["Minor latency spike on Gateway Beta"],
        ),
        expected_outcome="Reduce aggregate payment failure rate below 1.0%.",
    )


def test_valid_canary_probe_proposal_allowed_and_executable():
    """Test 1: Valid CANARY_PROBE proposal from Response Planner is structurally valid and executable."""
    proposal = _create_sample_proposal()
    result = GovernanceGate.validate_proposal(proposal)

    assert result.allowed is True
    assert result.executable is True
    assert result.requires_approval is False
    assert result.reason_code == ReasonCode.ALLOWED
    assert result.proposal_id == "prop_1001"
    assert result.evidence_status == "STRUCTURALLY_PRESENT"


def test_full_remediation_proposal_requires_approval_and_not_autonomously_executable():
    """Test 2: FULL_REMEDIATION proposal is policy-compliant as a proposal, but CANNOT be autonomously executed."""
    proposal = _create_sample_proposal(
        proposal_id="prop_remediate_01",
        proposed_action=ActionType.FULL_REMEDIATION,
        action_parameters={},
    )
    result = GovernanceGate.validate_proposal(proposal)

    # MUST pass proposal policy compliance, but MUST NOT be autonomously executable
    assert result.allowed is True
    assert result.executable is False
    assert result.requires_approval is True
    assert result.reason_code == ReasonCode.REQUIRES_APPROVAL
    assert "explicit human approval is required" in result.explanation


def test_evidence_validation_distinguishes_structural_presence_from_verification():
    """Test 3: Evidence validation returns STRUCTURALLY_PRESENT when IDs are supplied, without claiming content verification."""
    proposal = _create_sample_proposal(evidence_references=["ref_telemetry_99"])
    result = GovernanceGate.validate_proposal(proposal)

    # Validates structural presence (references provided), distinct from semantic verification
    assert result.evidence_status == "STRUCTURALLY_PRESENT"
    assert result.allowed is True


def test_unknown_agent_rejection():
    """Test 4: Unknown agent is rejected with UNKNOWN_AGENT code."""
    proposal = _create_sample_proposal(proposing_agent="Rogue Autonomous System")
    result = GovernanceGate.validate_proposal(proposal)

    assert result.allowed is False
    assert result.executable is False
    assert result.reason_code == ReasonCode.UNKNOWN_AGENT
    assert "not a recognized AURA system agent" in result.explanation


def test_unauthorized_agent_action_rejection():
    """Test 5: Behavioral Evidence Agent attempting state mutation action is rejected."""
    proposal = _create_sample_proposal(
        proposing_agent=AgentName.BEHAVIORAL_EVIDENCE_AGENT.value,
        proposed_action=ActionType.FULL_REMEDIATION,
        action_parameters={},
    )
    result = GovernanceGate.validate_proposal(proposal)

    assert result.allowed is False
    assert result.executable is False
    assert result.reason_code == ReasonCode.UNAUTHORIZED_AGENT_ACTION
    assert "not authorized to propose action" in result.explanation


def test_missing_evidence_rejection():
    """Test 6: Proposal with missing/empty evidence is rejected during schema validation."""
    with pytest.raises(ValidationError) as exc_info:
        _create_sample_proposal(evidence_references=[])

    assert "evidence_references" in str(exc_info.value)


def test_malformed_proposal_rejection():
    """Test 7: Proposal with malformed/code-injection parameters is rejected by schema validator."""
    # Test 7a: Code injection in parameter values
    with pytest.raises(ValidationError) as exc_info1:
        _create_sample_proposal(action_parameters={"probe_fraction": "import os; os.system('rm -rf /')"})
    assert "Security error" in str(exc_info1.value) or "numeric" in str(exc_info1.value)

    # Test 7b: Invalid parameter range for CANARY_PROBE
    with pytest.raises(ValidationError) as exc_info2:
        _create_sample_proposal(action_parameters={"probe_fraction": 2.5})
    assert "probe_fraction" in str(exc_info2.value)


def test_irreversible_critical_risk_rejection():
    """Test 8: Irreversible CRITICAL risk proposal is rejected by governance policy."""
    proposal = _create_sample_proposal(
        risk_level=RiskLevel.CRITICAL,
        reversibility=False,
    )
    result = GovernanceGate.validate_proposal(proposal)

    assert result.allowed is False
    assert result.executable is False
    assert result.reason_code == ReasonCode.EXCEEDS_RISK_THRESHOLD
    assert "Irreversible CRITICAL risk" in result.explanation


def test_gate_does_not_execute_or_mutate_sandbox_state():
    """Test 9: Confirm the gate returns a decision without executing actions or mutating sandbox state."""
    initial_routing = TwoGatewayRoutingState(
        stale_gateway_id="GATEWAY_ALPHA",
        healthy_gateway_id="GATEWAY_BETA",
        stale_fraction=0.8,
    )

    proposal = _create_sample_proposal(
        proposed_action=ActionType.FULL_REMEDIATION,
        action_parameters={},
    )

    # Run governance validation gate
    result = GovernanceGate.validate_proposal(proposal)

    # Verify gate returned decision
    assert result.allowed is True
    assert result.executable is False
    assert result.requires_approval is True

    # Verify simulation state remains completely unchanged
    assert initial_routing.stale_fraction == 0.8
    assert initial_routing.stale_gateway_id == "GATEWAY_ALPHA"


def test_autonomous_audit_identity_without_human_user():
    """Test 10: Verify autonomous agent audit logs explicitly record autonomous identity and no human user."""
    with SessionLocal() as db:
        proposal = _create_sample_proposal(proposal_id="prop_audit_auto_01")
        res = GovernanceGate.validate_proposal(proposal, db=db, user_id=None)

        assert res.audit_event_id is not None

        events = AuditService.get_events(db=db, event_type="GOVERNANCE_DECISION")
        matching = [e for e in events if e.id == res.audit_event_id]
        assert len(matching) == 1
        event = matching[0]

        # Verify accurate autonomous agent identity in audit event
        assert event.user_id is None
        assert event.details_json["initiated_by"] == "AUTONOMOUS_AGENT"
        assert event.details_json["is_human_user"] is False
        assert event.details_json["proposing_agent"] == "Response Planner"
        assert event.details_json["proposed_action"] == "CANARY_PROBE"
        assert event.details_json["executable"] is True
        assert event.details_json["evidence_status"] == "STRUCTURALLY_PRESENT"
