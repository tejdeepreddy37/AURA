#!/usr/bin/env python3
"""
AURA Demo & Test Data Inventory and Backup Utility
Non-destructive tool to inventory datasets, reports, and audit events,
and provide safe, opt-in timestamped backups.
"""
import os
import sys
import json
import shutil
import sqlite3
import argparse
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "aura.db"
VAULT_DIR = ROOT_DIR / "vault"
VAULT_REPORTS = VAULT_DIR / "reports"
VAULT_DATASETS = VAULT_DIR / "datasets"
BACKUPS_DIR = ROOT_DIR / "backups"

DEMO_DATASET_NAMES = {
    "customer churn & retention analytics",
    "saas customer churn",
    "churn.csv",
    "healthcare patient readmission",
    "financial risk portfolio",
}

LEGACY_CYBER_EVENT_TYPES = {
    "ATTACKER_SCENARIO_STARTED",
    "ATTACKER_SCENARIO_STEP",
    "CREDENTIAL_EXPOSURE_DETECTED",
    "LEDGER_IMPACT_RECORDED",
    "UNAUTHORIZED_TRANSACTION_DETECTED",
    "RECOVERY_VERIFICATION_COMPLETED",
}


def inventory_datasets():
    if not DB_PATH.exists():
        return []

    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='datasets'")
    if not cur.fetchone():
        conn.close()
        return []

    cur.execute("""
        SELECT d.id, d.name, d.filename, d.file_type, d.file_size_bytes,
               d.current_version_id, count(v.id) as version_count,
               max(v.row_count) as row_count, max(v.column_count) as column_count,
               d.created_at
        FROM datasets d
        LEFT JOIN dataset_versions v ON d.id = v.dataset_id
        GROUP BY d.id
    """)
    rows = cur.fetchall()
    conn.close()

    items = []
    for r in rows:
        name_lower = (r["name"] or "").strip().lower()
        fn_lower = (r["filename"] or "").strip().lower()

        if any(d in name_lower or d in fn_lower for d in DEMO_DATASET_NAMES):
            category = "CONFIRMED_DEMO"
        elif name_lower.startswith("test") or fn_lower.startswith("test") or "mock" in name_lower or "scores.csv" in fn_lower:
            category = "CONFIRMED_TEST"
        else:
            category = "UNCERTAIN"

        items.append({
            "id": r["id"],
            "name": r["name"],
            "filename": r["filename"],
            "category": category,
            "row_count": r["row_count"],
            "column_count": r["column_count"],
            "version_count": r["version_count"],
            "created_at": r["created_at"],
        })
    return items


def inventory_reports():
    if not VAULT_REPORTS.exists():
        return []

    reports = []
    for fname in sorted(os.listdir(str(VAULT_REPORTS))):
        if not fname.endswith(".json"):
            continue
        fpath = VAULT_REPORTS / fname
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                data = json.load(f)
            title = data.get("title", "")
            title_lower = title.lower()
            obj = data.get("objective", "")
            if "churn" in title_lower or "churn" in obj.lower() or "executive" in title_lower:
                category = "CONFIRMED_DEMO"
            elif "test" in title_lower or "test" in obj.lower() or "mock" in title_lower:
                category = "CONFIRMED_TEST"
            else:
                category = "UNCERTAIN"

            reports.append({
                "filename": fname,
                "report_id": data.get("report_id", fname.replace(".json", "")),
                "title": title,
                "category": category,
                "generated_at": data.get("generated_at"),
                "sha256": data.get("document_sha256_seal", "")[:12] + "...",
            })
        except Exception:
            continue
    return reports


def inventory_audit_events():
    if not DB_PATH.exists():
        return {}

    conn = sqlite3.connect(str(DB_PATH))
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='audit_events'")
    if not cur.fetchone():
        conn.close()
        return {}

    cur.execute("SELECT event_type, count(*) FROM audit_events GROUP BY event_type")
    rows = cur.fetchall()
    conn.close()

    summary = {"operational_security": 0, "legacy_cyber": 0, "other": 0, "breakdown": {}}
    for evt_type, count in rows:
        summary["breakdown"][evt_type] = count
        if evt_type in LEGACY_CYBER_EVENT_TYPES:
            summary["legacy_cyber"] += count
        else:
            summary["operational_security"] += count
    return summary


def create_backup():
    BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_path = BACKUPS_DIR / f"aura_backup_{ts}"
    backup_path.mkdir(parents=True, exist_ok=True)

    print(f"\n[BACKUP] Creating timestamped backup at: {backup_path}")

    # Backup SQLite DB
    if DB_PATH.exists():
        shutil.copy2(DB_PATH, backup_path / "aura.db")
        print(f"  - Backed up {DB_PATH.name} ({DB_PATH.stat().st_size:,} bytes)")

    # Backup Vault
    if VAULT_DIR.exists():
        shutil.copytree(VAULT_DIR, backup_path / "vault", dirs_exist_ok=True)
        num_reports = len(list(VAULT_REPORTS.glob("*.json"))) if VAULT_REPORTS.exists() else 0
        num_datasets = len(list(VAULT_DATASETS.glob("*.parquet"))) if VAULT_DATASETS.exists() else 0
        print(f"  - Backed up vault/ ({num_reports} reports, {num_datasets} parquet datasets)")

    print(f"[BACKUP SUCCESS] Clean snapshot saved to: {backup_path}\n")
    return backup_path


def main():
    parser = argparse.ArgumentParser(description="AURA Demo & Test Data Inventory Utility")
    parser.add_argument("--backup", action="store_true", help="Create an immutable timestamped backup of aura.db and vault/")
    args = parser.parse_args()

    print("=" * 70)
    print("AURA ASSET & DATA INTEGRITY INVENTORY")
    print("=" * 70)

    if args.backup:
        create_backup()

    datasets = inventory_datasets()
    print(f"\n1. DATASETS INVENTORY ({len(datasets)} records in aura.db):")
    print(f"{'Category':<16} | {'Name':<32} | {'Rows':<8} | {'Versions':<8}")
    print("-" * 70)
    for d in datasets:
        print(f"{d['category']:<16} | {d['name'][:30]:<32} | {str(d['row_count']):<8} | {str(d['version_count']):<8}")

    reports = inventory_reports()
    print(f"\n2. REPORTS INVENTORY ({len(reports)} sealed artifacts in vault/reports/):")
    print(f"{'Category':<16} | {'Report ID':<16} | {'Title':<30}")
    print("-" * 70)
    for r in reports[:10]:
        print(f"{r['category']:<16} | {r['report_id']:<16} | {r['title'][:28]:<30}")
    if len(reports) > 10:
        print(f"  ... and {len(reports) - 10} more reports")

    audit_summary = inventory_audit_events()
    print("\n3. AUDIT EVENTS INVENTORY:")
    print(f"  - Operational & Security Events: {audit_summary.get('operational_security', 0):,}")
    print(f"  - Archived Cyber Scenarios:     {audit_summary.get('legacy_cyber', 0):,}")
    print("  - Event Types:")
    for evt, cnt in sorted(audit_summary.get("breakdown", {}).items(), key=lambda x: -x[1]):
        tag = "[ARCHIVED CYBER]" if evt in LEGACY_CYBER_EVENT_TYPES else "[OPERATIONAL]"
        print(f"    * {evt:<36} {cnt:>4} {tag}")

    print("\n" + "=" * 70)
    print("Note: Run with '--backup' to create a non-destructive timestamped archive.")
    print("=" * 70)


if __name__ == "__main__":
    main()
