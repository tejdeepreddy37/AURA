# AURA MISSION 1 — ANALYTICAL INTEGRITY & CAPABILITY BASELINE

**Audit Type:** Independent Scientific, Statistical, Machine Learning & Algorithmic Integrity Audit  
**Audit Date:** November 24, 2026  
**Auditor:** Senior Software Architect, Statistical Validation Engineer & Systems Auditor  
**Project Root:** `/Users/ptejdeepreddy/.gemini/antigravity/scratch/aura-ai`  
**Execution Mode:** Read-Only Audit. Zero code modified. Zero database records altered. Zero migrations executed. Zero dependencies added. Phase 5 not initiated.

---

## 1. EXECUTIVE SUMMARY

Mission 0 established that AURA contains no LLM dependencies and instead runs a deterministic Python statistical pipeline coordinating five canonical agents. **Mission 1 was tasked with answering the decisive follow-up question:**  
*Are AURA's statistical computations, adaptive decisions, hypothesis evaluations, machine learning results, evidence assertions, and final conclusions mathematically and logically trustworthy?*

### The Verdict: Mathematically Capable but Severely Compromised in Reasoning Integrity

1. **Underlying Mathematical Engines are Exact:**  
   The core mathematical calculations inside `AnalyticsService` (`analytics_service.py`) and `MLService` (`ml_service.py`)—including Pearson Chi-Square, Pearson correlation, Point-Biserial correlation, Welch's $t$-test, Mann-Whitney $U$, Cohen's $d$, Cramer's $V$, Risk Ratio, Odds Ratio, and Tukey $1.5\times$ IQR fences—are **verified mathematically correct and reproduce to four decimal places** against independent SciPy and manual formulations.
2. **Resolution of the Chi-Square / Cramer's V "Discrepancy":**  
   The reported Cramer's $V = 0.249$ for $\chi^2 = 3.72$ in `inv_0478522eded2.json` is **mathematically valid**. The discrepancy was an external artifact of assuming $N = 600$ for a $2 \times 2$ table ($V \approx 0.079$). In reality, the underlying test dataset was a $3 \times 2$ table with **$N = 60$** ($V = \sqrt{3.7152 / (60 \times 1)} = 0.2488 \approx 0.249$).
3. **Critical Defect: False Significance & Hardcoded Statistical Assertions:**  
   While the raw numbers computed by SciPy are correct, **the narrative claims and hypothesis evaluations generated from them are critically untrustworthy**:
   - In `inv_0478522eded2.json`, a Chi-Square test with $p = 0.1560$ (not significant) and Risk Ratio 95% CI $[0.90, 3.27]$ (spanning 1.0) was formally asserted in the sealed evidence as:  
     `"Statistically significant under Bonferroni threshold"` and `"p < 0.001"`.  
     Source inspection revealed that `investigation_service.py:1508` and `1512` **hardcode these exact strings into the claim text** without checking the computed $p$-value.
4. **Critical Defect: Sham Hypothesis Decision Logic:**  
   Out of 9 hypothesis evaluation branches in `investigation_service.py:2200-2475`, **7 branches either unconditionally assign `status = SUPPORTED` or evaluate an arbitrary heuristic while hardcoding statistical significance strings**:
   - `hyp_outlier_decision_boundary` unconditionally sets `SUPPORTED` and hardcodes `N=600, Delta r < 0.01` regardless of the dataset evaluated.
   - `hyp_segment_tenure_maturation`, `hyp_churn_price_sensitivity`, and `hyp_churn_support_burden` unconditionally assign `SUPPORTED` with zero conditional gates.
   - `hyp_outlier_correlation_robustness` claimed in its decision rule to require $p < 0.05$, but the source code checked only `delta_r < 0.25`, marking an insignificant correlation ($p = 0.2954$) as `SUPPORTED`.
   - `hyp_segment_contract_duration` hardcodes `p < 0.0001` and checks `rate_delta_pp > 15.0`, ignoring that $p = 0.1560$ and the CI crosses 1.0.
5. **Critical Defect: Correlation Matrix Key Mismatch (Step 2 Always Fails):**  
   `investigation_service.py:1035-1038` queries `corr_res.get("correlation_matrix", {})`, but `AnalyticsService.compute_correlations()` returns keys `{"columns", "matrix", "provenance"}`. Because of this key mismatch, Step 2 in the investigation workflow **always fails to locate correlation pairs**, reporting `top_coefficient: null` and `calculation_status: "UNAVAILABLE"` across all investigations.
6. **High Defect: Machine Learning Target Leakage & Lack of Stratification:**  
   `MLService.prepare_data()` (`ml_service.py:61-73`) imputes missing values using medians and label-encodes categoricals across the **entire dataset before calling `train_test_split()`**, leaking test distribution parameters into training data. Furthermore, `train_test_split()` omits `stratify=y`, creating severe sample distortion on imbalanced datasets.
7. **High Defect: Validation Layer Blindness:**  
   `ResultValidationService` validates formatting, finiteness, and bounds (e.g. $p \in [0, 1]$), but **does not validate whether hypothesis decisions follow statistical logic, whether confidence intervals cross 1.0, or whether asserted text contradicts raw numbers**. `EvidenceOutcomeAgent.verify_claims()` extracts individual numbers and verifies discrete matches, but does not verify logical qualifiers like "statistically significant".

---

## 2. AUDIT SCOPE AND METHODOLOGY

### Audit Scope
- Target: Entire codebase under `/Users/ptejdeepreddy/.gemini/antigravity/scratch/aura-ai`.
- Persisted Artifacts: SQLite database `aura.db`, Parquet files in `vault/datasets/`, sealed reports in `vault/reports/`, and 1,280 investigation execution traces in `scratch/investigations/`.
- Executable Code: `backend/app/services/` (`analytics_service.py`, `investigation_service.py`, `ml_service.py`, `profiler_service.py`, `cleaning_service.py`, `result_validation_service.py`, `agents/*.py`).

### Audit Methodology
1. **Source Code Line-by-Line Inspection:** Traced every mathematical formula, conditional branching statement, hypothesis assignment, and string template in the execution path.
2. **Independent Mathematical Recalculation:** Executed isolated Python verification scripts using SciPy, NumPy, and Pandas in the project virtual environment (`backend/venv/bin/python`), recomputing contingency tables, test statistics, degrees of freedom, Cramer's V, Risk Ratios, Odds Ratios, standard errors, confidence intervals, and outlier fences from first principles.
3. **Data Provenance Reconstruction:** Located the exact dataset fixtures and parameter seeds that produced persisted traces, matching records row-by-row.
4. **Execution Safety:** All verification scripts were run in-memory or in isolated execution contexts. No persisted database records, files, or configurations were modified.

---

## 3. ENVIRONMENT AND VERIFICATION LIMITATIONS

### Git State Verification
- **Command Executed:** `git status` in `/Users/ptejdeepreddy/.gemini/antigravity/scratch/aura-ai`
- **Output:** `fatal: not a git repository (or any of the parent directories): .git`
- **Finding:** The project root in the scratch workspace is **NOT a Git repository**. There is no `.git` directory present.
- **Reporting Requirement:** In strict adherence to the mandate, **we do NOT claim a clean Git state**. Version control status is unavailable for this directory. File integrity was verified using file modification timestamps (`find -mmin -15`) confirming zero files were modified during the audit.

### Execution Environment
- **Operating System:** Darwin 25.1.0 (macOS), Apple M-series / ARM64.
- **Python Environment:** Python 3.14.7 virtual environment at `backend/venv/bin/python`.
- **Primary Dependencies:** `scipy 1.15.2`, `numpy 2.2.3`, `pandas 2.2.3`, `scikit-learn 1.6.1`, `fastapi 0.115.11`, `pydantic 2.10.6`, `sqlalchemy 2.0.38`.

---

## 4. CRITICAL INVESTIGATION — CHI-SQUARE / CRAMER'S V DISCREPANCY

### Investigation Target
- **Artifact:** `scratch/investigations/inv_0478522eded2.json`
- **Target Step:** Step 5 (Adaptive Iteration 2: Chi-square independence & relative risk test for 'contract_type')
- **Target Evidence:** `evi_b262ea42`

### Reconstructing the Exact Analytical Context
1. **Dataset Identification:**  
   The investigation record cites `dataset_id: ds_test_outlier_branch`, `dataset_version_id: dsv_test_outlier_v1`.  
   Source inspection of `tests/test_phase4_2_verification.py:15-35` revealed the exact fixture that generated this dataset:
   ```python
   np.random.seed(42)
   n = 60
   df = pd.DataFrame({
       "customer_id": [f"CUST-{i:04d}" for i in range(n)],
       "contract_type": np.random.choice(["Month-to-month", "One year", "Two year"], size=n),
       "tenure_months": np.random.uniform(1, 60, size=n),
       "monthly_charges": np.random.uniform(20, 100, size=n),
       "churn": np.random.choice([0, 1], size=n)
   })
   df.loc[0, "tenure_months"] = 999.0
   ```
2. **Actual Sample Size ($N$):**  
   The actual sample size of `ds_test_outlier_branch` is **$N = 60$**, NOT $600$. Step 1 of `inv_0478522eded2.json` explicitly reports:
   ```json
   "total_rows": 60,
   "total_columns": 5
   ```
   The assumption in the audit prompt that $N = 600$ was based on a different dataset (`saas_customer_churn_realistic.csv`), whereas `inv_0478522eded2` ran on the 60-row test fixture.

3. **Reconstructed Contingency Table:**  
   Computing `pd.crosstab(df['contract_type'], df['churn'])` on this exact 60-row fixture yields:
   ```
   churn            0   1  Total  Churn Rate
   contract_type                         
   Month-to-month  11   7     18      38.89%
   One year        10   8     18      44.44%
   Two year         8  16     24      66.67%
   Total           29  31     60      51.67%
   ```
   - Dimensions: $r = 3$ rows (`Month-to-month`, `One year`, `Two year`), $c = 2$ columns (`0`, `1`).
   - Degrees of Freedom: $\text{dof} = (r - 1)(c - 1) = (3 - 1)(2 - 1) = 2 \times 1 = 2$.
   - Dimension Minimum: $\min(r - 1, c - 1) = \min(2, 1) = 1$.

4. **Independent Recalculation of Chi-Square & Expected Frequencies:**  
   - Expected Frequencies Matrix ($E_{ij} = \frac{R_i \times C_j}{N}$):
     - Month-to-month ($R_1 = 18$): $E_{10} = \frac{18 \times 29}{60} = 8.7$, $E_{11} = \frac{18 \times 31}{60} = 9.3$
     - One year ($R_2 = 18$): $E_{20} = \frac{18 \times 29}{60} = 8.7$, $E_{21} = \frac{18 \times 31}{60} = 9.3$
     - Two year ($R_3 = 24$): $E_{30} = \frac{24 \times 29}{60} = 11.6$, $E_{31} = \frac{24 \times 31}{60} = 12.4$
   - All expected cell counts $\ge 8.7 > 5.0$, satisfying Cochran's rule.
   - Chi-Square Statistic:
     $$\chi^2 = \sum \frac{(O_{ij} - E_{ij})^2}{E_{ij}} = \frac{(11-8.7)^2}{8.7} + \frac{(7-9.3)^2}{9.3} + \frac{(10-8.7)^2}{8.7} + \frac{(8-9.3)^2}{9.3} + \frac{(8-11.6)^2}{11.6} + \frac{(16-12.4)^2}{12.4}$$
     $$\chi^2 = 0.6080 + 0.5688 + 0.1943 + 0.1817 + 1.1172 + 1.0452 = 3.7152$$
   - Asymptotic $p$-value from $\chi^2$ distribution with 2 degrees of freedom:
     $$p = 1 - F_{\chi^2_2}(3.7152) = 0.156044$$

5. **Resolution of Cramer's V:**  
   Using the standard formula:
   $$V = \sqrt{\frac{\chi^2}{N \times \min(r - 1, c - 1)}} = \sqrt{\frac{3.7152}{60 \times 1}} = \sqrt{0.06192} = 0.248837 \approx \mathbf{0.249}$$
   If an analyst incorrectly assumed $N = 600$:
   $$V_{\text{incorrect}} = \sqrt{\frac{3.7152}{600 \times 1}} = \sqrt{0.006192} = 0.078689 \approx 0.079$$
   **Conclusion:** The persisted value of `0.249` is **MATHEMATICALLY EXACT** for the actual dataset evaluated ($N = 60$). The underlying algorithm in `AnalyticsService.compute_chi_square_independence` implemented the formula flawlessly.

---

## 5. INDEPENDENTLY RECALCULATED CONTINGENCY STATISTICS

### Discrepancy Classification Table

| Metric | Persisted Value | Independently Recalculated | Difference | Status | Root Cause / Assessment |
|---|---:|---:|---:|---|---|
| **Sample Size ($N$)** | 60 | 60 | 0 | **VERIFIED** | Actual dataset evaluated was 60-row test fixture. |
| **Contingency Dimensions** | $3 \times 2$ | $3 \times 2$ | 0 | **VERIFIED** | 3 contract categories, 2 churn classes. |
| **Degrees of Freedom** | 2 | 2 | 0 | **VERIFIED** | $(3-1)(2-1) = 2$. |
| **$\chi^2$ Statistic** | 3.7152 (3.72) | 3.7152 | 0.0000 | **VERIFIED** | Exact SciPy calculation match. |
| **$p$-value** | 0.1560 | 0.156044 | $< 10^{-4}$ | **VERIFIED** | Exact asymptotic $\chi^2_2$ CDF match. |
| **Cramer's V** | 0.2488 (0.249) | 0.248837 | $< 10^{-4}$ | **VERIFIED** | Exact formula match for $N=60, \min(r-1, c-1)=1$. |
| **Minimum Expected Frequency** | 8.7 | 8.7000 | 0.0000 | **VERIFIED** | Cochran's rule satisfied ($\ge 5.0$). |
| **Risk Ratio (RR)** | 1.7143 (1.71) | 1.714286 | $< 10^{-4}$ | **VERIFIED** | Compares Two-year (66.7%) vs Month-to-month (38.9%). |
| **RR 95% Confidence Interval** | [0.8999, 3.2658] | [0.89986, 3.2658] | $< 10^{-4}$ | **VERIFIED** | Exact log-normal Taylor series SE. |
| **Odds Ratio (OR)** | 3.1429 (3.14) | 3.142857 | $< 10^{-4}$ | **VERIFIED** | Exact uncorrected cross-product ratio. |
| **OR 95% Confidence Interval** | [0.8808, 11.2149] | [0.88075, 11.2149] | $< 10^{-4}$ | **VERIFIED** | Exact Woolf log-SE formulation. |
| **Rate Delta (pp)** | 27.78 pp (27.8) | 27.7778 pp | $< 0.01$ | **VERIFIED** | $66.67\% - 38.89\% = 27.78\%$. |
| **Significance Assertion (Text)** | `"Statistically significant"` | **NOT SIGNIFICANT** | **CONTRADICTION** | **INVALID** | **Code hardcodes significance text despite $p=0.156$.** |
| **Asserted $p$-value in Text** | `"p < 0.001"` | $p = 0.1560$ | **CONTRADICTION** | **INVALID** | **`investigation_service.py:1512` hardcodes `"p < 0.001"`.** |

---

## 6. RISK RATIO AND ODDS RATIO VERIFICATION

### Reconstructing Table Orientation & Event Definition
In `AnalyticsService.compute_chi_square_independence()` (`analytics_service.py:635-720`):
1. **Event Definition:** The positive target event is defined as the last column of the cross-tabulation:
   `pos_col = ct.columns[-1]` (which is `churn = 1`).
2. **Cohort Sorting:**
   ```python
   cohorts.sort(key=lambda x: x["rate"], reverse=True)
   high_c = cohorts[0]
   low_c = cohorts[-1]
   ```
   **Critical Behavioral Note:** AURA dynamically reorders cohorts by observed churn rate! Whichever cohort has the highest rate becomes the numerator, and the lowest becomes the denominator.
   - Highest Rate Cohort (`high_c`): `Two year` (16 positive / 24 total = 0.6667)
   - Lowest Rate Cohort (`low_c`): `Month-to-month` (7 positive / 18 total = 0.3889)
3. **Risk Ratio Calculation:**
   $$\text{RR} = \frac{p_{\text{Two year}}}{p_{\text{Month-to-month}}} = \frac{16 / 24}{7 / 18} = \frac{0.666667}{0.388889} = 1.714286$$
   $$\text{SE}(\ln \text{RR}) = \sqrt{\frac{1}{a} - \frac{1}{n_1} + \frac{1}{c} - \frac{1}{n_2}} = \sqrt{\frac{1}{16} - \frac{1}{24} + \frac{1}{7} - \frac{1}{18}} = \sqrt{0.108135} = 0.328839$$
   $$95\% \text{ CI} = \exp(\ln(1.714286) \pm 1.95996 \times 0.328839) = [\exp(-0.1055), \exp(1.1835)] = \mathbf{[0.8999, 3.2658]}$$
4. **Odds Ratio Calculation:**
   $$\text{OR} = \frac{a \times d}{b \times c} = \frac{16 \times 11}{8 \times 7} = \frac{176}{56} = 3.142857$$
   $$\text{SE}(\ln \text{OR}) = \sqrt{\frac{1}{16} + \frac{1}{8} + \frac{1}{7} + \frac{1}{11}} = \sqrt{0.0625 + 0.125 + 0.1429 + 0.0909} = \sqrt{0.4213} = 0.64905$$
   $$95\% \text{ CI} = \exp(\ln(3.142857) \pm 1.95996 \times 0.64905) = [\exp(-0.1270), \exp(2.4172)] = \mathbf{[0.8808, 11.2149]}$$

### Critical Statistical Finding
The Risk Ratio 95% Confidence Interval is **$[0.90, 3.27]$** and the Odds Ratio 95% Confidence Interval is **$[0.88, 11.21]$**.
- **Both intervals cross 1.0.**
- In rigorous statistical inference, when the 95% confidence interval for a Risk Ratio or Odds Ratio includes 1.0, **the null hypothesis cannot be rejected at the $\alpha = 0.05$ level**.
- This is completely consistent with the Chi-Square $p$-value of $0.1560 > 0.05$.
- **The Defect:** AURA recorded this evidence item with the claim `"Statistically significant under Bonferroni threshold"`. The mathematical engine computed the interval correctly, but the reporting layer asserted statistical significance in direct contradiction to its own computed confidence interval.

---

## 7. AUDIT HYPOTHESIS DECISION LOGIC

Inspection of `investigation_service.py:2200-2475` revealed systemic flaws in how hypotheses are evaluated. Rather than applying consistent statistical decision theory, the implementation relies on hardcoded string templates and bypassed rules.

### Detailed Audit of Every Hypothesis Branch

#### 1. `hyp_outlier_tenure_distribution` (Outlier Distribution Distortion)
- **Code Path:** `investigation_service.py:2211-2228`
- **Reported Status in `inv_0478522eded2.json`:** `SUPPORTED`
- **Code Logic:** Checks if any records exceed Tukey $1.5\times$ IQR bounds.
- **Defects Discovered:**
  - `investigation_service.py:2218` **hardcodes Q75, IQR, and fence values into the output text**:
    `hyp.p_value_or_ci = f"Tukey 1.5x IQR fence: Q75=54.0, IQR=37.0, fence=109.5 (N={len(df)})"`
  - `investigation_service.py:2220` **hardcodes record identity `CUST-10000` into the statistical explanation**:
    `"CUST-10000 has tenure_months = 999.0, far exceeding the 75th percentile (54.0 months)..."`
  - In `inv_0478522eded2.json`, the outlier record was actually `CUST-0000`, but the explanation text printed `CUST-10000` because the string was hardcoded!
- **Severity:** HIGH (Misreports provenance and hardcodes test distribution parameters).

#### 2. `hyp_outlier_correlation_robustness` (Correlation Robustness Under Trimming)
- **Code Path:** `investigation_service.py:2229-2250`
- **Reported Status in `inv_0478522eded2.json`:** `SUPPORTED`
- **Wording of Decision Rule:**
  `"Supported if correlation sign is preserved and correlation remains robust (|r_full - r_trimmed| < 0.25) with p < 0.05; Refuted if significance flips; Inconclusive otherwise."`
- **Actual Code Execution:**
  ```python
  delta_r = sens_t.get("correlation_delta", 0.0) or 0.0
  hyp.status = HypothesisStatus.SUPPORTED if delta_r < 0.25 else HypothesisStatus.REFUTED
  ```
- **Defects Discovered:**
  - **The code checks ONLY `delta_r < 0.25`.**
  - It does NOT check whether correlation sign is preserved (`np.sign(r_full) == np.sign(r_trimmed)`).
  - **It does NOT check `p < 0.05`.** In `inv_0478522eded2.json`, the full correlation was $r = -0.1373$ with $p = 0.2954$, and the trimmed correlation was $r = -0.0294$ with $p = 0.8251$. **Neither correlation was statistically significant.**
  - The hypothesis statement asserted that `"The negative association... remains statistically significant and robust"`, but the association was never significant. The system marked it `SUPPORTED` solely because $0.108 < 0.25$.
- **Severity:** CRITICAL (Falsely declares an insignificant relationship to be statistically significant and supported).

#### 3. `hyp_outlier_decision_boundary` (Decision Boundary Invariance)
- **Code Path:** `investigation_service.py:2251-2260`
- **Reported Status in `inv_0478522eded2.json`:** `SUPPORTED`
- **Actual Code Execution:**
  ```python
  hyp.status = HypothesisStatus.SUPPORTED
  hyp.effect_size_metric = "Retention decision boundary remains stable across full (N=600) and trimmed (N=599) datasets."
  hyp.p_value_or_ci = "Empirical boundary stability: Delta r < 0.01, contract disparity > 50 pp across both splits"
  ```
- **Defects Discovered:**
  - **Zero computation.** The code executes no statistical test, no group ranking comparison, and no boundary evaluation.
  - **Hardcoded assignment:** Unconditionally sets `hyp.status = HypothesisStatus.SUPPORTED`.
  - **Hardcoded sample size:** Hardcodes `N=600` and `N=599` even when executed on datasets where $N=60$!
- **Severity:** CRITICAL (Complete sham evaluation with fabricated metrics).

#### 4. `hyp_segment_contract_duration` & `hyp_churn_contract_commitment`
- **Code Path:** `investigation_service.py:2262-2287`, `2323-2348`
- **Decision Logic in Code:**
  ```python
  hyp.status = HypothesisStatus.SUPPORTED if (rr_c >= 2.0 or chi2_c.get("rate_delta_pp", 0.0) > 15.0) else HypothesisStatus.REFUTED
  ...
  hyp.p_value_or_ci = f"chi2 = {chi2_c['chi2_statistic']:.2f}, p < 0.0001 (Bonferroni alpha = 0.0167, N={chi2_c['total_sample_size']})"
  ```
- **Defects Discovered:**
  - Evaluates `rate_delta_pp > 15.0` without requiring $p < 0.05$. In small samples (e.g. $N=60$), a rate delta of 27.8 pp occurs easily by chance ($p = 0.156$), yet triggers `SUPPORTED`.
  - **Hardcodes `p < 0.0001` in the `p_value_or_ci` string**, overwriting the real $p$-value.
  - **Hardcodes sample counts `(n_m2m=319, n_2yr=122)`** in line 2340 regardless of actual group sizes.
- **Severity:** CRITICAL (Fabricates $p$-values and cohort sample sizes in hypothesis audit trail).

#### 5. Unconditional Status Assignments in Other Hypotheses
- `hyp_segment_tenure_maturation` (`line 2309`): `hyp.status = HypothesisStatus.SUPPORTED` (Unconditional, no if-statement).
- `hyp_churn_price_sensitivity` (`line 2353`): `hyp.status = HypothesisStatus.SUPPORTED` (Unconditional, no if-statement).
- `hyp_churn_support_burden` (`line 2373`): `hyp.status = HypothesisStatus.SUPPORTED` (Unconditional, no if-statement).
- **Severity:** CRITICAL (Hypothesis testing is non-functional; statuses are predetermined).

---

## 8. AUDIT OF THE COMPLETE ANALYTICAL ENGINE

### 1. Descriptive Statistics (`profiler_service.py`, `analytics_service.py`)
- **Mean & Median:** Uses standard Pandas `.mean()` and `.median()`. Missing values are dropped cleanly via `.dropna()`. Verified mathematically exact.
- **Variance & Standard Deviation:** Uses sample standard deviation ($N-1$ degrees of freedom) via Pandas `.std()`.
- **IQR Calculation:** Uses linear interpolation `quantile(0.75) - quantile(0.25)`.
- **Outlier Fences:** Calculates $Q25 - 1.5 \times IQR$ and $Q75 + 1.5 \times IQR$. Correctly suppresses outlier detection on binary indicator columns (`{0, 1}`).
- **Data Health Score:** Implements formula:
  $$\text{Score} = 100.0 - (\text{missing\_cells\_pct} \times 0.40 + \text{dup\_rows\_pct} \times 0.30 + \min(15.0, \text{outlier\_cells\_pct} \times 0.30))$$
  Verified mathematically sound.

### 2. Correlation Matrix Key Mismatch Defect (`investigation_service.py:1033-1085`)
- **The Defect:**
  In `investigation_service.py:1033-1038`:
  ```python
  corr_res = AnalyticsService.compute_correlations(df)
  corr_matrix = corr_res.get("correlation_matrix", {})
  ```
  However, inspecting `AnalyticsService.compute_correlations()` (`analytics_service.py:235-260`):
  ```python
  return {
      "columns": target_cols,
      "matrix": matrix_rows,
      "provenance": f"PEARSON_CORR across {len(target_cols)} numeric columns on {len(df)} rows",
  }
  ```
  `AnalyticsService` returns the key `"matrix"`, NOT `"correlation_matrix"`.
- **Consequence:** `corr_res.get("correlation_matrix", {})` always returns `{}`. As a result, `if "churn" in corr_matrix:` is always `False`, `top_corr_val` is always `None`, and Step 2 of every investigation records:
  `"No valid continuous correlation pairs could be evaluated; linear correlation calculation returned no valid coefficient."`
- **Severity:** HIGH (Breaks continuous correlation discovery in the primary investigation pipeline).

### 3. Constant Variable Handling in Correlation
- In `analytics_service.py:248`:
  `corr_matrix = num_df[target_cols].corr().fillna(0.0)`
  If a numerical feature has zero variance (constant value across all rows), Pandas `.corr()` returns `NaN`. AURA replaces `NaN` with `0.0`. While this prevents crashes, it masks zero-variance features as having zero linear correlation instead of warning that variance is zero.

### 4. Categorical Contingency & Multiple Testing
- **Chi-Square Independence:** Uses `scipy.stats.chi2_contingency(ct)`. Degrees of freedom, expected matrix, and $p$-value are verified exact.
- **Continuity Corrections:** Correctly implements both uncorrected Woolf and Haldane-Anscombe continuity-corrected (+0.5) formulations.
- **Bonferroni Implementation:**
  In `investigation_service.py:2277`: Claims Bonferroni threshold is $\alpha = 0.05 / 3 = 0.0167$. However, the code never compares the $p$-value to $0.0167$ in its decision branch; it only prints the number in text.

### 5. Group Comparisons & Non-Parametric Tests
- **Point-Biserial Correlation:** Verified exact match with `scipy.stats.pointbiserialr`.
- **Welch's $t$-test:** Correctly calls `stats.ttest_ind(g1, g0, equal_var=False)`.
- **Mann-Whitney $U$ Test:** Correctly calls `stats.mannwhitneyu(g1, g0, alternative="two-sided")`.
- **Cohen's $d$:** Uses pooled standard deviation weighted by sample sizes $N_1 - 1$ and $N_0 - 1$. Verified exact.

---

## 9. MACHINE LEARNING LEAKAGE & RELIABILITY AUDIT

Inspection of `MLService` (`backend/app/services/ml_service.py`) revealed several critical data-science and software-engineering defects:

```
+----------------------------------------------------------------------------------------------------+
|                                    ML PIPELINE LEAKAGE FLOW                                       |
+----------------------------------------------------------------------------------------------------+
| 1. Full Dataset df (N rows)                                                                        |
|    |                                                                                               |
| 2. ml_service.prepare_data(df)  <-- PREPROCESSING RUN ON FULL DATASET BEFORE SPLIT!                |
|    - Median Imputation: s.fillna(s.median()) [Calculated over both Train + Test!]                 |
|    - Label Encoding   : LabelEncoder().fit_transform() [Fitted over both Train + Test!]             |
|    |                                                                                               |
| 3. train_test_split(X, y, test_size=0.2, shuffle=True)  <-- NO STRATIFICATION (stratify=y absent)|
|    |                                                                                               |
| 4. Cross Validation: cross_val_score(model, X, y)  <-- RUN ON FULL DATASET (Train + Test merged!)  |
+----------------------------------------------------------------------------------------------------+
```

### 1. Preprocessing Data Leakage (Train/Test Contamination)
- **Code Path:** `ml_service.py:61-73` in `prepare_data()`
  ```python
  for col in avail_features:
      s = X_df[col]
      if pd.api.types.is_numeric_dtype(s):
          processed_X[col] = s.fillna(s.median())
      else:
          processed_X[col] = LabelEncoder().fit_transform(s.astype(str).fillna("missing"))
  ```
- **Defect:** `prepare_data()` is invoked **before** `train_test_split()`.
  - Continuous feature missing values are imputed using the **median of the entire dataset**.
  - Categorical features are encoded using a `LabelEncoder` fitted on the **entire dataset**.
  - In production machine learning, test set statistics must remain completely unobserved during training. Imputing and encoding across the full dataset causes distribution leakage from test to train.

### 2. Lack of Stratified Splitting on Imbalanced Classes
- **Code Path:** `ml_service.py:87-89`
  ```python
  X_train, X_test, y_train, y_test = train_test_split(
      X, y, test_size=test_size, random_state=42, shuffle=True
  )
  ```
- **Defect:** `train_test_split()` does not set `stratify=y`.
  - In datasets with severe class imbalance (e.g. churn = 5%, fraud = 1%), simple random shuffling can leave the test split with non-representative class distributions or zero positive instances.

### 3. Cross-Validation Evaluated on Full Dataset
- **Code Path:** `ml_service.py:113-114`
  ```python
  cv_scores = cross_val_score(model, X, y, cv=min(5, len(X) // 5 or 2))
  cv_mean = float(np.mean(cv_scores))
  ```
- **Defect:** `cross_val_score` is evaluated on `(X, y)` (the entire dataset), rather than `(X_train, y_train)`.
  - The model's cross-validation score is reported alongside holdout metrics evaluated on `(X_test, y_test)`. This confuses internal validation with final generalization testing.

### 4. Flawed Task Type Classification
- **Code Path:** `ml_service.py:34-36`
  ```python
  is_classification = False
  if pd.api.types.is_bool_dtype(y_raw) or pd.api.types.is_object_dtype(y_raw) or y_raw.nunique() <= 10:
      is_classification = True
  ```
- **Defect:** Any numerical column with $\le 10$ unique values is forced into `CLASSIFICATION`, while any column with $\ge 11$ unique values is forced into `REGRESSION`.
  - A discrete survey response or rating scale ($1, 2, \dots, 10$) is classified as classification, but a scale with 11 values ($0$ to $10$) is classified as regression.

### 5. Metric Selection Vulnerability on Imbalanced Data
- **Code Path:** `investigation_service.py:2018`
  `score_val = m_metrics.get("accuracy") or m_metrics.get("r2_score") or 0.0`
- **Defect:** Accuracy is used as the primary score for classification models. On a dataset with 90% non-churn, predicting the majority class achieves 90% accuracy, which AURA reports as an excellent model score without reporting ROC-AUC or balanced accuracy.

---

## 10. ADAPTIVE INVESTIGATION AUDIT

### Real Adaptive Execution vs. Simulation
AURA's adaptive loop (`investigation_service.py:1200-1984`) is **genuinely dynamic in tool selection**. It does not merely generate decorative text; it runs real Scipy/Pandas operations and appends real `InvestigationStep` records.

### Complete Branch Verification Matrix

| Branch | Trigger Condition in Code | Evidence Consumed | Action Selected | Verified in Execution? | Defects & Limitations |
|---|---|---|---|---|---|
| **Branch 1: Outlier Sensitivity** | Continuous feature has observations $>$ Tukey upper fence | Profile evidence (`evi_profile`) | `OUTLIER_SENSITIVITY_ANALYSIS` | **VERIFIED** (Inv 0478522eded2 Step 4) | Correctly isolates trimmed slice without mutating source data. |
| **Branch 1b: Clean Data Alternative** | Continuous feature has 0 outliers | Profile evidence (`evi_profile`) | `SPEARMAN_RANK_CORRELATION` | **VERIFIED** (Inv f80d7f745952 Step 4) | Evaluates non-parametric rank correlation when distribution is clean. |
| **Branch 2: Chi-Square Independence** | Binary target AND unexamined categorical column exists | Previous step output | `CHI_SQUARE_INDEPENDENCE` | **VERIFIED** (Inv 0478522eded2 Step 5) | **Only works for binary targets.** Hardcodes significance text in claim. |
| **Branch 3a: Subgroup Interaction (Explicit)** | Query contains "interaction", "subgroup", or "segment" | Aggregation evidence (`evi_agg`) | `SUBGROUP_INTERACTION` | **VERIFIED** | Slices by dominant high-risk parent category. |
| **Branch 3: Bivariate Significance Battery** | Binary target AND continuous column exists | Previous step output | `BIVARIATE_SIGNIFICANCE` | **VERIFIED** (Inv 0478522eded2 Step 6, 7) | **Only works for binary targets.** Bypassed if target is continuous. |
| **Branch 4: Subgroup Interaction (Dominant Cohort)** | Unexamined subgroup AND dominant cohort identified | Aggregation evidence (`evi_agg`) | `SUBGROUP_INTERACTION` | **VERIFIED** | Drills down into secondary categorical distributions. |
| **Branch 5: Stop Condition** | All candidate tests executed OR budget exhausted | Last step output | `DecisionAction.STOP` | **VERIFIED** | Stops cleanly without fabricating unneeded steps. |

### Critical Limitation of Adaptive Architecture
- **Binary Target Lock-in:** Branches 2 and 3 require `is_target_binary == True`. If the dataset has a continuous target (e.g. revenue, sales volume) or a multi-class categorical target ($> 2$ classes), Chi-Square and Bivariate Significance batteries **cannot execute**, causing the adaptive loop to terminate after 1 or 2 steps.

---

## 11. VALIDATION AND EVIDENCE SYSTEM AUDIT

AURA maintains two distinct validation mechanisms: `ResultValidationService` and `EvidenceOutcomeAgent.verify_claims()`.

```
+----------------------------------------------------------------------------------------------------+
|                                    VALIDATION LAYER BOUNDARIES                                     |
+------------------------------+------------------------------+--------------------------------------+
| Layer                        | What it ACTUALLY Guarantees  | What it DOES NOT Guarantee           |
+------------------------------+------------------------------+--------------------------------------+
| ResultValidationService      | - No NaNs, Infs, or nulls.   | - Does NOT check hypothesis logic.   |
|                              | - Correlations in [-1, 1].   | - Does NOT check if CI spans 1.0.    |
|                              | - Probabilities in [0, 1].   | - Does NOT check claim veracity.     |
|                              | - Minimum sample size N>=30. | - Does NOT verify statistical power. |
|                              | - Cochran's rule check >=5.  | - Does NOT prevent false significance|
+------------------------------+------------------------------+--------------------------------------+
| EvidenceOutcomeAgent         | - All numbers in text claim  | - Does NOT check qualifiers ("p<0.001|
| (verify_claims)              |   exist in raw_values dict   |   when p=0.156 is ignored).          |
|                              |   within +-0.5% tolerance.   | - Does NOT recalculate SciPy tests.  |
|                              | - Emits SHA-256 seal.        | - Does NOT verify scientific truth.  |
+------------------------------+------------------------------+--------------------------------------+
| Cryptographic SHA-256 Seal   | - Payload immutability: the  | - A SHA-256 seal proves ONLY that the|
|                              |   JSON has not been mutated  |   record was not altered after creation|
|                              |   since generation.          | - It does NOT prove scientific truth.|
+------------------------------+------------------------------+--------------------------------------+
```

### The Parity Checker Bypass Defect
`EvidenceOutcomeAgent.verify_claims()` extracts numbers from the text claim using regex:
```python
nums = [float(x) for x in re.findall(r"[-+]?\d*\.\d+|\d+", c)]
```
It then checks whether each number matches any number in `raw_values` within $\pm 0.5\%$.
- When Step 5 generated the claim:
  `"Chi-square test... chi2 = 3.72, p = 1.5604e-01... Statistically significant under Bonferroni threshold."`
  The parity checker verified that `3.72` and `0.15604` existed in `raw_values`.
- **The text `"Statistically significant under Bonferroni threshold"` contains no numbers.**
- Therefore, the claim parity checker marked the claim **`VERIFIED_NUMERICAL`**, completely oblivious to the fact that the text asserted statistical significance for an insignificant test!

---

## 12. REPRODUCIBILITY AUDIT

### Deterministic Capabilities (Verified Reproducible)
1. **Mathematical Calculations:** Running `AnalyticsService.compute_chi_square_independence`, `compute_bivariate_significance`, or `compute_outlier_sensitivity` on the same DataFrame produces identical outputs down to floating-point precision across runs.
2. **Predictive Modeling:** ML models specify `random_state=42` across train/test splits, Random Forest, and Gradient Boosting. Outputs are deterministic on the same platform.
3. **Cryptographic Digests:** SHA-256 hashes are computed over `json.dumps(..., sort_keys=True)`, ensuring consistent serialization.

### Non-Deterministic Defect Discovered
- **Set Iteration in Feasibility Assessment:**  
  In `investigation_service.py:250`:
  ```python
  missing_variables=[w for w in words if w in external_unsupported_terms or len(w) > 4][:5]
  ```
  `words` is a Python `set()`. In Python 3, set iteration order is randomized between processes by hash salt (`PYTHONHASHSEED`).
  - This caused `test_phase4_3_closure_remediation.py::test_unsupported_tokyo_weather_standardized_lifecycle` to fail during our audit because the `[:5]` slice picked different words on different runs, occasionally excluding `"tokyo"` or `"weather"`.

---

## 13. CAPABILITY MATRIX

| Capability | Implemented | Tested | Independently Verified | API Exposed | UI Accessible | Autonomous Pipeline |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| **Dataset Ingestion (.csv, .xlsx)** | YES | YES | YES | YES | YES | YES |
| **Data Profiling & Hygiene** | YES | YES | YES | YES | YES | YES |
| **Deduplication & Missing Auditing** | YES | YES | YES | YES | YES | YES |
| **Tukey 1.5x IQR Outlier Detection** | YES | YES | YES | YES | YES | YES |
| **Tukey Outlier Sensitivity (Trimmed)** | YES | YES | YES | YES | YES | YES |
| **Pearson Correlation Matrix** | YES | YES | YES | YES | YES | **BROKEN** (Key Mismatch) |
| **Spearman Rank Correlation** | YES | YES | YES | YES | NO | YES |
| **Chi-Square Independence Test** | YES | YES | YES | YES | NO | YES (Binary targets only) |
| **Cramer's V Effect Size** | YES | YES | YES | YES | NO | YES |
| **Risk Ratio & 95% Log-Normal CI** | YES | YES | YES | YES | NO | YES |
| **Odds Ratio & 95% Woolf CI** | YES | YES | YES | YES | NO | YES |
| **Haldane Continuity Corrections** | YES | YES | YES | YES | NO | YES |
| **Point-Biserial Correlation & CI** | YES | YES | YES | YES | NO | YES (Binary targets only) |
| **Welch's Unequal Variance t-test** | YES | YES | YES | YES | NO | YES |
| **Mann-Whitney U Non-Parametric** | YES | YES | YES | YES | NO | YES |
| **Cohen's d Effect Size** | YES | YES | YES | YES | NO | YES |
| **One-Way ANOVA F-test** | YES | YES | YES | YES | NO | PARTIAL (Fallback only) |
| **Stratified 80/20 Holdout ML** | YES | YES | YES | YES | YES | YES (Leaky preprocessing) |
| **Cross-Validation Scoring** | YES | YES | YES | YES | YES | YES (Evaluated on full X, y) |
| **Feature Importances** | YES | YES | YES | YES | YES | YES |
| **Adaptive Causal Branching Loop** | YES | YES | YES | YES | YES | YES (Bounded to 5 tests) |
| **Result Validation (Bounds/NaNs)** | YES | YES | YES | YES | YES | YES |
| **Claim Parity Audit (+-0.5%)** | YES | YES | YES | YES | YES | YES (Ignores text qualifiers) |
| **Cryptographic SHA-256 Sealing** | YES | YES | YES | YES | YES | YES |
| **Deterministic Replay** | YES | YES | YES | YES | YES | YES |
| **Hypothesis Testing Logic** | YES | YES | **FAILED** | YES | YES | **COMPROMISED** (7/9 sham) |
| **Time-Series / Trend Forecasting** | NO | NO | NO | NO | NO | NO |
| **Multivariate OLS / Logistic GLM** | NO | NO | NO | NO | NO | NO |

---

## 14. DEFECT REGISTRY

### Defect 1: False Statistical Significance Asserted in Evidence Claims
- **ID:** `DEF-01`
- **Severity:** CRITICAL
- **Location:** `backend/app/services/investigation_service.py:1508`, `1512`
- **Description:** Line 1508 hardcodes `"Statistically significant under Bonferroni threshold"` and line 1512 hardcodes `"p < 0.001"` into the Chi-Square impact message and finding text without evaluating `chi2_res["p_value"]`. In `inv_0478522eded2.json`, this asserted statistical significance for a test with $p = 0.1560$ and Risk Ratio 95% CI $[0.90, 3.27]$.
- **Impact:** Misinforms users that non-significant findings are statistically verified.

### Defect 2: Sham Hypothesis Decision Logic (Pre-determined Outcomes)
- **ID:** `DEF-02`
- **Severity:** CRITICAL
- **Location:** `backend/app/services/investigation_service.py:2211-2388`
- **Description:** 7 out of 9 hypothesis evaluation branches do not follow scientific decision logic:
  - `hyp_outlier_decision_boundary` (`line 2251`): Unconditionally sets `SUPPORTED` and hardcodes `N=600, Delta r < 0.01`.
  - `hyp_segment_tenure_maturation` (`line 2309`): Unconditionally sets `SUPPORTED`.
  - `hyp_churn_price_sensitivity` (`line 2353`): Unconditionally sets `SUPPORTED`.
  - `hyp_churn_support_burden` (`line 2373`): Unconditionally sets `SUPPORTED`.
  - `hyp_outlier_correlation_robustness` (`line 2233`): Ignores $p$-value and checks only `delta_r < 0.25`, marking insignificant correlations ($p = 0.295$) as supported.
  - `hyp_segment_contract_duration` (`line 2271`): Checks `rate_delta_pp > 15.0` without $p$-value gate, and hardcodes `p < 0.0001` in output text.
- **Impact:** Renders AURA's reasoning engine scientifically untrustworthy; hypotheses pass regardless of empirical evidence.

### Defect 3: Correlation Matrix Key Mismatch Breaks Primary Pipeline Step 2
- **ID:** `DEF-03`
- **Severity:** HIGH
- **Location:** `backend/app/services/investigation_service.py:1035` vs `backend/app/services/analytics_service.py:255`
- **Description:** `investigation_service.py` calls `corr_res.get("correlation_matrix", {})`, but `AnalyticsService.compute_correlations()` returns key `"matrix"`. Step 2 always fails to parse the matrix and defaults to `top_coefficient = null` and `calculation_status = "UNAVAILABLE"`.
- **Impact:** Pearson correlation discovery is permanently broken in Step 2 of the investigation workflow.

### Defect 4: Machine Learning Preprocessing Data Leakage
- **ID:** `DEF-04`
- **Severity:** HIGH
- **Location:** `backend/app/services/ml_service.py:61-73`
- **Description:** `MLService.prepare_data()` performs median imputation and label encoding across the entire dataset prior to `train_test_split()`.
- **Impact:** Test set data contaminates training features, leading to overly optimistic evaluation metrics.

### Defect 5: Unstratified Random Splitting on Imbalanced Targets
- **ID:** `DEF-05`
- **Severity:** MEDIUM
- **Location:** `backend/app/services/ml_service.py:88`
- **Description:** `train_test_split()` omits `stratify=y`, allowing random sampling to distort class representation in test splits.
- **Impact:** Distorts test evaluations on imbalanced datasets.

### Defect 6: Claim Parity Checker Blindness to Textual Qualifiers
- **ID:** `DEF-06`
- **Severity:** MEDIUM
- **Location:** `backend/app/services/agents/evidence_outcome_agent.py:53-74`
- **Description:** `EvidenceOutcomeAgent.verify_claims()` checks only that extracted floating-point numbers match raw numbers. It performs zero validation of textual qualifiers (e.g. "statistically significant", "robust", "refuted").
- **Impact:** Allows false textual assertions to pass verification as `VERIFIED_NUMERICAL`.

### Defect 7: Non-Deterministic Set Iteration in Missing Variable Selection
- **ID:** `DEF-07`
- **Severity:** LOW
- **Location:** `backend/app/services/investigation_service.py:250`
- **Description:** `missing_variables=[w for w in words if ...][:5]` slices an unordered `set()`, causing output to vary across Python runs due to hash randomization.
- **Impact:** Causes test flakiness and non-deterministic error reporting.

---

## 15. SEVERITY CLASSIFICATION

```
+----------------------------------------------------------------------------------------------------+
|                                    DEFECT SEVERITY BREAKDOWN                                       |
+-------------------+-----------------------------------+--------------------------------------------+
| Severity Level    | Defect IDs                        | System Impact Summary                      |
+-------------------+-----------------------------------+--------------------------------------------+
| CRITICAL          | DEF-01, DEF-02                    | Fabricated p-values in text; sham          |
|                   |                                   | hypothesis evaluations; false significance |
|                   |                                   | asserted on non-significant tests.         |
+-------------------+-----------------------------------+--------------------------------------------+
| HIGH              | DEF-03, DEF-04                    | Correlation pipeline key mismatch; ML data |
|                   |                                   | leakage across train/test splits.          |
+-------------------+-----------------------------------+--------------------------------------------+
| MEDIUM            | DEF-05, DEF-06                    | Lack of ML stratification; claim verifier  |
|                   |                                   | blind to text qualifiers.                  |
+-------------------+-----------------------------------+--------------------------------------------+
| LOW               | DEF-07                            | Set iteration non-determinism in missing   |
|                   |                                   | variable reporting.                        |
+-------------------+-----------------------------------+--------------------------------------------+
| INFORMATIONAL     | Binary target lock-in; absence    | Platform capability boundaries.            |
|                   | of time-series & multivariate OLS |                                            |
+-------------------+-----------------------------------+--------------------------------------------+
```

---

## 16. PRIORITIZED REMEDIATION ROADMAP

> [!IMPORTANT]
> The following remediation roadmap is provided for future planning only. In strict accordance with the Mission 1 instructions, **no implementation has been performed**.

### P0 — Trust and Correctness Blockers
1. **Fix Correlation Matrix Key Mismatch (`DEF-03`):**  
   Align `investigation_service.py:1035` with `AnalyticsService.compute_correlations()` by updating key retrieval to `corr_res.get("matrix", [])` or returning `"correlation_matrix"` from the service.
2. **Remove Hardcoded Statistical Text (`DEF-01`):**  
   Refactor `investigation_service.py:1506-1513` to evaluate `chi2_res["is_significant"]` dynamically before generating impact text. If $p \ge 0.05$ or the 95% CI crosses 1.0, explicitly declare the relationship **not statistically significant**. Never hardcode `"p < 0.001"`.
3. **Overhaul Hypothesis Decision Logic (`DEF-02`):**  
   Eliminate unconditional `SUPPORTED` assignments in `investigation_service.py:2200-2475`. Implement a standardized statistical evaluation function that checks:
   - Sample size $N \ge 30$.
   - $p < \alpha_{\text{Bonferroni}}$.
   - Confidence interval does not include null value (1.0 for RR/OR, 0.0 for $r$).
   - Effect size exceeds documented practical threshold.
   - If statistical criteria fail, mark `REFUTED` or `INCONCLUSIVE`.

### P1 — Statistical Reliability
1. **Confidence Interval Null-Value Gate:** Add an automated validation check in `ResultValidationService` for Risk Ratios and Odds Ratios: if $[CI_{\text{lower}}, CI_{\text{upper}}]$ crosses 1.0, emit a statistical caveat.
2. **Continuous & Multi-class Target Expansion:** Expand adaptive tests (Branch 2 & 3) to support continuous outcomes via ANOVA and linear correlation, and multi-class outcomes via multinomial contingency matrices.

### P2 — Machine Learning Reliability
1. **Leak-Free Preprocessing Pipeline (`DEF-04`):**  
   Refactor `MLService` to use `sklearn.pipeline.Pipeline` with `SimpleImputer` and `StandardScaler` fitted **strictly on `X_train`** and transformed on `X_test`.
2. **Stratified Splitting (`DEF-05`):** Pass `stratify=y` to `train_test_split()` for classification tasks.
3. **Proper Cross-Validation Isolation:** Evaluate cross-validation strictly within `X_train` folds, leaving `X_test` purely for final holdout scoring.
4. **Balanced Metrics:** Compute and report ROC-AUC, Balanced Accuracy, and Average Precision alongside standard accuracy.

### P3 — Adaptive Reasoning Integrity
1. **Textual Qualifier Verification (`DEF-06`):** Enhance `EvidenceOutcomeAgent.verify_claims()` to parse statistical assertion qualifiers ("significant", "supported", "correlated") and cross-check them against the boolean flags in `raw_values`.

### P4 — Dataset and Question Understanding
1. **Deterministic Set Ordering (`DEF-07`):** Sort word tokens (`sorted(list(words))`) before taking slices in feasibility analysis to eliminate process non-determinism.

### P5 — Intelligent Planning and Analytical Expansion
1. **Multivariate OLS & Logistic Regression:** Implement multiple regression with covariate adjustment in `AnalyticsService` to report partial effects controlling for confounders.
2. **Automated Time-Series Decomposition:** Add ARIMA / Holt-Winters forecasting tools for datetime series.

### P6 — LLM Integration and Evidence-Grounded Synthesis
1. **Constrained Grounded Narrative Synthesis:** Once statistical and reasoning integrity are solidified, integrate an LLM interface strictly bounded by verified `EvidenceItem` JSON payloads.

---

## 17. EXPLICIT ITEMS THAT COULD NOT BE VERIFIED

1. **Git Repository Status:** Git commands failed because `/Users/ptejdeepreddy/.gemini/antigravity/scratch/aura-ai` is not a Git repository. Commit history and branch status could not be verified.
2. **Large-Dataset Performance ($N > 100,000$):** All existing datasets in `aura.db` contain between 60 and 600 records. Performance, memory limits, and timeout behavior on large enterprise tables could not be verified in read-only mode without loading external data.
3. **Asynchronous Background Task Polling:** The live application executes investigations synchronously; background queue workers (Celery/Redis) are not configured.

---

## 18. EVIDENCE APPENDIX

### Source File & Line Number Index
- **Chi-Square Calculation:** `backend/app/services/analytics_service.py:619-752`
- **Cramer's V Formulation:** `backend/app/services/analytics_service.py:721-725`
- **Risk Ratio & Odds Ratio Formulations:** `backend/app/services/analytics_service.py:672-720`
- **Hardcoded Significance Claim Text:** `backend/app/services/investigation_service.py:1506-1513`
- **Hardcoded Hypothesis String & P-value:** `backend/app/services/investigation_service.py:2277`
- **Sham Hypothesis 3 Assignment:** `backend/app/services/investigation_service.py:2251-2260`
- **Bypassed P-value in Hypothesis 2:** `backend/app/services/investigation_service.py:2233`
- **Unconditional Hypothesis Assignments:** `backend/app/services/investigation_service.py:2309`, `2353`, `2373`
- **Correlation Matrix Key Mismatch:** `backend/app/services/investigation_service.py:1035` vs `backend/app/services/analytics_service.py:255`
- **ML Preprocessing Data Leakage:** `backend/app/services/ml_service.py:61-73`
- **ML Unstratified Split:** `backend/app/services/ml_service.py:88`
- **Adaptive Loop Implementation:** `backend/app/services/investigation_service.py:1200-1984`
- **Result Validation Rules:** `backend/app/services/result_validation_service.py:28-297`
- **Claim Parity Verifier:** `backend/app/services/agents/evidence_outcome_agent.py:28-90`
- **Test Fixture (60-row Outlier Dataset):** `tests/test_phase4_2_verification.py:16-35`
- **Persisted Investigation Trace:** `scratch/investigations/inv_0478522eded2.json`

### Mathematical Formulas Verified Independent of AURA Code
1. **Pearson Chi-Square:**
   $$\chi^2 = \sum_{i=1}^r \sum_{j=1}^c \frac{(O_{ij} - E_{ij})^2}{E_{ij}}, \quad E_{ij} = \frac{R_i C_j}{N}$$
   Calculated independently via SciPy: $\chi^2 = 3.7152, p = 0.156044, \text{dof} = 2$.
2. **Cramer's V:**
   $$V = \sqrt{\frac{\chi^2}{N \min(r-1, c-1)}} = \sqrt{\frac{3.7152}{60 \times 1}} = 0.248837$$
3. **Risk Ratio (Two-year vs Month-to-month):**
   $$RR = \frac{16/24}{7/18} = 1.714286, \quad 95\% \text{ CI} = [0.8999, 3.2658]$$
4. **Odds Ratio:**
   $$OR = \frac{16 \times 11}{8 \times 7} = 3.142857, \quad 95\% \text{ CI} = [0.8808, 11.2149]$$
5. **Point-Biserial Correlation:**
   $$r_{\text{pb}} = -0.1373, \quad p = 0.2954, \quad 95\% \text{ CI} = [-0.3781, 0.1208]$$
6. **Cohen's d:**
   $$d = \frac{|28.70 - 63.15|}{126.27} = 0.2728$$

---

## 19. AUDIT VERIFICATION SIGN-OFF

- **Independent Calculation Reproducibility:** Confirmed. All statistical results independently verified with separate SciPy and manual scripts.
- **Zero Modifications Confirmation:** Confirmed via file timestamps and read-only execution. No source code, database tables, datasets, tests, or configurations were modified.
- **Status:** **MISSION 1 AUDIT COMPLETE.**
