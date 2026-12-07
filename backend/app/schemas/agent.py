"""
AURA Agent Proposal Schemas

Defines typed Pydantic models for agent proposals, risk assessments,
supported action types, and governance validation outcomes.
"""
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
import re
from pydantic import BaseModel, Field, field_validator, model_validator


class ActionType(str, Enum):
    """Actions deterministically supported by the active AURA banking simulation sandbox."""
    CANARY_PROBE = "CANARY_PROBE"
    FULL_REMEDIATION = "FULL_REMEDIATION"


class AgentName(str, Enum):
    """Canonical names of the four AURA system agents."""
    MISSION_RECOVERY_COORDINATOR = "Mission & Recovery Coordinator"
    BEHAVIORAL_EVIDENCE_AGENT = "Behavioral Evidence Agent"
    CHANGE_PROVENANCE_AGENT = "Change & Provenance Agent"
    RESPONSE_PLANNER = "Response Planner"


class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class RiskAssessment(BaseModel):
    risk_level: RiskLevel
    impact_analysis: str = Field(..., min_length=1, description="Analysis of potential impact")
    reversibility: bool = Field(default=True, description="Whether the proposed action is reversible")
    potential_side_effects: List[str] = Field(default_factory=list, description="List of potential side effects")


class AgentProposal(BaseModel):
    proposal_id: str = Field(..., min_length=1, description="Unique proposal identifier")
    mission_id: Optional[str] = Field(default=None, description="Associated mission or incident ID")
    proposing_agent: str = Field(..., min_length=1, description="Canonical name of the proposing agent")
    proposed_action: ActionType = Field(..., description="Action to be executed upon authorization")
    target_resource: str = Field(..., min_length=1, description="Target resource identifier")
    action_parameters: Dict[str, Any] = Field(default_factory=dict, description="Action parameters")
    evidence_references: List[str] = Field(..., min_length=1, description="Non-empty references to evidence")
    rationale: str = Field(..., min_length=5, description="Detailed rationale for the proposal")
    risk_assessment: RiskAssessment = Field(..., description="Risk assessment for the proposed action")
    expected_outcome: str = Field(..., min_length=1, description="Expected state or telemetry outcome")

    @field_validator("proposing_agent")
    @classmethod
    def validate_proposing_agent(cls, v: str) -> str:
        v_clean = v.strip()
        if not v_clean:
            raise ValueError("proposing_agent cannot be empty or whitespace")
        return v_clean

    @field_validator("evidence_references")
    @classmethod
    def validate_evidence_references(cls, v: List[str]) -> List[str]:
        if not v:
            raise ValueError("evidence_references cannot be empty")
        cleaned = []
        for ref in v:
            if not isinstance(ref, str) or not ref.strip():
                raise ValueError("evidence_references must contain non-empty string identifiers")
            cleaned.append(ref.strip())
        return cleaned

    @field_validator("action_parameters")
    @classmethod
    def validate_action_parameters(cls, params: Dict[str, Any]) -> Dict[str, Any]:
        """Strict validation against executable code injection or dangerous parameter shapes."""
        forbidden_patterns = [
            r"__", r"eval\(", r"exec\(", r"import\s", r"<script",
            r"DROP\s+TABLE", r"DELETE\s+FROM", r"system\(", r"subprocess"
        ]
        for key, val in params.items():
            if not re.match(r"^[a-zA-Z0-9_]+$", key):
                raise ValueError(f"Invalid parameter key '{key}': parameter names must be alphanumeric/snake_case")
            val_str = str(val)
            for pattern in forbidden_patterns:
                if re.search(pattern, val_str, re.IGNORECASE):
                    raise ValueError(f"Security error: Parameter value for '{key}' contains forbidden code patterns")
        return params

    @model_validator(mode="after")
    def validate_action_specific_params(self) -> "AgentProposal":
        """Validate parameters match the specific requirements of the proposed action."""
        params = self.action_parameters
        if self.proposed_action == ActionType.CANARY_PROBE:
            if "probe_fraction" in params:
                val = params["probe_fraction"]
                if not isinstance(val, (int, float)) or isinstance(val, bool):
                    raise ValueError("CANARY_PROBE parameter 'probe_fraction' must be a numeric float/int")
                if not (0.0 <= float(val) <= 1.0):
                    raise ValueError("CANARY_PROBE parameter 'probe_fraction' must be between 0.0 and 1.0")
            allowed_keys = {"probe_fraction"}
            extra_keys = set(params.keys()) - allowed_keys
            if extra_keys:
                raise ValueError(f"CANARY_PROBE does not accept unrecognized parameters: {extra_keys}")
        elif self.proposed_action == ActionType.FULL_REMEDIATION:
            allowed_keys: set[str] = {"remediation_type", "account_id", "reversal_amount", "incident_id"}
            extra_keys = set(params.keys()) - allowed_keys
            if extra_keys:
                raise ValueError(f"FULL_REMEDIATION does not accept unrecognized parameters: {extra_keys}")
        return self


class ReasonCode(str, Enum):
    ALLOWED = "ALLOWED"
    REQUIRES_APPROVAL = "REQUIRES_APPROVAL"
    UNKNOWN_AGENT = "UNKNOWN_AGENT"
    UNSUPPORTED_ACTION = "UNSUPPORTED_ACTION"
    UNAUTHORIZED_AGENT_ACTION = "UNAUTHORIZED_AGENT_ACTION"
    MISSING_EVIDENCE = "MISSING_EVIDENCE"
    MALFORMED_PROPOSAL = "MALFORMED_PROPOSAL"
    EXCEEDS_RISK_THRESHOLD = "EXCEEDS_RISK_THRESHOLD"


class GovernanceValidationResult(BaseModel):
    proposal_id: str
    allowed: bool = Field(description="Whether the proposal is structurally and policy compliant as a proposal")
    executable: bool = Field(default=False, description="Whether the proposed action is autonomously authorized to execute without human approval")
    requires_approval: bool = Field(default=False, description="Whether the action requires explicit human/governance approval before execution")
    reason_code: ReasonCode
    explanation: str
    evidence_status: str = Field(default="STRUCTURALLY_PRESENT", description="Evidence status: 'STRUCTURALLY_PRESENT' (references supplied) vs 'VERIFIED' (retrieved & validated)")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    audit_event_id: Optional[str] = None
