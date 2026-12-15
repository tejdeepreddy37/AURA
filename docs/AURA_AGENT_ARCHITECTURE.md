# AURA — Canonical Agent Architecture

## 1. Design Principle & Honest Classification
AURA's `AgentRegistry` (`backend/app/services/agents/agent_registry.py`) registers **exactly five canonical agents**. These are structured Python coordination and analytical modules—**not** five independently trained foundation models or external LLM wrappers. Each agent has a distinct role in the `OrchestratorAgent.execute_workflow()` pipeline (`POST /api/v1/agents/orchestrate` and `POST /api/v1/analytics/query`) and maps to the six-stage investigation workflow.

## 2. Agent Responsibility Matrix

| Canonical ID | Class (`backend/app/services/agents/`) | Purpose | Inputs | Services Called | Outputs | Limitations |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `ORCHESTRATOR` | `OrchestratorAgent` | Plans multi-step `ExecutionPlan` DAG, coordinates specialist agents, aggregates trace | User query, `dataset_id`, `version_id`, session | `DatasetService`, `DataIntelligenceAgent`, `AnalysisModelIntelligenceAgent`, `ReasoningDecisionAgent`, `EvidenceOutcomeAgent` | `ExecutionPlan`, `AgentExecutionTrace`, `QueryResponse` | Sequential execution of planned steps; not an open-ended autonomous loop in `/agents/orchestrate` |
| `DATA_INTELLIGENCE` | `DataIntelligenceAgent` | Profiles dataset schema, quality, missingness, duplicates, and readiness | `dataset_id`, `version_id`, DataFrame | `DatasetService`, `ProfilerService`, `DatasetIntelligenceService` | Dataset profile, quality diagnostics, semantic roles | Operates on tabular DataFrames; large datasets bounded by memory/JSON storage |
| `ANALYSIS_MODEL_INTELLIGENCE` | `AnalysisModelIntelligenceAgent` | Executes aggregations, statistical tests, and zero-leakage ML training/CV | Query intent, DataFrame, target/feature columns | `AnalyticsService`, `MLService` | Descriptive stats, test statistics/p-values, CV & holdout metrics | Does not compute `roc_auc`; only trains when a valid target/task is specified |
| `REASONING_DECISION` | `ReasoningDecisionAgent` | Synthesizes structured analytical answers and recommendations from computed results | Query, profile, analytics/ML outputs | Internal synthesis logic (`synthesize_answer`) | Structured answer, key drivers, confidence/abstention flags | Rule/heuristic-based synthesis; abstains when evidence is insufficient |
| `EVIDENCE_OUTCOME` | `EvidenceOutcomeAgent` | Verifies synthesized claims against raw computed numbers and assembles executive report | Synthesized answer, analytics/ML outputs, profile | `ResultValidationService`, `validate_answer_claims`, `assemble_executive_report` | Verification status, discrepancy flags, executive report | Verifies internal consistency against computed outputs, not external ground truth |

## 3. Architecture Evaluation (Overlaps & Boundaries)
- **Clear separation:** Data profiling (`DATA_INTELLIGENCE`), numeric/ML computation (`ANALYSIS_MODEL_INTELLIGENCE`), narrative/decision synthesis (`REASONING_DECISION`), and numeric claim verification (`EVIDENCE_OUTCOME`) are cleanly separated.
- **Orchestration vs. Investigation Engine:** `OrchestratorAgent` drives the direct query/orchestration endpoint (`/agents/orchestrate`), while `InvestigationService` + `AdaptiveInvestigationEngine` + `WorkflowEngineService` drive the persisted six-stage investigation lifecycle (`/investigations/*`).
- **Legacy agents excluded:** Four older banking-incident agents (`behavioral_evidence_agent.py`, `change_provenance_agent.py`, `mission_recovery_coordinator.py`, `response_planner.py`) remain outside `AgentRegistry` and are not part of active AURA analytics.
