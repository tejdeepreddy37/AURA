# AURA — Canonical Six-Stage Workflow Specification

## 1. End-to-End Flow

```mermaid
flowchart TD
    U["DATA UPLOAD (DatasetService)"] --> S1["Stage 1: Data Intelligence"]
    S1 --> S2["Stage 2: Discovery & Exploration"]
    S2 --> S3["Stage 3: Investigation Planning"]
    S3 --> S4["Stage 4: Analytical Investigation"]
    S4 --> S5["Stage 5: Evidence & Validation"]
    S5 --> S6["Stage 6: Intelligence Synthesis"]
    S6 --> DB["Final Decision Brief (AnalyticalInvestigationRecord)"]
```

## 2. Stage-by-Stage Specification (`backend/app/schemas/workflow.py` & `workflow_engine_service.py`)

Note: Stage-to-agent ownership reflects actual code execution rather than an artificial 1-to-1 split.

| Stage ID & Label | Trigger / Input | Responsible Agents & Services | Processing & Outputs | Persisted Record | Failure / Retry |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. `STAGE_01_DATA_INTELLIGENCE`** (*Data Intelligence*) | Investigation start (`dataset_id`, `dataset_version_id`) | `DATA_INTELLIGENCE` (`DatasetIntelligenceService`, `ProfilerService`) | Schema & grain inspection, identifier quarantine, data quality & capability assessment | `AnalyticalInvestigationRecord` (`question_understanding`, `dataset_intelligence`) | `FAILED` / `BLOCKED` if dataset missing or `UNSUPPORTED`; user selects valid dataset/version |
| **2. `STAGE_02_DISCOVERY_EXPLORATION`** (*Discovery & Exploration*) | Ready dataset profile & objective | `DATA_INTELLIGENCE` + `ORCHESTRATOR` (`DiscoveryIntelligenceEngine`, `QuestionUnderstandingService`) | Variable grounding, ambiguity detection, data-grounded opportunity discovery & hypotheses | `question_understanding`, discovery candidates | Ambiguity/unsupported objective flagged without fabricating results |
| **3. `STAGE_03_INVESTIGATION_PLANNING`** (*Investigation Planning*) | Grounded question + capability map | `ORCHESTRATOR` (`AnalyticalPlanningService`) | Builds DAG-validated, dependency-aware `AnalyticalPlan` with method selection & budget (`max_steps`) | `analytical_plan`, `plan_revisions` | Invalid DAG or unsupported method rejected prior to execution |
| **4. `STAGE_04_ANALYTICAL_INVESTIGATION`** (*Analytical Investigation*) | Approved `AnalyticalPlan` | `ANALYSIS_MODEL_INTELLIGENCE` + `ORCHESTRATOR` (`AdaptiveInvestigationEngine`, `AnalyticsService`, `MLService`) | Executes real statistical/ML methods, evaluates adaptive branches (`ADAPTIVE_BRANCH`), checks stopping rules (`STOPPING_DECISION`) | `execution_records`, `adaptive_decisions` | Bounded step budget & no-progress controller stop execution cleanly (`PAUSED` / `COMPLETED` / `FAILED`) |
| **5. `STAGE_05_EVIDENCE_VALIDATION`** (*Evidence & Validation*) | Executed `execution_records` | `EVIDENCE_OUTCOME` (`EvidenceOutcomeAgent`, `ResultValidationService`) | Grades evidence, detects contradictions & Simpson's paradox, computes SHA-256 evidence seals | `evidence_ledger` | Conflicting/weak evidence lowers confidence and triggers abstention rather than overclaiming |
| **6. `STAGE_06_INTELLIGENCE_SYNTHESIS`** (*Intelligence Synthesis*) | Validated `evidence_ledger` | `REASONING_DECISION` + `EVIDENCE_OUTCOME` (`InvestigationService`) | Synthesizes executive summary, findings, limitations, and Decision Brief | `investigation_synthesis`, `deterministic_replay_token` | Honest abstention when evidence is inconclusive |

## 3. UI State Rules (`SixStageWorkflowPanel.tsx`)
- Stages display real backend states (`PENDING`, `IN_PROGRESS` / Running, `COMPLETED`, `FAILED`, `BLOCKED` / Requires attention).
- No fabricated progress percentages or simulated streaming thoughts; every operation row maps to a persisted `OperationRecord`.
