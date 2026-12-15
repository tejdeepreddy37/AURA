# AURA — Evaluation, Statistical Rigor & Metrics

AURA does **not** report a single global "AURA accuracy" number. Different analytical operations use distinct, domain-appropriate validation metrics implemented in `backend/app/services/`.

## 1. Predictive Modeling (`MLService.train_and_evaluate`, `ml_service.py`)
- **Leakage Prevention:** Uses `sklearn.pipeline.Pipeline` with `train_test_split` (stratified for classification when class counts allow) and train-only `cross_val_score` (`StratifiedKFold` / `KFold`).
- **Classification Metrics Computed:** `accuracy` (`accuracy_score`), weighted `precision` (`precision_score`), weighted `recall` (`recall_score`), weighted `f1` (`f1_score`), `confusion_matrix`, `cv_score_mean`, `cv_score_std`, `cv_scores`, and `feature_importances_` / `coef_`.
  - **Honest Gap:** `roc_auc` is referenced as an optional display key in `workflow_engine_service.py` but is **not** currently computed by `MLService.train_and_evaluate`.
- **Regression Metrics Computed:** `r2` (`r2_score`), `rmse`, `mae` (`mean_absolute_error`), `mse` (`mean_squared_error`), `cv_score_mean`, `cv_score_std`, `cv_scores`.

## 2. Statistical Hypothesis Testing (`AnalyticsService` & `StatisticalInterpretationService`)
Every bivariate/group test reports the test used, test statistic, `p_value`, effect size (where applicable), and qualitative interpretation:
- **Categorical vs. Categorical:** `stats.chi2_contingency` (`chi2_statistic`, `p_value`, Cramér's V `cramers_v`).
- **Numeric vs. Binary Group:** Welch's t-test (`stats.ttest_ind(..., equal_var=False)`), Mann-Whitney U (`stats.mannwhitneyu`), point-biserial correlation, and Cohen's d (`cohens_d`).
- **Numeric vs. Multi-Group Categorical:** One-way ANOVA (`stats.f_oneway`).
- **Numeric vs. Numeric:** Pearson correlation (`stats.pearsonr`), including outlier-sensitivity comparison (full vs. trimmed `pearsonr`).
- **Descriptive Analytics:** Summarizes counts, means, medians, quantiles, missingness, and completeness without mislabeling descriptive summaries as "predictive accuracy."

## 3. Data Quality & Completeness (`DatasetService` & `DatasetIntelligenceService`)
- Tracks `row_count`, `column_count`, `null_count`, `unique_count`, identifier quarantine, and `dataset_completeness` (e.g., flagging partial legacy datasets when `available_rows < metadata_row_count` without fabricating missing rows).

## 4. Evidence Verification & Benchmark Harness
- **`EvidenceOutcomeAgent.verify_claims`:** Cross-checks synthesized narrative claims against raw computed outputs.
- **`EvaluationHarness` (`evaluation_harness.py`):** Evaluates missing-value/duplicate detection parity, grouped aggregation parity, holdout classification parity, and execution latency (`ms`) against deterministic baselines.
