# AURA — Platform Feature Disclosures & Verification Audit

**Project**: AURA — Agentic Unified Reasoning Assistance  
**Audit Date**: October 19, 2026  
**Document Status**: Authoritative Platform Capabilities Reference  
**Scope**: Verification against the actual codebase, persistence storage, API router, frontend views, and regression test suites.

---

## 1. Disclosure Classification Taxonomy

All platform features in AURA are classified strictly under one of five verified categories:

1. **Implemented and verified**: Full implementation exists in the current codebase, has been executed against live or isolated data, and is validated by automated test suites.
2. **Implemented, partially verified**: Implementation exists and functional execution passes, but certain edge cases, browser interactions, or asynchronous flows have not been tested via browser E2E.
3. **Partially implemented**: Core functionality exists, but material capabilities, UI widgets, or backend handlers are omitted or mocked.
4. **Planned**: Architecture or design documents describe the feature, but no functional implementation exists in the codebase.
5. **Unavailable / not configured**: Implementation requires external infrastructure, cloud providers, SMTP servers, or hardware credentials that are deliberately unconfigured or absent in this environment.

---

## 2. Comprehensive Capabilities Audit

### Area 1: Authentication & Role-Based Access Control (RBAC)
* **Status**: **Implemented and verified**
* **What it does**:
  - Implements JWT-based bearer authentication via `POST /api/v1/auth/login`.
  - Enforces password hashing using PBKDF2/SHA256 (`passlib`).
  - Supports role-based access control (`SUPER_ADMIN`, `ADMIN`, `ANALYST`, `DECISION_MAKER`, `VIEWER`, `OPERATOR`).
  - Protects restricted routes (e.g. `UserManagementView` restricts access to `SUPER_ADMIN` with explicit HTTP 403 Forbidden handling).
  - Implements 6-digit cryptographic OTP password recovery with a 45-second resend cooldown and HttpOnly cookie security.
* **What it does not do**:
  - Does not support third-party OAuth2/OIDC SSO providers (Google, Okta, Azure AD) without external connector configuration.
  - Does not enforce biometric or FIDO2 hardware tokens.
* **Evidence & Verification**:
  - `backend/tests/test_auth_account_experience.py`
  - `backend/tests/test_rbac.py`
  - `frontend/tests/recovery_flow.test.js`
  - `frontend/tests/registration_flow.test.js`
  - 100% passing tests across 62 frontend tests and 35+ backend auth tests.
* **Limitations**:
  - Production deployments require setting a unique `JWT_SECRET_KEY` and enabling TLS/HTTPS for secure cookie transmission.

---

### Area 2: Dataset Ingestion, Profiling, Cleaning & Version Lineage
* **Status**: **Implemented and verified**
* **What it does**:
  - Supports tabular dataset ingestion for CSV and Excel files up to 50MB via `POST /api/v1/analytics/datasets/upload`.
  - Calculates SHA-256 checksums at ingest for file integrity.
  - Implements a 12-rule deterministic profiler (`ProfilingService`) computing column null counts, uniqueness, outlier IQR ranges, and data hygiene scores.
  - Implements non-destructive dataset cleaning recipes (`CleaningService`): outlier clipping, missing value imputation, and type coercion.
  - Maintains strict version lineage (`DatasetVersion`), saving derived snapshots as immutable Parquet files in the vault without mutating parent versions.
  - Faithfully preserves intentional test outliers (e.g. `tenure_months: 999` in `Test Immutability Dataset` `ds_793e41ba5b43`, v2).
* **What it does not do**:
  - Does not support unstructured text/image data, streaming Kafka topics, or live distributed Spark clusters.
* **Evidence & Verification**:
  - `backend/tests/test_dataset_lifecycle.py`
  - `backend/tests/test_profiling.py`
  - Independent database inspection confirming version immutability in `aura.db` and `vault/datasets/`.
* **Limitations**:
  - Memory consumption scales with single-node Pandas DataFrame capacity (recommended $< 2$ GB per file).

---

### Area 3: Investigation Studio & Natural-Language Objective Composer
* **Status**: **Implemented, partially verified**
* **What it does**:
  - Primary post-authentication landing view (`activeView = 'investigation'`).
  - Objective Composer accepts free-form analytical queries.
  - Dynamically retrieves schema-grounded suggestions from `POST /api/v1/investigations/suggestions` based on real dataset columns.
  - Automatically assesses objective feasibility (`FEASIBLE`, `PARTIALLY_FEASIBLE`, `UNSUPPORTED_OUT_OF_DOMAIN`).
  - Dispatches bounded multi-agent investigations to `POST /api/v1/investigations/start`.
* **What it does not do**:
  - Does not stream token-by-token LLM conversational replies; execution is deterministic and synchronous.
  - Does not accept speech/voice audio input.
* **Evidence & Verification Separation**:
  - Automated Backend Integration: Verified via FastAPI `TestClient` and `pytest` (`backend/tests/test_investigation_lifecycle.py`).
  - Frontend Unit Tests: Verified via Node test runner (77 passed, `frontend/tests/investigation_studio.test.js`).
  - Frontend Production Build: Clean compilation via Vite (`npm run build`).
  - Browser-Driven UI / DOM E2E: **UNVERIFIED** (headless browser runner like Playwright/Puppeteer is not configured in this environment).

---

### Area 4: Five Canonical Agents & Specialist Responsibilities
* **Status**: **Implemented and verified**
* **What it does**:
  - Strictly preserves exactly five canonical agent identifiers in the system registry:
    1. `ORCHESTRATOR`: Coordinates tasks, decomposes objectives, allocates specialists, and manages bounded step execution.
    2. `DATA_INTELLIGENCE`: Profiles schema hygiene, audits nulls, checks duplicate rows, and detects distribution outliers.
    3. `ANALYSIS_MODEL_INTELLIGENCE`: Computes correlation matrices, group aggregations, and holdout predictive models.
    4. `REASONING_DECISION`: Evaluates testable hypotheses against empirical metrics, synthesizes findings, and formulates recommendations.
    5. `EVIDENCE_OUTCOME`: Verifies claims against raw engine outputs and seals Decision Briefs with SHA-256 receipts.
  - **Canonical Registry vs Actual Execution**: The system defines exactly these 5 canonical agents. During an investigation, the `ORCHESTRATOR` allocates only the subset of agents and tools required by the objective.
  - **Substantive Execution Verification**: Step execution asserts non-empty outputs, completed status, duration tracking, and evidence linkage—not merely the presence of an agent identifier string.
  - **Task-Dependent Execution**: For descriptive objectives, `ANALYSIS_MODEL_INTELLIGENCE` computes correlations and aggregations, but model training (`train_model`) is deliberately skipped.
* **What it does not do**:
  - Does not support dynamic creation of arbitrary autonomous agents with self-modifying code.
* **Evidence & Verification**:
  - `backend/app/schemas/agent_execution.py`
  - `backend/app/services/investigation_service.py`
  - `backend/tests/test_investigation_lifecycle.py` (`test_five_canonical_agents_strictly_preserved_and_allocated`)
  - All 257 backend regression tests pass with five canonical agents.

---

### Area 5: Hypothesis Generation & Bounded Investigation Execution
* **Status**: **Implemented and verified**
* **What it does**:
  - Formulates structured hypotheses with explicit statistical methods (`GROUP_RATE_DIFFERENCE`, `BIVARIATE_CORRELATION`, etc.).
  - Evaluates hypotheses against documented decision rules into `SUPPORTED`, `REFUTED`, or `INCONCLUSIVE`.
  - Requires minimum cohort sample sizes ($N \ge 30$) and practical significance thresholds.
  - Limits execution to a strict bounded step budget (default 8 steps) with documented stopping reasons.
  - Immediately halts out-of-domain or unsupported queries (`UNSUPPORTED_OUT_OF_DOMAIN`) with `FAILED` status and zero hallucinated steps.
* **What it does not do**:
  - Does not run unbounded iterative loops or open-ended web crawling.
* **Evidence & Verification**:
  - `backend/tests/test_investigation_lifecycle.py` (`test_hypothesis_statistical_evaluation_rules`, `test_unsupported_out_of_domain_objective_halts_immediately`)
  - Standalone demonstration script in isolated and read-only modes.

---

### Area 6: Power BI Canvas & Interactive Analytics
* **Status**: **Implemented and verified (API & Deep Link Contract); Browser Navigation Unverified**
* **What it does**:
  - Multi-dimensional visualization supporting Bar, Line, Area, Scatter, and Donut charts.
  - Computes exact dataset-level totals, row-level means, and distinct categories before top-20 chart truncation.
  - Strictly separates row-level dataset averages from averages of grouped sums.
  - Accepts deep-link navigation parameters (`datasetId`, `versionId`, `metric`, `groupby`) from Investigation Studio.
  - Validates incoming deep-link columns against actual dataset schema; safely falls back to defaults if columns are invalid.
  - Displays provenance modal detailing computation engine, group count, and execution timestamps.
* **What it does not do**:
  - Does not export live Microsoft Power BI `.pbix` binary desktop workbooks.
* **Evidence & Verification Separation**:
  - API-Level Aggregation: Verified via `AnalyticsService.compute_aggregation` and endpoint `/api/v1/analytics/aggregate`.
  - Deep-Link Contract: Parameter formatting and validation tested in unit suite.
  - Browser-Driven Interactive Navigation: **UNVERIFIED** (headless browser runner not configured).

---

### Area 7: Predictive Modeling & Model Evaluation
* **Status**: **Implemented and verified**
* **What it does**:
  - Provides tabular classification and regression via Scikit-Learn (`RandomForestClassifier`, `RandomForestRegressor`, `LogisticRegression`).
  - Enforces rigorous train/test holdout evaluation (80/20 split) with cross-validation.
  - Reports accuracy, precision, recall, F1-score, and ROC-AUC for classification; MAE, MSE, and $R^2$ for regression.
  - Computes holdout feature importances to identify predictive associations.
* **What it does not do**:
  - Does not claim that high feature importance constitutes proof of causal leverage.
  - Does not perform distributed GPU training or deep neural network pre-training.
* **Evidence & Verification**:
  - `backend/app/services/ml_service.py`
  - `backend/tests/test_predictive_service.py`
  - `backend/tests/test_investigation_lifecycle.py` (`test_predictive_objective_trains_model_and_evaluates_holdout`)

---

### Area 8: Evidence Verification & SHA-256 Integrity Seals
* **Status**: **Implemented and verified**
* **What it does**:
  - Records granular `EvidenceItem` artifacts for every quantitative claim made during an investigation.
  - Audits claim values against raw calculation outputs using exact matches for discrete keys/counts and arithmetic tolerances for floats.
  - Generates SHA-256 cryptographic hashes over raw values and serialization payloads.
  - Explicitly states in the UI that a valid SHA-256 hash proves computational immutability and tamper-resistance against calculation outputs, **not absolute factual truth**.
* **What it does not do**:
  - Does not claim that cryptographic hashes validate ground truth about the external world or counterfactual realities.
* **Evidence & Verification**:
  - `backend/tests/test_investigation_lifecycle.py` (`test_evidence_exact_and_float_tolerances`, `test_sha256_receipt_sealing`)
  - `frontend/src/views/InvestigationStudioView.tsx`

---

### Area 9: 10-Section Decision Brief & Honest Abstention
* **Status**: **Implemented and verified**
* **What it does**:
  - Generates a structured 10-section briefing:
    1. Executive Conclusion
    2. Key Findings (with evidence citations)
    3. Competing Explanations / Hypotheses Considered
    4. Model Predictions & Uncertainty (or explicit indicator that ML was skipped)
    5. Recommended Actions
    6. Expected Outcomes
    7. Risks & Data Caveats
    8. Unanswered Questions & Data Gaps
    9. Reproducibility & Cryptographic Provenance
    10. Mandatory Causal Boundary Disclaimer
  - **Honest Abstention**: When evidence is insufficient, inconclusive, or refuted, the system outputs an empty list (`[]`) of recommendations with an explicit honest abstention notice rather than fabricating ungrounded business advice.
* **What it does not do**:
  - Does not emit confident recommendations when underlying data lacks statistical support.
* **Evidence & Verification**:
  - `backend/tests/test_investigation_lifecycle.py` (`test_honest_abstention_allows_empty_recommendations`)
  - `frontend/tests/investigation_studio.test.js`

---

### Area 10: Audit Logs, Lineage & Governance Ledger
* **Status**: **Implemented and verified**
* **What it does**:
  - Records immutable audit events in SQLite (`audit_logs`) capturing user ID, session ID, event type (`INVESTIGATION_COMPLETED`, `DATASET_UPLOAD`, etc.), action status, IP address, and payload metadata.
  - Displays searchable audit trail via `AuditLogsView`.
  - Enforces RBAC permissions (`audit:view`).
  - Isolates test executions to `aura_test.db` to prevent pollution of production audit history.
* **What it does not do**:
  - Does not replicate logs to external enterprise SIEM systems (Splunk, Datadog) without webhook integration.
* **Evidence & Verification**:
  - `backend/app/services/audit_service.py`
  - `backend/tests/test_governance.py`
  - Verified `aura.db` unmodified after test runs.

---

### Area 11: Investigation Persistence & Retrieval
* **Status**: **Implemented and verified**
* **What it does**:
  - Persists completed investigation JSON artifacts to disk under `scratch/investigations/{id}.json`.
  - Maintains in-memory cache for fast sub-millisecond retrieval.
  - Implements `GET /api/v1/investigations/{investigation_id}` with automatic cache-miss disk fallback.
  - Returns HTTP 404 with structured error envelopes when investigation ID does not exist.
* **What it does not do**:
  - Does not store investigations in an external distributed document store (MongoDB, DynamoDB).
* **Evidence & Verification**:
  - `backend/tests/test_investigation_lifecycle.py` (`test_investigation_disk_persistence`, `test_api_get_investigation_by_id`, `test_api_get_nonexistent_investigation_returns_404`)
  - Inspected 27 persisted investigation files in `scratch/investigations/`.

---

### Area 12: Real-Time Streaming & External LLM Providers
* **Status**: **Unavailable / not configured**
* **What it does**:
  - The current investigation engine runs synchronously and deterministically on the server, completing bounded multi-agent reasoning in 10–50 ms.
  - The frontend shows a genuine loading indicator during HTTP transmission and immediately renders the verified execution trace upon response arrival.
* **What it does not do**:
  - **No SSE / WebSocket Live Streaming**: Does not maintain persistent WebSocket channels or Server-Sent Events (SSE) streaming incremental thought tokens.
  - **No External Commercial LLM API Dependency**: The core analytical engine, hypothesis generation, statistical testing, and brief compilation operate deterministically without calling external OpenAI, Anthropic, or external Gemini APIs.
  - **No Simulated Token Streaming**: The UI never fabricates simulated streaming pauses, fake typing effects, or artificial progress ticks.
* **Evidence & Verification**:
  - `backend/app/api/v1/investigations.py` (standard FastAPI HTTP POST/GET endpoints).
  - `frontend/src/views/InvestigationStudioView.tsx` (renders genuine loading state during synchronous fetch).
* **Limitations**:
  - If real-time step streaming across long-running queries is desired in the future, it would require configuring an ASGI WebSocket router or an SSE event generator.

---

## 3. Summary of Platform Integrity Invariants

| Category | Invariant Rule | Current Status |
| :--- | :--- | :---: |
| **Agent Identifiers** | Strictly 5 canonical agents (`ORCHESTRATOR`, `DATA_INTELLIGENCE`, `ANALYSIS_MODEL_INTELLIGENCE`, `REASONING_DECISION`, `EVIDENCE_OUTCOME`) | **PRESERVED** |
| **Production Storage** | `aura.db`, `vault/`, and backups never modified or purged by test suites | **PRESERVED** |
| **Test Outlier Record** | `tenure_months: 999` in `Test Immutability Dataset` (`ds_793e41ba5b43`, v2) remains intact | **PRESERVED** |
| **Honest Abstention** | Inconclusive evidence yields empty recommendations list | **PRESERVED** |
| **Causal Demarcation** | Observational findings explicitly disclaim causal counterfactuals | **PRESERVED** |
| **Integrity Demarcation** | SHA-256 seal disclosed as integrity mechanism, not truth proof | **PRESERVED** |

---

*Authoritative disclosure compiled for AURA Release Readiness Gate.*
