import os
"""
AURA Financial Cyber Incident Pipeline — Complete End-to-End Tests

Demonstrates the entire lifecycle:
1. Scenario Launch: PHISHING_UNAUTHORIZED_TRANSFER creates instance with persisted 5-step evidence and audit traces.
2. BEA Evaluation: Identifies UNAUTHORIZED_TRANSACTION (₹50,000) and AUTHENTICATION_ANOMALY (risk score 0.95).
3. CPA Correlation: Correlates account, session, transaction, and audit events; detects UNAUTHORIZED_CHANGES_DETECTED.
4. MRC Coordination: Synthesizes evidence-grounded hypotheses with financial impact assessment.
5. Response Planner: Generates governed containment & recovery option (FULL_REMEDIATION).
6. Governance Gate: Enforces that FULL_REMEDIATION requires explicit human approval.
7. Execution Control: Single-use token enforcement, pre/post telemetry capture, blocking execution without approval.
8. Post-Containment Attacker Retry: Attacker retry of ₹25,000 (TXN-92882) is blocked by containment state.
9. Controlled Ledger Recovery: ₹50,000 restored to account ACC-10428 (REC-92881).
10. Independent Recovery Verification: Evaluates restored ledger balance and issues RECOVERED, moving incident to RESOLVED.
11. Technical Scenarios: Unperturbed and continue using their standard telemetry path without regression.
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import SessionLocal
from app.models.incident import IncidentRecord, IncidentEvidenceRecord, ActionExecutionRecord, RecoveryVerificationRecord
from app.services.simulation.banking_sandbox import get_controlled_ledger
from app.services.simulation.telemetry_history import get_telemetry_history_provider

client = TestClient(app)


def _get_auth_headers():
    login_res = client.post("/api/v1/auth/login", json={
        "email": "admin@aura.local",
        "password": os.getenv("AURA_SUPERADMIN_PASSWORD", "AuraAdminDev2026!")
    })
    token = login_res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_flagship_financial_cyber_incident_end_to_end():
    headers = _get_auth_headers()
    db = SessionLocal()

    try:
        # =========================================================================
        # 1. SCENARIO LAUNCH: PHISHING_UNAUTHORIZED_TRANSFER
        # =========================================================================
        launch_res = client.post(
            "/api/v1/incident/launch",
            json={"scenario_id": "PHISHING_UNAUTHORIZED_TRANSFER", "total_steps": 5},
            headers=headers,
        )
        assert launch_res.status_code == 200, f"Launch failed: {launch_res.text}"
        launch_data = launch_res.json()
        incident_info = launch_data["incident"]
        sim_instance_id = incident_info["simulator_instance_id"]
        incident_id = incident_info["id"]

        assert incident_info["scenario_id"] == "PHISHING_UNAUTHORIZED_TRANSFER"
        assert incident_info["affected_account_id"] == "ACC-10428"
        assert incident_info["confirmed_loss"] == 50000.0
        assert incident_info["potential_loss"] == 75000.0
        assert incident_info["recovered_amount"] == 0.0
        assert incident_info["is_simulated"] is True

        # Check ledger balance in instance scope
        ledger = get_controlled_ledger()
        acc = ledger.get_account("ACC-10428", instance_id=sim_instance_id)
        assert acc is not None
        assert acc.current_balance == 75000.0  # 125,000 - 50,000

        # Check that 5-step evidence chain exists in DB
        evidence_records = db.query(IncidentEvidenceRecord).filter(
            IncidentEvidenceRecord.incident_id == incident_id
        ).order_by(IncidentEvidenceRecord.step.asc()).all()
        assert len(evidence_records) == 5
        assert evidence_records[0].step == 0  # Baseline
        assert evidence_records[1].step == 1  # Credential exposure
        assert evidence_records[2].step == 2  # Rogue session
        assert evidence_records[3].step == 3  # Unauthorized debit (50k)
        assert evidence_records[4].step == 4  # Ledger impact

        # =========================================================================
        # 2. INCIDENT DETAIL & MULTI-AGENT EVALUATION
        # =========================================================================
        detail_res = client.get(f"/api/v1/incident/{incident_id}/detail", headers=headers)
        assert detail_res.status_code == 200
        detail_data = detail_res.json()

        # Check BEA findings
        bea_pkg = detail_data["bea_package"]
        assert bea_pkg is not None
        assert bea_pkg["status"] == "EVIDENCE_FOUND"
        anomaly_names = [f["anomaly_type"] for f in bea_pkg["measured_findings"]]
        assert "UNAUTHORIZED_TRANSACTION" in anomaly_names
        assert "AUTHENTICATION_ANOMALY" in anomaly_names

        txn_finding = next(f for f in bea_pkg["measured_findings"] if f["anomaly_type"] == "UNAUTHORIZED_TRANSACTION")
        assert txn_finding["observed_value"] == 50000.0
        assert txn_finding["baseline_value"] == 0.0

        auth_finding = next(f for f in bea_pkg["measured_findings"] if f["anomaly_type"] == "AUTHENTICATION_ANOMALY")
        assert auth_finding["observed_value"] == 0.95
        assert auth_finding["baseline_value"] == 0.05

        # Check CPA correlation
        cpa_pkg = detail_data["cpa_package"]
        assert cpa_pkg is not None
        assert cpa_pkg["status"] == "UNAUTHORIZED_CHANGES_DETECTED"
        assert len(cpa_pkg["findings"]) >= 2
        classifications = [f["provenance"]["classification"] for f in cpa_pkg["findings"]]
        assert "UNAUTHORIZED_CHANGE" in classifications

        # Check MRC result
        mrc_res = detail_data["mrc_result"]
        assert mrc_res is not None
        assert mrc_res["status"] == "EVIDENCE_COLLECTED"
        assert len(mrc_res["hypotheses"]) >= 2
        hyp_statements = " ".join(h["statement"] for h in mrc_res["hypotheses"])
        assert "ACC-10428" in hyp_statements
        assert "50,000" in hyp_statements or "50000" in hyp_statements

        # Check Response Planner options
        planner_res = detail_data["planner_result"]
        assert planner_res is not None
        assert planner_res["status"] == "OPTIONS_GENERATED"
        assert len(planner_res["options"]) >= 1

        remediation_opt = next(o for o in planner_res["options"] if o["action_type"] == "FULL_REMEDIATION")
        assert remediation_opt["executable"] is False
        assert remediation_opt["requires_human_approval"] is True
        assert remediation_opt["governance_reason_code"] == "REQUIRES_APPROVAL"
        assert "Containment" in remediation_opt["title"] or "Remediation" in remediation_opt["title"]

        # =========================================================================
        # 3. ACTION PROPOSAL & GOVERNANCE GATE
        # =========================================================================
        prop_res = client.post(
            "/api/v1/incident/action/propose",
            json={
                "proposal_id": "prop-fin-001",
                "instance_id": sim_instance_id,
                "incident_id": incident_id,
                "proposing_agent": "Response Planner",
                "proposed_action": "FULL_REMEDIATION",
                "target_resource": "BANKING_LEDGER:ACC-10428",
                "evidence_references": ["TXN-92881", "evi_step2_session"],
                "risk_level": "HIGH",
                "reversibility": True,
            },
            headers=headers,
        )
        assert prop_res.status_code == 200
        prop_data = prop_res.json()
        execution_id = prop_data["id"]
        single_use_token = prop_data["single_use_token"]

        assert prop_data["action_type"] == "FULL_REMEDIATION"
        assert prop_data["status"] == "AWAITING_APPROVAL"
        assert prop_data["token_used"] is False

        # =========================================================================
        # 4. UNAPPROVED EXECUTION ATTEMPT BLOCKED
        # =========================================================================
        unapproved_exec_res = client.post(
            "/api/v1/incident/action/execute",
            json={"execution_id": execution_id, "single_use_token": single_use_token},
            headers=headers,
        )
        assert unapproved_exec_res.status_code == 403
        assert "requires approval before execution" in unapproved_exec_res.text.lower()

        # =========================================================================
        # 5. HUMAN OPERATOR APPROVAL
        # =========================================================================
        approve_res = client.post(
            "/api/v1/incident/action/approve",
            json={"execution_id": execution_id},
            headers=headers,
        )
        assert approve_res.status_code == 200
        approve_data = approve_res.json()
        assert approve_data["status"] == "APPROVED"

        # =========================================================================
        # 6. ACTION EXECUTION: CONTAINMENT, RETRY BLOCKING, & LEDGER RECOVERY
        # =========================================================================
        exec_res = client.post(
            "/api/v1/incident/action/execute",
            json={"execution_id": execution_id, "single_use_token": single_use_token},
            headers=headers,
        )
        assert exec_res.status_code == 200
        exec_data = exec_res.json()
        assert exec_data["status"] == "EXECUTED"
        assert exec_data["token_used"] is True

        # Verify attacker retry (TXN-92882) of ₹25,000 was BLOCKED in ledger
        assert "TXN-92882" in ledger._instance_transactions.get(sim_instance_id, {})
        retry_txn = ledger._instance_transactions[sim_instance_id]["TXN-92882"]
        assert retry_txn.status == "BLOCKED"
        assert retry_txn.amount == 25000.0

        # Verify controlled recovery (REC-92881) of ₹50,000 in ledger
        rec = ledger._instance_recovery_records.get(sim_instance_id, {}).get("REC-92881")
        assert rec is not None
        assert rec["status"] == "RECONCILED"
        assert rec["amount"] == 50000.0
        assert rec["reconciled_balance"] == 125000.0

        # Verify account balance restored to baseline
        acc_post = ledger.get_account("ACC-10428", instance_id=sim_instance_id)
        assert acc_post.current_balance == 125000.0

        # Verify token replay fails
        replay_res = client.post(
            "/api/v1/incident/action/execute",
            json={"execution_id": execution_id, "single_use_token": single_use_token},
            headers=headers,
        )
        assert replay_res.status_code == 409  # Conflict: token already used

        # Verify evidence timeline has recorded Step 5 (blocked retry) and Step 6 (recovery)
        updated_evidence = db.query(IncidentEvidenceRecord).filter(
            IncidentEvidenceRecord.incident_id == incident_id
        ).order_by(IncidentEvidenceRecord.step.asc()).all()
        steps = [e.step for e in updated_evidence]
        assert 5 in steps
        assert 6 in steps

        # =========================================================================
        # 7. INDEPENDENT RECOVERY VERIFICATION
        # =========================================================================
        verify_res = client.post(
            "/api/v1/incident/recovery/verify",
            json={"instance_id": sim_instance_id, "execution_id": execution_id},
            headers=headers,
        )
        assert verify_res.status_code == 200
        verify_data = verify_res.json()
        assert verify_data["verification_outcome"] == "RECOVERED"
        assert verify_data["evaluated_criteria"]["balance_restored_pass"] is True
        assert verify_data["evaluated_criteria"]["current_balance"] == 125000.0

        # Check incident is now RESOLVED
        inc_post = db.query(IncidentRecord).filter(IncidentRecord.id == incident_id).first()
        assert inc_post.lifecycle_state == "RESOLVED"
        assert inc_post.recovered_amount == 50000.0

    finally:
        db.close()


def test_technical_scenario_pipeline_unaffected():
    """Confirms technical simulation scenarios remain unaffected and functional."""
    headers = _get_auth_headers()
    run_res = client.post(
        "/api/v1/agents/simulator/run",
        json={"scenario_id": "LATENCY_SPIKE_ALPHA", "total_steps": 5},
        headers=headers,
    )
    assert run_res.status_code == 200
    tech_inst_id = run_res.json()["instance_id"]

    # BEA on technical instance finds LATENCY_ELEVATION
    provider = get_telemetry_history_provider()
    from app.services.agents.behavioral_evidence_agent import BehavioralEvidenceAgent
    from app.schemas.evidence import EvidenceRequest
    bea = BehavioralEvidenceAgent(provider)
    pkg = bea.analyze_instance(EvidenceRequest(instance_id=tech_inst_id))
    assert pkg.status.value == "EVIDENCE_FOUND"
    anomalies = [f.anomaly_type.value for f in pkg.measured_findings]
    assert "LATENCY_ELEVATION" in anomalies
    assert "UNAUTHORIZED_TRANSACTION" not in anomalies


def test_missing_verification_evidence_never_produces_recovered():
    """Confirms that missing ledger or telemetry evidence strictly blocks RECOVERED outcome."""
    headers = _get_auth_headers()
    
    # Verify non-existent instance returns INCONCLUSIVE or non-RECOVERED
    res = client.post(
        "/api/v1/incident/recovery/verify",
        json={"instance_id": "non_existent_instance_9999"},
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()
    assert data["verification_outcome"] != "RECOVERED"
    assert data["verification_outcome"] in ("VERIFICATION_INCONCLUSIVE", "NOT_RECOVERED")
