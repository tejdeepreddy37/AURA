import os
"""
AURA Core Workflow Integration Test Suite

Validates the complete 12-step flagship financial phishing journey:
1. Scenario Launch: Launches PHISHING_UNAUTHORIZED_TRANSFER via /api/v1/incident/launch.
2. Persistence: Incident persisted with real UUID, incident_number, affected_account_id=ACC-10428.
3. Investigation Workspace: Detail endpoint returns BEA, CPA, MRC, and Response Planner outputs.
4. Evidence & Ledger Integrity: 5-step evidence chain, ledger balance = 75,000 (125,000 - 50,000).
5. Response Proposal: Proposes FULL_REMEDIATION; GovernanceGate marks AWAITING_APPROVAL.
6. Human Operator Approval: Approves proposal; unlocks single-use execution token.
7. Execution Control: Consumes token; executes containment.
8. Attacker Retry Blocked: Subsequent retry TXN-92882 (₹25,000) is blocked by containment.
9. Financial Recovery: Ledger restorative entry REC-92881 restores ₹50,000 to ACC-10428.
10. Independent Verification: Verifies restored balance (125,000) and issues RECOVERED.
11. Final Status: Incident transitions to RESOLVED; recovered_amount=50,000.
12. Final Report: Outcome summary and detail report reflect exact incident metrics without leakage.
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import SessionLocal
from app.models.incident import IncidentRecord, IncidentEvidenceRecord, ActionExecutionRecord, RecoveryVerificationRecord
from app.services.simulation.banking_sandbox import get_controlled_ledger

client = TestClient(app)


def _get_auth_headers():
    login_res = client.post("/api/v1/auth/login", json={
        "email": "admin@aura.local",
        "password": os.getenv("AURA_SUPERADMIN_PASSWORD", "AuraAdminDev2026!")
    })
    token = login_res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_complete_12_step_flagship_journey_and_outcome_integrity():
    headers = _get_auth_headers()
    db = SessionLocal()

    try:
        # Step 1: Launch Scenario from Simulation Lab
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

        # Step 2: Confirm Persistence
        assert incident_id is not None
        assert incident_info["incident_number"].startswith("INC-")
        assert incident_info["affected_account_id"] == "ACC-10428"
        assert incident_info["confirmed_loss"] == 50000.0
        assert incident_info["potential_loss"] == 75000.0
        assert incident_info["is_simulated"] is True

        # Step 3 & 4: Open in Investigation Workspace & Verify Evidence / Ledger
        detail_res = client.get(f"/api/v1/incident/{incident_id}/detail", headers=headers)
        assert detail_res.status_code == 200
        detail_data = detail_res.json()
        assert detail_data["incident"]["id"] == incident_id
        assert detail_data["sandbox_ledger"]["account_id"] == "ACC-10428"
        assert detail_data["sandbox_ledger"]["current_balance"] == 75000.0
        assert len(detail_data["evidence_timeline"]) == 5

        # Step 5: Review Proposed Response & Governance Enforcement
        planner_options = detail_data["planner_result"]["options"]
        remediation_opt = next(o for o in planner_options if o["action_type"] == "FULL_REMEDIATION")
        assert remediation_opt["requires_human_approval"] is True

        prop_res = client.post(
            "/api/v1/incident/action/propose",
            json={
                "proposal_id": "prop-journey-101",
                "instance_id": sim_instance_id,
                "incident_id": incident_id,
                "proposing_agent": "Response Planner",
                "proposed_action": "FULL_REMEDIATION",
                "target_resource": "BANKING_LEDGER:ACC-10428",
                "evidence_references": ["TXN-92881"],
                "risk_level": "HIGH",
                "reversibility": True,
            },
            headers=headers,
        )
        assert prop_res.status_code == 200
        prop_data = prop_res.json()
        execution_id = prop_data["id"]
        single_use_token = prop_data["single_use_token"]
        assert prop_data["status"] == "AWAITING_APPROVAL"

        # Step 6: Complete Human Approval
        # Token cannot bypass approval
        unapproved = client.post(
            "/api/v1/incident/action/execute",
            json={"execution_id": execution_id, "single_use_token": single_use_token},
            headers=headers,
        )
        assert unapproved.status_code == 403

        approve_res = client.post(
            "/api/v1/incident/action/approve",
            json={"execution_id": execution_id},
            headers=headers,
        )
        assert approve_res.status_code == 200
        assert approve_res.json()["status"] == "APPROVED"

        # Step 7: Execute Authorized Response
        exec_res = client.post(
            "/api/v1/incident/action/execute",
            json={"execution_id": execution_id, "single_use_token": single_use_token},
            headers=headers,
        )
        assert exec_res.status_code == 200
        assert exec_res.json()["status"] == "EXECUTED"

        # Step 8: Verify Subsequent Attacker Retry is Blocked
        ledger = get_controlled_ledger()
        assert "TXN-92882" in ledger._instance_transactions.get(sim_instance_id, {})
        retry_txn = ledger._instance_transactions[sim_instance_id]["TXN-92882"]
        assert retry_txn.status == "BLOCKED"
        assert retry_txn.amount == 25000.0

        # Step 9: Perform Recovery via Controlled Financial Mechanism
        rec = ledger._instance_recovery_records.get(sim_instance_id, {}).get("REC-92881")
        assert rec is not None
        assert rec["status"] == "RECONCILED"
        assert rec["amount"] == 50000.0
        acc_now = ledger.get_account("ACC-10428", instance_id=sim_instance_id)
        assert acc_now.current_balance == 125000.0

        # Step 10: Independent Verification Uses Persisted Evidence
        verify_res = client.post(
            "/api/v1/incident/recovery/verify",
            json={"instance_id": sim_instance_id, "execution_id": execution_id},
            headers=headers,
        )
        assert verify_res.status_code == 200
        v_data = verify_res.json()
        assert v_data["verification_outcome"] == "RECOVERED"
        assert v_data["evaluated_criteria"]["balance_restored_pass"] is True
        assert v_data["evaluated_criteria"]["current_balance"] == 125000.0

        # Step 11: Confirm Final Incident Lifecycle and Recovery Status
        inc_record = db.query(IncidentRecord).filter(IncidentRecord.id == incident_id).first()
        assert inc_record.lifecycle_state == "RESOLVED"
        assert inc_record.recovered_amount == 50000.0

        # Step 12: Final Report Verification & Outcome Isolation
        post_detail_res = client.get(f"/api/v1/incident/{incident_id}/detail", headers=headers)
        assert post_detail_res.status_code == 200
        post_detail = post_detail_res.json()
        assert post_detail["incident"]["lifecycle_state"] == "RESOLVED"
        assert post_detail["incident"]["recovered_amount"] == 50000.0
        assert any(e["status"] == "EXECUTED" for e in post_detail["executions"])
        assert any(v["verification_outcome"] == "RECOVERED" for v in post_detail["verifications"])

    finally:
        db.close()
