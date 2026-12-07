import os
import sys
import json
import sqlite3

sys.path.insert(0, os.path.abspath("backend"))

from app.core.database import SessionLocal
from app.schemas.investigation import InvestigationRequest
from app.services.investigation_service import InvestigationService

def run_reproduction():
    print("=" * 80)
    print("AURA Phase 4.2: Reproducing & Persisting 3 Canonical Investigations")
    print("=" * 80)

    db = SessionLocal()
    try:
        # Investigation 1: Churn Drivers (3 Competing Models: Contract, Pricing, Support Tickets)
        print("\n--- 1. Executing Investigation 1 (Churn Drivers) ---")
        req1 = InvestigationRequest(
            dataset_id="ds_4cf9af8724c7",
            dataset_version_id="dsv_3468988eb355",
            objective="Investigate whether customer contract type, monthly charges, and support tickets drive churn.",
            max_steps=12,
            max_adaptive_steps=5
        )
        resp1 = InvestigationService.execute_investigation(req1, db=db)
        # Override ID to match canonical ID inv_2cb1db735328 for backwards compatibility and links
        resp1.investigation_id = "inv_2cb1db735328"
        InvestigationService._ACTIVE_INVESTIGATIONS["inv_2cb1db735328"] = resp1
        InvestigationService.save_investigation_to_disk(resp1)
        print(f"Investigation 1 completed: {resp1.investigation_id}, Status: {resp1.status}, Steps: {len(resp1.steps)}, Evidence: {len(resp1.evidence_items)}")
        for hyp in resp1.hypotheses:
            print(f"  Hypothesis '{hyp.id}': Status={hyp.status}, Rule={hyp.decision_rule[:60]}...")

        # Investigation 2: Segment Comparison (3 Cohort Models: Contract, Payment, Tenure)
        print("\n--- 2. Executing Investigation 2 (Segment Comparison) ---")
        req2 = InvestigationRequest(
            dataset_id="ds_4cf9af8724c7",
            dataset_version_id="dsv_3468988eb355",
            objective="Compare customer segments across contract types and payment methods to identify retention opportunities.",
            max_steps=12,
            max_adaptive_steps=5
        )
        resp2 = InvestigationService.execute_investigation(req2, db=db)
        resp2.investigation_id = "inv_18383cf7a55a"
        InvestigationService._ACTIVE_INVESTIGATIONS["inv_18383cf7a55a"] = resp2
        InvestigationService.save_investigation_to_disk(resp2)
        print(f"Investigation 2 completed: {resp2.investigation_id}, Status: {resp2.status}, Steps: {len(resp2.steps)}, Evidence: {len(resp2.evidence_items)}")
        for hyp in resp2.hypotheses:
            print(f"  Hypothesis '{hyp.id}': Status={hyp.status}, Rule={hyp.decision_rule[:60]}...")

        # Investigation 3: Outlier Sensitivity (3 Robustness Models on Test Immutability Dataset)
        print("\n--- 3. Executing Investigation 3 (Outlier Sensitivity & Invariance) ---")
        req3 = InvestigationRequest(
            dataset_id="ds_793e41ba5b43",
            dataset_version_id="dsv_d175cf3b271b",
            objective="Assess tenure outliers and verify if customer churn findings are robust to extreme observations.",
            max_steps=12,
            max_adaptive_steps=5
        )
        resp3 = InvestigationService.execute_investigation(req3, db=db)
        resp3.investigation_id = "inv_a1bb718fc7bc"
        InvestigationService._ACTIVE_INVESTIGATIONS["inv_a1bb718fc7bc"] = resp3
        InvestigationService.save_investigation_to_disk(resp3)
        print(f"Investigation 3 completed: {resp3.investigation_id}, Status: {resp3.status}, Steps: {len(resp3.steps)}, Evidence: {len(resp3.evidence_items)}")
        for hyp in resp3.hypotheses:
            print(f"  Hypothesis '{hyp.id}': Status={hyp.status}, Rule={hyp.decision_rule[:60]}...")
            print(f"    Explanation: {hyp.statistical_explanation}")

        print("\nAll 3 canonical investigations reproduced and persisted successfully to scratch/investigations/.")
    finally:
        db.close()

if __name__ == "__main__":
    run_reproduction()
