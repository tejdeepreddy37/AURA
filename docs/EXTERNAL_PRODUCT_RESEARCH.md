# External Product Research & Design Lessons for AURA

**Document:** `docs/EXTERNAL_PRODUCT_RESEARCH.md`  
**Date:** October 19, 2026  
**Audited Platforms:**
1. **ThoughtSpot Analytics & ThoughtSpot Analyst** (`https://www.thoughtspot.com/product/analytics`, `https://www.thoughtspot.com/analyst`)
2. **Hex AI & Hex Documentation** (`https://hex.tech/capability/ai/`, `https://learn.hex.tech/docs`)
3. **Microsoft Power BI Copilot** (`https://learn.microsoft.com/en-ie/power-bi/create-reports/copilot-introduction`)

---

## 1. Executive Summary

Modern AI-augmented and agentic analytics products have evolved beyond static dashboards and basic text-to-SQL toys. Industry leaders address the core user anxiety—*“Can I trust what the AI computed?”*—through consistent structural design choices:

1. **Grounded Context Before Generation:** ThoughtSpot and Hex anchor every query to a verified semantic model or dataset schema. Unbounded chat without dataset grounding produces hallucinations.
2. **Visible Analytical Lineage & Code Execution:** Rather than presenting an unsupported LLM narrative, Hex and Power BI Copilot expose the generated query, parameters, filters, and sample sizes alongside the chart.
3. **Verification & Governance Boundaries:** ThoughtSpot Analyst explicitly tags answers as *Verified* or *Ad-hoc*. Power BI Copilot requires model authors to prepare synonyms and verified measures to prevent misleading aggregations.
4. **Semantic Chart Defaults:** ThoughtSpot’s Search-to-Visualization automatically selects visual forms based on column cardinality and semantic data types (e.g., bar charts for low-cardinality categories, line charts for continuous dates, distributions for numeric variables, and tables for identifiers).
5. **Progressive Disclosure of Agent Activity:** Rather than bombarding users with internal agent scratchpads, Hex and Power BI display high-level task progress with expanders for deeper analytical inspection.

---

## 2. Platform Analysis & Design Patterns

### 2.1 ThoughtSpot Analytics & ThoughtSpot Analyst
- **Core Value Proposition:** Conversational agentic analytics (Spotter) turning natural language into governed, real-time insights across enterprise data warehouses.
- **Question-to-Insight Workflow:**
  - Search/prompt bar is front-and-center on the landing view.
  - As users type, ThoughtSpot resolves tokens to schema columns, measures, or verified formulas.
  - Results are rendered as interactive "Answers" with an explicit provenance chip (e.g., `SUM(revenue) by region for last_quarter`).
- **Key Design Lesson for AURA:**
  - *Token & Column Grounding:* The search input must show which dataset columns were recognized before executing.
  - *Verified Evidence Seals:* AURA's cryptographic SHA-256 seals mirror ThoughtSpot’s "Verified Answer" stamp, giving analysts assurance that output numbers have not been tampered with.

### 2.2 Hex AI
- **Core Value Proposition:** Multiplayer analytics combining natural language prompts, SQL, Python, and interactive no-code widgets grounded in governed data connections.
- **Workflow & Interaction Design:**
  - Dual-mode experience: Business stakeholders interact with curated apps/dashboards; analysts inspect the underlying notebook logic and cell dependencies.
  - Follow-up exploration: When an insight is generated, Hex suggests contextual follow-up questions (e.g., *"Break this down by customer tier"* or *"Identify the top 3 contributing factors"*).
  - Explicit Statuses: Code execution cells clearly indicate `Queued`, `Running`, `Completed`, or `Failed` with millisecond timings.
- **Key Design Lesson for AURA:**
  - *Adaptive Follow-up Chains:* When an initial test identifies a significant group disparity or outlier, AURA should propose and execute a bounded follow-up step that investigates the root cause or tests sensitivity.
  - *No-Code Cell Transparency:* Display raw data samples and calculation recipes directly underneath findings so operators can verify calculations independently.

### 2.3 Power BI Copilot
- **Core Value Proposition:** GenAI assistant embedded in Power BI reports and semantic models for ad-hoc summaries, narrative generation, and visual construction.
- **Guardrails & Boundaries:**
  - Copilot explicitly distinguishes between report-scoped questions and tenant-wide queries.
  - When a requested visualization is unsuitable (e.g., trying to plot 10,000 unique customer IDs on a pie chart), Copilot rejects the chart type and explains why (cardinality limit).
  - Mandatory disclaimer: Emphasizes that generated summaries are AI-assisted and should be validated against source reports.
- **Key Design Lesson for AURA:**
  - *Semantic Suitability Checking:* The canvas visualizer must reject non-analytical dimensions (such as unique IDs) as group-by categories, falling back to sensible categorical features or numeric distributions.
  - *Mandatory Causal Disclaimers:* In every Decision Brief, explicitly distinguish correlation from causation.

---

## 3. Actionable Implementation Matrix for AURA

| Design Dimension | Industry Best Practice | AURA Implementation Action |
|:---|:---|:---|
| **First Screen Experience** | Prominent question bar + dataset context + recent trustworthy findings | Transform landing view into a unified **Overview** answering: *Which dataset? What is its quality? What can I ask? What ran recently? What needs attention?* |
| **Navigation Structure** | Clear grouping separating workspace, analytics, reports, and governance | Standardize navigation into: `Overview`, `Investigations`, `Data Workspace`, `Analytics`, `Findings & Reports`, `Agent Activity`, `Governance & Audit`, `Settings`. |
| **Default Charting** | Type-aware visualization; never default to high-cardinality ID dimensions | Inspect column types and uniqueness ratios; select ranked bars for categories, histograms for metrics, and line charts for temporal series. |
| **Anomaly Presentation** | Transparent disclosure without destructive record alteration | Highlight records like `tenure_months = 999` in data quality, explain IQR detection rule, and offer interactive sensitivity toggles without purging data. |
| **Investigation Flow** | Bounded multi-step reasoning with adaptive follow-ups | Execute a bounded chain (Orchestrator → Data Intel → Analysis → Reasoning → Evidence) with conditional follow-up testing upon detecting anomalies or high variance. |
| **Evidence & Seals** | Verifiable data provenance and explicit confidence ratings | Every claim links to `dataset_id`, `version_id`, `sample_size`, `raw_values`, and SHA-256 calculation hashes. |
