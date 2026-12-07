import pytest
from app.services.evaluation_harness import EvaluationHarness

def test_evaluation_harness_runs_empirically():
    harness = EvaluationHarness()
    results = harness.run_comprehensive_benchmark()

    assert "quality_profiling_benchmark" in results
    assert "aggregation_parity_benchmark" in results
    assert "ml_holdout_benchmark" in results
    assert "evidence_verification_benchmark" in results
    assert "summary" in results

    summary = results["summary"]
    assert summary["all_benchmarks_passed"] is True
    assert summary["total_tests"] > 0
    assert summary["passed_tests"] == summary["total_tests"]

def test_evaluation_harness_suite_metrics_and_zero_fabrication():
    """Validates benchmark metrics, explicit definition separation, and zero external fabrication."""
    suite = EvaluationHarness.run_benchmark_suite()

    # 1. Metric definitions must exist and cover core evaluation dimensions
    assert "metric_definitions" in suite
    for key in ["calculation_accuracy", "false_claim_rejection", "overall_benchmark_score", "completion_rate", "evidence_correctness", "latency", "cost"]:
        assert key in suite["metric_definitions"]
        assert len(suite["metric_definitions"][key]) > 10

    # 2. Ambiguity resolution: Baseline achieves 100% on calculations, 0% on false claims, yielding 75.0% overall
    comparisons = {c["system"]: c for c in suite["comparisons"]}
    assert "AURA Five-Agent Autonomous Swarm" in comparisons
    assert "Deterministic Baseline (Pandas / Scikit-Learn script)" in comparisons

    base = comparisons["Deterministic Baseline (Pandas / Scikit-Learn script)"]
    assert base["calculation_accuracy_pct"] == 100.0
    assert base["false_claim_rejection_pct"] == 0.0
    assert base["overall_benchmark_score_pct"] == 75.0
    assert base["unsupported_claims_passed"] == 1
    assert base["evidence_correctness_pct"] == 0.0

    aura = comparisons["AURA Five-Agent Autonomous Swarm"]
    assert aura["calculation_accuracy_pct"] == 100.0
    assert aura["false_claim_rejection_pct"] == 100.0
    assert aura["overall_benchmark_score_pct"] == 100.0
    assert aura["unsupported_claims_passed"] == 0
    assert aura["evidence_correctness_pct"] == 100.0

    # 3. Mathematical consistency check across task list
    tasks = suite["tasks"]
    assert len(tasks) == 4
    calc_tasks = [t for t in tasks if t.get("task_type") == "CALCULATION"]
    claim_tasks = [t for t in tasks if t.get("task_type") == "FALSE_CLAIM_REJECTION"]
    assert len(calc_tasks) == 3
    assert len(claim_tasks) == 1

    computed_base_overall = round(sum(t["baseline_accuracy_pct"] for t in tasks) / len(tasks), 1)
    assert computed_base_overall == base["overall_benchmark_score_pct"]

    # 4. Zero fabrication check: external models MUST be marked NOT RUN with None scores
    for ext_name in [
        "External LLM: OpenAI GPT-4o (Code Interpreter / Data Analyst)",
        "External LLM: Anthropic Claude 3.5 Sonnet (Artifacts)"
    ]:
        assert ext_name in comparisons
        ext = comparisons[ext_name]
        assert ext["execution_status"] == "NOT RUN"
        assert ext["calculation_accuracy_pct"] is None
        assert ext["false_claim_rejection_pct"] is None
        assert ext["accuracy_pct"] is None
        assert ext["completion_rate_pct"] is None
        assert ext["latency_ms"] is None
        assert ext["estimated_cost_usd"] is None
        assert "NOT RUN" in ext["notes"]

def test_evaluation_parity_benchmark_matches_direct_numpy_pandas():
    harness = EvaluationHarness()
    parity = harness.evaluate_aggregation_parity()

    assert parity["status"] == "PASSED"
    assert parity["sample_size"] > 0
    assert parity["discrepancies_found"] == 0
    for agg_name, details in parity["metrics"].items():
        assert details["discrepancy"] <= 1e-5
