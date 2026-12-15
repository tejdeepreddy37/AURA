# AURA — Technical Interview Defence Guide

All answers below reflect AURA's actual implemented codebase.

1. **Why did you build AURA?**
   To bridge the gap between raw spreadsheets/BI dashboards (which lack statistical validation and hypothesis planning) and generic LLMs (which can hallucinate numbers without dataset provenance).
2. **Why is it needed?**
   Analysts frequently make mistakes from identifier leakage, small-group noise, outliers, or Simpson's paradox. AURA encodes those checks into a reproducible investigation pipeline.
3. **Why not just use Power BI?**
   BI tools visualize metrics you already know to slice. AURA automatically profiles data readiness, discovers candidate opportunities, plans a DAG of statistical/ML tests, checks contradictions, and produces a validated Decision Brief.
4. **Why not just use a generic LLM?**
   Generic LLMs do not guarantee deterministic numeric computation, zero-leakage train/test splits, or reproducible SHA-256-linked evidence records. AURA computes all numbers deterministically in Python (`pandas`, `scipy`, `scikit-learn`) and verifies claims against raw outputs.
5. **What is agentic about the system?**
   AURA separates responsibilities across five coordinated modules (`AgentRegistry`) and an adaptive investigation engine (`AdaptiveInvestigationEngine`) that evaluates intermediate evidence, branches when contradictions or confounding appear, and stops when budget or no-progress criteria trigger.
6. **How are the five agents different?**
   `ORCHESTRATOR` plans & coordinates; `DATA_INTELLIGENCE` profiles schema & quality; `ANALYSIS_MODEL_INTELLIGENCE` runs aggregations, statistical tests, and ML; `REASONING_DECISION` synthesizes structured findings; `EVIDENCE_OUTCOME` verifies claims against computed numbers.
7. **How are investigations planned?**
   `QuestionUnderstandingService` grounds variables and detects ambiguities; `AnalyticalPlanningService` builds a capability-verified, dependency-aware DAG (`AnalyticalPlan`) constrained by dataset readiness and step budget.
8. **How do you avoid hallucinated conclusions?**
   `EvidenceOutcomeAgent` and `ResultValidationService` validate synthesized claims against actual computed outputs, and `InvestigationService` / `WorkflowEngineService` abstain honestly when evidence is inconclusive.
9. **How is evidence traceable?**
   Every `DatasetVersion` has a SHA-256 hash and lineage metadata; investigation steps, adaptive decisions, and evidence ledger entries are persisted in `AnalyticalInvestigationRecord` with deterministic replay tokens.
10. **How is accuracy evaluated?**
    We do not invent a single global accuracy number. `MLService` uses zero-leakage `Pipeline`s, holdout splits, and k-fold CV (reporting accuracy, weighted precision/recall/F1, R2, RMSE, MAE); `AnalyticsService` reports exact test statistics, p-values, and effect sizes (Cohen's d, Cramér's V).
11. **How do you handle missing or invalid data?**
    `DatasetService` + `normalize_for_json()` converts `NaT`/`NaN`/`pd.NA`/inf to JSON `null` and timestamps to ISO 8601, rolls back failed DB transactions atomically, and `DatasetIntelligenceService` flags missingness and partial dataset completeness explicitly.
12. **How is the system scalable?**
    Stateless FastAPI backend + React SPA with route-level code splitting, PostgreSQL persistence (Neon) with pooled connections, and Parquet caching where local storage is available. Large-scale distributed compute (e.g. Spark) is not used; current DataFrame processing is single-node in-memory.
13. **What are the system limitations?**
    Deterministic/heuristic Python agents rather than foundation models; single-node Pandas memory bounds; `roc_auc` not yet computed in `MLService`; legacy simulation modules still present in repo (unmounted); no automated account deletion/retention scheduler yet.
14. **What would you improve next?**
    Add `roc_auc` for binary classification in `MLService`, remove/archive dormant legacy simulation files after deprecation sign-off, add background async job queues for large datasets, and configure automated data retention policies.
