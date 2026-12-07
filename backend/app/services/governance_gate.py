"""
AURA Deterministic Governance Validation Gate

Applies explicit, deterministic capability and policy authorization rules
to agent proposals. Does NOT execute actions or mutate simulation state.
"""
from typing import Optional, Set
from sqlalchemy.orm import Session

from app.schemas.agent import (
    AgentProposal,
    GovernanceValidationResult,
    ReasonCode,
    ActionType,
    AgentName,
    RiskLevel,
)
from app.services.audit_service import AuditService
from app.services.session_service import SessionService


class GovernanceGate:
    """Deterministic policy gate for AURA agent proposals.

    CRITICAL ARCHITECTURAL BOUNDARY:
    - Evaluates proposals and returns a GovernanceValidationResult decision.
    - Separates proposal structural compliance (allowed) from autonomous execution authorization (executable).
    - High-consequence actions like FULL_REMEDIATION are never autonomously executable (requires_approval=True).
    - NEVER executes actions, invokes BankingSimulationEngine, or mutates system state.
    - Operates independently of user authentication (AuthService/RBAC).
    """

    # Explicit deterministic capability matrix mapping agent names to allowed proposal actions
    AGENT_CAPABILITY_MATRIX: dict[str, Set[ActionType]] = {
        AgentName.RESPONSE_PLANNER.value: {
            ActionType.CANARY_PROBE,
            ActionType.FULL_REMEDIATION,
        },
        AgentName.MISSION_RECOVERY_COORDINATOR.value: {
            ActionType.CANARY_PROBE,
        },
        AgentName.BEHAVIORAL_EVIDENCE_AGENT.value: set(),  # Analysis only
        AgentName.CHANGE_PROVENANCE_AGENT.value: set(),    # Audit & provenance verification only
    }

    @classmethod
    def validate_proposal(
        cls,
        proposal: AgentProposal,
        db: Optional[Session] = None,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None
    ) -> GovernanceValidationResult:
        """Evaluates an AgentProposal against deterministic policy rules.

        Logs the decision to AuditService if a database session is provided.
        Returns a structured GovernanceValidationResult.
        """
        result = cls._evaluate_policy(proposal)

        if db is not None:
            # Audit log records "SUCCESS" for policy-compliant proposals, "DENIED" for policy rejections
            action_status = "SUCCESS" if result.allowed else "DENIED"
            details = {
                "proposal_id": proposal.proposal_id,
                "mission_id": proposal.mission_id,
                "proposing_agent": proposal.proposing_agent,
                "proposed_action": proposal.proposed_action.value,
                "target_resource": proposal.target_resource,
                "reason_code": result.reason_code.value,
                "explanation": result.explanation,
                "allowed": result.allowed,
                "executable": result.executable,
                "requires_approval": result.requires_approval,
                "evidence_status": result.evidence_status,
                "risk_level": proposal.risk_assessment.risk_level.value,
                "evidence_count": len(proposal.evidence_references),
                "initiated_by": "AUTONOMOUS_AGENT",
                "is_human_user": user_id is not None,
            }

            # Ensure valid session_id to satisfy both SQLite Foreign Key constraints and AuditEventResponse API schema
            from app.models.auth import User
            valid_user = db.query(User).filter(User.id == user_id).first() if user_id else None
            effective_user_id = valid_user.id if valid_user else None

            if not session_id:
                agent_session = SessionService.create_session(db, user_id=effective_user_id)
                effective_session_id = agent_session.id
            else:
                effective_session_id = session_id

            try:
                audit_event = AuditService.log_event(
                    db=db,
                    event_type="GOVERNANCE_DECISION",
                    session_id=effective_session_id,
                    user_id=effective_user_id,
                    resource_type="AGENT_PROPOSAL",
                    resource_id=proposal.proposal_id,
                    action_status=action_status,
                    details_json=details,
                )
                result.audit_event_id = audit_event.id
            except Exception as e:
                raise RuntimeError(f"GovernanceGate failed to record audit log: {e}") from e

        return result

    @classmethod
    def _evaluate_policy(cls, proposal: AgentProposal) -> GovernanceValidationResult:
        agent_name = proposal.proposing_agent

        # Rule 1: Recognized Agent Check
        valid_agents = {a.value for a in AgentName}
        if agent_name not in valid_agents:
            return GovernanceValidationResult(
                proposal_id=proposal.proposal_id,
                allowed=False,
                executable=False,
                requires_approval=False,
                reason_code=ReasonCode.UNKNOWN_AGENT,
                explanation=f"Proposing agent '{agent_name}' is not a recognized AURA system agent.",
                evidence_status="STRUCTURALLY_PRESENT" if proposal.evidence_references else "NONE",
            )

        # Rule 2: Capability Authorization Check
        allowed_actions = cls.AGENT_CAPABILITY_MATRIX.get(agent_name, set())
        if proposal.proposed_action not in allowed_actions:
            return GovernanceValidationResult(
                proposal_id=proposal.proposal_id,
                allowed=False,
                executable=False,
                requires_approval=False,
                reason_code=ReasonCode.UNAUTHORIZED_AGENT_ACTION,
                explanation=f"Agent '{agent_name}' is not authorized to propose action '{proposal.proposed_action.value}'.",
                evidence_status="STRUCTURALLY_PRESENT" if proposal.evidence_references else "NONE",
            )

        # Rule 3: Required Evidence Structural Presence Check
        # NOTE: This is a structural presence check (confirming non-empty evidence reference IDs supplied).
        # Semantic verification of evidence content against an evidence store is performed separately.
        if not proposal.evidence_references:
            return GovernanceValidationResult(
                proposal_id=proposal.proposal_id,
                allowed=False,
                executable=False,
                requires_approval=False,
                reason_code=ReasonCode.MISSING_EVIDENCE,
                explanation="Proposal rejected: At least one evidence reference is structurally required.",
                evidence_status="NONE",
            )

        # Rule 4: Autonomous Risk Boundary Check
        if proposal.risk_assessment.risk_level == RiskLevel.CRITICAL and not proposal.risk_assessment.reversibility:
            return GovernanceValidationResult(
                proposal_id=proposal.proposal_id,
                allowed=False,
                executable=False,
                requires_approval=False,
                reason_code=ReasonCode.EXCEEDS_RISK_THRESHOLD,
                explanation="Proposal rejected: Irreversible CRITICAL risk actions exceed autonomous policy authority.",
                evidence_status="STRUCTURALLY_PRESENT",
            )

        # Rule 5: Execution Authorization Boundary Separation
        # FULL_REMEDIATION is policy-compliant as a proposal, but is NEVER autonomously executable without human approval
        if proposal.proposed_action == ActionType.FULL_REMEDIATION:
            return GovernanceValidationResult(
                proposal_id=proposal.proposal_id,
                allowed=True,
                executable=False,
                requires_approval=True,
                reason_code=ReasonCode.REQUIRES_APPROVAL,
                explanation=f"Proposal '{proposal.proposal_id}' for FULL_REMEDIATION is policy-compliant as a proposal, but CANNOT be executed autonomously; explicit human approval is required.",
                evidence_status="STRUCTURALLY_PRESENT",
            )

        # Low-consequence CANARY_PROBE: Structurally valid and policy-authorized for autonomous execution
        return GovernanceValidationResult(
            proposal_id=proposal.proposal_id,
            allowed=True,
            executable=True,
            requires_approval=False,
            reason_code=ReasonCode.ALLOWED,
            explanation=f"Proposal '{proposal.proposal_id}' by '{agent_name}' for '{proposal.proposed_action.value}' authorized for autonomous execution.",
            evidence_status="STRUCTURALLY_PRESENT",
        )
