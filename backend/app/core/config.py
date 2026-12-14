import os
import json
from pathlib import Path
from typing import Annotated, Any
from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode

# Deterministic filesystem paths
BACKEND_DIR: Path = Path(__file__).resolve().parent.parent.parent
PROJECT_ROOT: Path = BACKEND_DIR.parent

# Explicitly permitted local development/test environments
ALLOWED_DEV_ENVIRONMENTS: set[str] = {"development", "dev", "test", "local"}

DEFAULT_DEV_JWT_SECRET: str = "aura-dev-jwt-secret-key-super-secure-change-in-prod-2026"
DEFAULT_DEV_OTP_HMAC_SECRET: str = "aura-dev-otp-hmac-secret-strictly-independent-2026"

class Settings(BaseSettings):
    PROJECT_NAME: str = "AURA AI"
    PROJECT_FULL_NAME: str = "Agentic Unified Reasoning Assistance"
    API_V1_STR: str = "/api/v1"
    
    BASE_DIR: Path = PROJECT_ROOT
    DATABASE_PATH: Path = BASE_DIR / "aura.db"
    DATABASE_URL: str = f"sqlite:///{DATABASE_PATH}"
    
    # Storage Vault Configuration
    VAULT_DIR: Path = BASE_DIR / "vault"
    VAULT_REPORTS_DIR: Path = BASE_DIR / "vault" / "reports"
    VAULT_DATASETS_DIR: Path = BASE_DIR / "vault" / "datasets"

    @property
    def effective_vault_dir(self) -> Path:
        env_val = os.environ.get("VAULT_DIR")
        return Path(env_val).resolve() if env_val else self.VAULT_DIR

    @property
    def effective_vault_reports_dir(self) -> Path:
        env_val = os.environ.get("VAULT_REPORTS_DIR")
        return Path(env_val).resolve() if env_val else (self.effective_vault_dir / "reports")

    @property
    def effective_vault_datasets_dir(self) -> Path:
        env_val = os.environ.get("VAULT_DATASETS_DIR")
        return Path(env_val).resolve() if env_val else (self.effective_vault_dir / "datasets")
    
    # Auth & Governance Configuration
    ENVIRONMENT: str = "development"
    JWT_SECRET_KEY: str = DEFAULT_DEV_JWT_SECRET
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours
    ALLOW_ANONYMOUS_ACCESS: bool = True  # Backward-compatible dev mode
    ALLOW_PUBLIC_REGISTRATION: bool = True
    DEFAULT_SUPERADMIN_EMAIL: str = "admin@aura.local"
    DEFAULT_SUPERADMIN_USERNAME: str = "admin"
    DEFAULT_SUPERADMIN_NAME: str = "P TejDeep Reddy"
    
    @property
    def DEFAULT_SUPERADMIN_PASSWORD(self) -> str:
        """Resolves superadmin password from AURA_SUPERADMIN_PASSWORD env var or local secure secret file."""
        env_pwd = os.getenv("AURA_SUPERADMIN_PASSWORD")
        if env_pwd:
            return env_pwd
        if self.ENVIRONMENT not in ALLOWED_DEV_ENVIRONMENTS:
            return ""  # Strict production requirement: must provide via environment variable
        # Development fallback: cryptographically random secret in vault/.dev_superadmin_secret
        secret_path = PROJECT_ROOT / "vault" / ".dev_superadmin_secret"
        try:
            if secret_path.exists():
                return secret_path.read_text(encoding="utf-8").strip()
            secret_path.parent.mkdir(parents=True, exist_ok=True)
            import secrets
            token = secrets.token_urlsafe(32)
            secret_path.write_text(token, encoding="utf-8")
            secret_path.chmod(0o600)
            return token
        except Exception:
            import secrets
            return secrets.token_urlsafe(32)
    
    # OTP Security Foundation
    OTP_HMAC_SECRET: str = ""
    OTP_EXPIRE_MINUTES: int = 10
    OTP_MAX_ATTEMPTS: int = 5
    OTP_RESEND_COOLDOWN_SECONDS: int = 45
    REGISTER_RATE_LIMIT_MAX: int = 10
    REGISTER_RATE_LIMIT_WINDOW_SECONDS: int = 300
    TRUSTED_PROXY_IPS: Annotated[list[str], NoDecode] = []

    # Email Infrastructure Configuration
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_SENDER: str = "noreply@aura.local"
    SMTP_USE_TLS: bool = True
    SMTP_USE_SSL: bool = False
    SMTP_TIMEOUT_SECONDS: int = 10
    FRONTEND_URL: str = "http://localhost:5173"
    REQUIRE_EMAIL_VERIFICATION: bool = False
    
    CORS_ORIGINS: Annotated[list[str], NoDecode] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:3000",
        "http://127.0.0.1:3000"
    ]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: Any) -> list[str]:
        if isinstance(v, list):
            return [str(item).strip() for item in v if str(item).strip()]
        if isinstance(v, str):
            raw = v.strip()
            if not raw:
                return []
            if raw.startswith("["):
                try:
                    parsed = json.loads(raw)
                    if isinstance(parsed, list):
                        return [str(item).strip() for item in parsed if str(item).strip()]
                except Exception:
                    pass
            return [item.strip() for item in raw.split(",") if item.strip()]
        return []

    # Deterministic .env loading precedence:
    # 1. Process environment (os.environ) takes highest precedence
    # 2. backend/.env overrides root .env
    # 3. Project root .env provides base configuration
    model_config = {
        "case_sensitive": True,
        "env_file": (PROJECT_ROOT / ".env", BACKEND_DIR / ".env"),
        "extra": "ignore"
    }

    def __init__(self, **values):
        super().__init__(**values)
        # Normalize environment string to prevent case bypasses (e.g. 'PRODUCTION', ' Staging ')
        self.ENVIRONMENT = (self.ENVIRONMENT or "development").strip().lower()

        # Normalize SMTP_PASSWORD: remove spaces if operator entered 16-char Google App Password with spaces
        if self.SMTP_PASSWORD:
            self.SMTP_PASSWORD = self.SMTP_PASSWORD.replace(" ", "").strip()

        if self.ENVIRONMENT in ALLOWED_DEV_ENVIRONMENTS:
            # Allow development fallback ONLY in explicitly permitted local dev/test environments
            if not self.OTP_HMAC_SECRET or not self.OTP_HMAC_SECRET.strip():
                self.OTP_HMAC_SECRET = DEFAULT_DEV_OTP_HMAC_SECRET
        else:
            # Enforce strict authentication in non-dev/production environments
            self.ALLOW_ANONYMOUS_ACCESS = False
            # Enforce strict secret requirements in all other environments (staging, uat, demo, production, etc.)
            if (
                not self.JWT_SECRET_KEY 
                or len(self.JWT_SECRET_KEY.strip()) < 32 
                or self.JWT_SECRET_KEY == DEFAULT_DEV_JWT_SECRET
            ):
                raise RuntimeError(
                    f"CRITICAL SECURITY CONFIGURATION ERROR: JWT_SECRET_KEY must be an explicit, secure key "
                    f"(at least 32 characters) in '{self.ENVIRONMENT}' environment. "
                    f"Do NOT use default development secrets."
                )

            if (
                not self.OTP_HMAC_SECRET 
                or len(self.OTP_HMAC_SECRET.strip()) < 32 
                or self.OTP_HMAC_SECRET == DEFAULT_DEV_OTP_HMAC_SECRET
            ):
                raise RuntimeError(
                    f"CRITICAL SECURITY CONFIGURATION ERROR: OTP_HMAC_SECRET must be an explicit, secure key "
                    f"(at least 32 characters) in '{self.ENVIRONMENT}' environment. "
                    f"Do NOT rely on development fallbacks."
                )

            if self.OTP_HMAC_SECRET == self.JWT_SECRET_KEY:
                raise RuntimeError(
                    f"CRITICAL SECURITY CONFIGURATION ERROR: OTP_HMAC_SECRET must NEVER be identical "
                    f"to JWT_SECRET_KEY. Cryptographic secrets must be strictly segregated."
                )

settings = Settings()

