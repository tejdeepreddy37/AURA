# AURA — Investigation-First Architecture Map & Implementation Blueprint

**Document Version:** 1.0.0 (Stage 1 Architecture Inspection)  
**System Identity:** AURA (Agentic Unified Reasoning Assistance)  
**Project Root:** `/Users/ptejdeepreddy/.gemini/antigravity/scratch/aura-ai`  
**Inspection Date:** October 19, 2026  
**Status:** **STAGE 1 COMPLETE (INSPECTION & BLUEPRINT ONLY)**

---

## 1. Verified Project Structure

The project is an unpacked monolithic full-stack application structured into dedicated Python/FastAPI backend, React 19 frontend, persistent vaults, and isolated test suites:

```
/Users/ptejdeepreddy/.gemini/antigravity/scratch/aura-ai/
├── aura.db                              # Active SQLite database (users, datasets, versions, audit_events)
├── aura_test.db                         # Isolated test database (auto-created/cloned for pytest)
├── backend/
│   ├── alembic/                         # Database schema migrations
│   ├── app/
│   │   ├── api/v1/                      # FastAPI v1 REST routers
│   │   │   ├── agents.py                # Five-agent registry and /orchestrate route
│   │   │   ├── analytics.py             # Datasets, aggregations, profiling, ML, reports
│   │   │   ├── api.py                   # Central API v1 router mounting all sub-routers
│   │   │   ├── auth.py                  # JWT authentication, login, registration, recovery
│   │   │   ├── governance.py            # RBAC roles, permissions, audit logs ledger
│   │   │   ├── incident.py              # Operational / simulation incident management
│   │   │   ├── integrations.py          # Webhooks and external connector stubs
│   │   │   └── sessions.py              # Ephemeral analytical session management
│   │   ├── core/                        # Database configuration, auth dependencies, settings
│   │   ├── models/                      # SQLAlchemy physical schema models
│   │   │   ├── audit.py                 # AuditEvent model
│   │   │   ├── auth.py                  # User, Role, Permission, RolePermission, UserRole
│   │   │   ├── dataset.py               # Dataset, DatasetVersion
│   │   │   ├── incident.py              # Operational incident schemas
│   │   │   └── session.py               # Session model
│   │   ├── schemas/                     # Pydantic v2 validation contracts
│   │   │   ├── agent_execution.py       # AgentTaskStep, ExecutionPlan, QueryResponse
│   │   │   └── ...
│   │   └── services/                    # Deterministic backend computational engines
│   │       ├── agents/                  # The 5 canonical agents & runtime registry
│   │       │   ├── agent_registry.py    # Runtime singleton containing exactly 5 agents
│   │       │   ├── orchestrator_agent.py# Central meta-cognitive workflow coordinator
│   │       │   ├── data_intelligence_agent.py
│   │       │   ├── analysis_model_intelligence_agent.py
│   │       │   ├── reasoning_decision_agent.py
│   │       │   └── evidence_outcome_agent.py
│   │       ├── analytics_service.py     # Aggregations (row vs group), correlations, KPIs
│   │       ├── cleaning_service.py      # Non-destructive transformation recipes
│   │       ├── dataset_service.py       # Parquet vault reader/writer, SHA-256 calculator
│   │       ├── ml_service.py            # Train/test holdout evaluation, scikit-learn ML
│   │       └── profiler_service.py      # Data health scoring, 12-rule quality diagnostics
│   ├── tests/                           # Active regression test suite (221 passing tests)
│   │   └── conftest.py                  # Test isolation fixtures (redirects DB to aura_test.db and vault to vault_test/)
│   └── venv/                            # Python 3.14 virtual environment
├── frontend/
│   ├── src/
│   │   ├── App.tsx                      # Primary view router, state coordinator, auth shell
│   │   ├── components/                  # Shared components (Sidebar.tsx, Header.tsx)
│   │   ├── services/api.ts              # AuraApi client & typed request/response handlers
│   │   ├── types/index.ts               # TypeScript contract interfaces
│   │   └── views/                       # Specialized UI workspaces
│   │       ├── AgentStudioView.tsx      # Current 5-agent studio
│   │       ├── AuditLogsView.tsx        # Governance & audit ledger
│   │       ├── CleaningView.tsx         # Data cleaning & profiling
│   │       ├── DashboardView.tsx        # Power BI Canvas (supporting analytics)
│   │       ├── DatasetsView.tsx         # Dataset upload & listing
│   │       ├── ModelsView.tsx           # Predictive ML Studio
│   │       └── ReportsView.tsx          # Executive report viewer
│   ├── tests/                           # Node.js test runner unit suites (62 passing tests)
│   └── package.json                     # Vite + React 19 + TypeScript build configuration
├── vault/                               # Active file storage
│   ├── datasets/                        # Parquet version files (42,029 files)
│   └── reports/                         # Sealed executive reports (1,135 JSON & MD files)
├── backups/                             # Authoritative pre-verification backups
└── docs/                                # Project documentation
    └── demo_checklist.md                # Operator demonstration runbook
```

---

## 2. Current Request-to-Result Execution Flow

A user submitting an analytical request currently flows through one of two parallel mechanisms:

### Flow A: Direct Interactive Analytics (Canvas)
1. User loads `DashboardView.tsx`, which queries `GET /api/v1/analytics/datasets/{id}`.
2. `DatasetService.get_dataframe` reads the requested Parquet snapshot from `vault/datasets/`.
3. User picks dimension `x`, measure `y`, and function `agg_func`.
4. Browser calls `POST /api/v1/analytics/datasets/{id}/aggregate`.
5. `AnalyticsService.compute_aggregation` executes deterministically in pandas:
   - Computes dataset-level metrics before truncation (`total_groups`, `dataset_total`, `dataset_mean`).
   - Slices top $N$ (default 20) and computes slice-specific metrics (`top_n_sum`, `top_n_avg`).
6. UI renders Recharts bar/line chart and updates four summary KPI cards.

### Flow B: Natural-Language Agent Query (Agent Studio)
1. User enters natural language prompt in `AgentStudioView.tsx` or clicks a suggested query pill.
2. Browser calls `POST /api/v1/analytics/query` (or `POST /api/v1/agents/orchestrate`).
3. `OrchestratorAgent.execute_workflow` constructs a fixed-sequence `ExecutionPlan`:
   - Step 0: `ORCHESTRATOR` (`plan_workflow`) — classifies intent.
   - Step 1: `DATA_INTELLIGENCE` (`profile_dataset`) — profiles schema and quality.
   - Step 2: `DATA_INTELLIGENCE` (`audit_data_quality`) — checks cleaning candidates.
   - Step 3: `ANALYSIS_MODEL_INTELLIGENCE` (`compute_aggregations`) — runs grouped aggregation.
   - Step 4: `ANALYSIS_MODEL_INTELLIGENCE` (`train_model`) — trains model only if predictive intent is detected.
   - Step 5: `REASONING_DECISION` (`query_dataset`) — synthesizes natural language summary with caveats.
   - Step 6: `EVIDENCE_OUTCOME` (`verify_claims`) — audits claims against outputs and seals report with SHA-256 hash.
4. Response returns `QueryResponse` containing `answer`, `plan`, `data_points`, `model_summary`, and `evidence_verification`.

**Architectural Assessment:** While Flow B coordinates five agents, it currently executes a single-shot linear pass. It does not iteratively test hypotheses, evaluate intermediate evidence, select follow-up analyses, or formulate a structured 10-section Decision Brief.

---

## 3. Five-Agent Responsibility & Interface Matrix

Exactly five canonical agents are registered in `AgentRegistry` (`backend/app/services/agents/agent_registry.py`). Their identifiers, existing contracts, and mapped investigation roles are:

| Canonical Agent (`AgentIdentifier`) | Source Module & Class | Existing Methods / Tools | Current Recorded Output | Reusable Investigation Capabilities | Missing Capabilities to Add |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`ORCHESTRATOR`** | `orchestrator_agent.py`<br>`OrchestratorAgent` | `build_execution_plan`<br>`execute_workflow` | `ExecutionPlan`<br>`AgentTaskStep` | Intent classification, step timing, dependency resolution | Bounded adaptive loop, dynamic hypothesis tracking, stopping condition evaluation |
| **`DATA_INTELLIGENCE`** | `data_intelligence_agent.py`<br>`DataIntelligenceAgent` | `profile_data`<br>`recommend_cleaning`<br>`preview_transformations`<br>`execute_cleaning` | Dict with `quality_score_pct`, column profiles, outlier counts | Schema validation, missingness detection, anomaly diagnosis | Feasibility check assessing whether specific objective columns exist |
| **`ANALYSIS_MODEL_INTELLIGENCE`** | `analysis_model_intelligence_agent.py`<br>`AnalysisModelIntelligenceAgent` | `calculate_kpis`<br>`calculate_aggregation`<br>`calculate_correlations`<br>`recommend_charts`<br>`train_model` | Numerical matrices, aggregation slices, holdout metrics, feature importances | Bivariate correlations, group aggregations, scikit-learn holdout training | Statistical tests (e.g. difference in proportions, confidence intervals) |
| **`REASONING_DECISION`** | `reasoning_decision_agent.py`<br>`ReasoningDecisionAgent` | `interpret_query`<br>`synthesize_answer` | Dict with `answer`, `data_points`, `recommendations`, `caveats` | Query intent extraction, text synthesis, caveat formulation | Rigorous hypothesis status evaluation (`SUPPORTED`, `REFUTED`, `INCONCLUSIVE`) |
| **`EVIDENCE_OUTCOME`** | `evidence_outcome_agent.py`<br>`EvidenceOutcomeAgent` | `verify_claim_numerical_parity`<br>`verify_claims`<br>`validate_answer_claims`<br>`assemble_executive_report` | Dict with `validation_receipt`, `sha256_seal`, report artifact ID | Numerical parity auditing, cryptographic SHA-256 sealing, markdown report assembly | Standalone Decision Brief compilation and granular tolerance rules |

---

## 4. Dataset & Evidence Provenance Flow

```mermaid
sequenceDiagram
    participant UI as Frontend (Investigation Studio / Canvas)
    participant API as Analytics / Investigation API
    participant DS as DatasetService
    participant V as Parquet Vault (vault/datasets/)
    participant AMI as AnalysisModelIntelligenceAgent
    participant EO as EvidenceOutcomeAgent
    participant DB as SQLite (aura.db)

    UI->>API: Start Investigation (dataset_id, version_id, objective)
    API->>DS: get_dataframe(dataset_id, version_id)
    DS->>DB: Query DatasetVersion record
    DS->>V: Read Parquet file (e.g. ds_4cf9af8724c7_v2.parquet)
    DS-->>API: pd.DataFrame (immutable snapshot)
    
    API->>AMI: compute_correlations / compute_aggregation / train_model
    AMI-->>API: Raw Engine Results (correlations, class metrics, importances)
    
    API->>EO: verify_claims(claims, raw_results)
    EO->>EO: Audit exact match (counts, IDs) & float tolerance
    EO->>EO: Generate SHA-256 seal over verified evidence items
    EO-->>API: Sealed Evidence Objects & Decision Brief
    
    API-->>UI: Complete Investigation State (traceable to version SHA-256)
```

### Key Provenance Guarantees
1. **Dataset Version Immutability**: Every calculation operates on an immutable Parquet snapshot in `vault/datasets/`. Data cleaning produces a new `DatasetVersion` linked via `parent_version_id` without mutating raw source files.
2. **Deterministic Calculation**: Aggregations, correlations, and ML metrics are calculated strictly by deterministic Python engines (`AnalyticsService`, `MLService`), never hallucinated by an LLM.
3. **SHA-256 Sealing**: SHA-256 hashes seal the verified evidence and executive report artifacts against tampering.
4. **Audit Trail**: Every significant administrative and governance action is permanently recorded in `audit_events` with timestamps and session identifiers.

---

## 5. Frontend Routing & Canvas Integration Points

### A. View Routing Architecture
- In `frontend/src/App.tsx`, active view is tracked via `activeView` state string:
  ```typescript
  const [activeView, setActiveView] = useState('investigation'); // Default landing view
  ```
- Sidebar navigation in `frontend/src/components/Sidebar.tsx` renders navigation items grouped into `ANALYTICS HUB` and `SYSTEM & AUDIT`.
- *Update:* Position `Investigation Studio` (`id: 'investigation'`) at the very top of `ANALYTICS HUB` with a `PRIMARY` badge, followed by `Power BI Canvas` (`id: 'dashboard'`).

### B. Safe Canvas Deep-Linking
`DashboardView.tsx` currently manages local state:
```typescript
const [selectedDatasetId, setSelectedDatasetId] = useState<string>('');
const [xCol, setXCol] = useState<string>('');
const [yCol, setYCol] = useState<string>('COUNT');
const [aggFunc, setAggFunc] = useState<string>('sum');
```
*Safe integration approach:*
1. Extend `DashboardViewProps` in `DashboardView.tsx` with optional initial parameters:
   ```typescript
   interface DashboardViewProps {
     onNavigate: (view: string, id?: string) => void;
     initialDatasetId?: string;
     initialVersionId?: string;
     initialX?: string;
     initialY?: string;
     initialAgg?: string;
   }
   ```
2. In `App.tsx`, manage navigation state when an evidence card in Investigation Studio triggers `"Inspect in Canvas"`:
   ```typescript
   const handleNavigateToCanvas = (datasetId: string, versionId?: string, x?: string, y?: string) => {
     setCanvasParams({ datasetId, versionId, x, y });
     setActiveView('dashboard');
   };
   ```
3. `DashboardView` verifies that `initialDatasetId` exists in `datasets` and `initialX`/`initialY` exist in `datasetDetail.profile.columns` before setting state, falling back safely to default columns if invalid.

### C. Outlier 999 Integrity in Canvas
In `Test Immutability Dataset` (`ds_793e41ba5b43`, Version 2), `CUST-10000` has `tenure_months: 999` (injected test case). Canvas will continue to display this data point faithfully while rendering an outlier diagnostic callout when values exceed 3 IQR above Q3, preventing visual truncation without mutating the underlying data.

---

## 6. Proposed API & Typed Contract Integration Points

To preserve existing functionality and test suites, the new investigation capabilities will be added as a cohesive, dedicated router:

### A. New API Router: `app.api.v1.investigations`
Mounted in `backend/app/api/v1/api.py`:
```python
from app.api.v1 import investigations
api_router.include_router(investigations.router, prefix="/investigations", tags=["investigations"])
```

### B. REST Endpoints
1. `POST /api/v1/investigations/start`:
   - Input: `InvestigationRequest` (`dataset_id`, `dataset_version_id`, `objective`, optional `constraints`).
   - Output: `InvestigationResponse` (Full structured state).
2. `GET /api/v1/investigations/{investigation_id}`:
   - Output: `InvestigationResponse` (Retrieved from state cache / database).
3. `POST /api/v1/investigations/suggestions`:
   - Input: `{"dataset_id": str, "version_id": Optional[str]}`.
   - Output: `List[InvestigationSuggestion]` (Dataset-aware suggestions generated from column profile).

### C. Core Pydantic Contracts (`app/schemas/investigation.py`)
- `Hypothesis`: Model capturing hypothesis ID, statement, test method, status (`PROPOSED`, `SUPPORTED`, `REFUTED`, `INCONCLUSIVE`), effect size, uncertainty notes, and evidence citations.
- `InvestigationStep`: Model recording step index, canonical agent, question addressed, tool executed, selection rationale, output result, evidence references, impact on investigation, and next action.
- `EvidenceItem`: Model capturing claim text, computation engine, metric path, values, verification status, and SHA-256 seal.
- `DecisionBrief`: 10-section structured briefing (Executive Conclusion, Key Findings, Competing Hypotheses, Predictions/Uncertainty, Recommended Actions, Expected Outcomes, Risks/Limitations, Unanswered Questions, Provenance).

---

## 7. Persistence & Bounded Execution Strategy

### A. In-Memory & Scratch Persistence
To avoid high-risk schema migrations while providing full reproducibility during demonstrations and sessions:
- Active investigations will be cached in `InvestigationService._ACTIVE_INVESTIGATIONS: Dict[str, InvestigationResponse]`.
- Completed investigations will also be serialized to JSON in `scratch/investigations/{investigation_id}.json`.
- A corresponding immutable audit log entry (`event_type="INVESTIGATION_COMPLETED"`) will be written to `audit_events`.

### B. Bounded Loop Invariants
1. **Hard Step Cap**: Maximum 8 execution steps per investigation.
2. **Explicit Stop Conditions**:
   - Condition 1: All formulated hypotheses evaluated and objective answered.
   - Condition 2: Step budget exhausted.
   - Condition 3: Required tool failed or data unsuitable.
   - Condition 4: Out-of-domain objective detected.
3. **Loop Non-Repetition**: An identical tool with identical parameter arguments is never executed twice in the same investigation.
4. **Truthful Progress**: Steps represent actual executed Python calculations; no fake delays, simulated streaming, or placeholder progress bars.

---

## 8. Test & Regression Strategy

### A. Isolated Test Execution
- Backend tests will continue using `backend/tests/conftest.py`, which redirects writes to `aura_test.db` and `vault_test/`.
- No test will ever mutate `aura.db` or `vault/`.

### B. Test Verification Layers
1. **Contract Tests (`tests/test_investigation_contracts.py`)**:
   Verify Pydantic schemas, validation rules, and error handling for malformed requests.
2. **Orchestration Tests (`tests/test_investigation_lifecycle.py`)**:
   - Verify objective decomposition and feasibility checking.
   - Verify task-dependent agent selection (descriptive queries skip ML; churn predictive objectives invoke ML).
   - Verify statistical hypothesis evaluation (`SUPPORTED` vs `REFUTED` vs `INCONCLUSIVE`).
   - Verify Decision Brief structure and evidence citations.
3. **Full Regression Gate**:
   - Full 221 backend tests in `backend/tests/`.
   - Full 62 frontend tests in `frontend/tests/`.
   - Production build (`npm run build`).

---

## 9. Risks, Missing Capabilities, and Unresolved Questions

### A. Technical Risks & Mitigations
| Risk | Severity | Mitigation |
| :--- | :---: | :--- |
| **Statistical Conflation (Correlation vs Causation)** | High | The Decision Brief and `ReasoningDecisionAgent` explicitly label all observational findings as associations, not causal proofs. |
| **Arbitrary Hypothesis Thresholds** | Medium | Decision rules incorporate effect size, sample size ($N \ge 30$), and practical significance; weak/ambiguous signals resolve to `INCONCLUSIVE`. |
| **Model Leakage / Target Imbalance** | Medium | `MLService` checks target class distribution, excludes target and identifier columns from $X$, and evaluates performance exclusively on an 80/20 holdout split. |
| **Navigation Disruption** | Low | Deep-links from Investigation Studio to Canvas validate dataset and column names before switching views, with graceful fallbacks. |

### B. Explicit Feature Disclosures
The following capabilities are **not** present in AURA and must be disclosed truthfully:
- No external web search or live Internet research.
- No autonomous code execution or unvetted scripts.
- No live external SMTP email delivery (runs in Safe Dev Mode).
- No automated causal inference without randomized experiments.

---

## 10. Ordered Implementation Roadmap (Stages 2–5)

```mermaid
flowchart LR
    S1[Stage 1: Architecture Map] --> S2[Stage 2: Contracts & Tests]
    S2 --> S3[Stage 3: Bounded Orchestration]
    S3 --> S4[Stage 4: Investigation UI]
    S4 --> S5[Stage 5: Disclosures & Demo]
```

### Stage 2: Typed Investigation Contracts & Focused Backend Tests
- **Deliverables:** `backend/app/schemas/investigation.py`, `backend/tests/test_investigation_contracts.py`.
- **Acceptance Criteria:** Pydantic models validate all 10 Decision Brief sections, hypothesis statuses, and evidence items. Contract unit tests pass.

### Stage 3: Bounded Orchestration Using Real Existing Tools
- **Deliverables:** `backend/app/services/investigation_service.py`, `backend/app/api/v1/investigations.py`, mount in `backend/app/api/v1/api.py`, `backend/tests/test_investigation_lifecycle.py`.
- **Acceptance Criteria:** Investigation loop executes across the 5 canonical agents; descriptive queries skip ML; predictive queries train holdout models; hypotheses evaluated responsibly; Decision Brief compiled with SHA-256 seal. All targeted and regression tests pass.

### Stage 4: Investigation Studio UI & Safe Canvas Deep-Links
- **Deliverables:** `frontend/src/views/InvestigationStudioView.tsx`, update `frontend/src/App.tsx`, `frontend/src/components/Sidebar.tsx`, `frontend/src/services/api.ts`, `frontend/src/views/DashboardView.tsx`.
- **Acceptance Criteria:** Investigation Studio is the default post-authentication view with 5 panels; suggested queries generate dynamically; timeline displays actual agent actions; "Inspect in Canvas" deep-links safely. Frontend tests and production build pass.

### Stage 5: Feature Disclosures, Regression Tests & Complete Demo
- **Deliverables:** `docs/FEATURE_DISCLOSURES.md`, `walkthrough.md`.
- **Acceptance Criteria:** Complete end-to-end investigation executed on `Saas Customer Churn Realistic` (`ds_4cf9af8724c7`, Version 2). All 221 backend tests and 62 frontend tests pass. Production build succeeds cleanly.
