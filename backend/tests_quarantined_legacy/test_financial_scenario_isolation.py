import os
"""
AURA Financial Scenario Isolation & Instance Scoping Tests

Validates:
1. Financial scenario launching via /api/v1/incident/launch creates fresh instances with scenario_id = FAKE_OTP_ACCOUNT_COMPROMISE.
2. Financial instance telemetry remains baseline-clean without gateway latency spikes or stale route shifts.
3. Multi-agent pipeline (BEA, CPA, MRC) evaluates the newly created instance in isolation.
4. Technical scenario launching via /api/v1/agents/simulator/run continues working independently.
5. Technical and financial instances do not cross-contaminate telemetry or evidence.
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import SessionLocal
from app.schemas.evidence import EvidenceRequest
from app.schemas.provenance import ProvenanceRequest
from app.schemas.mission import MissionRequest, MissionStatus
from app.services.agents.behavioral_evidence_agent import BehavioralEvidenceAgent
from app.services.agents.change_provenance_agent import ChangeProvenanceAgent
from app.services.agents.mission_recovery_coordinator import MissionRecoveryCoordinator
from app.services.simulation.telemetry_history import get_telemetry_history_provider
from app.services.audit_history_reader import DatabaseAuditHistoryReader
from app.services.governance_gate import GovernanceGate

client = TestClient(app)


def _get_auth_headers():
    login_res = client.post("/api/v1/auth/login", json={
        "email": "admin@aura.local",
        "password": os.getenv("AURA_SUPERADMIN_PASSWORD", "AuraAdminDev2026!")
    })
    token = login_res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_financial_scenario_launch_and_instance_isolation():
    headers = _get_auth_headers()
    db = SessionLocal()

    try:
        # 1. Launch a technical scenario first (TRAFFIC_HIJACK_STALE)
        tech_resp = client.post(
            "/api/v1/agents/simulator/run",
            json={"scenario_id": "TRAFFIC_HIJACK_STALE", "total_steps": 5},
            headers=headers,
        )
        assert tech_resp.status_code == 200, f"Technical scenario launch failed: {tech_resp.text}"
        tech_data = tech_resp.json()
        tech_instance_id = tech_data["instance_id"]
        assert tech_instance_id.startswith("sim_")

        # Verify technical instance has stale_fraction anomaly recorded
        provider = get_telemetry_history_provider()
        tech_history = provider.get_full_history(tech_instance_id)
        assert len(tech_history) == 5
        assert tech_history[-1].stale_fraction > 0.0

        # 2. Launch a financial scenario (FAKE_OTP_ACCOUNT_COMPROMISE) via /incident/launch
        fin_resp = client.post(
            "/api/v1/incident/launch",
            json={"scenario_id": "FAKE_OTP_ACCOUNT_COMPROMISE", "total_steps": 5},
            headers=headers,
        )
        assert fin_resp.status_code == 200, f"Financial scenario launch failed: {fin_resp.text}"
        fin_data = fin_resp.json()
        fin_incident = fin_data["incident"]
        fin_instance_id = fin_incident["simulator_instance_id"]

        # Verify instance IDs are distinct
        assert fin_instance_id != tech_instance_id
        assert fin_incident["scenario_id"] == "FAKE_OTP_ACCOUNT_COMPROMISE"

        # 3. Verify financial instance telemetry does NOT inherit stale_fraction shift anomaly
        fin_history = provider.get_full_history(fin_instance_id)
        assert len(fin_history) == 5
        assert fin_history[-1].stale_fraction == fin_history[0].stale_fraction  # Unperturbed baseline
        assert fin_history[-1].latency_ms == fin_history[0].latency_ms  # Baseline unperturbed latency

        # 4. Evaluate BEA on the financial instance in isolation
        bea = BehavioralEvidenceAgent(provider)
        bea_pkg = bea.analyze_instance(EvidenceRequest(instance_id=fin_instance_id))
        assert bea_pkg.instance_id == fin_instance_id
        # Should NOT find LATENCY_ELEVATION or STALE_ROUTE_SHIFT for the financial instance
        anomaly_types = [f.anomaly_type.value for f in bea_pkg.measured_findings]
        assert "LATENCY_ELEVATION" not in anomaly_types
        assert "STALE_ROUTE_SHIFT" not in anomaly_types

        # 5. Evaluate CPA on the financial instance
        audit_reader = DatabaseAuditHistoryReader(db)
        cpa = ChangeProvenanceAgent(provider, audit_reader=audit_reader)
        cpa_pkg = cpa.analyze_instance(ProvenanceRequest(instance_id=fin_instance_id))
        assert cpa_pkg.instance_id == fin_instance_id

        # 6. Evaluate MRC on the financial instance
        mrc = MissionRecoveryCoordinator(bea, cpa, governance_gate=GovernanceGate)
        mrc_res = mrc.coordinate_mission(
            MissionRequest(mission_id=f"m_{fin_instance_id}", instance_id=fin_instance_id),
            db=db,
            user_id="test_user",
        )
        assert mrc_res.instance_id == fin_instance_id
        # MRC should not generate infrastructure proposal for clean baseline telemetry
        assert mrc_res.status in (MissionStatus.NO_ANOMALY, MissionStatus.EVIDENCE_COLLECTED)
        assert mrc_res.proposal is None

    finally:
        db.close()


def test_technical_scenario_remains_functional():
    headers = _get_auth_headers()
    resp = client.post(
        "/api/v1/agents/simulator/run",
        json={"scenario_id": "LATENCY_SPIKE_ALPHA", "total_steps": 5, "max_latency_spike_ms": 1500.0},
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["scenario_id"] == "LATENCY_SPIKE_ALPHA"
    assert data["instance_id"].startswith("sim_")
