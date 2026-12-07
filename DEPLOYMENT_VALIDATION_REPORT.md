# AURA M13 — Deployment Validation Report ($0/month Architecture)

**Date**: December 7, 2026  
**Repository**: `https://github.com/tejdeepreddy37/AURA` (`main`)  
**Target Architecture**: Vercel Hobby (\$0/mo) + Render Free (\$0/mo) + Neon Free PostgreSQL (\$0/mo)

---

## 1. Completed & Locally Verified Checks

- **Backend Regression Suite (`pytest backend/tests/ -q`)**: **440 passed** (0 failures), including:
  - M13 persistence & completeness suite (`test_mission13_persistence_and_completeness.py`: 5/5 passed).
  - Auth, RBAC, M3–M12 analytical, SQL sandbox, and continuous intelligence suites.
- **Root Integration Suite (`pytest tests/ -q`)**: **49 passed** (0 failures).
- **Frontend Production Build (`npm run build`)**: `tsc -b && vite build` succeeded in `948ms` (0 TypeScript errors).
- **Startup Migration**: Verified `app.main` startup automatically creates `analytical_investigation_records` on an existing 23-table SQLite database (`aura_pre_m13_backup.db`).
- **Migration Parity & Safety Guard**: Verified `backend/scripts/migrate_sqlite_to_postgres.py` transfers all 24 tables in a single atomic transaction, checks PK sets + JSON SHA-256 hashes + FK integrity, and aborts (`UNSAFE REPEAT BLOCKED`) on non-empty target DBs.
- **Dataset Completeness**: Legacy partial dataset `dsv_59b60be4deca` (`100` of `354` rows available) is explicitly flagged `PARTIAL` in API responses, `DecisionBrief` caveats, `EvidenceItem.limitations`, and `DatasetsView.tsx` UI without fabricating missing rows.
- **Public Repository Security Audit**: Zero `.env`, `.db*`, `vault/`, `scratch/`, `.chrome_tmp*`, or literal JWT/secret tokens in Git history.

---

## 2. Acceptance Criteria Status

| Criterion | Status | Evidence / Blocker |
|---|---|---|
| Public GitHub repository & clean history | **PASS** | Published to `https://github.com/tejdeepreddy37/AURA` (`main`). |
| No secrets or databases in Git | **PASS** | Verified `.gitignore` exclusions & content scan. |
| Zero-cost deployment configs (`$0/mo`) | **PASS** | `render.yaml` (`plan: free`, no paid disk) & `frontend/vercel.json` verified. |
| Neon Free PostgreSQL provisioned & migrated | **BLOCKED** | External Neon account authorization required (`neonctl` not installed/authenticated). |
| Render Free backend deployed & healthy | **BLOCKED** | External Render account authorization required (`render` CLI not installed/authenticated). |
| Vercel Hobby frontend deployed & wired | **BLOCKED** | External Vercel account authorization required (`vercel` CLI not installed/authenticated). |
| Live HTTPS, CORS, auth, RBAC, restart tests | **NOT TESTED** | Blocked pending Neon, Render, and Vercel external provisioning. |

---

## 3. Free-Tier Operational Limits & Billing Protections
- **Neon Free (\$0/mo)**: 1 GB storage (~4.66 MB used), 100 CU-hours/mo, scales to zero after 5 min idle, no 30-day expiration, suspends compute on CU exhaustion without automatic charges.
- **Render Free (\$0/mo)**: 512 MB RAM, 750 instance hrs/mo, 5 GB egress/mo, spins down after 15 min idle (30–60s cold start), ephemeral local disk (all persistent records live in Neon PostgreSQL).
- **Vercel Hobby (\$0/mo)**: 100 GB Fast Data Transfer/mo, no automatic overage billing (pauses on quota until cycle reset).
