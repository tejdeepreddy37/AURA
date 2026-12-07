"""
AURA Intelligence Alert Engine
Generates evidence-grounded alerts exclusively from verified changes, finding transitions,
and reopening decisions. Enforces strict zero-alert policy when versions are identical or changes
fall below noise thresholds. Includes deterministic deduplication fingerprints.
"""
import uuid
import hashlib
from typing import Dict, Any, List, Optional, Set
from datetime import datetime, timezone

from app.schemas.continuous_intelligence import (
    ChangeType,
    ChangePriority,
    FindingLifecycleState,
    AlertCategory,
    AlertSeverity,
    AlertLifecycleState,
    DetectedChange,
    FindingEvaluation,
    ReopeningDecision,
    IntelligenceAlert,
)


class AlertEngine:
    """Generates evidence-backed intelligence alerts with deduplication and lifecycle management."""

    @classmethod
    def compute_alert_fingerprint(
        cls,
        category: AlertCategory,
        target_id: str,
        target_version_id: str,
        entity: str
    ) -> str:
        """Computes a deterministic fingerprint for deduplicating repeated alerts."""
        raw = f"{category.value}:{target_id}:{target_version_id}:{entity}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

    @classmethod
    def generate_alerts(
        cls,
        target_id: str,
        source_version_id: str,
        target_version_id: str,
        detected_changes: List[DetectedChange],
        finding_evaluations: List[FindingEvaluation],
        reopening_decisions: List[ReopeningDecision],
    ) -> List[IntelligenceAlert]:
        """
        Produces prioritized, evidence-backed intelligence alerts.
        Returns empty list if no meaningful changes or events occurred.
        """
        alerts: List[IntelligenceAlert] = []
        seen_fingerprints: Set[str] = set()

        # 1. Alerts from Reopening Decisions (Highest Priority)
        for rd in reopening_decisions:
            fp = cls.compute_alert_fingerprint(
                category=AlertCategory.INVESTIGATION_REOPEN_RECOMMENDED,
                target_id=target_id,
                target_version_id=target_version_id,
                entity=rd.investigation_id
            )
            if fp not in seen_fingerprints:
                seen_fingerprints.add(fp)
                alerts.append(IntelligenceAlert(
                    alert_id=f"alt_reopen_{uuid.uuid4().hex[:8]}",
                    category=AlertCategory.INVESTIGATION_REOPEN_RECOMMENDED,
                    target_id=target_id,
                    source_version_id=source_version_id,
                    target_version_id=target_version_id,
                    severity=AlertSeverity.HIGH if rd.priority in [ChangePriority.CRITICAL, ChangePriority.HIGH] else AlertSeverity.MEDIUM,
                    priority=rd.priority,
                    title=f"Reopening Recommended for Investigation {rd.investigation_id}",
                    evidence_explanation=f"Reopening triggered due to: {rd.reason}",
                    actual_measurements={"scope": rd.recommended_scope},
                    relevant_change_ids=rd.triggering_change_ids,
                    relevant_finding_ids=rd.affected_finding_ids,
                    limitations=[],
                    recommended_action=f"Review scope {rd.recommended_scope} and initiate adaptive reinvestigation.",
                    deduplication_fingerprint=fp,
                    lifecycle_state=AlertLifecycleState.ACTIVE
                ))

        # 2. Alerts from Finding Lifecycle Transitions
        for fe in finding_evaluations:
            if fe.new_state == FindingLifecycleState.REVERSED:
                fp = cls.compute_alert_fingerprint(AlertCategory.FINDING_REVERSED, target_id, target_version_id, fe.finding_id)
                if fp not in seen_fingerprints:
                    seen_fingerprints.add(fp)
                    alerts.append(IntelligenceAlert(
                        alert_id=f"alt_rev_{uuid.uuid4().hex[:8]}",
                        category=AlertCategory.FINDING_REVERSED,
                        target_id=target_id,
                        source_version_id=source_version_id,
                        target_version_id=target_version_id,
                        severity=AlertSeverity.CRITICAL,
                        priority=ChangePriority.CRITICAL,
                        title=f"Analytical Finding Reversed: {fe.assertion[:60]}",
                        evidence_explanation=fe.reasoning,
                        actual_measurements={
                            "original_value": fe.original_metric_value,
                            "new_value": fe.new_metric_value,
                            "delta": fe.effect_size_delta
                        },
                        relevant_change_ids=[],
                        relevant_finding_ids=[fe.finding_id],
                        limitations=fe.limitations,
                        recommended_action="Execute immediate reinvestigation to verify whether inversion represents true structural shift or sampling bias.",
                        deduplication_fingerprint=fp,
                        lifecycle_state=AlertLifecycleState.ACTIVE
                    ))
            elif fe.new_state == FindingLifecycleState.RESOLVED:
                fp = cls.compute_alert_fingerprint(AlertCategory.FINDING_RESOLVED, target_id, target_version_id, fe.finding_id)
                if fp not in seen_fingerprints:
                    seen_fingerprints.add(fp)
                    alerts.append(IntelligenceAlert(
                        alert_id=f"alt_res_{uuid.uuid4().hex[:8]}",
                        category=AlertCategory.FINDING_RESOLVED,
                        target_id=target_id,
                        source_version_id=source_version_id,
                        target_version_id=target_version_id,
                        severity=AlertSeverity.LOW,
                        priority=ChangePriority.LOW,
                        title=f"Analytical Finding Resolved: {fe.assertion[:60]}",
                        evidence_explanation=fe.reasoning,
                        actual_measurements={"original_value": fe.original_metric_value, "new_value": fe.new_metric_value},
                        relevant_change_ids=[],
                        relevant_finding_ids=[fe.finding_id],
                        limitations=fe.limitations,
                        recommended_action="Archive finding or adjust baseline expectations.",
                        deduplication_fingerprint=fp,
                        lifecycle_state=AlertLifecycleState.ACTIVE
                    ))
            elif fe.new_state == FindingLifecycleState.STRENGTHENED:
                fp = cls.compute_alert_fingerprint(AlertCategory.FINDING_STRENGTHENED, target_id, target_version_id, fe.finding_id)
                if fp not in seen_fingerprints:
                    seen_fingerprints.add(fp)
                    alerts.append(IntelligenceAlert(
                        alert_id=f"alt_str_{uuid.uuid4().hex[:8]}",
                        category=AlertCategory.FINDING_STRENGTHENED,
                        target_id=target_id,
                        source_version_id=source_version_id,
                        target_version_id=target_version_id,
                        severity=AlertSeverity.MEDIUM,
                        priority=ChangePriority.MEDIUM,
                        title=f"Analytical Finding Strengthened: {fe.assertion[:60]}",
                        evidence_explanation=fe.reasoning,
                        actual_measurements={"original_value": fe.original_metric_value, "new_value": fe.new_metric_value},
                        relevant_change_ids=[],
                        relevant_finding_ids=[fe.finding_id],
                        limitations=fe.limitations,
                        recommended_action="Update confidence intervals in synthesis reports.",
                        deduplication_fingerprint=fp,
                        lifecycle_state=AlertLifecycleState.ACTIVE
                    ))

        # 3. Alerts from Detected Changes (Filtered by Significance/Priority)
        for chg in detected_changes:
            # Only generate alerts for CRITICAL or HIGH priority changes
            if chg.priority not in [ChangePriority.CRITICAL, ChangePriority.HIGH]:
                continue

            cat = AlertCategory.STRUCTURAL_CHANGE
            if chg.change_type in [ChangeType.NUMERIC_DISTRIBUTION_DRIFT, ChangeType.CATEGORICAL_DISTRIBUTION_DRIFT]:
                cat = AlertCategory.DISTRIBUTION_DRIFT
            elif chg.change_type in [ChangeType.MISSINGNESS_RATE_CHANGED, ChangeType.DUPLICATE_RATE_CHANGED, ChangeType.QUALITY_SCORE_CHANGED]:
                cat = AlertCategory.DATA_QUALITY_REGRESSION
            elif "RELATIONAL" in chg.change_type.value:
                cat = AlertCategory.RELATIONAL_CHANGE

            fp = cls.compute_alert_fingerprint(cat, target_id, target_version_id, chg.target_entity)
            if fp not in seen_fingerprints:
                seen_fingerprints.add(fp)
                sev = AlertSeverity.CRITICAL if chg.priority == ChangePriority.CRITICAL else AlertSeverity.HIGH
                alerts.append(IntelligenceAlert(
                    alert_id=f"alt_{uuid.uuid4().hex[:8]}",
                    category=cat,
                    target_id=target_id,
                    source_version_id=source_version_id,
                    target_version_id=target_version_id,
                    severity=sev,
                    priority=chg.priority,
                    title=f"{cat.value.replace('_', ' ').title()} on {chg.target_entity}",
                    evidence_explanation="; ".join(chg.supporting_evidence),
                    actual_measurements=chg.actual_measurements,
                    relevant_change_ids=[chg.change_id],
                    relevant_finding_ids=[],
                    limitations=chg.limitations,
                    recommended_action=chg.priority_reason,
                    deduplication_fingerprint=fp,
                    lifecycle_state=AlertLifecycleState.ACTIVE
                ))

        return alerts
