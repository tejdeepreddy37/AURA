import os
from datetime import datetime, timezone
from typing import Optional, List, Callable
from fastapi import Depends, HTTPException, Security, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.config import settings
from app.models.auth import User, RoleName, ResourceAccessLevel
from app.services.auth_service import AuthService, decode_jwt_token

security = HTTPBearer(auto_error=False)

def get_current_user(
    db: Session = Depends(get_db),
    auth_header: Optional[HTTPAuthorizationCredentials] = Security(security)
) -> User:
    """Extract and validate JWT token from Authorization header.
    
    Strictly requires valid authentication credentials. Never falls back to a privileged identity.
    """
    if auth_header and auth_header.credentials:
        token = auth_header.credentials
        try:
            payload = decode_jwt_token(token)
            user_id = payload.get("sub")
            if not user_id:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid token claims: missing sub",
                    headers={"WWW-Authenticate": "Bearer"}
                )
            user = db.query(User).filter(User.id == user_id, User.is_active == True).first()
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="User not found or inactive",
                    headers={"WWW-Authenticate": "Bearer"}
                )
            # Invalidation check: reject tokens issued before user credentials update
            token_time = payload.get("token_ts", payload.get("iat"))
            if token_time is not None and user.updated_at is not None:
                user_updated_utc = user.updated_at if user.updated_at.tzinfo else user.updated_at.replace(tzinfo=timezone.utc)
                if token_time < user_updated_utc.timestamp():
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Token has been invalidated due to password change. Please log in again.",
                        headers={"WWW-Authenticate": "Bearer"}
                    )
            return user
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired authentication token",
                headers={"WWW-Authenticate": "Bearer"}
            )
            
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication credentials were not provided",
        headers={"WWW-Authenticate": "Bearer"}
    )

def get_optional_current_user(
    db: Session = Depends(get_db),
    auth_header: Optional[HTTPAuthorizationCredentials] = Security(security)
) -> Optional[User]:
    """Extract and validate JWT token from Authorization header if provided.
    
    If valid token is provided, returns the authenticated User.
    If no token is provided:
      - If ALLOW_ANONYMOUS_ACCESS is False: raises 401 UNAUTHORIZED.
      - If ALLOW_ANONYMOUS_ACCESS is True: returns None.
    """
    if auth_header and auth_header.credentials:
        token = auth_header.credentials
        try:
            payload = decode_jwt_token(token)
            user_id = payload.get("sub")
            if not user_id:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid token claims: missing sub",
                    headers={"WWW-Authenticate": "Bearer"}
                )
            user = db.query(User).filter(User.id == user_id, User.is_active == True).first()
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="User not found or inactive",
                    headers={"WWW-Authenticate": "Bearer"}
                )
            # Invalidation check: reject tokens issued before user credentials update
            token_time = payload.get("token_ts", payload.get("iat"))
            if token_time is not None and user.updated_at is not None:
                user_updated_utc = user.updated_at if user.updated_at.tzinfo else user.updated_at.replace(tzinfo=timezone.utc)
                if token_time < user_updated_utc.timestamp():
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Token has been invalidated due to password change. Please log in again.",
                        headers={"WWW-Authenticate": "Bearer"}
                    )
            return user
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired authentication token",
                headers={"WWW-Authenticate": "Bearer"}
            )
            
    if not settings.ALLOW_ANONYMOUS_ACCESS:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided",
            headers={"WWW-Authenticate": "Bearer"}
        )
        
    return None

def require_permission(permission_code: str) -> Callable:
    """Dependency factory checking if current user possesses the required permission code."""
    def dependency(
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
    ) -> User:
        if not AuthService.has_permission(db, user.id, permission_code):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied: Missing required permission '{permission_code}'"
            )
        return user
    return dependency

def require_role(role: RoleName) -> Callable:
    """Dependency factory checking if current user has the specific role."""
    def dependency(
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
    ) -> User:
        roles = AuthService.get_user_roles(db, user.id)
        if RoleName.SUPER_ADMIN.value in roles:
            return user
        if role.value not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied: Requires '{role.value}' role"
            )
        return user
    return dependency


def assert_resource_owner_or_superadmin(
    db: Session,
    resource_user_id: Optional[str],
    current_user: Optional[User],
    resource_label: str = "resource",
) -> None:
    """Enforces object-level ownership (IDOR protection) while preserving SUPER_ADMIN and test-mode shared access."""
    if current_user is None:
        if not settings.ALLOW_ANONYMOUS_ACCESS or resource_user_id is not None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied: Authentication required for this {resource_label}."
            )
        return

    if resource_user_id is None or resource_user_id == current_user.id:
        return

    roles = AuthService.get_user_roles(db, current_user.id)
    if RoleName.SUPER_ADMIN.value in roles:
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=f"Access denied: You do not own this {resource_label}."
    )
