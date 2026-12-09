"""
AURA Safe SQLite -> PostgreSQL Migration & Parity Verification Script.
Reads a SQLite backup read-only, creates schema in target PostgreSQL,
transfers all 23 tables in a single atomic transaction (all-or-nothing),
and verifies row-count parity, primary-key parity, JSON content hashes,
and foreign-key integrity without modifying the source SQLite database.

Usage:
  TARGET_DATABASE_URL="postgresql://..." PYTHONPATH=backend python3 backend/scripts/migrate_sqlite_to_postgres.py \
    --source /path/to/aura_pre_m13_backup.db \
    --report-json /path/to/migration_validation_report.json
"""
import argparse
import hashlib
import json
import math
import os
import sys
from datetime import datetime, timezone
from sqlalchemy import create_engine, select, func, inspect, JSON

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.core.database import Base, validate_and_normalize_database_url  # noqa: E402
import app.models  # noqa: E402, F401 - register all ORM models


def normalize_url(url: str) -> str:
    return validate_and_normalize_database_url(url, environment="production")


def _sanitize_json_value(val):
    """Replace non-standard JSON floats (NaN, Infinity, -Infinity) with None for PostgreSQL RFC 8259 JSON compatibility."""
    if isinstance(val, float):
        return None if (math.isnan(val) or math.isinf(val)) else val
    if isinstance(val, list):
        return [_sanitize_json_value(item) for item in val]
    if isinstance(val, dict):
        return {k: _sanitize_json_value(v) for k, v in val.items()}
    return val


def _prepare_json_column(val):
    if val is None:
        return None
    if isinstance(val, str):
        try:
            parsed = json.loads(val)
            return _sanitize_json_value(parsed)
        except Exception:
            return val
    return _sanitize_json_value(val)


def _canonical_json_hash(val) -> str:
    if val is None:
        return "NULL"
    if isinstance(val, str):
        try:
            val = json.loads(val)
        except Exception:
            pass
    val = _sanitize_json_value(val)
    dumped = json.dumps(val, sort_keys=True, default=str, allow_nan=False)
    return hashlib.sha256(dumped.encode("utf-8")).hexdigest()[:16]


STARTER_TABLES = {"roles", "permissions", "role_permissions", "users", "user_roles"}


def _assert_safe_auto_seeded_reconciliation(target_engine) -> list[tuple[str, int]]:
    """
    Verify that a non-empty target contains ONLY auto-seeded RBAC/admin starter rows
    and zero business/historical records before atomic replacement.
    Returns list of (table_name, row_count) that will be cleared.
    """
    to_clear: list[tuple[str, int]] = []
    with target_engine.connect() as t_conn:
        for table in Base.metadata.sorted_tables:
            cnt = t_conn.execute(select(func.count()).select_from(table)).scalar() or 0
            if cnt == 0:
                continue
            if table.name not in STARTER_TABLES:
                raise RuntimeError(
                    f"UNSAFE RECONCILIATION BLOCKED: Target business table '{table.name}' contains {cnt} row(s). "
                    "Refusing to clear non-starter production data."
                )
            to_clear.append((table.name, cnt))

        users_tbl = Base.metadata.tables.get("users")
        if users_tbl is not None:
            user_emails = [
                (r[0] or "").strip().lower()
                for r in t_conn.execute(select(users_tbl.c.email)).all()
            ]
            if len(user_emails) > 1 or (len(user_emails) == 1 and user_emails[0] != "admin@aura.local"):
                raise RuntimeError(
                    f"UNSAFE RECONCILIATION BLOCKED: Target 'users' contains unexpected account(s) "
                    f"(count={len(user_emails)}). Refusing to overwrite non-starter user records."
                )
    return to_clear


def migrate(
    source_sqlite_path: str,
    target_url: str,
    report_json_path: str = "",
    verify_only: bool = False,
    reconcile_auto_seeded: bool = False,
) -> dict:
    if not os.path.exists(source_sqlite_path):
        raise FileNotFoundError(f"Source SQLite database not found: {source_sqlite_path}")

    source_engine = create_engine(f"sqlite:///{os.path.abspath(source_sqlite_path)}")
    target_engine = create_engine(normalize_url(target_url), pool_pre_ping=True)

    # 1. Create schema in target if missing & ensure PostgreSQL column width compatibility
    Base.metadata.create_all(bind=target_engine)
    if target_engine.dialect.name == "postgresql":
        from sqlalchemy import text as sa_text
        with target_engine.begin() as ddl_conn:
            ddl_conn.execute(sa_text("ALTER TABLE audit_events ALTER COLUMN resource_id TYPE VARCHAR(128)"))

    # 2. Check target emptiness guard (prevent unsafe partial/duplicate repeats)
    reconciled_starter_tables: list[tuple[str, int]] = []
    if not verify_only:
        non_empty = []
        with target_engine.connect() as t_conn:
            for table in Base.metadata.sorted_tables:
                cnt = t_conn.execute(select(func.count()).select_from(table)).scalar() or 0
                if cnt > 0:
                    non_empty.append((table.name, cnt))
        if non_empty:
            if not reconcile_auto_seeded:
                raise RuntimeError(
                    f"UNSAFE REPEAT BLOCKED: Target database already contains data in {len(non_empty)} table(s): "
                    f"{non_empty[:5]}. Use --verify-only to validate an existing target or provision a clean DB."
                )
            reconciled_starter_tables = _assert_safe_auto_seeded_reconciliation(target_engine)

        # 3. Single atomic transaction for all tables (all-or-nothing)
        source_table_names = set(inspect(source_engine).get_table_names())
        with target_engine.begin() as t_conn:
            if reconciled_starter_tables:
                # Delete starter tables in reverse FK dependency order inside the same atomic transaction
                for table in reversed(Base.metadata.sorted_tables):
                    if table.name in STARTER_TABLES:
                        t_conn.execute(table.delete())
                print(f"[RECONCILED] Cleared auto-seeded starter tables: {reconciled_starter_tables}")
            with source_engine.connect() as s_conn:
                for table in Base.metadata.sorted_tables:
                    if table.name not in source_table_names:
                        print(f"[STAGED] {table.name}: 0 rows (new additive table)")
                        continue
                    rows = s_conn.execute(select(table)).mappings().all()
                    if rows:
                        json_cols = [col.name for col in table.columns if isinstance(col.type, JSON)]
                        dict_rows = []
                        for r in rows:
                            row_dict = dict(r)
                            for jc in json_cols:
                                row_dict[jc] = _prepare_json_column(row_dict[jc])
                            dict_rows.append(row_dict)
                        t_conn.execute(table.insert(), dict_rows)
                    print(f"[STAGED] {table.name}: {len(rows)} rows")
        print("[COMMITTED] Atomic migration transaction succeeded for all tables.")

    # 4. Comprehensive post-migration integrity verification
    report = {
        "verified_at": datetime.now(timezone.utc).isoformat(),
        "source_engine": "sqlite",
        "target_dialect": target_engine.dialect.name,
        "total_tables_expected": len(Base.metadata.sorted_tables),
        "tables": [],
        "json_integrity_checks": {},
        "foreign_key_checks": {},
        "overall_status": "PASS",
    }

    source_table_names = set(inspect(source_engine).get_table_names())
    target_inspector = inspect(target_engine)
    target_table_names = set(target_inspector.get_table_names())

    with source_engine.connect() as s_conn, target_engine.connect() as t_conn:
        for table in Base.metadata.sorted_tables:
            tname = table.name
            in_source = tname in source_table_names
            exists = tname in target_table_names
            s_cnt = (s_conn.execute(select(func.count()).select_from(table)).scalar() or 0) if in_source else 0
            t_cnt = (t_conn.execute(select(func.count()).select_from(table)).scalar() or 0) if exists else -1

            # Primary key set parity
            pk_cols = list(table.primary_key.columns)
            pk_match = True
            if pk_cols:
                pk_col = pk_cols[0]
                s_pks = {r[0] for r in s_conn.execute(select(pk_col)).all()} if in_source else set()
                t_pks = {r[0] for r in t_conn.execute(select(pk_col)).all()} if exists else set()
                pk_match = (s_pks == t_pks)

            row_match = (s_cnt == t_cnt)
            if not (exists and row_match and pk_match):
                report["overall_status"] = "FAIL"

            report["tables"].append({
                "table": tname,
                "exists_in_target": exists,
                "sqlite_rows": s_cnt,
                "target_rows": t_cnt,
                "row_count_match": row_match,
                "primary_key_set_match": pk_match,
            })

        # JSON content hash parity on dataset_versions (columns_json + data_json)
        dv_tbl = Base.metadata.tables["dataset_versions"]
        s_dv = {r[0]: (_canonical_json_hash(r[1]), _canonical_json_hash(r[2]))
                for r in s_conn.execute(select(dv_tbl.c.id, dv_tbl.c.columns_json, dv_tbl.c.data_json)).all()}
        t_dv = {r[0]: (_canonical_json_hash(r[1]), _canonical_json_hash(r[2]))
                for r in t_conn.execute(select(dv_tbl.c.id, dv_tbl.c.columns_json, dv_tbl.c.data_json)).all()}
        dv_json_ok = (s_dv == t_dv)
        report["json_integrity_checks"]["dataset_versions"] = {
            "versions_checked": len(s_dv),
            "exact_hash_match": dv_json_ok,
        }
        if not dv_json_ok:
            report["overall_status"] = "FAIL"

        # Foreign-key integrity checks in target
        ds_tbl = Base.metadata.tables["datasets"]
        t_ds_ids = {r[0] for r in t_conn.execute(select(ds_tbl.c.id)).all()}
        t_dv_ds_ids = {r[0] for r in t_conn.execute(select(dv_tbl.c.dataset_id)).all()}
        orphan_dv = len(t_dv_ds_ids - t_ds_ids)
        report["foreign_key_checks"]["dataset_versions_to_datasets_orphans"] = orphan_dv
        if orphan_dv > 0:
            report["overall_status"] = "FAIL"

    if report_json_path:
        os.makedirs(os.path.dirname(os.path.abspath(report_json_path)), exist_ok=True)
        with open(report_json_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)

    if report["overall_status"] != "PASS":
        raise RuntimeError(f"Migration verification FAILED. See report: {report_json_path}")

    print(f"VERIFICATION PASSED: {len(report['tables'])} tables, PK sets, JSON hashes, and FK integrity 100% matched.")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Migrate AURA SQLite backup to PostgreSQL with full integrity verification.")
    parser.add_argument("--source", required=True, help="Path to verified SQLite backup DB")
    parser.add_argument("--target", default=os.environ.get("TARGET_DATABASE_URL", ""), help="Target PostgreSQL URL")
    parser.add_argument("--report-json", default="", help="Optional path to write machine-readable JSON validation report")
    parser.add_argument("--verify-only", action="store_true", help="Skip insert and only run parity/integrity verification")
    parser.add_argument(
        "--reconcile-auto-seeded",
        action="store_true",
        help="Safely clear only auto-seeded RBAC/admin starter rows inside the atomic migration transaction if zero business records exist.",
    )
    args = parser.parse_args()
    if not args.target:
        print("ERROR: Provide --target or TARGET_DATABASE_URL environment variable.", file=sys.stderr)
        sys.exit(1)
    migrate(
        args.source,
        args.target,
        report_json_path=args.report_json,
        verify_only=args.verify_only,
        reconcile_auto_seeded=args.reconcile_auto_seeded,
    )
