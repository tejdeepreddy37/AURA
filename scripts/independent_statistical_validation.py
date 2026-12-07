import os
import sys
import json
import sqlite3
import numpy as np
import pandas as pd
from scipy import stats

# Add backend to path
sys.path.insert(0, os.path.abspath("backend"))

from app.core.config import settings
from app.core.database import SessionLocal
from app.services.dataset_service import DatasetService

def run_independent_validation():
    print("=" * 80)
    print("AURA Phase 4.2: Independent Statistical Validation")
    print("=" * 80)

    db = SessionLocal()
    try:
        # 1. Load exact dataset version
        # Target: Test Immutability Dataset ds_793e41ba5b43, version dsv_d175cf3b271b
        df_fixture = DatasetService.get_dataframe("ds_793e41ba5b43", version_id="dsv_d175cf3b271b", db=db)
        print(f"Loaded Test Immutability Dataset: shape={df_fixture.shape}")
        
        # Check CUST-10000
        cust_10000 = df_fixture[df_fixture["customer_id"] == "CUST-10000"]
        print(f"CUST-10000 record:\n{cust_10000[['customer_id', 'tenure_months', 'contract_type', 'churn']]}")
        tenure_outlier_val = float(cust_10000["tenure_months"].iloc[0])
        print(f"Verified tenure_months for CUST-10000 = {tenure_outlier_val} (expected 999.0)")

        # Also load Canonical SaaS dataset ds_4cf9af8724c7
        df_canonical = DatasetService.get_dataframe("ds_4cf9af8724c7", version_id="dsv_3468988eb355", db=db)
        cust_canon = df_canonical[df_canonical["customer_id"] == "CUST-10000"]
        print(f"Canonical SaaS Churn CUST-10000 tenure_months = {float(cust_canon['tenure_months'].iloc[0])} (expected 52.0)")
    finally:
        db.close()

    results = {}

    # 2. Chi-Square Test of Independence & Relative Risk on contract_type vs churn
    print("\n--- 1. Categorical Independence: contract_type vs churn ---")
    ct = pd.crosstab(df_fixture["contract_type"], df_fixture["churn"])
    print("Contingency Table:")
    print(ct)
    
    chi2, p_val, dof, expected = stats.chi2_contingency(ct)
    print(f"Chi-square statistic: {chi2:.4f}")
    print(f"p-value: {p_val:.4e}")
    print(f"Degrees of freedom: {dof}")
    print("Expected frequencies:")
    print(expected)
    
    # Cochran's rule check: expected cell counts >= 5
    cochran_satisfied = bool(np.all(expected >= 5.0))
    print(f"Cochran's rule (all expected >= 5): {cochran_satisfied} (min expected = {expected.min():.2f})")
    
    # Cramer's V
    n = len(df_fixture)
    min_dim = min(ct.shape[0] - 1, ct.shape[1] - 1)
    cramers_v = float(np.sqrt(chi2 / (n * min_dim)))
    print(f"Cramer's V: {cramers_v:.4f}")

    # Risk Ratio & Odds Ratio (Month-to-month vs Two year)
    m2m = df_fixture[df_fixture["contract_type"] == "Month-to-month"]["churn"]
    two_yr = df_fixture[df_fixture["contract_type"] == "Two year"]["churn"]
    
    r_m2m = float(m2m.mean())
    r_two_yr = float(two_yr.mean())
    risk_ratio = r_m2m / max(0.001, r_two_yr)
    
    # 95% CI for Risk Ratio using log-risk standard error
    a = float(m2m.sum())
    b = float(len(m2m) - a)
    c = float(two_yr.sum())
    d = float(len(two_yr) - c)
    se_log_rr = np.sqrt((b / (a * len(m2m))) + (d / (c * len(two_yr))))
    rr_ci_lower = float(np.exp(np.log(risk_ratio) - 1.96 * se_log_rr))
    rr_ci_upper = float(np.exp(np.log(risk_ratio) + 1.96 * se_log_rr))
    
    # Odds Ratio
    odds_ratio = (a * d) / max(0.001, b * c)
    se_log_or = np.sqrt((1/a) + (1/b) + (1/c) + (1/d))
    or_ci_lower = float(np.exp(np.log(odds_ratio) - 1.96 * se_log_or))
    or_ci_upper = float(np.exp(np.log(odds_ratio) + 1.96 * se_log_or))
    
    print(f"Month-to-month churn rate: {r_m2m:.4f} ({a}/{len(m2m)})")
    print(f"Two-year churn rate: {r_two_yr:.4f} ({c}/{len(two_yr)})")
    print(f"Rate delta: {(r_m2m - r_two_yr)*100:.2f} percentage points")
    print(f"Risk Ratio: {risk_ratio:.4f} [95% CI: {rr_ci_lower:.4f}, {rr_ci_upper:.4f}]")
    print(f"Odds Ratio: {odds_ratio:.4f} [95% CI: {or_ci_lower:.4f}, {or_ci_upper:.4f}]")

    results["contract_chi2"] = {
        "chi2": float(chi2), "p_val": float(p_val), "dof": int(dof),
        "cochran_satisfied": cochran_satisfied, "cramers_v": cramers_v,
        "m2m_rate": r_m2m, "two_yr_rate": r_two_yr, "delta_pp": (r_m2m - r_two_yr) * 100,
        "risk_ratio": risk_ratio, "rr_95_ci": [rr_ci_lower, rr_ci_upper],
        "odds_ratio": odds_ratio, "or_95_ci": [or_ci_lower, or_ci_upper]
    }

    # 3. Continuous Bivariate Significance: tenure_months, monthly_charges, support_tickets
    print("\n--- 2. Continuous Bivariate Significance Battery ---")
    predictors = ["tenure_months", "monthly_charges", "support_tickets"]
    results["continuous_battery"] = {}
    
    for pred in predictors:
        g1 = df_fixture[df_fixture["churn"] == 1][pred].dropna()
        g0 = df_fixture[df_fixture["churn"] == 0][pred].dropna()
        
        # Point-biserial r & p-value
        r_pb, p_pb = stats.pointbiserialr(df_fixture["churn"], df_fixture[pred])
        
        # Fisher z 95% CI for correlation
        z = np.arctanh(r_pb)
        se_z = 1.0 / np.sqrt(max(1, len(df_fixture) - 3))
        r_ci_lower = float(np.tanh(z - 1.96 * se_z))
        r_ci_upper = float(np.tanh(z + 1.96 * se_z))
        
        # Welch's t-test
        t_stat, p_welch = stats.ttest_ind(g1, g0, equal_var=False)
        
        # Mann-Whitney U test
        u_stat, p_u = stats.mannwhitneyu(g1, g0, alternative="two-sided")
        
        # Cohen's d
        s_pooled = np.sqrt(((len(g1)-1)*g1.var() + (len(g0)-1)*g0.var()) / (len(g1) + len(g0) - 2))
        cohen_d = float(abs(g1.mean() - g0.mean()) / s_pooled) if s_pooled > 0 else 0.0
        
        # Bonferroni corrected significance (k=3 tests, alpha=0.05/3 = 0.01667)
        bonferroni_thresh = 0.05 / len(predictors)
        sig_bonferroni = bool(p_pb < bonferroni_thresh)
        
        print(f"Predictor '{pred}':")
        print(f"  Point-biserial r: {r_pb:.4f} [95% CI: {r_ci_lower:.4f}, {r_ci_upper:.4f}], p={p_pb:.4e}")
        print(f"  Cohen's d: {cohen_d:.4f}")
        print(f"  Welch t: {t_stat:.4f}, p={p_welch:.4e}")
        print(f"  Mann-Whitney U: {u_stat:.1f}, p={p_u:.4e}")
        print(f"  Bonferroni significant (p < {bonferroni_thresh:.4f}): {sig_bonferroni}")
        print(f"  Means: Churned (N={len(g1)}) = {g1.mean():.2f}, Retained (N={len(g0)}) = {g0.mean():.2f}")
        
        results["continuous_battery"][pred] = {
            "point_biserial_r": float(r_pb), "r_95_ci": [r_ci_lower, r_ci_upper], "p_pb": float(p_pb),
            "cohens_d": cohen_d, "welch_t": float(t_stat), "p_welch": float(p_welch),
            "mann_whitney_u": float(u_stat), "p_u": float(p_u), "bonferroni_sig": sig_bonferroni,
            "churned_mean": float(g1.mean()), "retained_mean": float(g0.mean())
        }

    # 4. Non-Destructive Outlier Sensitivity Analysis on tenure_months
    print("\n--- 3. Outlier Sensitivity Analysis: Full vs Trimmed (tenure_months) ---")
    s_full = df_fixture["tenure_months"]
    q25 = float(s_full.quantile(0.25))
    q75 = float(s_full.quantile(0.75))
    iqr = q75 - q25
    tukey_lower = q25 - 1.5 * iqr
    tukey_upper = q75 + 1.5 * iqr
    
    clean_mask = (s_full >= tukey_lower) & (s_full <= tukey_upper)
    df_trimmed = df_fixture[clean_mask]
    
    print(f"Tukey IQR Boundaries: Q25={q25:.2f}, Q75={q75:.2f}, IQR={iqr:.2f}")
    print(f"Tukey Upper Fence: {tukey_upper:.2f}")
    print(f"Full Sample Size: {len(df_fixture)}")
    print(f"Trimmed Sample Size: {len(df_trimmed)} (Excluded: {len(df_fixture) - len(df_trimmed)})")
    
    full_mean = float(s_full.mean())
    full_std = float(s_full.std())
    trimmed_mean = float(df_trimmed["tenure_months"].mean())
    trimmed_std = float(df_trimmed["tenure_months"].std())
    
    r_full, p_full = stats.pearsonr(df_fixture["tenure_months"], df_fixture["churn"])
    r_trimmed, p_trimmed = stats.pearsonr(df_trimmed["tenure_months"], df_trimmed["churn"])
    delta_r = abs(r_full - r_trimmed)
    
    print(f"Full mean: {full_mean:.2f}, std: {full_std:.2f}")
    print(f"Trimmed mean: {trimmed_mean:.2f}, std: {trimmed_std:.2f}")
    print(f"Mean shift: {abs(full_mean - trimmed_mean):.2f} months")
    print(f"Std shift: {abs(full_std - trimmed_std):.2f} months")
    print(f"Full correlation with churn: r = {r_full:.4f} (p = {p_full:.4e})")
    print(f"Trimmed correlation with churn: r = {r_trimmed:.4f} (p = {p_trimmed:.4e})")
    print(f"Correlation delta |r_full - r_trimmed|: {delta_r:.4f}")
    print(f"Decision robustness preserved (|delta_r| < 0.25 and sign preserved): {bool(delta_r < 0.25 and np.sign(r_full) == np.sign(r_trimmed))}")

    results["outlier_sensitivity"] = {
        "q25": q25, "q75": q75, "iqr": iqr, "fence_upper": tukey_upper,
        "full_n": len(df_fixture), "trimmed_n": len(df_trimmed), "excluded_n": len(df_fixture) - len(df_trimmed),
        "full_mean": full_mean, "trimmed_mean": trimmed_mean, "mean_shift": abs(full_mean - trimmed_mean),
        "full_std": full_std, "trimmed_std": trimmed_std, "std_shift": abs(full_std - trimmed_std),
        "r_full": float(r_full), "r_trimmed": float(r_trimmed), "delta_r": float(delta_r),
        "robust": bool(delta_r < 0.25 and np.sign(r_full) == np.sign(r_trimmed))
    }

    # Save to JSON
    os.makedirs("scripts/output", exist_ok=True)
    out_path = "scripts/output/independent_validation_results.json"
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nWrote independent validation results to {out_path}")

if __name__ == "__main__":
    run_independent_validation()
