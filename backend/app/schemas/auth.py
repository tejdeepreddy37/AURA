from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field
from app.models.auth import RoleName, ResourceAccessLevel

class UserLogin(BaseModel):
    email: Optional[str] = None
    username: Optional[str] = None
    username_or_email: Optional[str] = None
    password: str
    remember_me: Optional[bool] = False

class UserRegister(BaseModel):
    email: str
    password: str = Field(..., min_length=6)
    confirm_password: Optional[str] = None
    full_name: str
    username: Optional[str] = None
    role: Optional[RoleName] = RoleName.ANALYST

class RegistrationConfirmationResponse(BaseModel):
    id: str
    user_id: str
    full_name: str
    username: str
    email: str
    account_type: str = "User"
    is_active: bool = True
    roles: List[str]
    permissions: List[str] = []
    primary_role: str = "USER"
    is_verified: bool
    email_sent: bool
    email_status: str = "EMAIL_DISABLED"
    email_message: str
    next_step: str = "Proceed to Sign In"

class PasswordResetRequest(BaseModel):
    username_or_email: str

class PasswordResetConfirm(BaseModel):
    new_password: str = Field(..., min_length=6)
    confirm_password: Optional[str] = None

class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=6)
    confirm_password: Optional[str] = None

class EmailVerificationRequest(BaseModel):
    token: str

class GenericMessageResponse(BaseModel):
    message: str
    status: str = "success"

class ForgotPasswordResponse(BaseModel):
    message: str
    status: str = "success"
    dev_mode: Optional[bool] = None
    delivery_channel: Optional[str] = None
    dev_challenge: Optional[str] = None

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    username: Optional[str] = None
    email: str
    full_name: str
    roles: List[str]
    primary_role: str = "USER"
    permissions: List[str]

class RoleResponse(BaseModel):
    id: str
    name: str
    description: str

class PermissionResponse(BaseModel):
    id: str
    code: str
    module: str
    description: str

class UserResponse(BaseModel):
    id: str
    username: Optional[str] = None
    email: str
    full_name: str
    is_active: bool
    is_verified: bool = True
    roles: List[str]
    primary_role: str = "USER"
    permissions: List[str]
    created_at: datetime
    updated_at: datetime

class UserRoleAssignRequest(BaseModel):
    role_name: RoleName

class UserStatusUpdateRequest(BaseModel):
    is_active: bool

class UserCreateRequest(BaseModel):
    email: str
    password: str = Field(..., min_length=6)
    full_name: str
    username: Optional[str] = None
    role: Optional[RoleName] = RoleName.ANALYST

class ResourcePermissionCreate(BaseModel):
    user_id: str
    resource_type: str
    resource_id: str
    access_level: ResourceAccessLevel

class ResourcePermissionResponse(BaseModel):
    id: str
    user_id: str
    resource_type: str
    resource_id: str
    access_level: str
    granted_by: Optional[str]
    created_at: datetime

# ---------------------------------------------------------------------------
# OTP & Password Recovery Schemas
# ---------------------------------------------------------------------------
class VerifyOTPRequest(BaseModel):
    email: str
    otp: str = Field(..., min_length=6, max_length=6, description="6-digit verification code")

class VerifyOTPResponse(BaseModel):
    message: str
    status: str = "success"
    masked_email: Optional[str] = None

class ResendOTPRequest(BaseModel):
    email: str

class ResendOTPResponse(BaseModel):
    message: str
    status: str = "success"
    cooldown_seconds: int = 45

class PasswordResetWithCookieRequest(BaseModel):
    new_password: str = Field(..., min_length=8)
    confirm_password: Optional[str] = None
