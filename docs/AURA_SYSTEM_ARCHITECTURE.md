# AURA — System Architecture

## 1. High-Level Architecture
AURA is structured as a decoupled full-stack analytical platform:
- **Frontend (`frontend/`):** React 19 + TypeScript + Vite SPA hosted on Vercel (`https://aura-iota-lemon-42.vercel.app`), communicating over HTTPS with the FastAPI backend (`VITE_API_BASE_URL`).
- **Backend (`backend/`):** FastAPI + SQLAlchemy application hosted on Render (`https://aura-ai-api-wk0p.onrender.com`).
- **Database & Storage:** PostgreSQL (Neon) in production / SQLite in local development for relational metadata, `data_json`, `summary_json`, `lineage_metadata_json`, investigation records, continuous intelligence, auth, and audit logs; Parquet files in `vault/datasets/` when local disk is available.

```mermaid
flowchart LR
    U["User Browser (React + Vite SPA)"] -->|"HTTPS + JWT Bearer / HttpOnly Reset Cookie"| API["FastAPI API Gateway (/api/v1)"]
    API --> AUTH["Auth & RBAC (auth_service, governance)"]
    API --> DATA["Dataset & Profiling (DatasetService, ProfilerService, DatasetIntelligenceService)"]
    API --> INV["Investigation & Workflow (InvestigationService, WorkflowEngineService)"]
    API --> AGENTS["5 Canonical Agents (AgentRegistry / OrchestratorAgent)"]
    API --> SQL["Relational & Continuous Intelligence (SQLEngine, ChangeDetection)"]
    DATA --> DB[("PostgreSQL / SQLite (24+ Tables)")]
    INV --> DB
    AUTH --> DB
    SQL --> DB
    DATA --> PQ["Parquet Vault (optional local cache)"]
```

## 2. Core Data Flow
1. **Ingestion:** User uploads `.csv` or `.xlsx`/`.xls` -> `DatasetService.load_content_to_dataframe()` -> `normalize_for_json()` -> strict JSON validation -> `Dataset` + `DatasetVersion` committed atomically.
2. **Intelligence & Discovery:** `DatasetIntelligenceService` + `DiscoveryIntelligenceEngine` inspect schema, quality, and candidate opportunities.
3. **Planning & Adaptive Execution:** `QuestionUnderstandingService` -> `AnalyticalPlanningService` (DAG) -> `AdaptiveInvestigationEngine` + `AnalyticsService` / `MLService` -> `WorkflowEngineService` builds the 6-stage `WorkflowInvestigationView`.
4. **Evidence & Audit:** Claims are checked against computed outputs (`EvidenceOutcomeAgent`, `ResultValidationService`), persisted in `AnalyticalInvestigationRecord`, and logged via `AuditService`.
