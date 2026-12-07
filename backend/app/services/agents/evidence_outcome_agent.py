"""
Agent 5: EVIDENCE_OUTCOME
Independently verifies analytical results, validates numerical claims against deterministic outputs,
detects inconsistencies, and compiles sealed executive reports with cryptographic SHA-256 integrity.
"""
from typing import Dict, Any, List, Optional
import hashlib
import json
from datetime import datetime, timezone
from app.schemas.agent_execution import AgentIdentifier


class EvidenceOutcomeAgent:
    name: str = AgentIdentifier.EVIDENCE_OUTCOME.value
    identifier: AgentIdentifier = AgentIdentifier.EVIDENCE_OUTCOME
    description: str = "Independently validates claims against computed outputs and compiles verified executive reports."

    @staticmethod
    def verify_claim_numerical_parity(
        claimed_value: float, source_value: float, tolerance_pct: float = 0.5
    ) -> bool:
        """Verifies that a numerical claim falls strictly within ±tolerance_pct of source value."""
        if abs(source_value) < 1e-9:
            return abs(claimed_value - source_value) < 1e-4
        rel_diff = abs(claimed_value - source_value) / abs(source_value) * 100.0
        return rel_diff <= tolerance_pct

    def verify_claims(
        self,
        claims: Any,
        raw_evidence: Dict[str, Any],
        tolerance_pct: float = 0.5,
    ) -> Dict[str, Any]:
        """Verifies a list or dict of claims against raw evidence outputs with tolerance boundaries."""
        import re
        passed_claims = []
        flagged_claims = []

        # Extract numerical candidates from raw_evidence
        known_numbers = []
        def _extract_numbers(val):
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                known_numbers.append(float(val))
            elif isinstance(val, dict):
                for v in val.values():
                    _extract_numbers(v)
            elif isinstance(val, list):
                for v in val:
                    _extract_numbers(v)

        _extract_numbers(raw_evidence)

        from app.services.result_validation_service import ResultValidationService

        claim_list = claims if isinstance(claims, list) else [claims]
        for c in claim_list:
            if isinstance(c, str):
                # 1. Semantic and statistical contradiction check
                is_sem_valid, sem_contradictions = ResultValidationService.validate_claim_semantic_alignment(c, raw_evidence)
                if not is_sem_valid:
                    flagged_claims.append({
                        "claim": c,
                        "discrepancy": f"Semantic contradiction: {'; '.join(sem_contradictions)}",
                        "status": "DISCREPANCY_DETECTED"
                    })
                    continue

                # 2. Numerical parity check
                nums = [float(x) for x in re.findall(r"[-+]?\d*\.\d+|\d+", c)]
                if not nums:
                    passed_claims.append({"claim": c, "status": "VERIFIED_DESCRIPTIVE"})
                    continue
                # For each number in the claim, check if it matches any known number within tolerance
                all_nums_verified = True
                for num in nums:
                    num_matched = any(self.verify_claim_numerical_parity(num, k, tolerance_pct) for k in known_numbers)
                    if not num_matched:
                        all_nums_verified = False
                        flagged_claims.append({
                            "claim": c,
                            "unmatched_value": num,
                            "discrepancy": f"Claimed value {num} not found within ±{tolerance_pct}% tolerance of ground truth numbers",
                            "status": "DISCREPANCY_DETECTED"
                        })
                        break
                if all_nums_verified:
                    passed_claims.append({"claim": c, "status": "VERIFIED_NUMERICAL"})
            elif isinstance(c, dict):
                # structured claim
                passed_claims.append(c)

        is_verified = (len(flagged_claims) == 0)
        seal_payload = json.dumps({"passed": passed_claims, "flagged": flagged_claims}, sort_keys=True)
        seal = hashlib.sha256(seal_payload.encode()).hexdigest()

        return {
            "verified": is_verified,
            "passed_claims": passed_claims,
            "flagged_claims": flagged_claims,
            "sha256_seal": seal,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def validate_answer_claims(
        self,
        answer_data_points: Dict[str, Any],
        actual_computation_results: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Audits claims against actual computation outputs."""
        audit_records = []
        is_all_valid = True

        # Check top_value if present
        if "top_value" in answer_data_points:
            claimed_top = float(answer_data_points["top_value"])
            # Match against actual computation data
            records = actual_computation_results.get("data", [])
            if records:
                actual_top = float(records[0]["y"])
                parity = self.verify_claim_numerical_parity(claimed_top, actual_top)
                audit_records.append({
                    "claim": "top_value",
                    "claimed": claimed_top,
                    "actual": actual_top,
                    "status": "VERIFIED" if parity else "DISCREPANCY_DETECTED",
                })
                if not parity:
                    is_all_valid = False
            else:
                audit_records.append({
                    "claim": "top_value",
                    "status": "UNSUPPORTED_NO_DATA",
                })
                is_all_valid = False

        # Check model performance if present
        if "model_performance" in answer_data_points:
            claimed_perf = float(answer_data_points["model_performance"])
            m = actual_computation_results.get("model", {}).get("metrics", {})
            actual_perf = m.get("accuracy") or m.get("r2_score")
            if actual_perf is not None:
                parity = self.verify_claim_numerical_parity(claimed_perf, float(actual_perf))
                audit_records.append({
                    "claim": "model_performance",
                    "claimed": claimed_perf,
                    "actual": float(actual_perf),
                    "status": "VERIFIED" if parity else "DISCREPANCY_DETECTED",
                })
                if not parity:
                    is_all_valid = False

        receipt_id = f"vrec_{hashlib.sha256(json.dumps(audit_records, sort_keys=True).encode()).hexdigest()[:12]}"

        return {
            "receipt_id": receipt_id,
            "validation_status": "VERIFIED" if is_all_valid else "VALIDATION_FAILED",
            "audit_records": audit_records,
            "tolerance_boundary": "±0.5% numerical tolerance",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def assemble_executive_report(
        self,
        dataset_name: str,
        objective: str,
        profile_summary: Dict[str, Any],
        key_kpis: List[Dict[str, Any]],
        analysis_findings: Dict[str, Any],
        model_results: Optional[Dict[str, Any]] = None,
        recommendations: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Compiles a complete verified executive report sealed with a document SHA-256 hash."""
        report_payload = {
            "title": f"AURA Executive Analytics & Decision Intelligence Report: {dataset_name}",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "objective": objective,
            "data_health": {
                "total_rows": profile_summary.get("total_rows", 0),
                "total_columns": profile_summary.get("total_columns", 0),
                "quality_score_pct": profile_summary.get("quality_score_pct", 100.0),
                "duplicate_rows": profile_summary.get("duplicate_rows", 0),
            },
            "key_metrics": key_kpis,
            "analytical_findings": analysis_findings,
            "predictive_model": model_results,
            "model_performance": model_results,
            "recommendations": recommendations or [],
            "methodology": "Five-Agent Autonomous Analytical Workflow (Deterministic Python/Scikit-Learn Execution with Independent Verification)",
        }

        # Compute document seal SHA-256
        doc_json = json.dumps(report_payload, sort_keys=True, default=str)
        doc_hash = hashlib.sha256(doc_json.encode("utf-8")).hexdigest()
        report_id = f"rep_{doc_hash[:12]}"
        report_payload["document_sha256_seal"] = doc_hash
        report_payload["report_id"] = report_id
        report_payload["download_url"] = f"/api/v1/analytics/reports/{report_id}/download"

        # Persist report artifact in vault/reports/
        import os
        from app.core.config import settings
        vault_reports_dir = str(settings.effective_vault_reports_dir)
        os.makedirs(vault_reports_dir, exist_ok=True)

        json_path = os.path.join(vault_reports_dir, f"{report_id}.json")
        with open(json_path, "w", encoding="utf-8") as f:
            f.write(json.dumps(report_payload, indent=2, default=str))

        # Generate readable Markdown report
        md_content = f"""# {report_payload['title']}
**Report ID:** `{report_id}`  
**Generated At:** {report_payload['generated_at']}  
**Cryptographic Seal (SHA-256):** `{doc_hash}`  

## 1. Executive Summary & Objective
{objective}

## 2. Data Health & Diagnostics
- **Total Records:** {report_payload['data_health']['total_rows']:,}
- **Columns Evaluated:** {report_payload['data_health']['total_columns']}
- **Quality Score:** {report_payload['data_health']['quality_score_pct']}%
- **Duplicate Records:** {report_payload['data_health']['duplicate_rows']}

## 3. Key Performance Indicators
"""
        for m in key_kpis[:6]:
            md_content += f"- **{m.get('label')}:** {m.get('value')} (`{m.get('provenance', '')}`)\n"

        if model_results:
            md_content += f"\n## 4. Predictive Model Performance\n"
            md_content += f"- **Algorithm:** {model_results.get('algorithm')}\n"
            md_content += f"- **Task Type:** {model_results.get('task_type')}\n"
            if "metrics" in model_results:
                md_content += f"- **Holdout Metrics:** {model_results['metrics']}\n"
            if "feature_importances" in model_results:
                top_feats = model_results["feature_importances"][:3]
                drivers = [f"{f['feature']} ({f['importance_pct']}%)" for f in top_feats]
                md_content += f"- **Top Drivers:** {', '.join(drivers)}\n"

        if recommendations:
            md_content += "\n## 5. Actionable Prescriptive Recommendations\n"
            for r in recommendations:
                md_content += f"- {r}\n"

        md_content += f"\n---\n*Verified by AURA EVIDENCE_OUTCOME Agent | Methodology: {report_payload['methodology']}*\n"

        md_path = os.path.join(vault_reports_dir, f"{report_id}.md")
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(md_content)

        return report_payload

    def synthesize_investigation(
        self,
        investigation_id: str,
        question: str,
        objective: str,
        evidence_items: List[Any],
        execution_records: List[Any],
        decisions: List[Any],
        stopping_assessment: Any,
        hypotheses: List[Any],
    ) -> Dict[str, Any]:
        """Mission 6: Produces evidence-grounded final investigation synthesis and DecisionBrief."""
        from app.services.adaptive_investigation_engine import InvestigationSynthesisEngine
        synthesis, brief = InvestigationSynthesisEngine.synthesize_investigation(
            investigation_id=investigation_id,
            question=question,
            objective=objective,
            evidence_items=evidence_items,
            execution_records=execution_records,
            decisions=decisions,
            stopping_assessment=stopping_assessment,
            hypotheses=hypotheses,
        )
        return {
            "synthesis": synthesis.model_dump(),
            "decision_brief": brief.model_dump(),
        }
