# AURA — Team Onboarding Guide (15–20 Minutes)

## 1. What AURA Is & Why It Matters
AURA is an analytical investigation platform that turns raw tabular datasets (`.csv`, `.xlsx`) into reproducible, evidence-backed findings. Rather than acting as an ungrounded chatbot or static dashboard, AURA enforces statistical guardrails, dataset versioning, and traceable evidence ledgers.

## 2. What Happens After You Upload a Dataset
1. **Upload (`POST /api/v1/analytics/upload`):** `DatasetService.register_dataset()` parses CSV/Excel into a Pandas DataFrame, normalizes timestamps/NaNs/NumPy types via `normalize_for_json()`, computes SHA-256, and commits `Dataset` + `DatasetVersion` v1 atomically.
2. **Profiling & Intelligence:** `ProfilerService` and `DatasetIntelligenceService` infer semantic column roles, detect identifiers, score data quality, and map supported analytical capabilities.
3. **Six-Stage Investigation (`InvestigationStudioView`):**
   - Stage 1 (`Data Intelligence`) -> Stage 2 (`Discovery & Exploration`) -> Stage 3 (`Investigation Planning`) -> Stage 4 (`Analytical Investigation`) -> Stage 5 (`Evidence & Validation`) -> Stage 6 (`Intelligence Synthesis`).
4. **Agents:** `ORCHESTRATOR` plans and coordinates `DATA_INTELLIGENCE`, `ANALYSIS_MODEL_INTELLIGENCE`, `REASONING_DECISION`, and `EVIDENCE_OUTCOME`.
5. **Outputs & Validation:** Statistical tests (t-test, Mann-Whitney, ANOVA, Chi-square, Pearson), zero-leakage ML metrics, SHA-256-sealed evidence ledger entries, and a Decision Brief.

## 3. Local Development Quickstart
- **Backend tests:**
  `ENVIRONMENT=test DATABASE_URL=sqlite:///./aura_test.db PYTHONPATH=backend backend/venv/bin/pytest backend/tests/ -q`
- **Frontend tests & build:**
  `cd frontend && npm test && npx tsc -b && npm run build`

## 4. Known Limitations
- Legacy banking-incident simulation views/services exist in the repo for historical test compatibility (`incident.py` is unmounted from `api.py`).
- Automated self-service account deletion, fixed data-retention purging, and `roc_auc` in `MLService` are not currently implemented.
- Public support email is intentionally unpublished (`LegalSupportView.tsx`).
