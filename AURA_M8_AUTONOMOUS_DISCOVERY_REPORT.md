# AURA M8 — AUTONOMOUS DISCOVERY & INVESTIGATION OPPORTUNITY INTELLIGENCE REPORT

**Project:** Autonomous Universal Research & Analytics (AURA)  
**Mission:** 8 — Autonomous Discovery & Investigation Opportunity Intelligence  
**Date:** November 2026  
**Status:** COMPLETE & VERIFIED  

---

## 1. Initial Discovery Capability Audit

Prior to Mission 8, AURA's discovery layer exhibited key architectural limitations:
1. **Hardcoded Canned Questions:** `InvestigationService.generate_suggestions()` relied on static `if "churn" in cols_lower:` logic, producing identical predefined strings whenever column names matched, rather than inspecting real data patterns.
2. **Missing Empirical Signal Evaluation:** Suggestions were generated without calculating statistical variance, correlations, group divergence, or missingness rates.
3. **No Prioritization or Scoring:** Suggestions were returned as an unranked, unweighted list with no mathematical or logical rationale explaining why one investigation was prioritized over another.
4. **No Minimum Sufficient Discovery:** Redundant inquiries targeting the exact same variables could not be suppressed, leading to potential investigation sprawl.
5. **Static Post-Execution State:** Once generated, candidate suggestions never evolved or updated as real analytical outcomes arrived from M6.

---

## 2. Autonomous Discovery Architecture

Mission 8 implements a dedicated, dataset-grounded intelligence layer centered around `DiscoveryIntelligenceEngine` and structured Pydantic schemas in `app/schemas/discovery.py`.

```
Dataset (DataFrame & Vault)
  │
  ▼
DatasetIntelligenceService (M3 Profile: Variables, Structure, Quarantined Keys)
  │
  ▼
DiscoveryIntelligenceEngine (M8)
  ├── 1. Empirical Signal Scanner (Correlations, ANOVA, Skewness, Missingness)
  ├── 2. Strict Anti-Leakage & Identifier Quarantine Filter
  ├── 3. Transparent Multi-Criteria Prioritization Formulation
  └── 4. Redundancy & Budget De-Duplication (Minimum Sufficient Discovery)
  │
  ├──► Output A: DiscoveryOpportunityProfile (REST API POST /discovery/opportunities)
  ├──► Output B: InvestigationSuggestion (Prioritized & Evidence-Backed)
  └──► Output C: M5 Planning Integration & M6 Adaptive Opportunity State Refinement
```

---

## 3. Opportunity Categories Implemented

The discovery engine dynamically evaluates four empirical categories:

| Category | Empirical Detection Rule | Statistical Metric | Example Investigative Output |
|:---|:---|:---|:---|
| **OUTCOME_ASSOCIATION** | Pearson $\|r\| \ge 0.15$ (or $\ge 0.08$ on designated targets) across $\ge 15$ complete records. | Correlation $r$, $p$-value | *Association Between Total Charges & Churn* |
| **SEGMENT_DIFFERENCE** | One-Way ANOVA across categorical cohorts with $F > 3.0$ and $p < 0.05$ across $\ge 30$ records. | ANOVA $F$-statistic, $p$-value | *Segment Variance in Tenure Months by Contract Type* |
| **DISTRIBUTIONAL_IRREGULARITY** | Skewness $\|s\| > 2.0$ or outlier rate $> 5\%$ beyond $1.5 	imes 	ext{IQR}$ across $\ge 20$ records. | Skewness, Kurtosis, Outlier % | *Distributional Asymmetry in Tenure Months* |
| **DATA_QUALITY_ANOMALY** | Missingness rate $> 15\%$ across analytical variables. | Missing count & percentage | *Missingness Concentration in Monthly Charges* |

---

## 4. Multi-Criteria Prioritization Formulation

Every candidate opportunity receives a transparent, reproducible composite priority score ($0.0$ to $100.0$):

$$	ext{Composite Priority Score} = 100 	imes \left(0.35 \cdot S + 0.25 \cdot A + 0.20 \cdot F + 0.20 \cdot Vight)$$

Where:
- **Signal Strength ($S \in [0, 1]$):** Normalized empirical magnitude of the pattern (e.g. $\|r\|$, normalized $F$-ratio, or skewness).
- **Data Adequacy ($A \in [0, 1]$):** Sample size backing the observation, scaling linearly up to 100 records ($N / 100$).
- **Analytical Feasibility ($F \in [0, 1]$):** Method availability in M5 inventory and complete absence of identifier contamination ($F = 1.0$ for clean analytical variables).
- **Potential Investigative Value ($V \in [0, 1]$):** Domain relevance and decision impact ($0.85$ for outcome targets, $0.80$ for segment divergence, $0.65$ for distributional checks).

### Priority Tiers & Minimum Sufficient Discovery
- **HIGH:** Composite score $\ge 70.0$
- **MEDIUM:** Composite score between $50.0$ and $69.9$
- **LOW:** Composite score $< 50.0$
- **De-duplication:** All candidate opportunities targeting the exact same variable pair as a higher-ranked opportunity are suppressed with an explicit `suppression_reason`.

---

## 5. Adaptive Refinement & Dynamic Evolution

`DiscoveryIntelligenceEngine.update_opportunity_status()` bridges M8 discovery with the M6 Adaptive Investigation loop:
- **`CONFIRMED`:** Statistical significance ($p < 0.05$) or `TERMINATE_SUCCESS` confirms the opportunity hypothesis.
- **`REVISED`:** Contradiction detected (`INVESTIGATE_CONTRADICTION`) revises the opportunity into a stratified subgroup drilldown.
- **`RESOLVED`:** Controller stopping decisions (`TERMINATE_NO_PROGRESS`, `TERMINATE_BUDGET_EXHAUSTED`) mark the exploration concluded.

---

## 6. Verification and Regression Results

```bash
# 1. Mission 8 Targeted Discovery Suite
PYTHONPATH=backend backend/venv/bin/pytest backend/tests/test_mission8_autonomous_discovery.py -q
6 passed in 2.29s

# 2. Mission Regression Suite (M2 through M8)
PYTHONPATH=backend backend/venv/bin/pytest backend/tests/test_mission* -q
130 passed, 4 warnings in 5.57s

# 3. Full Backend Test Suite (386 tests)
PYTHONPATH=backend backend/venv/bin/pytest backend/tests/ -q
386 passed, 263 warnings in 14.35s

# 4. Frontend Production Compilation
cd frontend && npm run build
✓ built in 976ms (0 TypeScript errors)
```

---

## 7. SQL Capability Assessment

- **Current Architecture:** Datasets reside in Pandas DataFrames, and statistical discovery routines operate via in-memory NumPy/SciPy algorithms.
- **SQL Representation in M8:**
  - Where SQL query inputs exist, they are preserved and displayed in opportunity execution pathways.
  - AURA honestly reports that relational SQL-native discovery (e.g. pushdown queries to DuckDB/PostgreSQL) is not yet active, avoiding false marketing claims of SQL-native autonomous discovery.

---

## 8. Non-Negotiable Preservation Audit

Direct SQLite table count audit of `aura.db` confirms zero table drops, zero schema migrations, and zero data loss:
- `datasets`: 18
- `dataset_versions`: 30
- `users`: 20
- `roles`: 5
- `permissions`: 4
- `sessions`: 509
- `audit_events`: 684
- `incident_records`: 32
- The **five canonical agents** (`ORCHESTRATOR`, `DATA_INTELLIGENCE`, `ANALYSIS_MODEL_INTELLIGENCE`, `REASONING_DECISION`, `EVIDENCE_OUTCOME`) remain unchanged.

---

## 9. Visual Verification Screenshots

All 5 visual verification screenshots were captured at `1440x900` resolution and saved to `M8_VISUAL_VERIFICATION/`:

| Screenshot | File Path | Verified Content |
|:---|:---|:---|
| **01 Overview** | `M8_VISUAL_VERIFICATION/M8_SCREENSHOT_01_DISCOVERY_OVERVIEW.png` | Composer showing prioritized Autonomous Discovery Opportunities with HIGH/MEDIUM badges and priority scores. |
| **02 Expanded** | `M8_VISUAL_VERIFICATION/M8_SCREENSHOT_02_OPPORTUNITY_EXPANDED.png` | Expanded opportunity card showing variables, target outcome, evidence grounding, and recommended next steps. |
| **03 Rationale** | `M8_VISUAL_VERIFICATION/M8_SCREENSHOT_03_PRIORITY_RATIONALE.png` | Prioritization Rationale box displaying transparent scoring logic and empirical justifications. |
| **04 Selected** | `M8_VISUAL_VERIFICATION/M8_SCREENSHOT_04_OPPORTUNITY_SELECTED.png` | Opportunity selected into objective composer; Question Understanding & M5 Plan preview cards automatically synthesized. |
| **05 Workflow** | `M8_VISUAL_VERIFICATION/M8_SCREENSHOT_05_RESULTING_WORKFLOW.png` | Resulting Canonical Six-Stage Workflow and Adaptive Graph executing the selected opportunity. |

---

## 10. Final Verdict

- **Autonomous Discovery Demonstrated:** YES — Generates empirical, dataset-specific opportunities and rejects tiny/unsupported datasets.
- **Evidence Grounding Demonstrated:** YES — Opportunities backed by actual correlations, ANOVA, skewness, and missingness metrics.
- **Transparent Prioritization Demonstrated:** YES — Multi-criteria mathematical score breakdown with clear rationale.
- **Redundancy Suppression Demonstrated:** YES — Suppresses duplicate investigations on identical variable pairs.
- **Visual Verification & Tests Passed:** YES — 386 backend tests passed, frontend build clean, all 5 screenshots verified.

**OFFICIAL M8 VERDICT:**  
`M8 AUTONOMOUS DISCOVERY & OPPORTUNITY INTELLIGENCE COMPLETE AND VERIFIED`
