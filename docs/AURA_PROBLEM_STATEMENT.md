# AURA — Problem Statement

## 1. Problem
Organizations routinely store structured operational datasets (CSV, Excel, relational tables) yet struggle to move systematically from raw files to defensible, evidence-backed decisions. In practice, teams face a fragmented workflow:
- Uploading a file into a generic BI tool produces charts without checking data quality, identifier leakage, or statistical assumptions.
- Asking an LLM or chatbot about a dataset risks fabricated numbers, unverified claims, and non-reproducible narratives.
- Running ad-hoc scripts lacks dataset versioning, lineage tracking, hypothesis planning, contradiction checks, and audit trails.

## 2. Existing Limitations (Before AURA)
- **Disconnected tooling:** Profiling, cleaning, statistical testing, ML evaluation, SQL querying, and reporting live in separate scripts or notebooks.
- **Weak analytical guardrails:** Non-analytical identifier columns, small-sample groups, or outlier-driven correlations can easily mislead naive summaries.
- **No investigation provenance:** Analysts cannot easily trace *which* dataset version, *which* statistical test, or *what* evidence produced a conclusion.
- **Static, one-shot execution:** Standard pipelines do not adapt when intermediate evidence is weak, contradictory, or affected by confounding (e.g., Simpson's paradox).

## 3. Target Users
- **Data & Business Analysts (`ANALYST`):** Upload datasets, inspect profiling/quality, run autonomous or guided investigations, explore charts/SQL, and export evidence-backed reports.
- **Platform Administrators (`SUPER_ADMIN`):** Manage users, roles, RBAC permissions, audit logs, and governance settings.
- **Technical Evaluators / Engineering Teams:** Inspect reproducible investigation traces, evidence ledgers, and validation metrics.

## 4. Proposed Solution
**AURA (Agentic Unified Reasoning Assistance)** is an integrated data analytics and autonomous investigation platform that coordinates:
1. **Deterministic Dataset Ingestion & Versioning:** Immutable SHA-256-hashed dataset versions (`Dataset`, `DatasetVersion`) with Parquet + relational JSON storage.
2. **Dataset Intelligence & Discovery:** Automated schema/grain profiling, quality scoring, identifier quarantine, capability readiness, and data-grounded opportunity discovery.
3. **Analytical Planning & Adaptive Execution:** Question understanding, DAG-based analytical planning, statistical/ML/SQL execution, contradiction & Simpson's paradox checks, and bounded stopping control.
4. **Evidence Validation & Synthesis:** Cryptographically hashed evidence ledgers, claim verification against computed outputs, and structured executive synthesis.

## 5. Core Use Cases
1. **Upload & Profile:** Upload `.csv` or `.xlsx`/`.xls` files, inspect schema, missingness, completeness, and analytical readiness.
2. **Autonomous & Guided Investigation:** Run a six-stage investigation in Investigation Studio to test hypotheses, detect anomalies/drivers, and produce a Decision Brief.
3. **Interactive Analytics & Modeling:** Inspect KPIs, recommended visualizations, and train/evaluate zero-leakage classification or regression models.
4. **Relational SQL Intelligence & Change Detection:** Query multi-table collections via validated SQL and detect statistically meaningful drift across dataset versions.
5. **Governance & Auditability:** Enforce RBAC (`SUPER_ADMIN`, `ANALYST`, `VIEWER`, `DECISION_MAKER`) and record security/analytical audit events.

## 6. Expected Outputs
- Versioned `DatasetVersion` records with SHA-256 hashes and completeness metadata.
- `DatasetIntelligenceProfile` (semantic roles, quality dimensions, capability map, candidate opportunities).
- Six-stage `WorkflowInvestigationView` with `OperationRecord` items and `AdaptiveInvestigationGraph`.
- Evidence ledger entries, statistical test outputs (statistic, p-value, effect size), ML evaluation metrics, and `DecisionBrief` / executive reports.

## 7. What AURA Does Not Claim to Solve
- AURA does **not** run five independently trained foundation models or external LLM agents; its five canonical agents are deterministic/heuristic Python coordination and analytical modules.
- AURA does **not** guarantee causal proof from observational tabular data alone.
- AURA does **not** compute `roc_auc` in `MLService.train_and_evaluate` today, and does **not** claim a single universal "AURA accuracy" percentage across unrelated datasets.
- AURA does **not** provide automated self-service account deletion or fixed data-retention purging schedules yet.

## 8. Implemented vs. Planned Functionality
| Capability | Status | Implementation Location |
| :--- | :--- | :--- |
| CSV / XLSX ingestion, versioning, SHA-256, JSON normalization | **Implemented** | `backend/app/services/dataset_service.py`, `backend/app/core/json_utils.py` |
| Dataset profiling, quality, identifier quarantine, discovery | **Implemented** | `profiler_service.py`, `dataset_intelligence_service.py`, `discovery_intelligence_engine.py` |
| 5 canonical agents & 6-stage investigation workflow | **Implemented** | `backend/app/services/agents/*`, `investigation_service.py`, `workflow_engine_service.py` |
| Statistical tests (ANOVA, Welch t, Mann-Whitney, Chi-square, Pearson) | **Implemented** | `backend/app/services/analytics_service.py`, `statistical_interpretation_service.py` |
| Zero-leakage ML training & CV (`MLService`) | **Implemented** | `backend/app/services/ml_service.py` |
| Relational SQL intelligence & continuous change detection | **Implemented** | `sql_intelligence_engine.py`, `continuous_intelligence_service.py` |
| Auth, RBAC, Public Registration (`ANALYST`), Forgot-Password OTP | **Implemented** | `auth.py`, `auth_service.py`, `governance.py` |
| Legacy banking incident simulator (`incident.py` / `simulation/*`) | **Dormant / Unmounted** | `backend/app/api/v1/incident.py` (not mounted in `api.py`) |
| Mandatory login 2FA, automated account deletion, `roc_auc` metric | **Not Active / Planned** | Excluded by design or not yet implemented |
