import os
import io
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import SessionLocal
from app.models.incident import IncidentRecord, IncidentEvidenceRecord
from app.models.audit import AuditEvent

client = TestClient(app)


def _get_auth_headers():
    login_res = client.post("/api/v1/auth/login", json={
        "email": "admin@aura.local",
        "password": os.getenv("AURA_SUPERADMIN_PASSWORD", "AuraAdminDev2026!")
    })
    token = login_res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_csv_upload_diagnostics_and_candidate_discovery():
    """Validates CSV upload, column type inference, data quality scoring,

    and explainable anomaly candidate discovery.
    """
    headers = _get_auth_headers()

    csv_data = (
        "transaction_id,timestamp,account_id,amount,beneficiary_id,risk_score\n"
        "TXN-101,2026-10-01T10:00:00Z,ACC-1001,500.0,BEN-900,0.1\n"
        "TXN-102,2026-10-01T10:05:00Z,ACC-1002,450.0,BEN-901,0.1\n"
        "TXN-103,2026-10-01T10:10:00Z,ACC-1003,550.0,BEN-902,0.15\n"
        "TXN-104,2026-10-01T10:15:00Z,ACC-1004,600.0,BEN-903,0.12\n"
        "TXN-105,2026-10-01T10:20:00Z,ACC-1005,520.0,BEN-904,0.1\n"
        "TXN-106,2026-10-01T10:25:00Z,ACC-1006,480.0,BEN-905,0.08\n"
        "TXN-107,2026-10-01T10:30:00Z,ACC-1007,510.0,BEN-906,0.11\n"
        "TXN-108,2026-10-01T10:35:00Z,ACC-1008,490.0,BEN-907,0.14\n"
        "TXN-109,2026-10-01T10:40:00Z,ACC-1009,530.0,BEN-908,0.09\n"
        "TXN-999,2026-10-01T10:45:00Z,ACC-ROGU,89000.0,BEN-SHAD,0.95\n"
    )

    files = {"file": ("financial_telemetry.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")}
    res = client.post("/api/v1/analytics/csv-upload", files=files, headers=headers)
    assert res.status_code == 200, f"Upload failed: {res.text}"

    data = res.json()
    assert data["filename"] == "financial_telemetry.csv"
    assert data["schema_info"]["detected_schema_type"] == "FINANCIAL_TRANSACTIONS"
    assert data["schema_info"]["primary_key_column"] == "transaction_id"
    assert data["schema_info"]["amount_column"] == "amount"

    # Data Quality
    dq = data["data_quality"]
    assert dq["total_rows"] == 10
    assert dq["total_columns"] == 6
    assert dq["quality_score_pct"] == 100.0
    assert dq["duplicate_records_count"] == 0

    # Analytics: observed facts vs calculated statistics vs AI interpretations
    analytics = data["analytics"]
    assert analytics["observed_facts"]["total_rows"] == 10
    assert analytics["calculated_statistics"]["mean_value"] is not None
    assert analytics["ai_interpretations"]["disclaimer"] is not None

    # Anomaly candidates: TXN-999 must be discovered as outlier
    candidates = data["candidates"]
    assert len(candidates) >= 1
    outlier = next((c for c in candidates if c["primary_identifier"] == "TXN-999"), None)
    assert outlier is not None, "TXN-999 must be flagged as an anomaly candidate"
    assert outlier["amount"] == 89000.0
    assert outlier["anomaly_score"] >= 0.8
    assert len(outlier["detection_reasons"]) > 0


def test_csv_upload_payload_size_limit():
    """Validates that uploads exceeding 10MB are rejected with 413 Payload Too Large."""
    headers = _get_auth_headers()
    large_payload = b"col1,col2\n" + b"a,b\n" * (1024 * 1024 * 11 // 4)
    files = {"file": ("huge_dataset.csv", io.BytesIO(large_payload), "text/csv")}
    res = client.post("/api/v1/analytics/csv-upload", files=files, headers=headers)
    assert res.status_code == 413


def test_csv_upload_empty_or_malformed():
    """Validates that empty or invalid files return 400 Bad Request."""
    headers = _get_auth_headers()
    files = {"file": ("empty.csv", io.BytesIO(b""), "text/csv")}
    res = client.post("/api/v1/analytics/csv-upload", files=files, headers=headers)
    assert res.status_code == 400


def test_create_investigation_from_candidate_and_provenance():
    """Validates promoting a candidate into a real incident with evidence correlation,

    audit trail logging, and strictly isolated non-simulated ledger state.
    """
    headers = _get_auth_headers()
    db = SessionLocal()

    candidate_payload = {
        "dataset_filename": "q4_audit_records.csv",
        "candidate_id": "CAND-AUDIT-9921",
        "row_index": 42,
        "primary_identifier": "LOG-SUSPECT-001",
        "affected_entity": "IDENTITY_GATEWAY_PROD",
        "amount": 0.0,
        "suggested_severity": "HIGH",
        "detection_reasons": ["High velocity authentication spike", "Z-score deviation > 3.0"],
        "supporting_records": {
            "log_id": "LOG-SUSPECT-001",
            "actor": "compromised_service_account",
            "ip": "198.51.100.24",
            "action": "PRIVILEGE_ELEVATION"
        },
        "anomaly_score": 0.92,
        "dataset_summary": {
            "filename": "q4_audit_records.csv",
            "schema_type": "SECURITY_AUDIT_LOG",
            "total_rows": 1200,
            "quality_score_pct": 98.5
        }
    }

    # 1. Create candidate investigation
    res = client.post(
        "/api/v1/analytics/create-investigation-from-candidate",
        json=candidate_payload,
        headers=headers
    )
    assert res.status_code == 200, f"Creation failed: {res.text}"
    detail = res.json()
    incident = detail["incident"]

    assert incident["id"] is not None
    assert incident["incident_number"].startswith("INC-")
    assert incident["source"] == "DATASET_ANALYSIS"
    assert incident["is_simulated"] is False
    assert incident["lifecycle_state"] == "INVESTIGATING"
    assert incident["affected_service"] == "IDENTITY_GATEWAY_PROD"

    # Ledger isolation: Non-simulated dataset incident must NOT attach controlled bank ledger data
    assert detail["sandbox_ledger"] is None

    # Evidence verification: Must have DATASET_ANOMALY_CANDIDATE evidence record
    evidence_items = detail["evidence_timeline"]
    cand_ev = next((e for e in evidence_items if e["evidence_type"] == "DATASET_ANOMALY_CANDIDATE"), None)
    assert cand_ev is not None
    assert cand_ev["audit_payload_json"]["candidate_id"] == "CAND-AUDIT-9921"
    assert cand_ev["audit_payload_json"]["anomaly_score"] == 0.92
    assert "compromised_service_account" in str(cand_ev["audit_payload_json"]["supporting_records"])

    # Audit log verification: DATASET_CANDIDATE_LINKED_TO_INCIDENT must be logged
    audit_event = db.query(AuditEvent).filter(
        AuditEvent.event_type == "DATASET_CANDIDATE_LINKED_TO_INCIDENT"
    ).order_by(AuditEvent.timestamp.desc()).first()
    assert audit_event is not None
    assert audit_event.details_json["candidate_id"] == "CAND-AUDIT-9921"
    assert audit_event.details_json["incident_id"] == incident["id"]

    # 2. Idempotency test: Re-submitting the exact same candidate returns existing incident without duplicates
    res_repeat = client.post(
        "/api/v1/analytics/create-investigation-from-candidate",
        json=candidate_payload,
        headers=headers
    )
    assert res_repeat.status_code == 200
    repeat_detail = res_repeat.json()
    assert repeat_detail["incident"]["id"] == incident["id"]
    assert repeat_detail["incident"]["incident_number"] == incident["incident_number"]

    # Check database: only 1 incident and 1 candidate evidence record created
    matching_ev = db.query(IncidentEvidenceRecord).filter(
        IncidentEvidenceRecord.incident_id == incident["id"],
        IncidentEvidenceRecord.evidence_type == "DATASET_ANOMALY_CANDIDATE"
    ).all()
    assert len(matching_ev) == 1, "Idempotency must prevent duplicate evidence records"

    # 3. Linking candidate to an existing incident
    candidate_payload_2 = dict(candidate_payload)
    candidate_payload_2["candidate_id"] = "CAND-AUDIT-9922"
    candidate_payload_2["row_index"] = 43
    candidate_payload_2["primary_identifier"] = "LOG-SUSPECT-002"
    candidate_payload_2["existing_incident_id"] = incident["id"]

    res_link = client.post(
        "/api/v1/analytics/create-investigation-from-candidate",
        json=candidate_payload_2,
        headers=headers
    )
    assert res_link.status_code == 200
    link_detail = res_link.json()
    assert link_detail["incident"]["id"] == incident["id"]

    # Now incident should have 2 candidate evidence items
    all_cand_ev = db.query(IncidentEvidenceRecord).filter(
        IncidentEvidenceRecord.incident_id == incident["id"],
        IncidentEvidenceRecord.evidence_type == "DATASET_ANOMALY_CANDIDATE"
    ).all()
    assert len(all_cand_ev) == 2


def test_unauthenticated_requests_rejected():
    """Validates that unauthorized requests return 401 Unauthorized."""
    res_upload = client.post("/api/v1/analytics/csv-upload")
    assert res_upload.status_code == 401

    res_create = client.post(
        "/api/v1/analytics/create-investigation-from-candidate",
        json={"dataset_filename": "test.csv", "candidate_id": "C-1", "row_index": 1, "primary_identifier": "T-1"}
    )
    assert res_create.status_code == 401
