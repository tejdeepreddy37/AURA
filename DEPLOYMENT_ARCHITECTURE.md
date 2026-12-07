# AURA Deployment Architecture Report (Phase 2 Audit)

## 1. System Topology

```
[ Teammate Browser (HTTPS) ]
          │
          ▼
[ Vercel Frontend (React + Vite + TypeScript) ]
  - Root Directory: frontend
  - Build: npm run build -> dist/
  - SPA Fallback: frontend/vercel.json
  - API Base URL: import.meta.env.VITE_API_BASE_URL
          │
          │ HTTPS REST (/api/v1/*) + CORS Allowlist
          ▼
[ Render Web Service (FastAPI + Uvicorn, --workers 1) ]
  - Start: PYTHONPATH=backend uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1
  - Health: GET /health, GET /ready
  - Auth: JWT Bearer + RBAC + Strict Production Secret Validation
          │
          ▼
[ Render Persistent Disk (/var/data) ]
  - /var/data/aura.db (SQLite WAL mode, 23 tables)
  - /var/data/vault/ (Parquet datasets & reports)
  - /var/data/investigations/ (Persisted investigation JSONs)
```

---

## 2. Audit Findings & Production Adaptations

### 2.1 Frontend API Base URL & Proxy
- **Observed**: `frontend/src/services/api.ts` resolves `API_BASE = import.meta.env.VITE_API_BASE_URL || '/api/v1'`.
- **Development**: `frontend/vite.config.ts` proxies `/api` -> `http://127.0.0.1:8000`.
- **Production**: Set `VITE_API_BASE_URL=https://<backend-host>/api/v1` in Vercel. No localhost API calls occur in production.
- **Adjustment Applied**: Updated the fallback network error message in `frontend/src/services/api.ts` so it no longer references `http://127.0.0.1:8000`.

### 2.2 Backend CORS & Security
- **Observed**: `backend/app/main.py` configures `CORSMiddleware` using `settings.CORS_ORIGINS` with `allow_credentials=True`.
- **Adjustment Applied**: Added a Pydantic `field_validator` on `CORS_ORIGINS` in `backend/app/core/config.py` so operators can supply either a comma-separated string (`https://aura-ai.vercel.app`) or a JSON array.
- **Production Auth Hardening**: In `backend/app/core/config.py`, non-dev environments (`ENVIRONMENT=production`) now enforce:
  - `ALLOW_ANONYMOUS_ACCESS = False`
  - `ALLOW_PUBLIC_REGISTRATION = False`
  - Explicit `JWT_SECRET_KEY` (>= 32 chars, non-default)
  - Explicit, segregated `OTP_HMAC_SECRET` (>= 32 chars, non-default)

### 2.3 Registered API Route Prefixes (`backend/app/api/v1/api.py`)
- `/api/v1/auth`
- `/api/v1/governance`
- `/api/v1/sessions`
- `/api/v1/agents`
- `/api/v1/analytics`
- `/api/v1/integrations`
- `/api/v1/investigations`
- `/api/v1/relational`
- `/api/v1/continuous-intelligence`
- System probes at `/health` and `/ready`

### 2.4 Local Filesystem Assumptions Addressed
- `VAULT_DIR` / `VAULT_DATASETS_DIR` / `VAULT_REPORTS_DIR`: Configurable via `VAULT_DIR=/var/data/vault`.
- `InvestigationService.PERSISTENCE_DIR`: Updated to read `AURA_INVESTIGATIONS_DIR` or `<VAULT_DIR>/investigations` when `VAULT_DIR` is set, preventing investigation state loss across ephemeral container redeploys.
- **Relational SQL Sandbox (`M11`)**: Executes exclusively in ephemeral `sqlite3.connect(":memory:")` instances — never opens or exposes production `aura.db`.

### 2.5 Canonical Invariants Preserved
- **5 Canonical Agents**: `ORCHESTRATOR`, `DATA_INTELLIGENCE`, `ANALYSIS_MODEL_INTELLIGENCE`, `REASONING_DECISION`, `EVIDENCE_OUTCOME`.
- **6 Canonical Workflow Stages**: Data Intelligence -> Discovery & Exploration -> Investigation Planning -> Analytical Investigation -> Evidence & Validation -> Intelligence Synthesis.
