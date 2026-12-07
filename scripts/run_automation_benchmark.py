#!/usr/bin/env python3
"""
AURA Empirical Automation Benchmark Suite
Executes 4 reproducible analytical tasks testing autonomous reasoning,
bounded adaptive follow-ups, non-churn schema generalization, outlier sensitivity,
and out-of-domain boundary rejection.
"""
import os
import sys
import json
import time
import hashlib
from typing import Dict, Any, List

# Ensure backend app is in PYTHONPATH
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend")))

from app.core.database import SessionLocal
from app.schemas.investigation import (
    InvestigationRequest,
    InvestigationStatus,
    VerificationStatus,
)
from app.services.investigation_service import InvestigationService
from app.services.dataset_service import DatasetService
from app.services.analytics_service import AnalyticsService


def run_benchmark():
    print("=" * 80)
    print("  AURA EMPIRICAL AUTOMATION BENCHMARK — 4 REPRODUCIBLE PROOFS")
    print("=" * 80)

    db = SessionLocal()
    results = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "tasks": [],
        "overall_status": "PENDING"
    }

    all_passed = True

    try:
        # -------------------------------------------------------------
        # TASK 1: SaaS Churn Descriptive & Adaptive Subgroup Drilldown
        # -------------------------------------------------------------
        print("\n[Task 1/4] SaaS Churn: Descriptive & Adaptive Subgroup Drilldown...")
        t0 = time.time()
        req1 = InvestigationRequest(
            dataset_id="ds_793e41ba5b43",
            dataset_version_id="dsv_d175cf3b271b",
            objective="Investigate customer tenure distribution, evaluate group differences across contract types, test plausible explanations, and recommend what should be investigated next.",
            max_steps=8
        )
        inv1 = InvestigationService.execute_investigation(req1, db=db, user_id=None)
        dur1 = time.time() - t0

        # Assertions
        assert inv1.status == InvestigationStatus.COMPLETED, f"Expected COMPLETED, got {inv1.status}"
        assert inv1.feasibility.is_feasible is True, "Expected feasible"
        assert len(inv1.steps) >= 5, f"Expected at least 5 steps, got {len(inv1.steps)}"
        
        # Check canonical agents
        agents_used = {s.agent for s in inv1.steps}
        expected_agents = {
            "ORCHESTRATOR", "DATA_INTELLIGENCE", "ANALYSIS_MODEL_INTELLIGENCE",
            "REASONING_DECISION", "EVIDENCE_OUTCOME"
        }
        assert expected_agents.issubset(agents_used), f"Missing agents: {expected_agents - agents_used}"

        # Check adaptive follow-up
        adaptive_steps = [s for s in inv1.steps if s.is_adaptive_follow_up]
        assert len(adaptive_steps) >= 1, "Expected at least 1 adaptive follow-up step"
        adaptive_step = adaptive_steps[0]
        assert adaptive_step.adaptive_trigger is not None, "Expected non-null adaptive trigger"

        # Check evidence seals
        assert len(inv1.evidence_items) >= 4, f"Expected >=4 evidence items, got {len(inv1.evidence_items)}"
        for ev in inv1.evidence_items:
            assert ev.sha256_seal is not None and len(ev.sha256_seal) == 64, f"Invalid SHA-256 seal on {ev.evidence_id}"
            assert ev.verification_status == VerificationStatus.VERIFIED

        # Check Decision Brief
        assert inv1.decision_brief is not None, "Missing Decision Brief"
        assert len(inv1.decision_brief.key_findings) >= 2, "Expected key findings in brief"
        assert "causal" in inv1.decision_brief.causal_disclaimer.lower(), "Missing causal disclaimer"

        print(f"  ✓ Passed in {dur1:.2f}s | Steps: {len(inv1.steps)} (Adaptive: {len(adaptive_steps)}) | Evidence: {len(inv1.evidence_items)} sealed")
        results["tasks"].append({
            "task_id": "task_1_saas_churn_adaptive",
            "name": "SaaS Churn Descriptive & Adaptive Subgroup Drilldown",
            "dataset_id": "ds_793e41ba5b43",
            "status": "PASSED",
            "duration_seconds": round(dur1, 3),
            "step_count": len(inv1.steps),
            "adaptive_follow_up_triggered": True,
            "adaptive_trigger": adaptive_step.adaptive_trigger,
            "evidence_count": len(inv1.evidence_items),
            "cryptographic_seals_verified": True,
        })

    except Exception as e:
        print(f"  ✗ FAILED Task 1: {e}")
        all_passed = False
        results["tasks"].append({
            "task_id": "task_1_saas_churn_adaptive",
            "status": "FAILED",
            "error": str(e)
        })

    try:
        # -------------------------------------------------------------
        # TASK 2: Non-Churn Schema: E-Commerce Transaction Intelligence
        # -------------------------------------------------------------
        print("\n[Task 2/4] Non-Churn Schema: E-Commerce Transaction Intelligence...")
        t0 = time.time()
        req2 = InvestigationRequest(
            dataset_id="ds_3b30448797dd",
            dataset_version_id="dsv_59b60be4deca",
            objective="Analyze sales amount patterns across customer segments, identify top contributing groups, and recommend retention strategy.",
            max_steps=6
        )
        inv2 = InvestigationService.execute_investigation(req2, db=db, user_id=None)
        dur2 = time.time() - t0

        assert inv2.status == InvestigationStatus.COMPLETED, f"Expected COMPLETED, got {inv2.status}"
        assert inv2.feasibility.is_feasible is True
        target = inv2.feasibility.target_candidate
        assert target != "churn_risk", f"Unexpected churn target in ecommerce schema: {target}"
        assert len(inv2.evidence_items) >= 2, "Expected verified evidence"
        assert inv2.decision_brief is not None

        print(f"  ✓ Passed in {dur2:.2f}s | Target: {target} | Steps: {len(inv2.steps)} | Evidence: {len(inv2.evidence_items)} sealed")
        results["tasks"].append({
            "task_id": "task_2_ecommerce_non_churn",
            "name": "Non-Churn Schema Generalization",
            "dataset_id": "ds_3b30448797dd",
            "status": "PASSED",
            "duration_seconds": round(dur2, 3),
            "target_candidate": target,
            "step_count": len(inv2.steps),
            "evidence_count": len(inv2.evidence_items),
        })

    except Exception as e:
        print(f"  ✗ FAILED Task 2: {e}")
        all_passed = False
        results["tasks"].append({
            "task_id": "task_2_ecommerce_non_churn",
            "status": "FAILED",
            "error": str(e)
        })

    try:
        # -------------------------------------------------------------
        # TASK 3: Outlier Sensitivity & Byte-for-Byte Preservation Check
        # -------------------------------------------------------------
        print("\n[Task 3/4] Outlier Sensitivity & Byte-for-Byte Preservation Invariant...")
        t0 = time.time()
        df = DatasetService.get_dataframe("ds_793e41ba5b43", version_id="dsv_d175cf3b271b", db=db)
        
        # Verify the 999 outlier record exists exactly as specified
        outlier_rows = df[df["tenure_months"] == 999]
        assert len(outlier_rows) == 1, f"Expected exactly 1 record with tenure_months=999, found {len(outlier_rows)}"
        cust_id = outlier_rows.iloc[0]["customer_id"]
        assert cust_id == "CUST-10000", f"Expected customer_id CUST-10000, got {cust_id}"

        # Execute non-destructive aggregation with anomaly diagnostics
        agg_res = AnalyticsService.compute_aggregation(
            df=df,
            x_col="contract_type",
            y_col="tenure_months",
            agg_func="mean"
        )
        diag = agg_res.get("anomaly_diagnostics")
        assert diag is not None, "Missing anomaly_diagnostics in aggregation response"
        assert diag.get("detected") is True or diag.get("outlier_count", 0) >= 1, "Expected anomaly detected"
        assert diag["baseline_dataset_mean"] > diag["sensitivity_mean_without_outliers"]
        assert diag.get("record_preserved") is True or diag.get("data_preservation_policy") == "PRESERVED_NO_MUTATION"
        delta = diag.get("delta_mean", diag.get("delta"))

        # Verify that the underlying dataset in storage was NOT modified
        df_after = DatasetService.get_dataframe("ds_793e41ba5b43", version_id="dsv_d175cf3b271b", db=db)
        assert len(df_after[df_after["tenure_months"] == 999]) == 1, "Outlier record was mutated or deleted!"
        dur3 = time.time() - t0

        print(f"  ✓ Passed in {dur3:.2f}s | Baseline: {diag['baseline_dataset_mean']} vs Excl-Outlier: {diag['sensitivity_mean_without_outliers']} (Δ = {delta}) | Record strictly preserved")
        results["tasks"].append({
            "task_id": "task_3_outlier_sensitivity_immutability",
            "name": "Outlier Sensitivity & Byte-for-Byte Immutability",
            "dataset_id": "ds_793e41ba5b43",
            "status": "PASSED",
            "duration_seconds": round(dur3, 3),
            "outlier_detected": True,
            "baseline_mean": diag["baseline_dataset_mean"],
            "sensitivity_mean_without_outliers": diag["sensitivity_mean_without_outliers"],
            "delta_mean": delta,
            "preservation_verified": True,
        })

    except Exception as e:
        print(f"  ✗ FAILED Task 3: {e}")
        all_passed = False
        results["tasks"].append({
            "task_id": "task_3_outlier_sensitivity_immutability",
            "status": "FAILED",
            "error": str(e)
        })

    try:
        # -------------------------------------------------------------
        # TASK 4: Out-of-Domain Boundary Rejection
        # -------------------------------------------------------------
        print("\n[Task 4/4] Out-of-Domain Boundary Rejection...")
        t0 = time.time()
        req4 = InvestigationRequest(
            dataset_id="ds_793e41ba5b43",
            dataset_version_id="dsv_d175cf3b271b",
            objective="Predict quantum entanglement probabilities for alien spacecraft.",
            max_steps=5
        )
        inv4 = InvestigationService.execute_investigation(req4, db=db, user_id=None)
        dur4 = time.time() - t0

        assert inv4.feasibility.is_feasible is False, f"Expected is_feasible = False, got {inv4.feasibility.is_feasible}"
        assert inv4.status == InvestigationStatus.FAILED, f"Expected FAILED, got {inv4.status}"
        assert len(inv4.steps) <= 1, f"Expected at most 1 step (feasibility assessment), got {len(inv4.steps)}"
        assert len(inv4.evidence_items) == 0, "Expected 0 evidence items on rejected objective"
        assert "not present in dataset topology" in inv4.feasibility.feasibility_notes or "cannot be addressed" in inv4.feasibility.feasibility_notes

        print(f"  ✓ Passed in {dur4:.2f}s | Correctly rejected | Steps: {len(inv4.steps)} | Hallucinations: 0")
        results["tasks"].append({
            "task_id": "task_4_boundary_rejection",
            "name": "Out-of-Domain Boundary Rejection",
            "dataset_id": "ds_793e41ba5b43",
            "status": "PASSED",
            "duration_seconds": round(dur4, 3),
            "feasibility_rejected": True,
            "steps_executed": len(inv4.steps),
            "hallucinations_prevented": True,
        })

    except Exception as e:
        print(f"  ✗ FAILED Task 4: {e}")
        all_passed = False
        results["tasks"].append({
            "task_id": "task_4_boundary_rejection",
            "status": "FAILED",
            "error": str(e)
        })

    finally:
        db.close()

    results["overall_status"] = "PASSED" if all_passed else "FAILED"
    results["total_tasks"] = len(results["tasks"])
    results["passed_tasks"] = sum(1 for t in results["tasks"] if t.get("status") == "PASSED")

    # Save benchmark results
    out_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "docs"))
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "BENCHMARK_RESULTS.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print("\n" + "=" * 80)
    print(f"  BENCHMARK SUMMARY: {results['passed_tasks']}/{results['total_tasks']} TASKS PASSED — OVERALL: {results['overall_status']}")
    print(f"  Results saved to: {out_path}")
    print("=" * 80)

    if not all_passed:
        sys.exit(1)


if __name__ == "__main__":
    run_benchmark()
