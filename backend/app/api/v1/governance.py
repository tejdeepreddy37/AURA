from typing import List, Optional, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.core.database import get_db
from app.core.auth_deps import get_current_user, require_permission
from app.models.auth import User, Role, Permission, UserRole, ResourcePermission, RoleName
from app.schemas.auth import (
    UserResponse, RoleResponse, PermissionResponse, 
    UserRoleAssignRequest, UserStatusUpdateRequest, UserCreateRequest,
    ResourcePermissionCreate, ResourcePermissionResponse
)
from app.schemas.audit import AuditEventResponse
from app.services.auth_service import AuthService, hash_password
from app.services.audit_service import AuditService
from datetime import datetime
import uuid
import re

EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
USERNAME_REGEX = re.compile(r"^[a-zA-Z0-9_-]{3,50}$")

router = APIRouter()

@router.get("/users", response_model=List[UserResponse])
def list_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("user:manage"))
):
    """List all registered users (Requires user:manage)."""
    users = db.execute(select(User).order_by(User.created_at.asc())).scalars().all()
    res = []
    for u in users:
        roles = AuthService.get_user_roles(db, u.id)
        perms = list(AuthService.get_user_permissions(db, u.id))
        primary_role = AuthService.get_primary_role(roles)
        res.append(UserResponse(
            id=u.id,
            username=u.username,
            email=u.email,
            full_name=u.full_name,
            is_active=u.is_active,
            is_verified=u.is_verified,
            roles=roles,
            primary_role=primary_role,
            permissions=perms,
            created_at=u.created_at,
            updated_at=u.updated_at
        ))
    return res

@router.post("/users", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_team_member(
    payload: UserCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("user:manage"))
):
    """Provision a new real project team member (Requires user:manage)."""
    clean_email = payload.email.strip().lower()
    if not EMAIL_REGEX.match(clean_email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid email format."
        )

    raw_username = payload.username.strip() if payload.username else clean_email.split('@')[0]
    if not USERNAME_REGEX.match(raw_username):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username must be 3-50 characters containing only letters, numbers, hyphens, and underscores."
        )

    if len(payload.password) < 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 6 characters in length."
        )

    # Check duplicates
    if db.execute(select(User).where(User.email == clean_email)).scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already registered."
        )

    if db.execute(select(User).where(User.username == raw_username)).scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username is already taken."
        )

    now = datetime.utcnow()
    new_user = User(
        id=str(uuid.uuid4()),
        email=clean_email,
        username=raw_username,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        is_active=True,
        is_verified=True,
        created_at=now,
        updated_at=now
    )
    db.add(new_user)
    db.flush()

    # Assign role
    role_to_assign = payload.role.value if payload.role else RoleName.ANALYST.value
    role_obj = db.execute(select(Role).where(Role.name == role_to_assign)).scalar_one_or_none()
    if role_obj:
        ur = UserRole(
            id=str(uuid.uuid4()),
            user_id=new_user.id,
            role_id=role_obj.id,
            created_at=now
        )
        db.add(ur)

    db.commit()
    db.refresh(new_user)

    roles = AuthService.get_user_roles(db, new_user.id)
    perms = list(AuthService.get_user_permissions(db, new_user.id))
    primary_role = AuthService.get_primary_role(roles)

    return UserResponse(
        id=new_user.id,
        username=new_user.username,
        email=new_user.email,
        full_name=new_user.full_name,
        is_active=new_user.is_active,
        is_verified=new_user.is_verified,
        roles=roles,
        primary_role=primary_role,
        permissions=perms,
        created_at=new_user.created_at,
        updated_at=new_user.updated_at
    )

@router.post("/users/{user_id}/role")
def assign_user_role(
    user_id: str,
    payload: UserRoleAssignRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("user:manage"))
):
    """Assign or change role for a specific user."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        
    role = db.query(Role).filter(Role.name == payload.role_name.value).first()
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")
        
    if user.id == current_user.id and payload.role_name != RoleName.SUPER_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot revoke SUPER_ADMIN role from your own active account."
        )

    # Clear existing roles and assign new
    db.query(UserRole).filter(UserRole.user_id == user.id).delete()
    ur = UserRole(
        id=str(uuid.uuid4()),
        user_id=user.id,
        role_id=role.id,
        created_at=datetime.utcnow()
    )
    db.add(ur)
    user.updated_at = datetime.utcnow()
    db.commit()

    return {"status": "SUCCESS", "message": f"Assigned role '{payload.role_name.value}' to user '{user.email}'"}

@router.post("/users/{user_id}/status")
def update_user_status(
    user_id: str,
    payload: UserStatusUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("user:manage"))
):
    """Enable or disable a user account.
    
    Safety guard: A SUPER_ADMIN cannot deactivate their own account.
    """
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        
    if user.id == current_user.id and not payload.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot deactivate your own administrator account."
        )
        
    user.is_active = payload.is_active
    user.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(user)

    return {
        "status": "SUCCESS",
        "message": f"User '{user.email}' account status updated to {'active' if user.is_active else 'inactive'}.",
        "is_active": user.is_active
    }




@router.get("/roles", response_model=List[RoleResponse])
def list_roles(db: Session = Depends(get_db)):
    """List standard platform roles."""
    AuthService.seed_default_roles_and_permissions(db)
    roles = db.execute(select(Role)).scalars().all()
    return [RoleResponse(id=r.id, name=r.name, description=r.description) for r in roles]

@router.get("/permissions", response_model=List[PermissionResponse])
def list_permissions(db: Session = Depends(get_db)):
    """List all registered system permissions."""
    AuthService.seed_default_roles_and_permissions(db)
    perms = db.execute(select(Permission)).scalars().all()
    return [PermissionResponse(id=p.id, code=p.code, module=p.module, description=p.description) for p in perms]

SENSITIVE_KEYS = {
    "password", "otp", "token", "reset_token", "secret", "password_hash",
    "current_password", "new_password", "access_token", "refresh_token",
    "authorization", "api_key"
}


def _sanitize_details_json(val: Any) -> Any:
    if isinstance(val, dict):
        sanitized = {}
        for k, v in val.items():
            if isinstance(k, str) and any(sk in k.lower() for sk in SENSITIVE_KEYS):
                sanitized[k] = "[REDACTED]"
            else:
                sanitized[k] = _sanitize_details_json(v)
        return sanitized
    elif isinstance(val, list):
        return [_sanitize_details_json(item) for item in val]
    else:
        return val


@router.get("/audit-logs", response_model=List[AuditEventResponse])
def list_audit_logs(
    session_id: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
    event_type: Optional[str] = Query(None),
    category: Optional[str] = Query("operational", description="Category filter: 'operational' (default), 'legacy_cyber', or 'all'"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("audit:view"))
):
    """Retrieve immutable enterprise audit logs with sensitive key redaction and category segregation."""
    events = AuditService.get_events(
        db=db,
        session_id=session_id,
        user_id=user_id,
        event_type=event_type,
        category=category,
        limit=limit,
        offset=offset
    )
    return [
        AuditEventResponse(
            id=e.id,
            event_type=e.event_type,
            user_id=e.user_id,
            session_id=e.session_id,
            resource_type=e.resource_type,
            resource_id=e.resource_id,
            action_status=e.action_status,
            details_json=_sanitize_details_json(e.details_json or {}),
            ip_address=e.ip_address,
            user_agent=e.user_agent,
            timestamp=e.timestamp
        ) for e in events
    ]


@router.post("/acl", response_model=ResourcePermissionResponse)
def grant_resource_acl(
    payload: ResourcePermissionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("acl:manage"))
):
    """Grant or update resource-level ACL."""
    acl = AuthService.grant_resource_access(
        db=db,
        user_id=payload.user_id,
        resource_type=payload.resource_type,
        resource_id=payload.resource_id,
        access_level=payload.access_level,
        granted_by=current_user.id
    )
    return ResourcePermissionResponse(
        id=acl.id,
        user_id=acl.user_id,
        resource_type=acl.resource_type,
        resource_id=acl.resource_id,
        access_level=acl.access_level,
        granted_by=acl.granted_by,
        created_at=acl.created_at
    )
