# AURA Zero-Cost Deployment Architecture ($0/month)

## 1. System Topology

```
[ Teammate Browser (HTTPS) ]
          │
          ▼
[ Vercel Hobby Frontend (React + Vite + TypeScript) — $0/mo ]
  - Root Directory: frontend
  - Build: npm run build -> dist/
  - SPA Fallback: frontend/vercel.json
  - API Base URL: import.meta.env.VITE_API_BASE_URL
          │
          │ HTTPS REST (/api/v1/*) + CORS Allowlist
          ▼
[ Render Free Web Service (FastAPI + Uvicorn, --workers 1) — $0/mo ]
  - Start: PYTHONPATH=backend uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1
  - Health: GET /health, GET /ready
  - Auth: JWT Bearer + RBAC + Strict Production Secret Validation
  - Ephemeral local scratch: /tmp/aura_vault, /tmp/aura_investigations
          │
          │ TLS PostgreSQL Connection (pool_pre_ping=True)
          ▼
[ Neon Free PostgreSQL (Serverless Postgres, 1 GB storage) — $0/mo ]
  - All 23 AURA tables migrated from aura.db
  - All 30 dataset_versions include full data_json in PostgreSQL
  - Analytical SQL sandbox (M11) still runs in isolated :memory: SQLite
```

---

## 2. Free-Tier Limits & Tradeoffs (Documented Honestly)

| Component | Provider & Tier | Monthly Cost | Key Limits & Behavior |
|---|---|---|---|
| **Frontend** | Vercel Hobby | **$0/mo** | 100 GB bandwidth, automatic HTTPS, global CDN, SPA rewrites. |
| **Backend** | Render Free | **$0/mo** | 512 MB RAM, 750 instance hrs/mo, 5 GB egress/mo, **spins down after 15 min inactivity** (30–60s cold start). Ephemeral local disk. |
| **Database** | Neon Free PostgreSQL | **$0/mo** | **1 GB storage** (AURA DB is ~5 MB), **100 CU-hours/mo**, scales to zero after 5 min idle (~1s wake), **no 30-day expiration**. |

---

## 3. Canonical Invariants Preserved
- **5 Canonical Agents**: `ORCHESTRATOR`, `DATA_INTELLIGENCE`, `ANALYSIS_MODEL_INTELLIGENCE`, `REASONING_DECISION`, `EVIDENCE_OUTCOME`.
- **6 Canonical Workflow Stages**: Data Intelligence -> Discovery & Exploration -> Investigation Planning -> Analytical Investigation -> Evidence & Validation -> Intelligence Synthesis.
- **SQLite Dev Compatibility**: `backend/app/core/database.py` automatically detects `sqlite://` vs `postgresql://` so local tests and dev continue working without changes.
