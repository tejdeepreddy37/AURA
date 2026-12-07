from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.engine import Engine
from app.core.config import settings


def _normalize_database_url(url: str) -> str:
    """Normalize legacy postgres:// URLs to postgresql:// for SQLAlchemy 2.x."""
    if url.startswith("postgres://"):
        return "postgresql://" + url[len("postgres://"):]
    return url


EFFECTIVE_DATABASE_URL = _normalize_database_url(settings.DATABASE_URL)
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
