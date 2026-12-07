import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.core.config import settings

client = TestClient(app)

def test_governance_audit_log_query():
    # Login as superadmin
    login_res = client.post("/api/v1/auth/login", json={
        "email": "admin@aura.local",
        "password": settings.DEFAULT_SUPERADMIN_PASSWORD
    })
    token = login_res.json()["access_token"]
    
    # Query audit logs
    logs_res = client.get("/api/v1/governance/audit-logs", headers={
        "Authorization": f"Bearer {token}"
    })
    assert logs_res.status_code == 200
    events = logs_res.json()
    assert isinstance(events, list)

def test_governance_role_assignment():
    admin_token = client.post("/api/v1/auth/login", json={
        "email": "admin@aura.local",
        "password": settings.DEFAULT_SUPERADMIN_PASSWORD
    }).json()["access_token"]
    
    # Create test user
    import uuid
    user_email = f"new_member_{uuid.uuid4().hex[:8]}@aura.local"
    reg_res = client.post("/api/v1/auth/register", json={
        "email": user_email,
        "password": "Password123!",
        "full_name": "New Team Member",
        "role": "VIEWER"
    })
    user_id = reg_res.json()["id"]
    
    # Promote to DECISION_MAKER
    role_res = client.post(
        f"/api/v1/governance/users/{user_id}/role",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"role_name": "DECISION_MAKER"}
    )
    assert role_res.status_code == 200
    assert role_res.json()["status"] == "SUCCESS"

def test_audit_event_immutability():
    # Login as admin
    admin_token = client.post("/api/v1/auth/login", json={
        "email": "admin@aura.local",
        "password": settings.DEFAULT_SUPERADMIN_PASSWORD
    }).json()["access_token"]
    
    # Ensure at least one audit event exists
    from app.core.database import SessionLocal
    from app.services.session_service import SessionService
    from app.services.audit_service import AuditService
    with SessionLocal() as db:
        sess = SessionService.create_session(db)
        AuditService.log_event(
            db=db,
            event_type="TEST_IMMUTABILITY_EVENT",
            session_id=sess.id,
            action_status="SUCCESS",
            details_json={"test": True}
        )
    
    # 1. Fetch existing audit logs
    logs_res = client.get("/api/v1/governance/audit-logs", headers={
        "Authorization": f"Bearer {admin_token}"
    })
    assert logs_res.status_code == 200
    logs = logs_res.json()
    assert len(logs) > 0
    test_event = logs[0]
    event_id = test_event["id"]
    original_action_status = test_event["action_status"]
    
    # 2. Attempt direct PUT/PATCH/DELETE mutation on audit log endpoint
    put_res = client.put(f"/api/v1/governance/audit-logs/{event_id}", headers={
        "Authorization": f"Bearer {admin_token}"
    }, json={"action_status": "TAMPERED"})
    assert put_res.status_code in (404, 405)
    
    patch_res = client.patch(f"/api/v1/governance/audit-logs/{event_id}", headers={
        "Authorization": f"Bearer {admin_token}"
    }, json={"action_status": "TAMPERED"})
    assert patch_res.status_code in (404, 405)
    
    delete_res = client.delete(f"/api/v1/governance/audit-logs/{event_id}", headers={
        "Authorization": f"Bearer {admin_token}"
    })
    assert delete_res.status_code in (404, 405)
    
    # 3. Verify original event remains completely unchanged
    verify_logs = client.get("/api/v1/governance/audit-logs", headers={
        "Authorization": f"Bearer {admin_token}"
    }).json()
    found = next((l for l in verify_logs if l["id"] == event_id), None)
    assert found is not None
    assert found["action_status"] == original_action_status


def test_operator_and_viewer_audit_view_rbac_permissions():
    """Verify audit:view permission enforcement and admin boundaries across OPERATOR, ANALYST, DECISION_MAKER, and VIEWER roles."""
    import uuid

    # 1. OPERATOR Role -> Access to audit-logs (read-only), blocked from user:manage and acl:manage
    op_email = f"operator_role_{uuid.uuid4().hex[:6]}@aura.local"
    client.post("/api/v1/auth/register", json={
        "email": op_email,
        "password": "Password123!",
        "full_name": "Incident Operator",
        "role": "OPERATOR"
    })
    token_op = client.post("/api/v1/auth/login", json={
        "username_or_email": op_email,
        "password": "Password123!"
    }).json()["access_token"]

    # Read-only audit log access MUST succeed (200 OK)
    res_op_audit = client.get("/api/v1/governance/audit-logs", headers={"Authorization": f"Bearer {token_op}"})
    assert res_op_audit.status_code == 200, f"Operator role must have audit:view: {res_op_audit.text}"
    assert isinstance(res_op_audit.json(), list)

    # Privileged administrative actions MUST be denied (403 Forbidden)
    res_op_users = client.get("/api/v1/governance/users", headers={"Authorization": f"Bearer {token_op}"})
    assert res_op_users.status_code == 403, "Operator role must be denied user management access"

    res_op_acl = client.post("/api/v1/governance/acl", headers={"Authorization": f"Bearer {token_op}"}, json={
        "user_id": "usr_dummy", "resource_type": "incident", "resource_id": "inc_1", "access_level": "READ"
    })
    assert res_op_acl.status_code == 403, "Operator role must be denied ACL management access"

    # 2. ANALYST Role -> Access to audit-logs, blocked from admin actions
    analyst_email = f"analyst_op_{uuid.uuid4().hex[:6]}@aura.local"
    client.post("/api/v1/auth/register", json={
        "email": analyst_email,
        "password": "Password123!",
        "full_name": "Analyst Operator",
        "role": "ANALYST"
    })
    token_analyst = client.post("/api/v1/auth/login", json={
        "username_or_email": analyst_email,
        "password": "Password123!"
    }).json()["access_token"]

    res_analyst = client.get("/api/v1/governance/audit-logs", headers={"Authorization": f"Bearer {token_analyst}"})
    assert res_analyst.status_code == 200, f"Analyst operator should have audit:view: {res_analyst.text}"

    # 3. DECISION_MAKER Role -> Access to audit-logs, blocked from admin actions
    dm_email = f"dm_op_{uuid.uuid4().hex[:6]}@aura.local"
    client.post("/api/v1/auth/register", json={
        "email": dm_email,
        "password": "Password123!",
        "full_name": "Decision Maker Operator",
        "role": "DECISION_MAKER"
    })
    token_dm = client.post("/api/v1/auth/login", json={
        "username_or_email": dm_email,
        "password": "Password123!"
    }).json()["access_token"]

    res_dm = client.get("/api/v1/governance/audit-logs", headers={"Authorization": f"Bearer {token_dm}"})
    assert res_dm.status_code == 200, f"Decision Maker should have audit:view: {res_dm.text}"

    # 4. VIEWER Role -> Restricted from audit-logs -> HTTP 403 Forbidden
    viewer_email = f"viewer_op_{uuid.uuid4().hex[:6]}@aura.local"
    client.post("/api/v1/auth/register", json={
        "email": viewer_email,
        "password": "Password123!",
        "full_name": "Viewer User",
        "role": "VIEWER"
    })
    token_viewer = client.post("/api/v1/auth/login", json={
        "username_or_email": viewer_email,
        "password": "Password123!"
    }).json()["access_token"]

    res_viewer = client.get("/api/v1/governance/audit-logs", headers={"Authorization": f"Bearer {token_viewer}"})
    assert res_viewer.status_code == 403, "Viewer role should be denied audit:view access"
    assert "Permission denied" in res_viewer.json()["detail"]

    # 5. Unauthenticated -> HTTP 401 Unauthorized
    res_unauth = client.get("/api/v1/governance/audit-logs")
    assert res_unauth.status_code == 401


def test_audit_logs_category_segregation_and_pagination():
    """Verify that audit logs segregate operational vs legacy cyber events and preserve pagination."""
    from app.core.database import SessionLocal
    from app.services.audit_service import AuditService, LEGACY_CYBER_EVENT_TYPES

    with SessionLocal() as db:
        # Seed both an operational event and a legacy cyber event
        AuditService.log_event(
            db=db,
            event_type="OPERATIONAL_SECURITY_CHECK",
            action_status="SUCCESS",
            details_json={"check": "rbac_audit"}
        )
        AuditService.log_event(
            db=db,
            event_type="ATTACKER_SCENARIO_STARTED",
            action_status="FAILED",
            details_json={"scenario": "test_attack"}
        )

    admin_token = client.post("/api/v1/auth/login", json={
        "email": "admin@aura.local",
        "password": settings.DEFAULT_SUPERADMIN_PASSWORD
    }).json()["access_token"]
    headers = {"Authorization": f"Bearer {admin_token}"}

    # 1. Default (operational) query: MUST NOT contain legacy cyber events
    res_op = client.get("/api/v1/governance/audit-logs?category=operational", headers=headers)
    assert res_op.status_code == 200
    op_logs = res_op.json()
    assert len(op_logs) > 0
    for log in op_logs:
        assert log["event_type"] not in LEGACY_CYBER_EVENT_TYPES, f"Legacy cyber event {log['event_type']} found in operational view"
    assert any(l["event_type"] == "OPERATIONAL_SECURITY_CHECK" for l in op_logs)

    # 2. Legacy Cyber query: MUST contain ONLY legacy cyber events
    res_cyber = client.get("/api/v1/governance/audit-logs?category=legacy_cyber", headers=headers)
    assert res_cyber.status_code == 200
    cyber_logs = res_cyber.json()
    assert len(cyber_logs) > 0
    for log in cyber_logs:
        assert log["event_type"] in LEGACY_CYBER_EVENT_TYPES, f"Non-cyber event {log['event_type']} found in cyber view"
    assert any(l["event_type"] == "ATTACKER_SCENARIO_STARTED" for l in cyber_logs)

    # 3. All Records query: contains both
    res_all = client.get("/api/v1/governance/audit-logs?category=all", headers=headers)
    assert res_all.status_code == 200
    all_logs = res_all.json()
    assert len(all_logs) >= len(op_logs)

    # 4. Pagination (limit and offset)
    res_page1 = client.get("/api/v1/governance/audit-logs?category=all&limit=2&offset=0", headers=headers)
    assert res_page1.status_code == 200
    assert len(res_page1.json()) <= 2

    # 5. Direct event_type filter override
    res_filtered = client.get("/api/v1/governance/audit-logs?event_type=OPERATIONAL_SECURITY_CHECK", headers=headers)
    assert res_filtered.status_code == 200
    filtered_logs = res_filtered.json()
    assert len(filtered_logs) > 0
    assert all(l["event_type"] == "OPERATIONAL_SECURITY_CHECK" for l in filtered_logs)


