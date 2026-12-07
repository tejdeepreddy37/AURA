"""
AURA Continuous Intelligence Service
Coordinates change detection, finding lifecycles, reopening decisions, and intelligence alerts.
Supports dual-layer persistence (thread-safe memory registry + SQLite database models).
Integrates with M11 Relational Intelligence and M5/M6 Analytical Investigation workflows.
"""
import uuid
import json
from typing import Dict, Any, List, Optional, Tuple, Set
from datetime import datetime, timezone
import pandas as pd
from sqlalchemy.orm import Session as DbSession

from app.schemas.continuous_intelligence import (
    ChangeType,
    ChangePriority,
    FindingLifecycleState,
    AlertCategory,
    AlertSeverity,
    AlertLifecycleState,
    MonitoringStatus,
    TargetType,
    DetectedChange,
    StructuralDiff,
    VolumeDiff,
    QualityDiff,
    DriftMetric,
    FindingEvaluation,
    ReopeningDecision,
    IntelligenceAlert,
    MonitoringTarget,
    VersionComparisonResult,
)
from app.models.continuous_intelligence import (
    MonitoringTargetModel,
    ContinuousIntelligenceEvaluationModel,
    IntelligenceAlertModel,
    InvestigationReopeningDecisionModel,
)
from app.services.dataset_service import DatasetService
from app.services.change_detection_engine import ChangeDetectionEngine
from app.services.finding_lifecycle_engine import FindingLifecycleEngine
from app.services.investigation_reopening_engine import InvestigationReopeningEngine
from app.services.alert_engine import AlertEngine


class ContinuousIntelligenceService:
    """Service orchestrating continuous dataset version monitoring and change intelligence."""

    _TARGETS: Dict[str, MonitoringTarget] = {}
    _EVALUATIONS: Dict[str, VersionComparisonResult] = {}
    _ALERTS: Dict[str, IntelligenceAlert] = {}
    _REOPENING_DECISIONS: Dict[str, ReopeningDecision] = {}

    # -------------------------------------------------------------
    # 1. Monitoring Target Management
    # -------------------------------------------------------------

    @classmethod
    def create_monitoring_target(
        cls,
        target_type: TargetType,
        target_id: str,
        name: str,
        baseline_version_id: str,
        config: Optional[Dict[str, Any]] = None,
        owner_id: Optional[str] = None,
        db: Optional[DbSession] = None,
    ) -> MonitoringTarget:
        """Creates and registers a new continuous intelligence monitoring target."""
        m_id = f"mon_{uuid.uuid4().hex[:12]}"
        now = datetime.now(timezone.utc)
        target = MonitoringTarget(
            monitoring_id=m_id,
            target_type=target_type,
            target_id=target_id,
            name=name,
            baseline_version_id=baseline_version_id,
            last_evaluated_version_id=None,
            status=MonitoringStatus.ENABLED,
            config=config or {},
            owner_id=owner_id,
            created_at=now,
            updated_at=now,
            last_evaluation_status="INITIALIZED",
            last_evaluation_summary=None
        )

        cls._TARGETS[m_id] = target

        if db:
            try:
                db_model = MonitoringTargetModel(
                    id=m_id,
                    target_type=target_type.value,
                    target_id=target_id,
                    name=name,
                    baseline_version_id=baseline_version_id,
                    last_evaluated_version_id=None,
                    status=MonitoringStatus.ENABLED.value,
                    config_json=config or {},
                    owner_id=owner_id,
                    last_evaluation_status="INITIALIZED",
                    last_evaluation_summary_json=None,
                    created_at=now,
                    updated_at=now
                )
                db.add(db_model)
                db.commit()
            except Exception:
                db.rollback()

        return target

    @classmethod
    def get_monitoring_target(cls, monitoring_id: str, db: Optional[DbSession] = None) -> Optional[MonitoringTarget]:
        """Retrieves a monitoring target by ID."""
        if monitoring_id in cls._TARGETS:
            return cls._TARGETS[monitoring_id]

        if db:
            m = db.query(MonitoringTargetModel).filter(MonitoringTargetModel.id == monitoring_id).first()
            if m:
                target = MonitoringTarget(
                    monitoring_id=m.id,
                    target_type=TargetType(m.target_type),
                    target_id=m.target_id,
                    name=m.name,
                    baseline_version_id=m.baseline_version_id,
                    last_evaluated_version_id=m.last_evaluated_version_id,
                    status=MonitoringStatus(m.status),
                    config=m.config_json or {},
                    owner_id=m.owner_id,
                    created_at=m.created_at,
                    updated_at=m.updated_at,
                    last_evaluation_status=m.last_evaluation_status,
                    last_evaluation_summary=m.last_evaluation_summary_json
                )
                cls._TARGETS[m.id] = target
                return target
        return None

    @classmethod
    def list_monitoring_targets(
        cls,
        owner_id: Optional[str] = None,
        target_type: Optional[TargetType] = None,
        db: Optional[DbSession] = None
    ) -> List[MonitoringTarget]:
        """Lists active and registered monitoring targets."""
        targets = list(cls._TARGETS.values())
        if owner_id:
            targets = [t for t in targets if t.owner_id == owner_id]
        if target_type:
            targets = [t for t in targets if t.target_type == target_type]
        return targets

    @classmethod
    def pause_monitoring(cls, monitoring_id: str, db: Optional[DbSession] = None) -> Optional[MonitoringTarget]:
        """Pauses a monitoring target."""
        t = cls.get_monitoring_target(monitoring_id, db)
        if not t:
            return None
        t.status = MonitoringStatus.PAUSED
        t.updated_at = datetime.now(timezone.utc)
        if db:
            try:
                db.query(MonitoringTargetModel).filter(MonitoringTargetModel.id == monitoring_id).update({
                    "status": MonitoringStatus.PAUSED.value,
                    "updated_at": t.updated_at
                })
                db.commit()
            except Exception:
                db.rollback()
        return t

    @classmethod
    def resume_monitoring(cls, monitoring_id: str, db: Optional[DbSession] = None) -> Optional[MonitoringTarget]:
        """Resumes a paused monitoring target."""
        t = cls.get_monitoring_target(monitoring_id, db)
        if not t:
            return None
        t.status = MonitoringStatus.ENABLED
        t.updated_at = datetime.now(timezone.utc)
        if db:
            try:
                db.query(MonitoringTargetModel).filter(MonitoringTargetModel.id == monitoring_id).update({
                    "status": MonitoringStatus.ENABLED.value,
                    "updated_at": t.updated_at
                })
                db.commit()
            except Exception:
                db.rollback()
        return t

    # -------------------------------------------------------------
    # 2. Version Comparison & Evaluation Engine
    # -------------------------------------------------------------

    @classmethod
    def compare_dataset_versions(
        cls,
        dataset_id: str,
        source_version_id: str,
        target_version_id: str,
        df_source: Optional[pd.DataFrame] = None,
        df_target: Optional[pd.DataFrame] = None,
        prior_findings: Optional[List[Dict[str, Any]]] = None,
        investigation_id: Optional[str] = None,
        db: Optional[DbSession] = None,
    ) -> VersionComparisonResult:
        """
        Executes a rigorous comparison between two dataset versions:
        1. Compares DataFrames for structural, volume, quality, and drift shifts.
        2. Evaluates finding lifecycle transitions on existing findings.
        3. Formulates investigation reopening decisions if warranted.
        4. Synthesizes intelligence alerts with deduplication.
        5. Persists evaluation bundle.
        """
        # Load DataFrames if not passed directly
        if df_source is None:
            df_source = DatasetService.get_dataframe(dataset_id=dataset_id, version_id=source_version_id, db=db)
        if df_target is None:
            df_target = DatasetService.get_dataframe(dataset_id=dataset_id, version_id=target_version_id, db=db)

        # Step 1: Execute change detection
        struct_diff, vol_diff, qual_diff, drift_metrics, detected_changes = ChangeDetectionEngine.compare_dataframes(
            df_source=df_source,
            df_target=df_target,
            dataset_id=dataset_id,
            source_version_id=source_version_id,
            target_version_id=target_version_id
        )

        # Step 2: Evaluate finding lifecycles
        findings_evals: List[FindingEvaluation] = []
        if prior_findings:
            findings_evals = FindingLifecycleEngine.evaluate_findings_for_dataset(
                prior_findings=prior_findings,
                df_target=df_target,
                target_version_id=target_version_id
            )

        # Step 3: Evaluate investigation reopening
        reopening_decisions: List[ReopeningDecision] = []
        if investigation_id:
            reopen_dec = InvestigationReopeningEngine.evaluate_reopening(
                investigation_id=investigation_id,
                source_version_id=source_version_id,
                target_version_id=target_version_id,
                detected_changes=detected_changes,
                finding_evaluations=findings_evals,
                allow_automatic=False
            )
            if reopen_dec:
                reopening_decisions.append(reopen_dec)
                cls._REOPENING_DECISIONS[reopen_dec.decision_id] = reopen_dec

        # Step 4: Synthesize alerts
        alerts = AlertEngine.generate_alerts(
            target_id=dataset_id,
            source_version_id=source_version_id,
            target_version_id=target_version_id,
            detected_changes=detected_changes,
            finding_evaluations=findings_evals,
            reopening_decisions=reopening_decisions
        )
        for alt in alerts:
            cls._ALERTS[alt.alert_id] = alt

        # Step 5: Build synthesis summary
        comp_id = f"cmp_{uuid.uuid4().hex[:12]}"
        now = datetime.now(timezone.utc)
        sig_drifts = [d.column_name for d in drift_metrics if d.is_significant or d.practical_significance]
        summary = (
            f"Evaluated transition from {source_version_id} to {target_version_id}. "
            f"Detected {len(detected_changes)} changes ({len(sig_drifts)} drift columns). "
            f"Quality delta: {qual_diff.quality_score_delta:+.3f}. "
            f"Generated {len(alerts)} alerts and {len(reopening_decisions)} reopening decisions."
        )

        result = VersionComparisonResult(
            comparison_id=comp_id,
            dataset_id=dataset_id,
            source_version_id=source_version_id,
            target_version_id=target_version_id,
            structural_diff=struct_diff,
            volume_diff=vol_diff,
            quality_diff=qual_diff,
            drift_metrics=drift_metrics,
            detected_changes=detected_changes,
            findings_evaluations=findings_evals,
            reopening_decisions=reopening_decisions,
            alerts=alerts,
            summary=summary,
            evaluated_at=now
        )

        cls._EVALUATIONS[comp_id] = result

        # Step 6: Persist in SQLite if DB session provided
        if db:
            try:
                db_eval = ContinuousIntelligenceEvaluationModel(
                    id=comp_id,
                    target_id=dataset_id,
                    source_version_id=source_version_id,
                    target_version_id=target_version_id,
                    summary=summary,
                    metrics_json={"drift_metrics": [d.model_dump() for d in drift_metrics]},
                    changes_json=[c.model_dump(mode="json") for c in detected_changes],
                    findings_json=[f.model_dump(mode="json") for f in findings_evals],
                    reopening_decisions_json=[r.model_dump(mode="json") for r in reopening_decisions],
                    alerts_json=[a.model_dump(mode="json") for a in alerts],
                    evaluated_at=now
                )
                db.add(db_eval)

                # Persist alerts
                for alt in alerts:
                    db_alt = IntelligenceAlertModel(
                        id=alt.alert_id,
                        category=alt.category.value,
                        target_id=alt.target_id,
                        source_version_id=alt.source_version_id,
                        target_version_id=alt.target_version_id,
                        severity=alt.severity.value,
                        priority=alt.priority.value,
                        title=alt.title,
                        evidence_explanation=alt.evidence_explanation,
                        actual_measurements_json=alt.actual_measurements,
                        relevant_change_ids_json=alt.relevant_change_ids,
                        deduplication_fingerprint=alt.deduplication_fingerprint,
                        lifecycle_state=alt.lifecycle_state.value,
                        created_at=alt.created_at
                    )
                    db.add(db_alt)

                # Persist reopening decisions
                for rd in reopening_decisions:
                    db_rd = InvestigationReopeningDecisionModel(
                        id=rd.decision_id,
                        investigation_id=rd.investigation_id,
                        source_version_id=rd.source_version_id,
                        target_version_id=rd.target_version_id,
                        reason=rd.reason,
                        priority=rd.priority.value,
                        recommended_scope_json=rd.recommended_scope,
                        execution_mode=rd.execution_mode.value,
                        deduplication_fingerprint=rd.deduplication_fingerprint,
                        executed_investigation_id=rd.executed_investigation_id,
                        created_at=rd.created_at
                    )
                    db.add(db_rd)

                db.commit()
            except Exception:
                db.rollback()

        return result

    # -------------------------------------------------------------
    # 3. Alert Management
    # -------------------------------------------------------------

    @classmethod
    def list_alerts(
        cls,
        target_id: Optional[str] = None,
        category: Optional[AlertCategory] = None,
        severity: Optional[AlertSeverity] = None,
        lifecycle_state: Optional[AlertLifecycleState] = None,
        db: Optional[DbSession] = None
    ) -> List[IntelligenceAlert]:
        """Lists and filters stored intelligence alerts."""
        alerts = list(cls._ALERTS.values())
        if target_id:
            alerts = [a for a in alerts if a.target_id == target_id]
        if category:
            alerts = [a for a in alerts if a.category == category]
        if severity:
            alerts = [a for a in alerts if a.severity == severity]
        if lifecycle_state:
            alerts = [a for a in alerts if a.lifecycle_state == lifecycle_state]
        return sorted(alerts, key=lambda a: a.created_at, reverse=True)

    @classmethod
    def acknowledge_alert(cls, alert_id: str, db: Optional[DbSession] = None) -> Optional[IntelligenceAlert]:
        """Marks an alert as acknowledged."""
        if alert_id in cls._ALERTS:
            alt = cls._ALERTS[alert_id]
            alt.lifecycle_state = AlertLifecycleState.ACKNOWLEDGED
            if db:
                try:
                    db.query(IntelligenceAlertModel).filter(IntelligenceAlertModel.id == alert_id).update({
                        "lifecycle_state": AlertLifecycleState.ACKNOWLEDGED.value
                    })
                    db.commit()
                except Exception:
                    db.rollback()
            return alt
        return None

    @classmethod
    def dismiss_alert(cls, alert_id: str, db: Optional[DbSession] = None) -> Optional[IntelligenceAlert]:
        """Dismisses an alert."""
        if alert_id in cls._ALERTS:
            alt = cls._ALERTS[alert_id]
            alt.lifecycle_state = AlertLifecycleState.DISMISSED
            if db:
                try:
                    db.query(IntelligenceAlertModel).filter(IntelligenceAlertModel.id == alert_id).update({
                        "lifecycle_state": AlertLifecycleState.DISMISSED.value
                    })
                    db.commit()
                except Exception:
                    db.rollback()
            return alt
        return None

    # -------------------------------------------------------------
    # 4. System Summary
    # -------------------------------------------------------------

    @classmethod
    def get_system_summary(cls, db: Optional[DbSession] = None) -> Dict[str, Any]:
        """Aggregates system-wide continuous intelligence posture."""
        active_alerts = [a for a in cls._ALERTS.values() if a.lifecycle_state == AlertLifecycleState.ACTIVE]
        reopenings = list(cls._REOPENING_DECISIONS.values())
        targets = list(cls._TARGETS.values())

        return {
            "monitored_targets_count": len(targets),
            "active_alerts_count": len(active_alerts),
            "critical_alerts_count": len([a for a in active_alerts if a.severity == AlertSeverity.CRITICAL]),
            "reopening_decisions_count": len(reopenings),
            "total_evaluations_count": len(cls._EVALUATIONS),
            "last_updated": datetime.now(timezone.utc).isoformat()
        }
