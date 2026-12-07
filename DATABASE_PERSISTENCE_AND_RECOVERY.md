# AURA Database Persistence & Migration Guide ($0/mo Neon PostgreSQL)

## 1. Source Database Inventory (`aura_pre_m13_backup.db`)
- **Backup Integrity**: `PRAGMA integrity_check` = `ok` (`4,886,528` bytes, 23 tables).
- **Dataset Versions**: `30` versions (`29` referenced Parquet files, `30/30` versions have `data_json` persisted inside the database).
- **Bundle Size**: `5.2 MB` total — fits comfortably within Neon Free's **1 GB** PostgreSQL storage limit (`~0.5%` utilization).

---

## 2. Why Neon Free PostgreSQL Was Selected
- **Render Free Local Disk**: Ephemeral — wiped on every restart/sleep. Unsuitable for `aura.db`.
- **Render Free PostgreSQL**: Expires after **30 days** — unsuitable for preserving AURA's historical records.
- **Supabase Free PostgreSQL**: 500 MB limit and auto-pauses after 7 days of inactivity.
- **Neon Free PostgreSQL**: **1 GB** storage, **100 CU-hours/month**, **no 30-day expiration**, scales to zero cleanly (`pool_pre_ping=True` in `database.py`).

---

## 3. Safe Migration Procedure (`aura_pre_m13_backup.db` -> Neon PostgreSQL)
1. Create a free Neon project at `https://console.neon.tech` and copy the PostgreSQL connection string (`postgresql://...`).
2. Run the non-destructive migration script locally against the verified backup:
   ```bash
   TARGET_DATABASE_URL="postgresql://..." PYTHONPATH=backend backend/venv/bin/python3 \
     backend/scripts/migrate_sqlite_to_postgres.py \
     --source /Users/ptejdeepreddy/.gemini/antigravity/brain/aa330ca1-ecc7-4429-9d5c-90b178a34d68/scratch/aura_pre_m13_backup.db
   ```
3. The script creates all 23 tables, inserts rows in topological foreign-key order, and verifies **100% row-count parity** across every table.
4. Original `aura.db` and `aura_pre_m13_backup.db` remain untouched as offline recovery sources.
