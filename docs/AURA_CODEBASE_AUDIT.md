# AURA — Codebase & Redundancy Audit

## 1. Repository Baseline
- **Branch:** `main` (production baseline `6ec3ab7d27a705e8b610fc7c7c42323e2f501b3e`)
- **Backend:** FastAPI + SQLAlchemy (`backend/app/`) — PostgreSQL (Neon) in production, SQLite in local dev/test.
- **Frontend:** React 19 + TypeScript + Vite + Tailwind + TanStack Query + Recharts (`frontend/src/`).

## 2. Active vs. Dormant Backend Modules
### Mounted API Routers (`backend/app/api/v1/api.py`)
- `auth.py` (`/auth`), `governance.py` (`/governance`), `sessions.py` (`/sessions`), `agents.py` (`/agents`), `analytics.py` (`/analytics`), `integrations.py` (`/integrations`), `investigations.py` (`/investigations`), `relational.py` (`/relational`), `continuous_intelligence.py` (`/continuous-intelligence`).

### Redundant / Unused / Dormant Backend Entities
| Entity | What It Does | Referenced By | Unique Functionality? | Used in Prod? | Recommendation |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `backend/app/services/csv_analytics_service.py` | Legacy CSV-only analytics helper | Zero imports across repo | No (superseded by `DatasetService` + `AnalyticsService`) | No | Safe to archive/remove in future cleanup |
| `backend/app/api/v1/incident.py` | Legacy banking incident & simulation endpoints | Not mounted in `api.py` | Legacy demo only | No | Keep unmounted or archive after confirming no external consumers |
| `backend/app/services/simulation/*` (6 files) & `governance_gate.py` | Attacker/banking sandbox simulation | Only `incident.py` & legacy tests | Legacy demo only | No | Keep isolated for test compatibility until formal deprecation |
| 4 legacy agents (`behavioral_evidence_agent.py`, `change_provenance_agent.py`, `mission_recovery_coordinator.py`, `response_planner.py`) | Incident-response simulation agents | Only `incident.py` & each other | Legacy demo only | No | Excluded from `AgentRegistry`; keep separate from 5 canonical agents |
| `backend/app/models/incident.py` | 5 incident/telemetry tables | `models/__init__.py`, `incident.py`, DB migrations | Preserved for historical `aura.db` / Neon parity | Historical rows preserved | **Do not drop** (preserve existing DB schema & records) |

## 3. Active vs. Redundant Frontend Views & Assets
`Sidebar.tsx` exposes **6 active workspaces**: `overview` (`OverviewLandingView`), `investigation` (`InvestigationStudioView`), `datasets` (`DatasetsView`), `dashboard` (`DashboardView`), `reports` (`ReportsView`), and `governance` (`GovernanceView`).

| Category | Files | Status / Recommendation |
| :--- | :--- | :--- |
| **Unused views (0 imports)** | `AgentStudioView.tsx`, `CleaningView.tsx`, `DashboardPlaceholderView.tsx`, `ModelsView.tsx` | Superseded by `InvestigationStudioView`, `DatasetsView`, `DashboardView`. Safe to remove after owner sign-off. |
| **Unused components (0 imports)** | `ArchitectureDiagram.tsx`, `HeroPanel.tsx` | Safe to remove after owner sign-off. |
| **Legacy incident views (in `App.tsx`, unreachable from `Sidebar.tsx`)** | `LiveIncidentDemoView.tsx`, `IncidentsView.tsx`, `IncidentDetailView.tsx`, `ResponseApprovalsView.tsx`, `RecoveryVerificationView.tsx`, `SimulationLabView.tsx`, `ScenarioWorkflowView.tsx`, `InvestigationsView.tsx`, `RecoveryTasksView.tsx`, `MissionCoordinatorView.tsx`, `EvidenceAgentView.tsx`, `ProvenanceAgentView.tsx`, `ResponsePlannerView.tsx`, `IntegrationsView.tsx` | Lazy-load or keep unreachable from sidebar to avoid bloating the initial JS bundle (~1.39 MB). |
| **Stale image assets (`frontend/src/assets/`)** | `flag_crop.png`, `header_crop.png`, `test_bank_text_3x.png`, `domain_cards_*.png`, `building_*.png`, `card_*.png`, `bank_*.png`, `edu_*.png`, `hosp_*.png`, `clean_*.png`, `target_left_panel.png`, `hero.png` | ~25 unreferenced PNGs (~2.5 MB on disk). Vite already excludes unimported assets from `dist/`, so they do not affect bundle size, but can be cleaned up later. |

## 4. Confirmed Production Defects Found During Audit
1. **P0 — Dataset Ingestion `Timestamp` JSON Serialization Failure:** `DatasetService.register_dataset` and `save_derived_version` passed raw `df.to_dict(orient="records")` (containing `pandas.Timestamp`, `NaT`, `NaN`, NumPy scalars) directly into SQLAlchemy `JSON` columns (`data_json`, `summary_json`, `lineage_metadata_json`). **Fixed locally** via `backend/app/core/json_utils.py`.
2. **Frontend Initial Bundle Size:** `App.tsx` eagerly imported all 28+ views (including legacy views and Recharts-heavy dashboards), producing a `1,393.98 kB` single JS chunk. Addressed in the performance optimization phase via route-level `React.lazy` code-splitting.
