"""
AURA Safe SQLite -> PostgreSQL Migration & Parity Verification Script.
Reads a SQLite backup read-only, creates schema in target PostgreSQL,
transfers all tables in topological foreign-key order, and verifies exact
row-count parity without modifying the source SQLite database.

Usage:
  TARGET_DATABASE_URL="postgresql://..." PYTHONPATH=backend python3 backend/scripts/migrate_sqlite_to_postgres.py --source /path/to/aura_pre_m13_backup.db
"""
import argparse
import os
import sys
from sqlalchemy import create_engine, select, func, text

# Ensure backend/app is importable
BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.core.database import Base  # noqa: E402
import app.models  # noqa: E402, F401 - register all ORM models on Base.metadata


def normalize_url(url: str) -> str:
    if url.startswith("postgres://"):
        return "postgresql://" + url[len("postgres://"):]
    return url


def migrate(source_sqlite_path: str, target_url: str) -> None:
    if not os.path.exists(source_sqlite_path):
        raise FileNotFoundError(f"Source SQLite database not found: {source_sqlite_path}")

    source_engine = create_engine(f"sqlite:///{os.path.abspath(source_sqlite_path)}")
    target_engine = create_engine(normalize_url(target_url), pool_pre_ping=True)

    # 1. Create all tables in target PostgreSQL
    Base.metadata.create_all(bind=target_engine)

    # 2. Check target is empty before inserting (idempotency / safety guard)
    with target_engine.connect() as t_conn:
        for table in Base.metadata.sorted_tables:
            existing_count = t_conn.execute(select(func.count()).select_from(table)).scalar() or 0
            if existing_count > 0:
                print(f"[SKIP] Target table '{table.name}' already has {existing_count} rows.")
                continue

            with source_engine.connect() as s_conn:
                rows = s_conn.execute(select(table)).mappings().all()

            if rows:
                dict_rows = [dict(r) for r in rows]
                t_conn.execute(table.insert(), dict_rows)
                t_conn.commit()
            print(f"[MIGRATED] {table.name}: {len(rows)} rows")

    # 3. Verify exact row-count parity across all tables
    print("\n=== ROW-COUNT PARITY VERIFICATION ===")
    mismatches = []
    with source_engine.connect() as s_conn, target_engine.connect() as t_conn:
        for table in Base.metadata.sorted_tables:
            s_cnt = s_conn.execute(select(func.count()).select_from(table)).scalar() or 0
            t_cnt = t_conn.execute(select(func.count()).select_from(table)).scalar() or 0
            status = "MATCH" if s_cnt == t_cnt else "MISMATCH"
            print(f"  {table.name:40s} SQLite={s_cnt:5d} | Postgres={t_cnt:5d} [{status}]")
            if s_cnt != t_cnt:
                mismatches.append((table.name, s_cnt, t_cnt))

    if mismatches:
        raise RuntimeError(f"Migration parity check FAILED for tables: {mismatches}")
    print("\nALL TABLES VERIFIED WITH 100% ROW-COUNT PARITY.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Migrate AURA SQLite backup to PostgreSQL.")
    parser.add_argument("--source", required=True, help="Path to verified SQLite backup DB")
    parser.add_argument("--target", default=os.environ.get("TARGET_DATABASE_URL", ""), help="Target PostgreSQL URL")
    args = parser.parse_args()
    if not args.target:
        print("ERROR: Provide --target or TARGET_DATABASE_URL environment variable.", file=sys.stderr)
        sys.exit(1)
    migrate(args.source, args.target)
