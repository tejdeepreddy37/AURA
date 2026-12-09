from typing import Optional
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.engine.url import make_url
from sqlalchemy.orm import sessionmaker, declarative_base
from app.core.config import settings, ALLOWED_DEV_ENVIRONMENTS


def validate_and_normalize_database_url(raw_url: Optional[str], environment: str = "development") -> str:
    """
    Validates and normalizes DATABASE_URL without ever logging or exposing credentials.
    - Rejects missing/empty URLs (never silently falls back to SQLite).
    - Rejects SQLite in non-development/production environments.
    - Rejects accidental CLI commands (e.g. `psql '...'`) or malformed schemes.
    - Normalizes `postgres://`, `postgresql://`, and `postgresql+psycopg://` -> `postgresql+psycopg2://` while preserving SSL/query options.
    """
    env_norm = (environment or "development").strip().lower()
    if raw_url is None:
        raise RuntimeError(
            "CRITICAL DATABASE CONFIGURATION ERROR: DATABASE_URL is not set. "
            "Configure a valid PostgreSQL connection URI (postgresql://...) in your environment."
        )

    cleaned = raw_url.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in ("'", '"'):
        cleaned = cleaned[1:-1].strip()

    if not cleaned:
        raise RuntimeError(
            "CRITICAL DATABASE CONFIGURATION ERROR: DATABASE_URL is empty. "
            "Set a valid PostgreSQL connection URI (postgresql://...) in Render Environment Variables."
        )

    if cleaned.lower().startswith("psql "):
        raise RuntimeError(
            "CRITICAL DATABASE CONFIGURATION ERROR: DATABASE_URL starts with 'psql '. "
            "Provide only the bare connection URI starting with 'postgresql://', not the full CLI command."
        )

    if cleaned.startswith("postgres://"):
        cleaned = "postgresql+psycopg2://" + cleaned[len("postgres://"):]
    elif cleaned.startswith("postgresql+psycopg://"):
        cleaned = "postgresql+psycopg2://" + cleaned[len("postgresql+psycopg://"):]
    elif cleaned.startswith("postgresql://"):
        cleaned = "postgresql+psycopg2://" + cleaned[len("postgresql://"):]

    is_sqlite = cleaned.startswith("sqlite")
    is_postgres = cleaned.startswith("postgresql://") or cleaned.startswith("postgresql+")

    if not (is_sqlite or is_postgres):
        scheme_hint = cleaned.split("://", 1)[0] if "://" in cleaned else "missing-scheme"
        raise RuntimeError(
            f"CRITICAL DATABASE CONFIGURATION ERROR: Unsupported DATABASE_URL scheme ('{scheme_hint}'). "
            "Expected 'postgresql://...' in production or 'sqlite:///...' in local development."
        )

    if env_norm not in ALLOWED_DEV_ENVIRONMENTS and is_sqlite:
        raise RuntimeError(
            f"CRITICAL DATABASE CONFIGURATION ERROR: SQLite is not permitted in '{env_norm}' environment. "
            "Configure a persistent PostgreSQL DATABASE_URL (postgresql://...)."
        )

    try:
        parsed = make_url(cleaned)
    except Exception:
        # Never include raw_url or exception details that might leak credentials
        raise RuntimeError(
            "CRITICAL DATABASE CONFIGURATION ERROR: DATABASE_URL could not be parsed as a valid SQLAlchemy URL. "
            "Expected format: postgresql://<user>:<password>@<host>/<database>?sslmode=require"
        )

    if is_postgres and (not parsed.host or not parsed.database):
        raise RuntimeError(
            "CRITICAL DATABASE CONFIGURATION ERROR: PostgreSQL DATABASE_URL must include both host and database name."
        )

    return cleaned


EFFECTIVE_DATABASE_URL = validate_and_normalize_database_url(settings.DATABASE_URL, settings.ENVIRONMENT)
IS_SQLITE = EFFECTIVE_DATABASE_URL.startswith("sqlite")

if IS_SQLITE:
    engine = create_engine(
        EFFECTIVE_DATABASE_URL,
        connect_args={"check_same_thread": False},
        echo=False,
    )

    @event.listens_for(Engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
else:
    engine = create_engine(
        EFFECTIVE_DATABASE_URL,
        pool_pre_ping=True,
        pool_recycle=300,
        pool_size=5,
        max_overflow=5,
        echo=False,
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def run_migrations():
    """Ensure database schema includes new financial tracking columns."""
    with engine.connect() as conn:
        columns_to_add = [
            ("affected_account_id", "VARCHAR(64)"),
            ("potential_loss", "FLOAT DEFAULT 0.0"),
            ("confirmed_loss", "FLOAT DEFAULT 0.0"),
            ("prevented_loss", "FLOAT DEFAULT 0.0"),
            ("recovered_amount", "FLOAT DEFAULT 0.0"),
        ]
        for col_name, col_type in columns_to_add:
            try:
                conn.execute(text(f"ALTER TABLE incident_records ADD COLUMN {col_name} {col_type}"))
                conn.commit()
            except Exception:
                conn.rollback()  # Reset failed transaction (required on PostgreSQL)
        if not IS_SQLITE:
            try:
                conn.execute(text("ALTER TABLE audit_events ALTER COLUMN resource_id TYPE VARCHAR(128)"))
                conn.commit()
            except Exception:
                conn.rollback()
