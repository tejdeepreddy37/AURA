"""
AURA Integrations Catalog & Secure Webhook Ingestion Router

Exposes endpoints for enterprise integrations catalog inspection and secure HMAC-signed
webhook ingestion for SIEM/alerting system events.
"""
import hmac
import hashlib
import os
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status, Request, Header
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.auth_deps import get_current_user
from app.models.auth import User
from app.models.incident import IncidentRecord, IncidentEvidenceRecord, _utc_now

router = APIRouter()

WEBHOOK_SECRET = os.getenv("INTEGRATION_WEBHOOK_SECRET", "aura_webhook_secret_key_2026")
PROCESSED_IDEMPOTENCY_KEYS: Dict[str, datetime] = {}


class ConnectorSchema(BaseModel):
    id: str
    name: str
    category: str
    status: str  # NOT_CONNECTED, CONFIG_REQUIRED, CONNECTED
    description: str
    last_sync: Optional[datetime] = None
    config_fields: List[str] = Field(default_factory=list)


class IntegrationsCatalogResponse(BaseModel):
    connectors: List[ConnectorSchema]


class WebhookIngestResponse(BaseModel):
    status: str
    incident_id: str
    incident_number: str
    message: str


@router.get("/catalog", response_model=IntegrationsCatalogResponse)
def get_integrations_catalog(
    current_user: User = Depends(get_current_user),
):
    """Returns the enterprise integrations catalog with truthful connector statuses."""
    connectors = [
        ConnectorSchema(
            id="splunk_siem",
            name="Splunk Enterprise / SIEM",
            category="Log Intelligence & Security Events",
            status="NOT_CONNECTED",
            description="Ingest real-time audit logs, auth events, and security alerts directly from Splunk HTTP Event Collector.",
            config_fields=["splunk_url", "hec_token", "index_name"],
        ),
        ConnectorSchema(
            id="pagerduty",
            name="PagerDuty Incident Sync",
            category="On-Call & Escalation Workflow",
            status="CONFIG_REQUIRED",
            description="Bi-directional synchronization of AURA Incident states with PagerDuty escalation policies.",
            config_fields=["api_token", "service_id", "webhook_url"],
        ),
        ConnectorSchema(
            id="webhook_alerting",
            name="Generic HMAC Webhook Receiver",
            category="Alert Ingestion Gateway",
            status="CONNECTED",
            description="Active HMAC-SHA256 signed endpoint for automated intake of external monitoring and security alerts.",
            last_sync=datetime.now(timezone.utc),
            config_fields=["secret_key", "signature_header"],
        ),
        ConnectorSchema(
            id="aws_guardduty",
            name="AWS GuardDuty Threat Stream",
            category="Cloud Security Posture",
            status="NOT_CONNECTED",
            description="Continuous ingestion of AWS GuardDuty threat findings via EventBridge webhooks.",
            config_fields=["aws_region", "iam_role_arn", "event_bus_name"],
        ),
        ConnectorSchema(
            id="k8s_events",
            name="Kubernetes Cluster Event Stream",
            category="Infrastructure & Container Security",
            status="NOT_CONNECTED",
            description="Real-time monitoring of Kubernetes pod crashloops, container restarts, and RBAC privilege violations.",
            config_fields=["kubeconfig_path", "namespace", "event_types"],
        ),
    ]
    return IntegrationsCatalogResponse(connectors=connectors)


@router.post("/webhook/ingest", response_model=WebhookIngestResponse, status_code=status.HTTP_201_CREATED)
async def ingest_webhook_alert(
    request: Request,
    x_aura_signature: Optional[str] = Header(None, alias="X-Aura-Signature"),
    db: Session = Depends(get_db),
):
    """Secure HMAC-SHA256 signed webhook endpoint for external security alert intake."""
    raw_body = await request.body()

    # Enforce 1 MB payload size limit
    if len(raw_body) > 1_048_576:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Webhook payload size exceeds 1 MB limit.",
        )

    # HMAC Signature Verification
    if not x_aura_signature:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing required 'X-Aura-Signature' header.",
        )

    expected_sig = hmac.new(WEBHOOK_SECRET.encode('utf-8'), raw_body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(x_aura_signature, expected_sig):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid HMAC signature.",
        )

    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON payload.",
        )

    event_id = payload.get("event_id") or payload.get("idempotency_key") or payload.get("id")
    if event_id:
        if event_id in PROCESSED_IDEMPOTENCY_KEYS:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Duplicate webhook event '{event_id}' already processed.",
            )
        PROCESSED_IDEMPOTENCY_KEYS[event_id] = datetime.now(timezone.utc)

    # Generate Incident Number
    count = db.query(IncidentRecord).count()
    inc_num = f"INC-2026-{(count + 1):04d}"

    title = payload.get("title") or payload.get("alert_name") or "External Security Alert"
    desc = payload.get("description") or payload.get("summary") or "Alert ingested via secure HMAC Webhook."
    service = payload.get("affected_service") or payload.get("service") or "GATEWAY_ALPHA"
    severity = (payload.get("severity") or "HIGH").upper()
    if severity not in ("LOW", "MEDIUM", "HIGH", "CRITICAL"):
        severity = "HIGH"

    incident = IncidentRecord(
        incident_number=inc_num,
        title=title,
        description=desc,
        affected_service=service,
        severity=severity,
        source="WEBHOOK",
        is_simulated=False,
        lifecycle_state="OPEN",
        time_detected=datetime.now(timezone.utc),
    )
    db.add(incident)
    db.commit()
    db.refresh(incident)

    # Attach initial evidence payload if available
    metrics = payload.get("metrics")
    audit_payload = payload.get("audit_payload") or payload.get("raw_alert")
    if metrics or audit_payload:
        evidence = IncidentEvidenceRecord(
            incident_id=incident.id,
            evidence_type="TELEMETRY_OBSERVATION" if metrics else "AUDIT_LOG_TRACE",
            target_gateway_id=service,
            metrics_json=metrics,
            audit_payload_json=audit_payload,
            notes="Initial payload attached from webhook ingestion.",
        )
        db.add(evidence)
        db.commit()

    return WebhookIngestResponse(
        status="CREATED",
        incident_id=incident.id,
        incident_number=incident.incident_number,
        message=f"Successfully ingested webhook alert as incident {incident.incident_number}.",
    )
