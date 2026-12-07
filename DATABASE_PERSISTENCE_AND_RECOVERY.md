# AURA Database Persistence & Recovery Strategy

## 1. Pre-Deployment Database Inventory (`aura.db`)
- **Database Engine**: SQLite 3 (WAL mode enabled via `PRAGMA journal_mode=WAL`, `PRAGMA foreign_keys=ON`).
- **Local Path**: `/Users/ptejdeepreddy/.gemini/antigravity/scratch/aura-ai/aura.db`
- **Verified Pre-M13 Backup**: `aura_pre_m13_backup.db` (4,886,528 bytes, created via `sqlite3.Connection.backup()`).
- **Total Tables**: 23

| Table Name | Record Count |
|---|---|
| `action_execution_records` | 17 |
| `audit_events` | 764 |
| `auth_rate_limits` | 7 |
| `continuous_intelligence_evaluations` | 0 |
| `dataset_versions` | 30 |
| `datasets` | 18 |
| `email_verification_tokens` | 0 |
| `incident_evidence_records` | 166 |
| `incident_records` | 32 |
| `intelligence_alerts` | 0 |
| `investigation_reopening_decisions` | 0 |
| `monitoring_targets` | 0 |
| `otp_records` | 7 |
| `password_reset_tokens` | 0 |
| `permissions` | 4 |
| `recovery_verification_records` | 14 |
| `resource_permissions` | 0 |
| `role_permissions` | 11 |
| `roles` | 5 |
| `sessions` | 522 |
| `telemetry_observation_records` | 164 |
| `user_roles` | 20 |
| `users` | 20 |

---

## 2. Hosting Evaluation: Option A (Persistent SQLite) vs. Option B (Managed PostgreSQL)

### Option A — Persistent SQLite on Mounted Disk (Selected for Initial Team Evaluation)
- **Why Suitable**: AURA already uses SQLite WAL mode, JSON columns, and single-node in-memory caches (`DatasetService._DATAFRAME_CACHE`, `InvestigationService._ACTIVE_INVESTIGATIONS`, `RelationalCollectionService._REGISTRY`).
- **Mandatory Constraints**:
  1. Single backend instance (`--workers 1`) to avoid multi-process SQLite lock contention and split in-memory caches.
  2. Persistent mounted disk (`/var/data`) outside the ephemeral container directory (`DATABASE_URL=sqlite:////var/data/aura.db`).
  3. Co-located persistent vault (`/var/data/vault` and `/var/data/investigations`).

### Option B — Managed PostgreSQL (Deferred Future Scale Path)
- **When Needed**: Multi-instance horizontal scaling or high concurrent write volume.
- **Migration Prerequisites (Not Executed Without Approval)**:
  - Convert SQLite `PRAGMA journal_mode=WAL` / `PRAGMA foreign_keys=ON` listener in `backend/app/core/database.py` to dialect-conditional hooks.
  - Externalize in-memory service caches (`_DATAFRAME_CACHE`, `_ACTIVE_INVESTIGATIONS`, `_REGISTRY`) to Redis/DB.
  - Perform schema & data migration using Alembic + verified row-count parity checks.

---

## 3. Backup, Transfer & Restore Procedure

### Creating a Safe Local Snapshot
Never copy `aura.db` while ignoring `-wal` and `-shm` files; use SQLite's online backup API:
```bash
python3 -c "
import sqlite3
src = sqlite3.connect('aura.db')
dst = sqlite3.connect('aura_snapshot.db')
src.backup(dst)
dst.close(); src.close()
"
```

### Transferring to Render Persistent Disk (Owner-Authorized)
1. Provision the Render service with the `/var/data` disk (`render.yaml`).
2. Upload `aura_snapshot.db` to `/var/data/aura.db` via Render Shell / SSH / secure object transfer, and upload `vault/` contents to `/var/data/vault/`.
3. Restart the Render service and verify `/ready` returns `{"status": "ready", "database": "connected"}` and all 23 table counts match the pre-deployment baseline.
