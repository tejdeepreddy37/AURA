"""
Mission 2 Real Investigation Verification Script.
Executes real investigations and prints the exact outputs for DEF-01 through DEF-07 verification.
"""
import sys
import os
import json
import pandas as pd

sys.path.insert(0, os.path.abspath("backend"))

from app.core.database import SessionLocal
from app.models.dataset import Dataset, DatasetVersion
from app.schemas.investigation import InvestigationRequest, HypothesisStatus
from app.services.dataset_service import DatasetService
from app.services.investigation_service import InvestigationService
from app.services.analytics_service import AnalyticsService
from app.services.ml_service import MLService
from app.services.statistical_interpretation_service import StatisticalInterpretationService
from app.services.result_validation_service import ResultValidationService

def run_verification():
    db = SessionLocal()
    target_ds = db.query(Dataset).filter(Dataset.id == "ds_af7d24644a57").first()
    if not target_ds:
        target_ds = db.query(Dataset).first()
    
    print(f"Using dataset: {target_ds.id} ({target_ds.name})")
    df = DatasetService.get_dataframe(target_ds.id, db=db)
    print(f"Dataframe shape: {df.shape}")
    print(f"Columns: {list(df.columns)}")

    print("\n=== 1. VERIFYING DEF-03: CORRELATION MATRIX DATA FLOW ===")
    corr_res = AnalyticsService.compute_correlations(df)
    print(f"Correlation calculation status: {corr_res.get('calculation_status')}")
    print(f"Has 'matrix' (list of rows): {isinstance(corr_res.get('matrix'), list)} (len: {len(corr_res.get('matrix', []))})")
    print(f"Has 'correlation_matrix' (dict-of-dicts): {isinstance(corr_res.get('correlation_matrix'), dict)}")
    if corr_res.get("correlation_matrix"):
        first_col = list(corr_res["correlation_matrix"].keys())[0]
        second_col = list(corr_res["correlation_matrix"].keys())[1]
        print(f"Sample cell [{first_col}][{first_col}]: {corr_res['correlation_matrix'][first_col][first_col]}")
        print(f"Sample cross-cell [{first_col}][{second_col}]: {corr_res['correlation_matrix'][first_col][second_col]}")

    print("\n=== 2. VERIFYING DEF-01: STATISTICAL CLAIM GENERATION ===")
    test_p_values = [0.00001, 0.0034, 0.045, 0.12, 0.85]
    for p in test_p_values:
        eval_res = StatisticalInterpretationService.evaluate_significance(p, alpha=0.05, adjusted_alpha=0.05/3)
        formatted_p = StatisticalInterpretationService.format_p_value(p)
        print(f"p={p:<8} -> formatted: {formatted_p:<10} | sig: {eval_res['is_significant']} | verdict: {eval_res['verdict']}")

    print("\n=== 3. VERIFYING DEF-04, DEF-05, DEF-06: ML PREPROCESSING & CV PIPELINE ===")
    target_col = "churn" if "churn" in df.columns else df.columns[-1]
    print(f"Target column selected: {target_col}")
    ml_res = MLService.train_and_evaluate(df, target_col=target_col, algorithm="RandomForest", test_size=0.25)
    print(f"ML Algorithm: {ml_res.get('algorithm')}")
    print(f"Train samples: {ml_res.get('train_samples')}, Test samples: {ml_res.get('test_samples')}")
    print(f"Stratification status: {ml_res.get('stratification_status')}")
    print(f"Train/Test split isolated: {ml_res.get('leakage_quarantine_enforced')}")
    print(f"CV Scores (k={len(ml_res.get('cv_scores', []))} on train only): {ml_res.get('cv_scores')}")
    print(f"Holdout Test Metrics: {ml_res.get('metrics')}")

    print("\n=== 4. VERIFYING DEF-02, DEF-06, DEF-07: REAL INVESTIGATION EXECUTION ===")
    req = InvestigationRequest(
        dataset_id=target_ds.id,
        objective="What factors influence customer churn and what patterns predict churn risk?",
        max_steps=8
    )
    inv = InvestigationService.execute_investigation(req, db=db)
    print(f"Investigation ID: {inv.investigation_id}")
    print(f"Status: {inv.status}")
    print(f"Steps count: {len(inv.steps)}")
    
    print("\nStep Summaries & Validation Statuses:")
    for step in inv.steps:
        print(f"  Step {step.step_number}: Agent={step.agent.value:<20} Tool={step.tool_name.value:<20} Val={step.validation_status.value}")

    print("\nHypotheses Decisions & Evidence:")
    for hyp in inv.hypotheses:
        print(f"  Hypothesis {hyp.id}: [{getattr(hyp, 'detailed_status', None) or hyp.status.value}] {hyp.statement[:70]}...")
        if getattr(hyp, "evidence_citations", None):
            print(f"    Evidence citations: {json.dumps(hyp.evidence_citations)[:120]}...")

    print("\nStep 2 Correlation Output in Real Investigation:")
    s2 = next((s for s in inv.steps if s.step_number == 2), None)
    if s2 and s2.output_result:
        print(f"  Calculation status: {s2.output_result.get('calculation_status')}")
        print(f"  Top correlated pair: {s2.output_result.get('top_correlated_pair')}")
        print(f"  Correlation matrix keys: {list(s2.output_result.get('correlation_matrix', {}).keys())[:4]}...")

    print("\nStep 3 Statistical Test Claims in Real Investigation:")
    s3 = next((s for s in inv.steps if s.step_number == 3), None)
    if s3 and s3.output_result:
        for claim in s3.output_result.get("claims", [])[:3]:
            print(f"  Claim: {claim}")

    print("\n=== 5. VERIFYING DEF-06: SEMANTIC CONTRADICTION DETECTOR ===")
    test_valid, test_issues = ResultValidationService.validate_claim_semantic_alignment(
        claim_text="Statistically significant relationship found (p < 0.0001, Bonferroni confirmed).",
        structured_values={"p_value": 0.45, "is_significant": False, "bonferroni_significant": False}
    )
    print(f"Contradiction detection test: Is Valid={test_valid} | Issues Detected={test_issues}")

    print("\nALL VERIFICATIONS COMPLETE.")

if __name__ == "__main__":
    run_verification()
