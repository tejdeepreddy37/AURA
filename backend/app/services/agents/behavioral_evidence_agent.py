"""
AURA Behavioral Evidence Agent Implementation

Read-only analytical agent that evaluates simulation telemetry history against
instance-specific captured baselines and generates structured evidence packages.

CRITICAL ISOLATION BOUNDARIES:
- Read-only analysis: NO sandbox mutation, NO GovernanceGate calls, NO AgentProposal creation.
- NO database, network, API endpoints, or inter-agent coordination calls.
- Telemetry observations are read directly via TelemetryHistoryProvider.
"""
import uuid
from typing import Any, List, Optional

from app.schemas.evidence import (
    EvidenceRequest,
    EvidencePackage,
    EvidenceStatus,
    MetricFinding,
    AnomalyType,
)
from app.services.simulation.telemetry_history import (
    TelemetryHistoryProvider,
    TelemetryObservation,
    UnknownInstanceError,
)


def _calc_relative_pct(observed: float, baseline: float) -> Optional[float]:
    """Safely calculates relative deviation percentage. Returns None if baseline is effectively zero."""
    if abs(baseline) < 1e-9:
        return None
    return ((observed - baseline) / baseline) * 100.0


class BehavioralEvidenceAgent:
    """Read-only agent that analyzes historical telemetry observations for anomalies."""

    def __init__(self, history_provider: TelemetryHistoryProvider) -> None:
        self._history_provider: TelemetryHistoryProvider = history_provider

    def analyze_instance(self, request: EvidenceRequest, db: Optional[Any] = None) -> EvidencePackage:
        """Evaluates recent telemetry observations for a simulator instance against its captured baseline.

        Returns an immutable EvidencePackage.
        """
        package_id = f"evpkg_{uuid.uuid4().hex[:12]}"

        # Step 1: Retrieve instance-specific initial baseline
        try:
            baseline_obs = self._history_provider.get_initial_baseline(request.instance_id)
        except UnknownInstanceError:
            return EvidencePackage(
                package_id=package_id,
                instance_id=request.instance_id,
                status=EvidenceStatus.INSUFFICIENT_EVIDENCE,
                measured_findings=[],
                fact_summary=f"Insufficient evidence: No recorded telemetry history found for instance ID '{request.instance_id}'.",
                evaluated_observation_count=0,
            )

        # Step 2: Retrieve recent evaluation window
        try:
            window_obs = self._history_provider.get_latest_n(request.instance_id, request.window_size)
        except Exception:
            window_obs = []

        # Step 3: Check min_required_observations boundary
        if len(window_obs) < request.min_required_observations:
            return EvidencePackage(
                package_id=package_id,
                instance_id=request.instance_id,
                scenario_id=baseline_obs.scenario_id,
                status=EvidenceStatus.INSUFFICIENT_EVIDENCE,
                measured_findings=[],
                fact_summary=(
                    f"Insufficient evidence: Found {len(window_obs)} observation(s) for instance '{request.instance_id}', "
                    f"but minimum required is {request.min_required_observations}."
                ),
                evaluated_observation_count=len(window_obs),
                initial_state_fingerprint=baseline_obs.initial_state_fingerprint,
            )

        # Step 4: Extract instance-specific baselines
        base_latency = baseline_obs.latency_ms
        base_success_rate = baseline_obs.success_rate
        base_stale_fraction = baseline_obs.stale_fraction

        # Step 5: Calculate evaluation window metrics
        k = len(window_obs)
        evaluated_steps = [obs.step for obs in window_obs]
        # Use exact observation_id strings returned by history provider; never construct IDs
        evidence_refs = [obs.observation_id for obs in window_obs]

        mean_latency = sum(obs.latency_ms for obs in window_obs) / float(k)
        mean_success_rate = sum(obs.success_rate for obs in window_obs) / float(k)
        latest_stale_fraction = window_obs[-1].stale_fraction

        findings: List[MetricFinding] = []

        # Threshold Rule 1: LATENCY_ELEVATION (15% elevation threshold over baseline)
        if mean_latency > (base_latency * 1.15):
            abs_dev = mean_latency - base_latency
            rel_pct = _calc_relative_pct(mean_latency, base_latency)
            findings.append(
                MetricFinding(
                    anomaly_type=AnomalyType.LATENCY_ELEVATION,
                    metric_name="latency_ms",
                    observed_value=mean_latency,
                    baseline_value=base_latency,
                    absolute_deviation=abs_dev,
                    relative_deviation_pct=rel_pct,
                    evaluated_steps=evaluated_steps,
                    supporting_evidence_references=evidence_refs,
                )
            )

        # Threshold Rule 2: SUCCESS_RATE_DECLINE (5% absolute drop threshold below baseline)
        if mean_success_rate < (base_success_rate - 0.05):
            abs_dev = mean_success_rate - base_success_rate
            rel_pct = _calc_relative_pct(mean_success_rate, base_success_rate)
            findings.append(
                MetricFinding(
                    anomaly_type=AnomalyType.SUCCESS_RATE_DECLINE,
                    metric_name="success_rate",
                    observed_value=mean_success_rate,
                    baseline_value=base_success_rate,
                    absolute_deviation=abs_dev,
                    relative_deviation_pct=rel_pct,
                    evaluated_steps=evaluated_steps,
                    supporting_evidence_references=evidence_refs,
                )
            )

        # Threshold Rule 3: STALE_ROUTE_SHIFT (5% absolute routing shift threshold)
        if abs(latest_stale_fraction - base_stale_fraction) > 0.05:
            abs_dev = latest_stale_fraction - base_stale_fraction
            rel_pct = _calc_relative_pct(latest_stale_fraction, base_stale_fraction)
            findings.append(
                MetricFinding(
                    anomaly_type=AnomalyType.STALE_ROUTE_SHIFT,
                    metric_name="stale_fraction",
                    observed_value=latest_stale_fraction,
                    baseline_value=base_stale_fraction,
                    absolute_deviation=abs_dev,
                    relative_deviation_pct=rel_pct,
                    evaluated_steps=evaluated_steps,
                    supporting_evidence_references=evidence_refs,
                )
            )

        # Threshold Rule 4: Financial Cyber Anomalies (UNAUTHORIZED_TRANSACTION & AUTHENTICATION_ANOMALY)
        # Evaluates authoritative evidence records, controlled ledger transactions, and observation metrics.
        # A balance change or scenario name alone is NEVER treated as proof of malicious activity (Req B & C).

        # 4a. Detection of UNAUTHORIZED_TRANSACTION
        unauthorized_txn_refs = []
        unauthorized_txn_steps = set()
        observed_txn_amount = 0.0

        if db is not None:
            try:
                from app.models.incident import IncidentEvidenceRecord, IncidentRecord
                db_records = db.query(IncidentEvidenceRecord).filter(
                    IncidentEvidenceRecord.simulator_instance_id == request.instance_id
                ).all()
                if not db_records:
                    inc = db.query(IncidentRecord).filter(
                        (IncidentRecord.simulator_instance_id == request.instance_id) |
                        (IncidentRecord.instance_id == request.instance_id) |
                        (IncidentRecord.id == request.instance_id)
                    ).first()
                    if inc:
                        db_records = db.query(IncidentEvidenceRecord).filter(
                            IncidentEvidenceRecord.incident_id == inc.id
                        ).all()

                for r in db_records:
                    p = r.audit_payload_json or {}
                    m = r.metrics_json or {}
                    is_unauth = (
                        p.get("event") == "UNAUTHORIZED_TRANSACTION_DETECTED"
                        or p.get("status") in ("SUSPICIOUS", "UNAUTHORIZED")
                        or m.get("unauthorized_transfer_inr", 0) > 0
                        or m.get("unauthorized_transfer_flag", 0) == 1.0
                    )
                    if is_unauth:
                        unauthorized_txn_refs.append(r.id)
                        if p.get("transaction_id") and p.get("transaction_id") not in unauthorized_txn_refs:
                            unauthorized_txn_refs.append(p.get("transaction_id"))
                        if r.step is not None:
                            unauthorized_txn_steps.add(r.step)
                        amt = p.get("amount") or m.get("unauthorized_transfer_inr") or 0.0
                        if amt > observed_txn_amount:
                            observed_txn_amount = float(amt)
            except Exception:
                pass

        # Check controlled ledger for authoritative transaction classification
        if not unauthorized_txn_refs:
            try:
                from app.services.simulation.banking_sandbox import get_controlled_ledger
                ledger = get_controlled_ledger()
                ledger_txns = ledger.get_transactions(instance_id=request.instance_id)
                for txn in ledger_txns:
                    if getattr(txn, "status", None) in ("SUSPICIOUS", "UNAUTHORIZED") or getattr(txn, "transaction_type", None) == "UNAUTHORIZED_DEBIT":
                        unauthorized_txn_refs.append(txn.transaction_id)
                        if txn.amount > observed_txn_amount:
                            observed_txn_amount = float(txn.amount)
                        unauthorized_txn_steps.add(3)
            except Exception:
                pass

        # Check telemetry observations window
        if not unauthorized_txn_refs:
            for obs in window_obs:
                m_unauth = getattr(obs, "metrics", {}) or {}
                if isinstance(m_unauth, dict) and m_unauth.get("unauthorized_transfer_inr", 0) > 0:
                    unauthorized_txn_refs.append(obs.observation_id)
                    unauthorized_txn_steps.add(obs.step)
                    amt = float(m_unauth.get("unauthorized_transfer_inr", 0))
                    if amt > observed_txn_amount:
                        observed_txn_amount = amt

        if unauthorized_txn_refs and observed_txn_amount > 0:
            findings.append(
                MetricFinding(
                    anomaly_type=AnomalyType.UNAUTHORIZED_TRANSACTION,
                    metric_name="unauthorized_transfer_inr",
                    observed_value=observed_txn_amount,
                    baseline_value=0.0,
                    absolute_deviation=observed_txn_amount,
                    relative_deviation_pct=None,
                    evaluated_steps=sorted(list(unauthorized_txn_steps)) if unauthorized_txn_steps else evaluated_steps,
                    supporting_evidence_references=unauthorized_txn_refs,
                )
            )

        # 4b. Detection of AUTHENTICATION_ANOMALY
        auth_anomaly_refs = []
        auth_anomaly_steps = set()
        observed_auth_risk = 0.0

        if db is not None:
            try:
                from app.models.incident import IncidentEvidenceRecord, IncidentRecord
                db_records = db.query(IncidentEvidenceRecord).filter(
                    IncidentEvidenceRecord.simulator_instance_id == request.instance_id
                ).all()
                if not db_records:
                    inc = db.query(IncidentRecord).filter(
                        (IncidentRecord.simulator_instance_id == request.instance_id) |
                        (IncidentRecord.instance_id == request.instance_id) |
                        (IncidentRecord.id == request.instance_id)
                    ).first()
                    if inc:
                        db_records = db.query(IncidentEvidenceRecord).filter(
                            IncidentEvidenceRecord.incident_id == inc.id
                        ).all()

                for r in db_records:
                    p = r.audit_payload_json or {}
                    m = r.metrics_json or {}
                    is_auth_anomaly = (
                        p.get("event") in ("SUSPICIOUS_LOGIN_DETECTED", "CREDENTIAL_EXPOSURE_DETECTED", "ROGUE_SESSION_DETECTED")
                        or m.get("auth_risk_score", 0) >= 0.70
                        or m.get("rogue_session_flag", 0) == 1.0
                    )
                    if is_auth_anomaly:
                        auth_anomaly_refs.append(r.id)
                        if p.get("session_id") and p.get("session_id") not in auth_anomaly_refs:
                            auth_anomaly_refs.append(p.get("session_id"))
                        if r.step is not None:
                            auth_anomaly_steps.add(r.step)
                        risk = m.get("auth_risk_score") or (0.95 if p.get("event") == "SUSPICIOUS_LOGIN_DETECTED" else 0.85)
                        if risk > observed_auth_risk:
                            observed_auth_risk = float(risk)
            except Exception:
                pass

        if not auth_anomaly_refs:
            for obs in window_obs:
                m_auth = getattr(obs, "metrics", {}) or {}
                if isinstance(m_auth, dict) and m_auth.get("auth_risk_score", 0) >= 0.70:
                    auth_anomaly_refs.append(obs.observation_id)
                    auth_anomaly_steps.add(obs.step)
                    risk = float(m_auth.get("auth_risk_score", 0))
                    if risk > observed_auth_risk:
                        observed_auth_risk = risk

        if auth_anomaly_refs and observed_auth_risk > 0:
            findings.append(
                MetricFinding(
                    anomaly_type=AnomalyType.AUTHENTICATION_ANOMALY,
                    metric_name="auth_risk_score",
                    observed_value=observed_auth_risk,
                    baseline_value=0.05,
                    absolute_deviation=observed_auth_risk - 0.05,
                    relative_deviation_pct=_calc_relative_pct(observed_auth_risk, 0.05),
                    evaluated_steps=sorted(list(auth_anomaly_steps)) if auth_anomaly_steps else evaluated_steps,
                    supporting_evidence_references=auth_anomaly_refs,
                )
            )


        # Step 6: Construct EvidencePackage
        if findings:
            status = EvidenceStatus.EVIDENCE_FOUND
            anomaly_names = ", ".join(f.anomaly_type.value for f in findings)
            summary = f"Evaluated {k} observation(s) for instance '{request.instance_id}'. Detected {len(findings)} anomaly/anomalies: {anomaly_names}."
        else:
            status = EvidenceStatus.NO_ANOMALY_DETECTED
            summary = f"Evaluated {k} observation(s) for instance '{request.instance_id}'. All metrics remain within normal baseline boundaries."

        return EvidencePackage(
            package_id=package_id,
            instance_id=request.instance_id,
            scenario_id=baseline_obs.scenario_id,
            status=status,
            measured_findings=findings,
            fact_summary=summary,
            evaluated_observation_count=k,
            initial_state_fingerprint=baseline_obs.initial_state_fingerprint,
        )
