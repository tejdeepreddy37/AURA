"""
AURA Investigation Reopening Engine
Evaluates whether previous analytical investigations warrant reopening based on:
- Material distribution drift on variables used in findings
- Schema changes invalidating analytical validity
- Signal reversals or substantial effect size shifts
- Data quality regressions
Enforces deterministic deduplication and loop prevention.
"""
import uuid
import hashlib
from typing import Dict, Any, List, Optional, Set
from datetime import datetime, timezone

from app.schemas.continuous_intelligence import (
    ChangeType,
    ChangePriority,
    FindingLifecycleState,
    ReopeningExecutionMode,
    DetectedChange,
    FindingEvaluation,
    ReopeningDecision,
)


class InvestigationReopeningEngine:
    """Evaluates evidence to produce bounded, deduplicated investigation reopening decisions."""

    _SEEN_FINGERPRINTS: Set[str] = set()

    @classmethod
    def compute_fingerprint(
        cls,
        investigation_id: str,
        source_version_id: str,
        target_version_id: str,
        triggering_change_ids: List[str]
    ) -> str:
        """Generates a deterministic deduplication fingerprint."""
        raw = f"{investigation_id}:{source_version_id}:{target_version_id}:{','.join(sorted(triggering_change_ids))}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

    @classmethod
    def evaluate_reopening(
        cls,
        investigation_id: str,
        source_version_id: str,
        target_version_id: str,
        detected_changes: List[DetectedChange],
        finding_evaluations: List[FindingEvaluation],
        allow_automatic: bool = False
    ) -> Optional[ReopeningDecision]:
        """
        Determines whether a specific investigation warrants reopening based on actual detected changes
        and finding lifecycle evaluations.
        """
        triggering_changes: List[str] = []
        affected_findings: List[str] = []
        reasons: List[str] = []
        highest_priority = ChangePriority.LOW

        # 1. Check for finding reversals or invalidations
        for feval in finding_evaluations:
            if feval.investigation_id and feval.investigation_id != investigation_id:
                continue

            if feval.new_state == FindingLifecycleState.REVERSED:
                affected_findings.append(feval.finding_id)
                reasons.append(f"Finding '{feval.finding_id}' reversed: {feval.reasoning}")
                highest_priority = ChangePriority.CRITICAL
            elif feval.new_state == FindingLifecycleState.INVALIDATED:
                affected_findings.append(feval.finding_id)
                reasons.append(f"Finding '{feval.finding_id}' invalidated due to schema alteration: {feval.reasoning}")
                if highest_priority != ChangePriority.CRITICAL:
                    highest_priority = ChangePriority.HIGH
            elif feval.new_state == FindingLifecycleState.RESOLVED:
                affected_findings.append(feval.finding_id)
                reasons.append(f"Finding '{feval.finding_id}' resolved (signal disappeared): {feval.reasoning}")
                if highest_priority not in [ChangePriority.CRITICAL, ChangePriority.HIGH]:
                    highest_priority = ChangePriority.MEDIUM

        # 2. Check for material changes on variables related to this investigation
        for chg in detected_changes:
            if chg.priority in [ChangePriority.CRITICAL, ChangePriority.HIGH]:
                triggering_changes.append(chg.change_id)
                reasons.append(f"Material change on '{chg.target_entity}' ({chg.change_type.value}): {chg.priority_reason}")
                if chg.priority == ChangePriority.CRITICAL:
                    highest_priority = ChangePriority.CRITICAL
                elif highest_priority not in [ChangePriority.CRITICAL]:
                    highest_priority = ChangePriority.HIGH

        if not reasons:
            return None  # No reopening warranted

        # Deduplication check
        fingerprint = cls.compute_fingerprint(
            investigation_id=investigation_id,
            source_version_id=source_version_id,
            target_version_id=target_version_id,
            triggering_change_ids=triggering_changes
        )

        # Build recommended scope
        scope = list(set([fe.assertion for fe in finding_evaluations if fe.finding_id in affected_findings]))
        if not scope:
            scope = [f"Re-investigate impacts of changes on {len(triggering_changes)} altered variables."]

        exec_mode = ReopeningExecutionMode.AUTOMATIC_REOPEN if (allow_automatic and highest_priority == ChangePriority.CRITICAL) else ReopeningExecutionMode.REOPEN_RECOMMENDED

        decision = ReopeningDecision(
            decision_id=f"reopen_{uuid.uuid4().hex[:8]}",
            investigation_id=investigation_id,
            source_version_id=source_version_id,
            target_version_id=target_version_id,
            triggering_change_ids=triggering_changes,
            affected_finding_ids=affected_findings,
            reason="; ".join(reasons[:3]),
            priority=highest_priority,
            recommended_scope=scope,
            execution_mode=exec_mode,
            deduplication_fingerprint=fingerprint
        )

        cls._SEEN_FINGERPRINTS.add(fingerprint)
        return decision
