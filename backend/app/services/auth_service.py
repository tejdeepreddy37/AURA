import os
import json
import base64
import hmac
import hashlib
import time
import uuid
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any, Set

logger = logging.getLogger(__name__)

from fastapi import HTTPException, status
from sqlalchemy.orm import Session
import re
import secrets
from app.core.config import settings, ALLOWED_DEV_ENVIRONMENTS
from app.core.errors import ValidationException, NotFoundException
from app.models.auth import (
    User, Role, Permission, RolePermission, UserRole, 
    ResourcePermission, RoleName, ResourceAccessLevel,
    PasswordResetToken, EmailVerificationToken,
    OTPRecord, AuthRateLimit
)
from app.models.session import Session as UserSession
from app.services.email_service import EmailService
from sqlalchemy import select, update, delete, func
from sqlalchemy.exc import IntegrityError

# ---------------------------------------------------------------------------
# Cryptographic Password Hashing (PBKDF2-HMAC-SHA256)
# ---------------------------------------------------------------------------
PBKDF2_ITERATIONS = 100_000

def hash_password(password: str) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a secure random 16-byte salt."""
    salt = os.urandom(16)
    key = hashlib.pbkdf2_hmac(
        'sha256',
        password.encode('utf-8'),
        salt,
        PBKDF2_ITERATIONS
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${key.hex()}"

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against a stored PBKDF2 hash string."""
    try:
        parts = hashed_password.split('$')
        if len(parts) != 4 or parts[0] != 'pbkdf2_sha256':
            return False
        iterations = int(parts[1])
        salt = bytes.fromhex(parts[2])
        expected_key = bytes.fromhex(parts[3])
        key = hashlib.pbkdf2_hmac(
            'sha256',
            plain_password.encode('utf-8'),
            salt,
            iterations
        )
        return hmac.compare_digest(key, expected_key)
    except Exception:
        return False

def validate_password_strength(password: str) -> None:
    """Validate password against enterprise password policy:
    - At least 8 characters
    - At least one letter
    - At least one number
    - At least one special character
    """
    if not password or len(password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 8 characters long."
        )
    if not re.search(r'[A-Za-z]', password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must contain at least one letter."
        )
    if not re.search(r'\d', password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must contain at least one number."
        )
    if not re.search(r'[^A-Za-z0-9]', password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must contain at least one special character."
        )

# ---------------------------------------------------------------------------
# JWT Implementation (Pure Python HMAC-SHA256)
# ---------------------------------------------------------------------------
def _base64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode('utf-8').rstrip('=')

def _base64url_decode(data: str) -> bytes:
    padding = '=' * (4 - (len(data) % 4)) if (len(data) % 4) != 0 else ''
    return base64.urlsafe_b64decode((data + padding).encode('utf-8'))

def create_jwt_token(payload: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Create a signed JWT token with standard HS256."""
    header = {"alg": settings.JWT_ALGORITHM, "typ": "JWT"}
    to_encode = payload.copy()
    
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        
    to_encode.update({
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "token_ts": now.timestamp()
    })
    
    header_json = json.dumps(header, separators=(',', ':'), sort_keys=True).encode('utf-8')
    payload_json = json.dumps(to_encode, separators=(',', ':'), sort_keys=True).encode('utf-8')
    
    header_b64 = _base64url_encode(header_json)
    payload_b64 = _base64url_encode(payload_json)
    
    signing_input = f"{header_b64}.{payload_b64}".encode('utf-8')
    signature = hmac.new(settings.JWT_SECRET_KEY.encode('utf-8'), signing_input, hashlib.sha256).digest()
    sig_b64 = _base64url_encode(signature)
    
    return f"{header_b64}.{payload_b64}.{sig_b64}"

def decode_jwt_token(token: str) -> Dict[str, Any]:
    """Decode and verify an HS256 JWT token. Raises ValueError on invalid/expired token."""
    parts = token.split('.')
    if len(parts) != 3:
        raise ValueError("Invalid JWT token format")
        
    header_b64, payload_b64, sig_b64 = parts
    signing_input = f"{header_b64}.{payload_b64}".encode('utf-8')
    expected_sig = hmac.new(settings.JWT_SECRET_KEY.encode('utf-8'), signing_input, hashlib.sha256).digest()
    actual_sig = _base64url_decode(sig_b64)
    
    if not hmac.compare_digest(expected_sig, actual_sig):
        raise ValueError("Invalid JWT signature")
        
    payload_raw = _base64url_decode(payload_b64)
    payload = json.loads(payload_raw.decode('utf-8'))
    
    exp = payload.get("exp")
    if exp is None or int(time.time()) > int(exp):
        raise ValueError("JWT token missing expiration or expired")
        
    return payload

# ---------------------------------------------------------------------------
# Default Permissions Matrix Definition
# ---------------------------------------------------------------------------
DEFAULT_PERMISSIONS = [
    # Administration & Governance
    {"code": "audit:view", "module": "governance", "description": "View system audit logs"},
    {"code": "user:manage", "module": "governance", "description": "Manage users, roles and permissions"},
    {"code": "acl:manage", "module": "governance", "description": "Manage resource-level ACLs"},
    {"code": "system:access", "module": "system", "description": "Standard platform workspace access"}
]

ROLE_PERMISSION_MAPPINGS: Dict[RoleName, List[str]] = {
    RoleName.SUPER_ADMIN: [
        "audit:view", "user:manage", "acl:manage", "system:access"
    ],
    RoleName.OPERATOR: [
        "audit:view", "system:access"
    ],
    RoleName.ANALYST: [
        "audit:view", "system:access"
    ],
    RoleName.DECISION_MAKER: [
        "audit:view", "system:access"
    ],
    RoleName.VIEWER: [
        "system:access"
    ]
}

# ---------------------------------------------------------------------------
# Auth & RBAC Service
# ---------------------------------------------------------------------------
class AuthService:
    
    @staticmethod
    def seed_default_roles_and_permissions(db: Session) -> None:
        """Seed default permissions and 5 standard roles if not already populated."""
        # 1. Seed Permissions
        perm_map: Dict[str, Permission] = {}
        for p_def in DEFAULT_PERMISSIONS:
            existing = db.execute(select(Permission).where(Permission.code == p_def["code"])).scalar_one_or_none()
            if not existing:
                perm = Permission(
                    id=str(uuid.uuid4()),
                    code=p_def["code"],
                    module=p_def["module"],
                    description=p_def["description"],
                    created_at=datetime.utcnow()
                )
                db.add(perm)
                db.flush()
                perm_map[perm.code] = perm
            else:
                perm_map[existing.code] = existing

        # 2. Seed Roles
        role_descs = {
            RoleName.SUPER_ADMIN: "Full unrestricted platform administrator",
            RoleName.OPERATOR: "Operational incident response, investigation, and recovery execution access",
            RoleName.ANALYST: "Full data science, ML, cleaning, and analysis access",
            RoleName.DECISION_MAKER: "Read, decision modeling, executive reporting, and agent queries",
            RoleName.VIEWER: "Read-only access to datasets and execution traces"
        }
        
        role_entities: Dict[RoleName, Role] = {}
        for role_enum in RoleName:
            role_obj = db.execute(select(Role).where(Role.name == role_enum.value)).scalar_one_or_none()
            if not role_obj:
                role_obj = Role(
                    id=str(uuid.uuid4()),
                    name=role_enum.value,
                    description=role_descs[role_enum],
                    created_at=datetime.utcnow()
                )
                db.add(role_obj)
                db.flush()
            role_entities[role_enum] = role_obj

        # 3. Associate Role Permissions
        for role_enum, allowed_codes in ROLE_PERMISSION_MAPPINGS.items():
            role_obj = role_entities[role_enum]
            existing_role_perms = db.execute(
                select(RolePermission.permission_id).where(RolePermission.role_id == role_obj.id)
            ).scalars().all()
            existing_perm_ids = set(existing_role_perms)
            
            for code in allowed_codes:
                perm_obj = perm_map.get(code)
                if perm_obj and perm_obj.id not in existing_perm_ids:
                    rp = RolePermission(
                        id=str(uuid.uuid4()),
                        role_id=role_obj.id,
                        permission_id=perm_obj.id,
                        created_at=datetime.utcnow()
                    )
                    db.add(rp)

        # 4. Seed default Super Admin user if none exists
        admin_user = db.execute(
            select(User).where(
                (User.email == settings.DEFAULT_SUPERADMIN_EMAIL) | (User.username == "admin")
            )
        ).scalars().first()
        if not admin_user:
            admin_user = User(
                id=str(uuid.uuid4()),
                email=settings.DEFAULT_SUPERADMIN_EMAIL,
                username="admin",
                full_name="AURA System Administrator",
                password_hash=hash_password(settings.DEFAULT_SUPERADMIN_PASSWORD),
                is_active=True,
                is_verified=True,
            )
            db.add(admin_user)
            db.flush()
            
            sa_role = role_entities.get(RoleName.SUPER_ADMIN)
            if sa_role:
                ur = UserRole(
                    id=str(uuid.uuid4()),
                    user_id=admin_user.id,
                    role_id=sa_role.id,
                    created_at=datetime.utcnow(),
                )
                db.add(ur)

        # 5. Heal any active user without a role by assigning default ANALYST role
        unassigned_users = db.execute(
            select(User)
            .outerjoin(UserRole, User.id == UserRole.user_id)
            .where(UserRole.id.is_(None), User.is_active == True)
        ).scalars().all()
        
        analyst_role = role_entities.get(RoleName.ANALYST)
        if analyst_role:
            for u in unassigned_users:
                ur = UserRole(
                    id=str(uuid.uuid4()),
                    user_id=u.id,
                    role_id=analyst_role.id,
                    created_at=datetime.utcnow(),
                )
                db.add(ur)
                    
        db.commit()

    @staticmethod
    def authenticate_user(db: Session, identifier: str, password: str) -> Optional[User]:
        """Authenticate user with username or email and plain password."""
        clean_id = identifier.strip().lower()
        user = db.execute(
            select(User).where((func.lower(User.email) == clean_id) | (func.lower(User.username) == clean_id))
        ).scalar_one_or_none()
        if not user or not user.is_active:
            return None
        if not verify_password(password, user.password_hash):
            return None
        return user

    @staticmethod
    def get_primary_role(roles: List[str]) -> str:
        """Map canonical roles to high-level product experience (ADMIN vs USER)."""
        if RoleName.SUPER_ADMIN.value in roles:
            return "ADMIN"
        return "USER"

    @staticmethod
    def request_password_reset(
        db: Session, 
        username_or_email: str, 
        client_ip: Optional[str] = None
    ) -> Dict[str, Any]:
        """Generate single-use cryptographically secure reset token and 6-digit numeric OTP.
        Always returns generic message to prevent account enumeration.
        Enforces 45-second resend cooldown via AuthRateLimit table.
        """
        clean_identifier = username_or_email.strip().lower()
        now = datetime.utcnow()

        # 1. Enforce persistent 45-second resend cooldown via AuthRateLimit
        rate_limit_key = f"resend_otp:email:{clean_identifier}"
        rate_record = db.execute(
            select(AuthRateLimit).where(AuthRateLimit.key == rate_limit_key)
        ).scalar_one_or_none()

        if rate_record:
            elapsed = (now - rate_record.last_attempt_at).total_seconds()
            if elapsed < settings.OTP_RESEND_COOLDOWN_SECONDS:
                remaining = int(settings.OTP_RESEND_COOLDOWN_SECONDS - elapsed)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Please wait {remaining} seconds before requesting another verification code."
                )
            rate_record.last_attempt_at = now
            rate_record.attempt_count += 1
            rate_record.updated_at = now
        else:
            rate_record = AuthRateLimit(
                id=f"rl_{uuid.uuid4().hex[:12]}",
                key=rate_limit_key,
                action="RESEND_OTP",
                identifier=clean_identifier,
                last_attempt_at=now,
                attempt_count=1,
                window_start=now,
                created_at=now,
                updated_at=now
            )
            db.add(rate_record)

        db.commit()

        # 2. Account lookup (generic response prevents enumeration)
        user = db.execute(
            select(User).where(
                (func.lower(User.email) == clean_identifier) | (func.lower(User.username) == clean_identifier)
            )
        ).scalar_one_or_none()

        generic_response = {
            "message": "If an account exists for the provided information, password reset instructions have been sent.",
            "status": "success"
        }

        if not user or not user.is_active:
            return generic_response

        # 3. Invalidate existing unused OTP records for this user/email
        existing_otps = db.execute(
            select(OTPRecord).where(
                (OTPRecord.email == user.email) | (OTPRecord.user_id == user.id),
                OTPRecord.is_used == False
            )
        ).scalars().all()
        for otp_rec in existing_otps:
            otp_rec.is_used = True
            otp_rec.updated_at = now

        # Invalidate existing unused legacy tokens for backward compatibility
        existing_tokens = db.execute(
            select(PasswordResetToken).where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None)
            )
        ).scalars().all()
        for t in existing_tokens:
            t.used_at = now

        # 4. Generate cryptographically secure 6-digit numeric OTP
        raw_otp = f"{secrets.randbelow(900000) + 100000:06d}"
        otp_hmac = hmac.new(
            settings.OTP_HMAC_SECRET.encode("utf-8"),
            raw_otp.encode("utf-8"),
            hashlib.sha256
        ).hexdigest()

        # 5. Persist OTPRecord (storing HMAC only, NEVER plaintext)
        otp_record = OTPRecord(
            id=f"otp_{uuid.uuid4().hex[:12]}",
            user_id=user.id,
            email=user.email,
            otp_hmac=otp_hmac,
            purpose="PASSWORD_RESET",
            attempts=0,
            max_attempts=settings.OTP_MAX_ATTEMPTS,
            is_used=False,
            expires_at=now + timedelta(minutes=settings.OTP_EXPIRE_MINUTES),
            ip_address=client_ip,
            created_at=now,
            updated_at=now
        )
        db.add(otp_record)
        db.commit()

        email_fp = hashlib.sha256(user.email.strip().lower().encode("utf-8")).hexdigest()[:12]
        secret_fp = hashlib.sha256(settings.OTP_HMAC_SECRET.encode("utf-8")).hexdigest()[:8]
        logger.info(
            f"[OTP_ISSUANCE] corr_id={otp_record.id} user_id={user.id} email_fp={email_fp} "
            f"secret_fp={secret_fp} hmac_fp={otp_hmac[:12]} expires_at={otp_record.expires_at.isoformat()} "
            f"db={settings.DATABASE_PATH}"
        )

        # 6. Outbound Delivery: Dispatch real verification email with OTP via EmailService
        delivery_failed = False
        try:
            email_result = EmailService.send_password_reset_otp(
                to_email=user.email,
                full_name=user.full_name,
                otp_code=raw_otp
            )
            # Treat EMAIL_FAILED, EMAIL_DISABLED, or any sent=False as delivery failure
            if email_result.get("status") in ("EMAIL_FAILED", "EMAIL_DISABLED") or not email_result.get("sent"):
                delivery_failed = True
        except Exception:
            delivery_failed = True

        if delivery_failed:
            # Invalidate newly issued OTP so an undelivered code cannot be used
            otp_record.is_used = True
            otp_record.updated_at = datetime.utcnow()
            db.commit()

            logger.warning(
                f"[OTP_ISSUANCE_FAILED] category=DELIVERY_FAILED corr_id={otp_record.id} user_id={user.id} email_fp={email_fp}"
            )

            # Return HTTP 503 with exact generic detail
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Unable to process password reset request at this time. Please try again later."
            )

        # When email dispatch succeeds (custom sender or SMTP), return generic response
        return generic_response

    @staticmethod
    def verify_otp(
        db: Session,
        email: str,
        otp_code: str,
        client_ip: Optional[str] = None
    ) -> Dict[str, Any]:
        """Verify 6-digit numeric OTP using HMAC-SHA256 constant-time comparison.
        Enforces 5-attempt limit, 10-minute expiry, single-use consumption,
        and generates a 15-minute reset authorization token stored strictly as HMAC.
        """
        clean_email = email.strip().lower()
        clean_otp = otp_code.strip()

        if len(clean_otp) != 6 or not clean_otp.isdigit():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid verification code format. Code must be 6 digits."
            )

        email_fp = hashlib.sha256(clean_email.encode("utf-8")).hexdigest()[:12]
        secret_fp = hashlib.sha256(settings.OTP_HMAC_SECRET.encode("utf-8")).hexdigest()[:8]

        user = db.execute(
            select(User).where((func.lower(User.email) == clean_email) | (func.lower(User.username) == clean_email))
        ).scalar_one_or_none()

        # Zero account enumeration: generic message if user not found or inactive
        if not user or not user.is_active:
            logger.warning(
                f"[OTP_VERIFY_REJECT] category=USER_NOT_FOUND input_email_fp={email_fp} secret_fp={secret_fp} db={settings.DATABASE_PATH}"
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired verification code."
            )

        # Retrieve the latest active (unused, unverified) PASSWORD_RESET OTP record for this user
        otp_record = db.execute(
            select(OTPRecord)
            .where(
                (func.lower(OTPRecord.email) == user.email.lower()) | (OTPRecord.user_id == user.id),
                OTPRecord.purpose == "PASSWORD_RESET",
                OTPRecord.is_used == False,
                OTPRecord.verified_at.is_(None)
            )
            .order_by(OTPRecord.created_at.desc(), OTPRecord.id.desc())
        ).scalars().first()

        if not otp_record:
            any_rec = db.execute(
                select(OTPRecord)
                .where(
                    (func.lower(OTPRecord.email) == user.email.lower()) | (OTPRecord.user_id == user.id),
                    OTPRecord.purpose == "PASSWORD_RESET"
                )
                .order_by(OTPRecord.created_at.desc(), OTPRecord.id.desc())
            ).scalars().first()

            if not any_rec:
                category = "NO_ACTIVE_OTP"
            elif any_rec.verified_at is not None:
                category = "OTP_ALREADY_VERIFIED"
            elif any_rec.is_used:
                category = "OTP_ALREADY_USED"
            elif any_rec.expires_at <= datetime.utcnow():
                category = "OTP_EXPIRED"
            else:
                category = "NO_ACTIVE_OTP"

            logger.warning(
                f"[OTP_VERIFY_REJECT] category={category} rec_id={any_rec.id if any_rec else 'NONE'} "
                f"user_id={user.id} email_fp={email_fp} secret_fp={secret_fp} db={settings.DATABASE_PATH}"
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired verification code."
            )

        now = datetime.utcnow()
        stored_hmac_fp = otp_record.otp_hmac[:12]

        # 1. Check if expired
        if otp_record.expires_at <= now:
            otp_record.is_used = True
            otp_record.updated_at = now
            db.commit()
            logger.warning(
                f"[OTP_VERIFY_REJECT] category=OTP_EXPIRED rec_id={otp_record.id} "
                f"user_id={user.id} email_fp={email_fp} expires_at={otp_record.expires_at.isoformat()} now={now.isoformat()}"
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Verification code has expired. Please request a new code."
            )

        # 2. Check if attempts already exhausted
        if otp_record.attempts >= otp_record.max_attempts:
            otp_record.is_used = True
            otp_record.updated_at = now
            db.commit()
            logger.warning(
                f"[OTP_VERIFY_REJECT] category=ATTEMPTS_EXHAUSTED rec_id={otp_record.id} "
                f"user_id={user.id} email_fp={email_fp} attempts={otp_record.attempts}"
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Maximum verification attempts exceeded. Please request a new code."
            )

        # 3. Constant-time comparison using HMAC-SHA256
        candidate_hmac = hmac.new(
            settings.OTP_HMAC_SECRET.encode("utf-8"),
            clean_otp.encode("utf-8"),
            hashlib.sha256
        ).hexdigest()

        candidate_hmac_fp = candidate_hmac[:12]

        if not hmac.compare_digest(otp_record.otp_hmac, candidate_hmac):
            otp_record.attempts += 1
            otp_record.updated_at = now
            if otp_record.attempts >= otp_record.max_attempts:
                otp_record.is_used = True
                db.commit()
                logger.warning(
                    f"[OTP_VERIFY_REJECT] category=ATTEMPTS_EXHAUSTED rec_id={otp_record.id} "
                    f"user_id={user.id} email_fp={email_fp} secret_fp={secret_fp} stored_hmac_fp={stored_hmac_fp} candidate_hmac_fp={candidate_hmac_fp}"
                )
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Maximum verification attempts exceeded. Please request a new code."
                )
            db.commit()
            remaining = otp_record.max_attempts - otp_record.attempts
            logger.warning(
                f"[OTP_VERIFY_REJECT] category=HMAC_MISMATCH rec_id={otp_record.id} "
                f"user_id={user.id} email_fp={email_fp} secret_fp={secret_fp} stored_hmac_fp={stored_hmac_fp} candidate_hmac_fp={candidate_hmac_fp} remaining={remaining}"
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid verification code. {remaining} attempt{'s' if remaining != 1 else ''} remaining."
            )

        # 4. Success: Consume OTP and issue short-lived reset authorization token
        logger.info(
            f"[OTP_VERIFY_SUCCESS] rec_id={otp_record.id} user_id={user.id} "
            f"email_fp={email_fp} secret_fp={secret_fp} hmac_fp={stored_hmac_fp}"
        )
        otp_record.attempts += 1
        otp_record.is_used = True
        otp_record.verified_at = now
        otp_record.updated_at = now

        raw_reset_token = secrets.token_urlsafe(32)
        reset_token_hmac = hmac.new(
            settings.OTP_HMAC_SECRET.encode("utf-8"),
            raw_reset_token.encode("utf-8"),
            hashlib.sha256
        ).hexdigest()

        otp_record.reset_token_hmac = reset_token_hmac
        otp_record.reset_token_expires_at = now + timedelta(minutes=15)
        db.commit()

        # Mask email helper: e.g. j***e@example.com
        name_part, domain_part = user.email.split("@", 1)
        if len(name_part) <= 2:
            masked_name = name_part[0] + "*"
        else:
            masked_name = name_part[0] + "*" * (len(name_part) - 2) + name_part[-1]
        masked_email = f"{masked_name}@{domain_part}"

        return {
            "raw_reset_token": raw_reset_token,
            "masked_email": masked_email,
            "user_id": user.id,
            "email": user.email
        }

    @staticmethod
    def reset_password_with_cookie(
        db: Session,
        raw_token: str,
        new_password: str,
        confirm_password: Optional[str] = None
    ) -> User:
        """Atomically verify reset token cookie, consume it, update password, and revoke sessions."""
        if not raw_token or not raw_token.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Reset authorization token is missing or invalid."
            )

        if confirm_password is not None and new_password != confirm_password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Password and confirmation password do not match."
            )

        # Enforce approved password policy
        validate_password_strength(new_password)

        token_hmac = hmac.new(
            settings.OTP_HMAC_SECRET.encode("utf-8"),
            raw_token.strip().encode("utf-8"),
            hashlib.sha256
        ).hexdigest()

        now = datetime.utcnow()

        try:
            # 1. Look up OTPRecord with matching reset_token_hmac and unexpired
            otp_record = db.execute(
                select(OTPRecord).where(
                    OTPRecord.reset_token_hmac == token_hmac,
                    OTPRecord.reset_token_expires_at > now
                )
            ).scalar_one_or_none()

            if not otp_record:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid, expired, or already-used reset authorization token."
                )

            # 2. Fetch associated user
            user = db.execute(select(User).where(User.id == otp_record.user_id)).scalar_one_or_none()
            if not user or not user.is_active:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="User account associated with this token is not active."
                )

            # 3. Conditional atomic update on the token:
            # Sets reset_token_hmac to NULL only if it matches and is unexpired
            consume_stmt = (
                update(OTPRecord)
                .where(
                    OTPRecord.id == otp_record.id,
                    OTPRecord.reset_token_hmac == token_hmac,
                    OTPRecord.reset_token_expires_at > now
                )
                .values(
                    reset_token_hmac=None,
                    updated_at=now
                )
            )
            consume_res = db.execute(consume_stmt)
            if consume_res.rowcount == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Reset authorization token has already been consumed."
                )

            # 4. Update user password and updated_at (for JWT revocation)
            user.password_hash = hash_password(new_password)
            user.updated_at = now

            # 5. Revoke all active sessions for this user
            db.execute(delete(UserSession).where(UserSession.user_id == user.id))

            # 6. Commit transaction atomically
            db.commit()
            db.refresh(user)
            return user
        except HTTPException:
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            logger.error("Unexpected error during password reset execution: %s", type(e).__name__)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="An unexpected error occurred while processing your password reset request. Please try again."
            )


    @staticmethod
    def change_password(db: Session, user: User, current_password: str, new_password: str) -> None:
        """Change password for an authenticated user verifying current password."""
        if not verify_password(current_password, user.password_hash):
            raise ValidationException("Current password is incorrect.")
        if len(new_password) < 6:
            raise ValidationException("New password must be at least 6 characters.")
        if current_password == new_password:
            raise ValidationException("New password must be different from current password.")

        user.password_hash = hash_password(new_password)
        user.updated_at = datetime.utcnow()
        db.commit()

    @staticmethod
    def verify_email(db: Session, token: str) -> User:
        """Verify user email address using single-use verification token."""
        if not token or not token.strip():
            raise ValidationException("Verification token is required.")

        token_hash = hashlib.sha256(token.strip().encode("utf-8")).hexdigest()
        now = datetime.utcnow()

        record = db.execute(
            select(EmailVerificationToken).where(
                EmailVerificationToken.token_hash == token_hash,
                EmailVerificationToken.used_at.is_(None),
                EmailVerificationToken.expires_at > now
            )
        ).scalar_one_or_none()

        if not record:
            raise ValidationException("Invalid or expired email verification token.")

        user = db.execute(select(User).where(User.id == record.user_id)).scalar_one_or_none()
        if not user:
            raise NotFoundException("User account not found.")

        user.is_verified = True
        user.updated_at = now
        record.used_at = now

        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def get_user_roles(db: Session, user_id: str) -> List[str]:
        """Retrieve list of role names assigned to user. Auto-assigns default ANALYST role if unassigned."""
        roles = db.execute(
            select(Role.name)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user_id)
        ).scalars().all()
        
        if not roles:
            user = db.execute(select(User).where(User.id == user_id, User.is_active == True)).scalar_one_or_none()
            if user:
                analyst_role = db.execute(select(Role).where(Role.name == RoleName.ANALYST.value)).scalar_one_or_none()
                if analyst_role:
                    ur = UserRole(
                        id=str(uuid.uuid4()),
                        user_id=user.id,
                        role_id=analyst_role.id,
                        created_at=datetime.utcnow()
                    )
                    db.add(ur)
                    db.commit()
                    return [RoleName.ANALYST.value]
        return list(roles)

    @staticmethod
    def get_user_permissions(db: Session, user_id: str) -> Set[str]:
        """Retrieve set of permission codes available to user through their roles."""
        perms = db.execute(
            select(Permission.code)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .join(UserRole, UserRole.role_id == RolePermission.role_id)
            .where(UserRole.user_id == user_id)
        ).scalars().all()
        return set(perms)

    @staticmethod
    def has_permission(db: Session, user_id: str, required_permission: str) -> bool:
        """Check if user has a specific permission code."""
        roles = AuthService.get_user_roles(db, user_id)
        if RoleName.SUPER_ADMIN.value in roles:
            return True
        perms = AuthService.get_user_permissions(db, user_id)
        return required_permission in perms

    @staticmethod
    def check_resource_access(
        db: Session, 
        user_id: str, 
        resource_type: str, 
        resource_id: str, 
        required_access: ResourceAccessLevel = ResourceAccessLevel.READ
    ) -> bool:
        """Check if user has access to a specific resource (dataset, report, decision)."""
        roles = AuthService.get_user_roles(db, user_id)
        if RoleName.SUPER_ADMIN.value in roles:
            return True
            
        # Check specific ACL
        acl = db.execute(
            select(ResourcePermission)
            .where(
                ResourcePermission.user_id == user_id,
                ResourcePermission.resource_type == resource_type,
                ResourcePermission.resource_id == resource_id
            )
        ).scalar_one_or_none()
        
        if not acl:
            # If no explicit ACL row is defined, default role-based module permission governs
            return True
            
        level_hierarchy = {
            ResourceAccessLevel.READ.value: 1,
            ResourceAccessLevel.WRITE.value: 2,
            ResourceAccessLevel.ADMIN.value: 3
        }
        user_level = level_hierarchy.get(acl.access_level, 0)
        req_level = level_hierarchy.get(required_access.value, 1)
        return user_level >= req_level

    @staticmethod
    def grant_resource_access(
        db: Session,
        user_id: str,
        resource_type: str,
        resource_id: str,
        access_level: ResourceAccessLevel,
        granted_by: Optional[str] = None
    ) -> ResourcePermission:
        """Grant or update resource-level ACL."""
        acl = db.execute(
            select(ResourcePermission)
            .where(
                ResourcePermission.user_id == user_id,
                ResourcePermission.resource_type == resource_type,
                ResourcePermission.resource_id == resource_id
            )
        ).scalar_one_or_none()
        
        if acl:
            acl.access_level = access_level.value
            acl.granted_by = granted_by
        else:
            acl = ResourcePermission(
                id=str(uuid.uuid4()),
                user_id=user_id,
                resource_type=resource_type,
                resource_id=resource_id,
                access_level=access_level.value,
                granted_by=granted_by,
                created_at=datetime.utcnow()
            )
            db.add(acl)
        db.commit()
        db.refresh(acl)
        return acl

    @staticmethod
    def _enforce_atomic_window_rate_limit(
        db: Session,
        key: str,
        action: str,
        identifier: str,
        max_attempts: int,
        window_seconds: int,
    ) -> None:
        """Atomically enforce a sliding/fixed window rate limit in AuthRateLimit without read-then-increment races."""
        now = datetime.utcnow()
        cutoff = now - timedelta(seconds=window_seconds)

        # Ensure row exists (atomic insert-if-absent)
        existing = db.execute(select(AuthRateLimit.id).where(AuthRateLimit.key == key)).scalar_one_or_none()
        if existing is None:
            try:
                db.add(AuthRateLimit(
                    id=f"rl_{uuid.uuid4().hex[:12]}",
                    key=key,
                    action=action,
                    identifier=identifier,
                    last_attempt_at=now,
                    attempt_count=1,
                    window_start=now,
                    created_at=now,
                    updated_at=now,
                ))
                db.commit()
                return
            except IntegrityError:
                db.rollback()

        # 1. Try atomic window reset if expired
        reset_res = db.execute(
            update(AuthRateLimit)
            .where(AuthRateLimit.key == key, AuthRateLimit.window_start < cutoff)
            .values(window_start=now, attempt_count=1, last_attempt_at=now, updated_at=now)
        )
        if reset_res.rowcount == 1:
            db.commit()
            return

        # 2. Try atomic increment within active window
        inc_res = db.execute(
            update(AuthRateLimit)
            .where(
                AuthRateLimit.key == key,
                AuthRateLimit.window_start >= cutoff,
                AuthRateLimit.attempt_count < max_attempts,
            )
            .values(
                attempt_count=AuthRateLimit.attempt_count + 1,
                last_attempt_at=now,
                updated_at=now,
            )
        )
        if inc_res.rowcount == 1:
            db.commit()
            return

        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many sign-in attempts. Please wait a few minutes before trying again.",
        )

