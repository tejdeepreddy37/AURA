# AURA — Controlled Demonstration Checklist & Operator Guide

**Target System:** AURA — Agentic Unified Reasoning Assistance  
**Directory:** `/Users/ptejdeepreddy/.gemini/antigravity/scratch/aura-ai`  
**Target Environment:** Local Verified Demonstration Baseline  
**Verification Date:** October 17, 2026  
**Status:** **READY FOR CONTROLLED DEMONSTRATION**

---

## 1. System Startup & Safe Shutdown Instructions

### 1.1 Startup Sequence

Open two independent terminal windows (or persistent terminal sessions):

#### Terminal 1: Backend API Gateway & Agents
```bash
cd /Users/ptejdeepreddy/.gemini/antigravity/scratch/aura-ai/backend
source venv/bin/activate
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
*Expected Startup Output:*
```
INFO:     Started server process [PID]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

#### Terminal 2: React 19 Frontend Client
```bash
cd /Users/ptejdeepreddy/.gemini/antigravity/scratch/aura-ai/frontend
npm run dev
```
*Expected Startup Output:*
```
  VITE v6.x.x  ready in ~200 ms

  ➜  Local:   http://localhost:5173/
  ➜  Network: use --host to expose
```

### 1.2 Health Check Verification
In a separate terminal or browser tab, verify health probes:
```bash
curl -s http://127.0.0.1:8000/health
# Expected: {"status":"healthy","service":"AURA AI"}

curl -s http://127.0.0.1:8000/ready
# Expected: {"status":"ready","database":"connected"}
```

### 1.3 Safe Shutdown Sequence
To safely shut down the demonstration environment without data corruption:
1. In Terminal 2 (Frontend), press `Ctrl + C`.
2. In Terminal 1 (Backend), press `Ctrl + C`. Wait for:
   ```
   INFO:     Waiting for application shutdown.
   INFO:     Application shutdown complete.
   INFO:     Finished server process [PID]
   ```
3. Never force-kill with `kill -9` while database writes are active. SQLite WAL checkpoints cleanly on graceful process exit.

---

## 2. Safety & Data Protection Protocol

> [!IMPORTANT]
> **READ-ONLY DEMONSTRATION INVARIANT**
> - All demonstration steps below are strictly read-only inspection operations.
> - **DO NOT** execute "Delete Dataset", "Purge Audit Logs", or run automated database cleaning scripts during the demonstration.
> - **DO NOT** run ad-hoc scripts that write to `vault/reports/` or `vault/datasets/`.
> - The live report vault contains 1,135 authoritative sealed reports matching backup `aura_backup_20261016_164431`. This storage is frozen.

---

## 3. Step-by-Step Controlled Demonstration Protocol

### Step 1: Authentication
1. Navigate to `http://localhost:5173` in Google Chrome or any modern browser.
2. The unified login screen is presented.
3. Authenticate using the configured demonstration credentials (e.g. `admin` account credentials configured in your environment; do not project or print credentials).
4. **Expected Observation:**
   - Successful JWT generation and storage.
   - Immediate redirect to the main navigation shell.
   - User profile badge reflects the administrator/analyst identity.

---

### Step 2: Open Power BI Canvas & Select Demonstration Dataset
1. In the left navigation menu, click **Power BI Canvas** (or Canvas Dashboard).
2. Locate the dataset selector dropdown at the top of the workspace.
3. Select the canonical verified dataset:
   - **Dataset Name:** `Saas Customer Churn Realistic`
   - **Dataset ID:** `ds_4cf9af8724c7`
   - **Active Version:** `Version 2` (`dsv_3468988eb355`, Derivation: `CLEANED`)
4. **Expected Observation:**
   - The UI loads data profiles and KPI metrics seamlessly.
   - The parent version `Version 1` (`dsv_bed4fb240603`, `RAW`) is reflected in the lineage metadata.

---

### Step 3: Demonstrate Dataset-Wide Metrics
1. Inspect the top four summary KPI cards before applying any dimension grouping:
2. **Expected Observations:**
   - **Card 1 (Total Records):** `600` (Subtitle: `Across all 600 records`)
   - **Card 2 (Distinct Customers):** `600` (Subtitle: `COUNT(DISTINCT customer_id) across dataset`)
   - **Card 3 (Total Tenure):** `21,266` (Subtitle: `SUM(tenure_months) across all 600 records`)
   - **Card 4 (Dataset Mean Tenure):** `35.44` (Subtitle: `MEAN(tenure_months) across dataset`)
3. **Presenter Talking Point:**
   - Highlight that these numbers are computed deterministically by the Python Analytics Engine across the entire dataset, not estimated by an LLM.

---

### Step 4: Group Tenure by `contract_type` (Categorical Dimension)
1. In the **Group By (Dimension)** selector, choose `contract_type`.
2. Ensure the **Metric** selector is set to `tenure_months` with aggregation `MEAN`.
3. **Expected Observations:**
   - Distinct Groups: `3` (`Month-to-month`, `One year`, `Two year`).
   - Bar Chart renders all 3 bars without truncation (no slice badge displayed).
   - KPI Card 4 shows: `35.44` with subtitle `MEAN(tenure_months) across dataset (Grouped avg: 36)`.
   - Max Group Callout shows: `MAX MEAN(tenure_months) group: Two year = 38.8`.
4. **Presenter Explanation (Mathematical Distinction):**
   - Explain the difference between:
     - **Row-level dataset mean (`35.4433`):** Total tenure (21,266) divided by total rows (600).
     - **Unweighted grouped mean (`36.0020`):** Simple average of the 3 category means:
       $$\frac{34.5549 (\text{Month-to-month, } N=319) + 34.6478 (\text{One year, } N=159) + 38.8033 (\text{Two year, } N=122)}{3} = 36.0020$$
   - Emphasize that AURA explicitly displays both values to avoid statistical conflation.

---

### Step 5: Group by `customer_id` (High-Cardinality Dimension & Top-20 Slice)
1. Change the **Group By (Dimension)** selector to `customer_id`.
2. **Expected Observations:**
   - An amber badge appears above the chart: **`Top 20 of 600 Groups`**.
   - The bar chart visualizes the top 20 customers by tenure (descending).
   - Chart slice summary displays:
     - **Slice Sum:** `1,398.0` (sum of tenure for the top 20 customers only).
     - **Slice Average:** `69.9` (mean tenure of the top 20 customers only).
     - **Max Group:** `CUST-10491 = 71.0`.
   - The KPI cards at the top continue to display dataset-wide totals (`600` rows, `21,266` sum, `35.44` mean).
3. **Presenter Explanation (Top-20 Scope & Mathematical Identity):**
   - Point out that the chart slice is explicitly labeled so viewers know `1,398.0` and `69.9` represent the visible slice, not the entire dataset.
   - Explain why `dataset_mean` (`35.44`) equals `grouped_mean` (`35.44`): Because each customer has exactly 1 row ($n_k = 1$), the average of 600 single-item averages is mathematically identical to the average of all 600 rows.

---

### Step 6: Provenance & Version Traceability
1. Click the **View Provenance / Calculation Trace** button in the Canvas toolbar.
2. **Expected Observations:**
   - Modal reveals the exact calculation lineage:
     - Dataset ID: `ds_4cf9af8724c7`
     - Version ID: `dsv_3468988eb355` (Cleaned from `dsv_bed4fb240603`)
     - Source File SHA-256: `1d557b6b8dbc170300cd7a1dde846b466b7a2f5dbbe8767e5335c0edc98e34a9`
     - Deterministic Computation Engine: `StatisticalAnalyticsEngine`
3. Close the modal.

---

### Step 7: Agent Studio & Canonical Five Agents
1. In the navigation menu, select **Agent Studio** (or Agent Control Center).
2. Verify the 5 canonical agents displayed in the architecture panel:
   - `ORCHESTRATOR` — Meta-cognitive workflow coordination & query routing
   - `DATA_INTELLIGENCE` — Schema profiling, quality auditing, cleaning
   - `ANALYSIS_MODEL_INTELLIGENCE` — Statistical aggregations & scikit-learn ML
   - `REASONING_DECISION` — Contextual decision matrix & prescriptive options
   - `EVIDENCE_OUTCOME` — Grounded evidence verification & cryptographic report sealing
3. Observe the **Suggested Queries** pill container below the query input.
4. **Expected Observations:**
   - 4 dynamic, schema-grounded query suggestions appear based on the active dataset:
     1. *"What is the average tenure months grouped by contract type?"*
     2. *"Which features correlate highest with tenure months?"*
     3. *"Build a predictive classification model to predict churn"*
     4. *"Audit data quality in tenure months and generate an executive report"*
   - No hallucinated column names (all references match real dataset columns).

---

### Step 8: Audit Logs & Category Segregation
1. In the navigation menu, navigate to **Governance & Audit Logs**.
2. **Expected Observations:**
   - **Default View (`Operational & Security`):** Displays **111** events. All events reflect genuine operational activity (logins, role checks, dataset access, report seals). Zero synthetic cyber scenario events are shown.
   - **Filter Switch 1 (`Archived Cyber Scenarios`):** Click the category tab/dropdown for `Archived Cyber Scenarios`. Displays **227** historical benchmark events.
   - **Filter Switch 2 (`All Records`):** Click `All Records`. Displays all **338** events (111 + 227 = 338, verified disjoint union).
   - **Pagination Test:** Click to Page 2 (offset 50) and observe zero overlapping records with Page 1.
3. **Presenter Talking Point:**
   - Historical audit records are preserved immutably rather than deleted, fulfilling enterprise compliance requirements while keeping operational views clutter-free.

---

### Step 9: Boundary & Roadmap Distinction
1. Conclude the demonstration by presenting the platform boundary:
   - **Current Verified Capabilities:**
     - Deterministic calculations (zero LLM hallucinations in metrics).
     - Full cryptographic evidence trail (`EvidenceObject` with SHA-256 seals).
     - Strict 5-agent coordination.
     - Immutable dataset versioning and lineage DAGs.
     - Strict RBAC and category-segregated audit trails.
   - **Roadmap / Planned Enhancements (Not in Scope for Current Release):**
     - External live SMTP delivery (currently running in verified Safe Dev Mode).
     - Streaming WebSocket progress updates for long-running hyperparameter grids.
     - Distributed multi-tenant Parquet storage clustering.

---

## 4. Emergency Troubleshooting

| Symptom | Cause | Solution |
| :--- | :--- | :--- |
| Port 8000 already in use | Stale uvicorn process running | Run `lsof -i :8000` and terminate the orphaned PID. |
| Port 5173 already in use | Stale Vite dev server running | Run `lsof -i :5173` and terminate the orphaned PID. |
| Canvas displays 0 records | Incorrect dataset selected | Re-select `Saas Customer Churn Realistic` (`ds_4cf9af8724c7`, `Version 2`). |
| Database locked error | Multiple simultaneous write processes | Ensure no concurrent test suites or write scripts are running against `aura.db`. |
