import uuid
import re
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Request, Response
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.core.config import settings
from app.core.database import get_db
from app.core.auth_deps import get_current_user
from app.core.errors import ValidationException, NotFoundException
from app.models.auth import User, Role, UserRole, RoleName
from app.schemas.auth import (
    UserLogin, 
    UserRegister, 
    RegistrationConfirmationResponse,
    TokenResponse, 
    UserResponse,
    PasswordResetRequest,
    PasswordResetConfirm,
    VerifyOTPRequest,
    VerifyOTPResponse,
    ChangePasswordRequest,
    EmailVerificationRequest,
    GenericMessageResponse,
    ForgotPasswordResponse
)
from app.services.auth_service import AuthService, hash_password, create_jwt_token
from app.services.email_service import EmailService
from app.services.audit_service import AuditService

router = APIRouter()

USERNAME_REGEX = re.compile(r"^[a-zA-Z0-9_-]{3,50}$")
EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

@router.post("/login", response_model=TokenResponse)
def login(payload: UserLogin, request: Request, db: Session = Depends(get_db)):
    """Authenticate user with username or email and issue signed JWT token."""
    # Ensure static roles and permissions exist
    AuthService.seed_default_roles_and_permissions(db)
    
    # Resolve identifier (email or username)
    identifier = payload.username_or_email or payload.email or payload.username
    if not identifier:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username or email is required."
        )

    user = AuthService.authenticate_user(db, identifier.strip(), payload.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password"
        )
        
    roles = AuthService.get_user_roles(db, user.id)
    permissions = list(AuthService.get_user_permissions(db, user.id))
    primary_role = AuthService.get_primary_role(roles)
    
    token = create_jwt_token({
        "sub": user.id,
        "email": user.email,
        "username": user.username,
        "name": user.full_name,
        "roles": roles,
        "primary_role": primary_role
    })
    
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        user_id=user.id,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        roles=roles,
        primary_role=primary_role,
        permissions=permissions
    )

@router.post("/register", response_model=RegistrationConfirmationResponse)
def register(payload: UserRegister, db: Session = Depends(get_db)):
    """Register a new user account with default USER (ANALYST) role."""
    if not settings.ALLOW_PUBLIC_REGISTRATION:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public registration is disabled in this environment. Accounts must be provisioned by a SUPER_ADMIN."
        )
        
    if payload.role == RoleName.SUPER_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="SUPER_ADMIN role cannot be self-assigned. It must be provisioned by an existing SUPER_ADMIN."
        )

    # 1. Validate Email
    clean_email = payload.email.strip().lower()
    if not EMAIL_REGEX.match(clean_email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid email format."
        )

    # 2. Validate Username
    raw_username = payload.username.strip() if payload.username else clean_email.split('@')[0]
    if not USERNAME_REGEX.match(raw_username):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username must be 3-50 characters containing only letters, numbers, hyphens, and underscores."
        )

    # 3. Validate Password Confirmation
    if payload.confirm_password and payload.password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password and confirmation password do not match."
        )

    if len(payload.password) < 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 6 characters in length."
        )

    AuthService.seed_default_roles_and_permissions(db)
    
    # 4. Duplicate checks
    existing_email = db.execute(select(User).where(User.email == clean_email)).scalar_one_or_none()
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already registered"
        )

    existing_username = db.execute(select(User).where(User.username == raw_username)).scalar_one_or_none()
    if existing_username:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username is already taken."
        )
        
    now = datetime.utcnow()
    user = User(
        id=str(uuid.uuid4()),
        email=clean_email,
        username=raw_username,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        is_active=True,
        is_verified=not settings.REQUIRE_EMAIL_VERIFICATION,
        created_at=now,
        updated_at=now
    )
    db.add(user)
    db.flush()
    
    # Assign standard role (defaults to ANALYST which maps to product USER)
    target_role = payload.role or RoleName.ANALYST
    role_obj = db.execute(select(Role).where(Role.name == target_role.value)).scalar_one_or_none()
    if role_obj:
        ur = UserRole(
            id=str(uuid.uuid4()),
            user_id=user.id,
            role_id=role_obj.id,
            created_at=now
        )
        db.add(ur)
        
    db.commit()
    db.refresh(user)
    
    roles = AuthService.get_user_roles(db, user.id)
    permissions = list(AuthService.get_user_permissions(db, user.id))
    primary_role = AuthService.get_primary_role(roles)
    
    # Dispatch welcome email (safe dev mode if unconfigured)
    email_result = EmailService.send_welcome_email(
        full_name=user.full_name,
        email=user.email,
        username=user.username or raw_username,
        account_type="User"
    )

    return RegistrationConfirmationResponse(
        id=user.id,
        user_id=user.id,
        full_name=user.full_name,
        username=user.username or raw_username,
        email=user.email,
        account_type="User",
        is_active=user.is_active,
        roles=roles,
        permissions=permissions,
        primary_role=primary_role,
        is_verified=user.is_verified,
        email_sent=email_result.get("sent", False),
        email_status=email_result.get("status", "EMAIL_DISABLED"),
        email_message=email_result.get("message", ""),
        next_step="Proceed to Sign In"
    )

@router.post("/forgot-password", response_model=GenericMessageResponse)
def forgot_password(payload: PasswordResetRequest, request: Request, db: Session = Depends(get_db)):
    """Request password reset. Returns enumeration-safe generic response."""
    client_ip = request.client.host if request.client else None
    result = AuthService.request_password_reset(db, payload.username_or_email, client_ip=client_ip)
    return GenericMessageResponse(
        message=result["message"],
        status=result.get("status", "success")
    )

@router.post("/verify-otp", response_model=VerifyOTPResponse)
def verify_otp(
    payload: VerifyOTPRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db)
):
    """Verify 6-digit numeric OTP and issue short-lived reset authorization token via HttpOnly cookie."""
    client_ip = request.client.host if request.client else None
    result = AuthService.verify_otp(
        db=db,
        email=payload.email,
        otp_code=payload.otp,
        client_ip=client_ip
    )

    is_production = settings.ENVIRONMENT.lower() not in {"development", "local", "test"}
    response.set_cookie(
        key="aura_reset_token",
        value=result["raw_reset_token"],
        max_age=15 * 60,
        expires=15 * 60,
        path="/api/v1/auth/reset-password",
        httponly=True,
        secure=is_production,
        samesite="lax"
    )

    return VerifyOTPResponse(
        message="Verification code confirmed successfully.",
        status="success",
        masked_email=result.get("masked_email")
    )

def get_clear_reset_cookie_header(is_production: Optional[bool] = None):
    if is_production is None:
        is_production = settings.ENVIRONMENT.lower() not in {"development", "local", "test"}
    from fastapi.responses import Response as RawResponse
    dummy = RawResponse()
    dummy.delete_cookie(
        key="aura_reset_token",
        path="/api/v1/auth/reset-password",
        httponly=True,
        secure=is_production,
        samesite="lax"
    )
    cookie_str = dummy.headers.get("set-cookie")
    return {"Set-Cookie": cookie_str} if cookie_str else {}

@router.post("/reset-password", response_model=GenericMessageResponse)
def reset_password(
    payload: PasswordResetConfirm,
    request: Request,
    response: Response,
    db: Session = Depends(get_db)
):
    """Reset password using HttpOnly reset authorization cookie.
    Legacy URL query and JSON body tokens are strictly disallowed without a valid cookie.
    """
    is_production = settings.ENVIRONMENT.lower() not in {"development", "local", "test"}
    cookie_token = request.cookies.get("aura_reset_token")

    if not cookie_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reset authorization token is missing or invalid."
        )

    try:
        AuthService.reset_password_with_cookie(
            db=db,
            raw_token=cookie_token,
            new_password=payload.new_password,
            confirm_password=payload.confirm_password
        )
        # Clear cookie on successful consumption
        response.delete_cookie(
            key="aura_reset_token",
            path="/api/v1/auth/reset-password",
            httponly=True,
            secure=is_production,
            samesite="lax"
        )
        return GenericMessageResponse(
            message="Your password has been reset successfully.",
            status="success"
        )
    except HTTPException as e:
        # If terminal failure (invalid/expired/consumed token), clear cookie in response headers
        if "Invalid, expired, or already-used" in str(e.detail) or "already been consumed" in str(e.detail):
            clear_headers = get_clear_reset_cookie_header(is_production=is_production)
            raise HTTPException(
                status_code=e.status_code,
                detail=e.detail,
                headers=clear_headers
            )
        raise e

@router.post("/change-password", response_model=GenericMessageResponse)
def change_password(
    payload: ChangePasswordRequest, 
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Change password for current authenticated user."""
    if payload.confirm_password and payload.new_password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password and confirmation password do not match."
        )

    try:
        AuthService.change_password(db, user, payload.current_password, payload.new_password)
        return GenericMessageResponse(
            message="Password updated successfully.",
            status="success"
        )
    except ValidationException as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

@router.post("/verify-email", response_model=GenericMessageResponse)
def verify_email(payload: EmailVerificationRequest, db: Session = Depends(get_db)):
    """Verify email address with verification token."""
    try:
        AuthService.verify_email(db, payload.token)
        return GenericMessageResponse(
            message="Email address verified successfully.",
            status="success"
        )
    except (ValidationException, NotFoundException) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

@router.post("/logout", response_model=GenericMessageResponse)
def logout(user: User = Depends(get_current_user)):
    """Acknowledge logout and record audit event."""
    return GenericMessageResponse(
        message="Logged out successfully.",
        status="success"
    )

@router.get("/me", response_model=UserResponse)
def get_current_user_profile(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get current authenticated user profile with roles, permissions, and primary_role."""
    roles = AuthService.get_user_roles(db, user.id)
    permissions = list(AuthService.get_user_permissions(db, user.id))
    primary_role = AuthService.get_primary_role(roles)
    
    return UserResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        is_verified=user.is_verified,
        roles=roles,
        primary_role=primary_role,
        permissions=permissions,
        created_at=user.created_at,
        updated_at=user.updated_at
    )
