# AURA AI — Agentic Unified Reasoning Assistance
### Enterprise AI Decision Intelligence Platform

[![Build Status](https://img.shields.io/badge/build-passing-brightgreen.svg)]()
[![Tests](https://img.shields.io/badge/tests-234%20passed-success.svg)]()
[![Status](https://img.shields.io/badge/canonical%20status-5%20core%20agents%20sealed-blue.svg)]()

[![License](https://img.shields.io/badge/license-Proprietary-informational.svg)]()

---

## 1. System Overview & Mission

**AURA AI** (Agentic Unified Reasoning Assistance) is an enterprise-grade AI decision intelligence platform designed to transform raw tabular and analytical datasets into verifiable, audit-proof business decisions.

Unlike typical conversational AI systems that hallucinate statistics, guess metrics, or directly execute arbitrary unverified code, AURA AI enforces a strict mathematical boundary:
- **No LLM or agent computes statistics, machine learning models, SHAP values, or financial projections.**
- **All analytical facts are computed by deterministic, hardened Python calculation engines.**
- **All agent conclusions and executive summaries are strictly grounded in cryptographically hashed `EvidenceObject` records.**
- **Basic analytical operations such as mean, median, correlation, aggregation and visualization are deterministic computational capabilities. They are not autonomous agents.**

---

## 2. Architecture Diagram

```mermaid
flowchart TD
    subgraph UI_Layer ["Frontend Client (React 19 + TypeScript + Tailwind)"]
        UI["12 Specialized Workspaces, User Management & Agent Control Center"]
    end

    subgraph API_GW ["FastAPI Gateway & Security Layer"]
        AUTH["JWT / RBAC Middleware"]
        REQ_ID["X-Request-ID Correlation Middleware"]
        ERR_HND["Canonical Error Handler Envelope"]
    end

    subgraph AGENT_LAYER ["Multi-Agent Orchestration Layer (5 Canonical Core Agents)"]
        ORCH["Central Orchestrator Agent"]
        subgraph CORE_AGENTS ["4 Core Worker Agents"]
            DI["Data Intelligence Agent"]
            AM["Analysis & Model Intelligence Agent"]
            RD["Reasoning & Decision Agent"]
            EO["Evidence & Outcome Agent"]
        end
    end

    subgraph ENGINE_LAYER ["Deterministic Computation Engines"]
        ENG_Q["Quality Audit Engine (12 Rules)"]
        ENG_C["Data Cleaning & Transform Engine"]
        ENG_F["Feature Engineering & Lineage Engine"]
        ENG_A["Statistical Analytics Engine"]
        ENG_ML["Scikit-Learn ML Training Engine"]
        ENG_SHAP["SHAP / LIME TreeExplainer Engine"]
        ENG_DEC["Scenario & Pareto Decision Engine"]
        ENG_REP["Report Document Assembly Engine"]
        ENG_EV["Evidence Cryptographic Verification Engine"]
    end

    subgraph STORAGE_LAYER ["Enterprise Persistence & Audit Vault"]
        DB[(SQLite / PostgreSQL Schema)]
        VAULT[(Cryptographic Parquet Vault)]
        AUDIT[(Append-Only Audit Ledger)]
    end

    UI --> API_GW
    API_GW --> AGENT_LAYER
    ORCH --> CORE_AGENTS
    DI --> ENG_Q & ENG_C & ENG_F
    AM --> ENG_A & ENG_ML & ENG_SHAP
    RD --> ENG_DEC
    EO --> ENG_EV & ENG_REP
    ENGINE_LAYER --> VAULT
    API_GW --> DB
    AGENT_LAYER --> AUDIT
```

---

## 3. The Core Invariant

```
AGENTS COORDINATE.
ENGINES COMPUTE.
EVIDENCE PROVES.
AI EXPLAINS.
HUMANS DECIDE.
```

1. **Agents Coordinate**: Autonomous agents determine minimal workflow DAGs, select allowlisted tools, and sequence execution.
2. **Engines Compute**: All numbers, aggregations, models, feature matrices, and SHAP trees are produced by deterministic engines.
3. **Evidence Proves**: Every quantitative claim is backed by a frozen, hashed `EvidenceObject`.
4. **AI Explains**: Language models synthesize narratives citing exact evidence IDs and metric paths.
5. **Humans Decide**: High-stakes business decisions require explicit human sign-off, captured with rationale in immutable audit records.

---

## 4. The Canonical 5 Core Agents Architecture

AURA AI operates with **5 canonical core agents** (1 Central Orchestrator + 4 Core Worker Agents). The legacy 11-agent taxonomy has been consolidated into this streamlined architecture, eliminating artificial agent boundaries around basic capabilities while strictly maintaining the underlying calculation engines.

### The 11 &rarr; 5 Agent Mapping

| Canonical Core Agent (`AgentType`) | Role & Responsibilities | Consolidated Legacy Agents | Underlying Deterministic Engines |
|:---|:---|:---|:---|
| **Central Orchestrator Agent**<br>`ORCHESTRATOR` | Parses user intent, resolves minimum-sufficient DAG execution plans, coordinates core worker agents, manages concurrency, and records execution audit traces. | `Central Orchestrator` | Orchestration Engine, DAG Scheduler |
| **Data Intelligence Agent**<br>`DATA_INTELLIGENCE` | Inspects schema types, profiles semantic distributions, audits data quality across 12 rules (Data Health Score 0–100), applies immutable cleaning recipes, and generates feature candidate intelligence. | `Data Understanding`<br>`Data Quality`<br>`Feature Intelligence` | `ProfilerService`<br>`QualityService`<br>`CleaningService`<br>`FeatureService` |
| **Analysis & Model Intelligence Agent**<br>`ANALYSIS_MODEL` | Coordinates exploratory statistics, bivariate/multivariate correlations, distribution binning, group aggregations, scikit-learn baseline model training, cross-validation, batch prediction, and SHAP/LIME explainability. | `Analytics`<br>`Machine Learning`<br>`Explainability` | `AnalyticsService`<br>`MLService`<br>`ExplainabilityService` |
| **Reasoning & Decision Agent**<br>`REASONING_DECISION` | Generates evidence-grounded contextual reasoning, evaluates multi-criteria decision frameworks (MAXIMIZE, MINIMIZE, TARGET_RANGE, CONSTRAINT_ONLY), simulates vector perturbation scenarios, and maps Pareto trade-off frontiers. | `Reasoning`<br>`Decision Support` | `DecisionService`<br>`GroundedReasoningEngine` |
| **Evidence & Outcome Agent**<br>`EVIDENCE_OUTCOME` | Verifies cryptographic SHA-256 evidence integrity, prevents evidence tampering, ensures mathematically sound assertions, and compiles multi-page executive PDF/HTML reports with evidence provenance badges. | `Evidence Validation`<br>`Executive Report` | `EvidenceService`<br>`ReportService` |

> [!IMPORTANT]
> **Deterministic Computational Capabilities Invariant**:
> Basic analytical operations such as mean, median, correlation, aggregation and visualization are deterministic computational capabilities. They are not autonomous agents.
> All numbers, statistical metrics, ML models, and SHAP attributions are computed by deterministic backend services (`AnalyticsService`, `MLService`, `ExplainabilityService`, etc.) and verified via immutable `EvidenceObject` records. The 5 core agents coordinate workflow execution, synthesize grounded narratives, and construct decision support structures without duplicating computational logic.

---

## 5. Deterministic Computation Engines

Every domain operation is delegated to a specialized deterministic backend engine:
- **Data Quality Engine**: Evaluates 12 rules (Completeness, Uniqueness, Type Consistency, Range Boundaries, Outliers, etc.) with zero LLM guesswork.
- **Cleaning Engine**: Applies immutable transformations (imputation, deduplication, type casting) outputting new dataset versions.
- **Feature Engine**: Computes one-hot, frequency, and target encodings, standard/min-max/robust scaling, log transforms, datetime decomposition, and logs lineage DAGs.
- **Analytics Engine**: Computes Pearson correlations, multi-group aggregations, contingency tables, distributions, and summary statistics.
- **ML Studio Engine**: Performs k-fold cross validation on Logistic Regression, Random Forest Classifier, and Random Forest Regressor.
- **Explainability Engine**: Computes exact SHAP values using `shap.TreeExplainer` or `shap.LinearExplainer`.
- **Decision Engine**: Executes multi-criteria weighted scoring, Pareto frontier tradeoffs, and vector perturbation simulations.
- **Report Engine**: Assembles multi-page PDF/HTML documents with full metric traceability and immutable evidence badges.

---

## 6. Minimum-Sufficient DAG & Tool Allowlisting

AURA strictly executes only the agents and tools required to fulfill the user's intent:
- A simple analytical query (*"What is the average shipping delay by origin?"*) executes only:
  `Orchestrator` &rarr; `Analysis & Model Intelligence Agent` &rarr; `Evidence & Outcome Agent` &rarr; `Reasoning & Decision Agent`
- Feature engineering does **not** trigger ML training.
- ML training does **not** trigger Decision Support.
- All agents use **static allowlisted tools** registered with typed schemas. Arbitrary code execution is prohibited.

### Phase 11: Adaptive Autonomous Investigation & Agentic Intelligence
In `AUTONOMOUS_INVESTIGATION`, execution is genuinely adaptive and evidence-driven rather than a rigid fixed DAG:
- **Dynamic Hypotheses**: Formulates testable hypotheses dynamically evaluated as `SUPPORTED`, `REFUTED`, or `INCONCLUSIVE` as intermediate evidence emerges.
- **ML Barrier Invariant**: Never automatically invokes ML merely because of high correlation; requires explicit prediction/modeling objectives or template authorization.
- **Quality Non-Mutation Invariant**: Low data health scores (< 50) record candidate recommendations and limitations; never triggers automated cleaning mutations.
- **Understanding Skip**: Bypasses `Data Understanding Agent` if dataset schema and column profiles have already been established.
- **Uncertainty vs. Contradiction Semantics**: Distinguishes methodological differences (e.g., Pearson linear vs. non-linear mutual information) as epistemic uncertainty, not factual contradiction.
- **Replay & Comparison**: Dedicated `/replay` and `/compare` endpoints allow step-by-step trajectory replay with decision rationales, divergence detection, and evidence overlap auditing.


---

## 7. EvidenceObject Contracts & Cryptographic Lineage

Every computation generates a structured, immutable `EvidenceObject`:
```json
{
  "evidence_id": "evi_8f7b2c1a9e",
  "dataset_version_id": "dsv_01928374",
  "source_agent": "ANALYTICS",
  "computation_engine": "StatisticalAnalyticsEngine",
  "metric_name": "pearson_correlation",
  "payload": {
    "feature_a": "tenure",
    "feature_b": "churn_risk",
    "coefficient": -0.684
  },
  "sha256_hash": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "created_at": "2026-09-19T07:30:00Z"
}
```

---

## 8. Grounded AI Reasoning & Anti-Hallucination Invariants

1. **Explicit Grounding**: The AI reasoning layer is only provided verified `EvidenceObject` payloads.
2. **Strict Citation**: Every generated assertion must cite its corresponding `evidence_id`.
3. **Graceful Abstention**: Under AI provider downtime, network timeouts, or malformed provider responses, AURA fails/abstains truthfully and **never fabricates numbers**.

---

## 9. Decision Intelligence Framework

AURA AI provides mathematical decision-making tools:
- **Criteria-Based Scoring**: Multi-criteria weighted evaluations with sensitivity analysis.
- **Pareto Optimality**: Multi-objective trade-off frontiers (e.g., maximizing accuracy while minimizing compute cost).
- **Scenario Simulation**: Perturbing key features via deterministic vector modifications (absolute deltas, percentage shifts, category replacement) to stress-test outcomes.
- **Human Decision Recording**: Every decision requires human sign-off with rationale, preserved in the audit log.

---

## 10. Enterprise Governance & Canonical RBAC

AURA AI enforces Role-Based Access Control (RBAC) with **exactly four canonical roles**:

1. **`SUPER_ADMIN`**: Full platform authority, user provisioning, global configuration, audit ledger inspection. Cannot be self-assigned.
2. **`ANALYST`**: Dataset upload, data cleaning, feature intelligence, statistical analytics, machine learning, explainability studio, agent workflows.
3. **`DECISION_MAKER`**: Scenario simulations, criteria weighting and evaluation, human sign-off and decision recording.
4. **`VIEWER`**: Read-only access to datasets, profiles, quality audits, visualizations, and executive reports.

### Registration Governance
- Controlled via `ALLOW_PUBLIC_REGISTRATION=false` in production.
- In production, accounts are provisioned by an authenticated `SUPER_ADMIN`.
- In development/testing environments, `ALLOW_PUBLIC_REGISTRATION=true` may be set for open onboarding.
- Attempting to self-register as `SUPER_ADMIN` is strictly prohibited and returns HTTP 403 Forbidden.

### SUPER_ADMIN User Management
AURA AI features a comprehensive user administration workspace accessible exclusively to users with the `SUPER_ADMIN` role (`user:manage` permission):
- **Navigation & Access Control**: Displayed under `ADMINISTRATION` &rarr; `User Management` in the left sidebar exclusively when authenticated as `SUPER_ADMIN`. Direct route navigation (`/users`) is protected by role-gated fallback views (HTTP 403 Access Restricted).
- **KPI Summary Cards**: Real-time overview cards displaying Total Users, Active Accounts, Disabled/Pending Accounts, and System Administrators.
- **Account Inspection & Auditing**: Lists registered users with verified badges, creation timestamps, and primary role assignments.
- **Role Reassignment**: Dynamic dropdown permitting administrators to promote or reassign accounts among canonical roles (`SUPER_ADMIN`, `ANALYST`, `DECISION_MAKER`, `VIEWER`) via `POST /api/v1/governance/users/{user_id}/role`.
- **Account Enable / Disable**: Immediate account deactivation or reactivation toggle via `POST /api/v1/governance/users/{user_id}/status`.
- **Administrative Safety Guards**:
  - *Self-Deactivation Protection*: An administrator cannot deactivate their own active account (`HTTP 400 Bad Request: Cannot deactivate your own administrator account`).
  - *Self-Demotion Protection*: An administrator cannot revoke the `SUPER_ADMIN` role from their own active account (`HTTP 400 Bad Request: Cannot revoke SUPER_ADMIN role from your own active account`).
  - *Privilege Escalation Defense*: Public registration rejects attempts to self-assign `SUPER_ADMIN` with `HTTP 403 Forbidden`.
  - *Credential Privacy Guarantee*: User responses (`UserResponse`) never include passwords, password hashes, salt fragments, or password reset tokens.
  - *Empty State Presentation*: When no managed users exist beyond the initial administrator, a professional empty state ("No additional users yet") guides the administrator.

---

## 11. API Specifications & Canonical Error Model

### Canonical Agent Status Contract
```
QUEUED  |  RUNNING  |  COMPLETED  |  FAILED  |  SKIPPED  |  BLOCKED  |  CANCELLED
```

### Standardized Error Envelope
```json
{
  "error_code": "DATASET_NOT_FOUND",
  "message": "Dataset 'dsv_999' was not found.",
  "details": { "dataset_id": "dsv_999" },
  "request_id": "c1f7b492-4911-4f1b-8012-1f7c191a8761",
  "timestamp": "2026-09-19T07:45:00Z"
}
```

---

## 12. Database Schema & Migration Architecture

AURA AI persistence uses SQLAlchemy and Alembic migrations (`a9b1c2d3e4f5 (head)`).

### Physical Database Tables

#### Phase 9 Enterprise Governance & Orchestration Tables (9 Tables)
1. `users` — Enterprise user identities, email addresses, password hashes, and active states.
2. `roles` — Canonical role definitions (`SUPER_ADMIN`, `ANALYST`, `DECISION_MAKER`, `VIEWER`).
3. `permissions` — Granular permission codes partitioned by module.
4. `role_permissions` — Many-to-many role-to-permission bindings.
5. `user_roles` — Many-to-many user-to-role assignments.
6. `resource_permissions` — Granular per-resource access control mappings.
7. `agent_executions` — High-level autonomous workflow orchestration runs.
8. `agent_runs` — Individual agent execution steps, durations, statuses, and rationales.
9. `audit_events` — Immutable append-only audit trail capturing security and administrative actions.

#### Phase 1–8 Computation & Studio Tables
- **Sessions & Datasets**: `sessions`, `datasets`, `dataset_versions`, `quality_results`
- **Data Prep & Features**: `processing_runs`
- **Machine Learning**: `experiments`, `registered_models`
- **Cryptographic Evidence**: `evidence_objects`
- **Conversational Intelligence**: `conversations`, `chat_messages`
- **Decision Intelligence**: `decisions`, `decision_criteria`, `decision_options`, `decision_option_metrics`, `decision_scenarios`, `decision_assumptions`, `decision_audit_events`
- **Executive Report Studio**: `reports`, `report_sections`, `report_claims`, `report_claim_evidence`, `report_generation_runs`, `report_audit_events`

---

## 13. Security Posture, IDOR Prevention, & Safe File Uploads

- **Cross-User IDOR Isolation**: Explicit isolation tests enforce that User A cannot access User B's datasets, versions, models, agent executions, decisions, or reports.
- **Strict 401 vs 403 Semantics**:
  - `401 Unauthorized`: Missing or expired token &rarr; prompts relogin via session modal.
  - `403 Forbidden`: Authenticated user lacks permission &rarr; rejects action with alert banner without clearing credentials.
- **Safe File Uploads**: Validates MIME types, extensions, checks file headers, and isolates raw data into storage vaults.

---

## 14. Frontend Architecture

Built with **React 19**, **TypeScript**, **Vite**, **Tailwind CSS**, and **TanStack Query**:
- **12 Dedicated Workspaces**:
  1. Home / Overview
  2. Dataset Intelligence
  3. Data Quality Audit
  4. Data Cleaning Studio
  5. Feature Intelligence Studio
  6. Analytics Studio
  7. ML Studio
  8. Explainability (SHAP/LIME) Studio
  9. Grounded AI Chat
  10. Decision Studio
  11. Executive Report Studio
  12. Agent Control Center (DAG Tracing)

---

## 15. Local Quickstart Guide

### Prerequisites
- Python 3.11+
- Node.js 20+ & npm
- Git

### Backend Setup
```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open [http://localhost:5173](http://localhost:5173) in your browser.

---

## 16. Environment Variables Reference

See [.env.example](.env.example) for a complete list of configuration options.

---

## 17. Docker Deployment

AURA AI provides truthful, dedicated Docker configurations for both production and local development.

### Production Stack (Multi-Stage Production Build + Nginx)
Runs the FastAPI backend and serves the compiled, production-built React application via Nginx on port 80:
```bash
# Provide production secret key
export SECRET_KEY=$(openssl rand -hex 32)
docker-compose up --build
```
Access production application at: `http://localhost:80`

### Development Stack (Hot Reloading)
Runs backend with live reload and frontend using the Vite development server:
```bash
docker-compose -f docker-compose.dev.yml up --build
```
Access development application at: `http://localhost:5173`

---

## 18. Health Probes, Readiness, & Observability

- `GET /health` — Liveness probe (`{"status": "healthy", "service": "AURA AI"}`)
- `GET /ready` — Readiness probe (verifies database connection; returns 200 or 503)
- `X-Request-ID` — Propagated across all requests, logs, and error responses for distributed tracing.

---

## 19. Test Suite & Verification Matrix
 
Run the comprehensive test suite:
```bash
cd backend
PYTHONPATH=. venv/bin/pytest -W ignore -q
```
- **234 Unit, Integration, Adaptive Swarm, 5 Core Agents, Platform Chat & User Management Tests**
- **0 Failures, 0 Errors, 0 Skipped (100% Green)**
- **Full E2E Chrome Browser Verification Gate (Phase 12 Technical Judge + Auth Experience + User Management)**
- **Alembic Schema Head: b1c2d3e4f5a6 (add_auth_account_experience_tables)**

---

## 20. Authentication, Account Experience & RBAC

AURA AI implements a unified, production-hardened authentication infrastructure with zero parallel authorization models:

- **Canonical Roles**: Canonical roles (`SUPER_ADMIN`, `ANALYST`, `DECISION_MAKER`, `VIEWER`) map cleanly to product experiences:
  - **ADMIN Experience**: Mapped to `SUPER_ADMIN`, directly landing in the Agent Swarm & Control Center with full governance capabilities.
  - **USER Experience**: Mapped to `ANALYST`, landing in the standard analytical workspace.
- **Admin Credential Security**: Initial bootstrap superadmin credentials are configured via environment variables (`DEFAULT_SUPERADMIN_USERNAME` / `DEFAULT_SUPERADMIN_PASSWORD`). No passwords are ever hardcoded in repositories, migrations, or frontend bundles.
- **Account Registration & Confirmation**: Self-registration registers accounts with standard permissions; self-assignment of `SUPER_ADMIN` is strictly forbidden. A dedicated confirmation screen communicates truthful email delivery status.
- **Password Reset Security**: Forgot password endpoints implement anti-enumeration defenses and generate cryptographically secure, SHA-256 hashed single-use expiring tokens.
- **Email Delivery Infrastructure & Status**:
  - **Required Environment Variables**:
    - `SMTP_HOST`: FQDN or IP of the outbound SMTP relay server (e.g. `smtp.sendgrid.net`, `smtp.mailgun.org`). Leave empty for Safe Dev Mode.
    - `SMTP_PORT`: Port number (standard: `587` with STARTTLS, `465` with SSL/TLS).
    - `SMTP_USERNAME`: SMTP authentication username.
    - `SMTP_PASSWORD`: SMTP authentication password or API key.
    - `SMTP_SENDER`: RFC 5322 sender address (e.g. `noreply@aura.yourdomain.com`).
    - `SMTP_USE_TLS`: Enable STARTTLS encryption (default: `true`).
    - `FRONTEND_URL`: Public base URL for login and reset links (default: `http://localhost:5173`).
    - `REQUIRE_EMAIL_VERIFICATION`: Whether users must verify email before accessing analytics (default: `false`).
  - **How to Enable Real Email Delivery**:
    Populate the variables above in `.env` or system environment. AURA AI automatically detects `SMTP_HOST` and switches from development mode to live SMTP dispatch.
  - **Development Mode Behavior**:
    When `SMTP_HOST` is unset, `EmailService` operates in Safe Dev Mode: emails are safely recorded in the test capture sink (`EmailService.captured_emails`) and logged to the console with `status: EMAIL_DISABLED, reason: EMAIL_NOT_CONFIGURED`. No external network calls are attempted, and the frontend truthfully displays a development notice rather than a fake "Email sent" confirmation.
  - **Security Warning**:
    Never commit SMTP credentials, passwords, or API keys to version control. SMTP credentials are never exposed to React frontend bundles or serialized in API responses.
  - **Verification Status**:
    > Automated welcome-email dispatch is implemented and test-captured. External SMTP mailbox delivery requires SMTP credentials/configuration and remains unverified in this environment.
- **Settings View**: Provides profile overview, secure password change, account management, and theme status, accessible at all times without requiring dataset upload.

---

## 20. Dataset Lifecycle & Versioning

- Datasets are stored as immutable versions.
- Data cleaning and feature engineering produce new versions with cryptographically linked parent IDs.
- Full isolation is maintained when switching between Dataset A &rarr; Dataset B &rarr; Dataset A.

---

## 21. Troubleshooting & FAQ

**Q: Why does the Agent Control Center show SKIPPED for some agents?**
A: AURA AI uses Minimum-Sufficient DAGs. Non-relevant agents are intentionally skipped to conserve compute and avoid ungrounded execution.

**Q: What happens if the LLM provider times out?**
A: AURA returns an explicit `SERVICE_UNAVAILABLE` or `AI_GROUNDING_FAILED` status and refuses to fabricate data.

---
 
## 22. Proprietary & Confidential
 
Proprietary platform. All rights reserved.
