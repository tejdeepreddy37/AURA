import React, { useState, useEffect } from "react";
import {
  ArrowLeft,
  Activity,
  CheckCircle2,
  Plus,
  Zap,
  Eye,
  GitBranch,
  Target,
  ListChecks,
  FlaskConical,
  ShieldCheck,
  RefreshCw,
  DollarSign,
  Key,
  UserCheck,
  AlertCircle,
  Database,
  ShieldAlert,
  Clock,
  Check,
  FileText,
} from "lucide-react";
import { AuraApi } from "../services/api";
import type {
  IncidentDetailResponse,
  ActionExecutionSchema,
  ResponseOption,
  MetricFinding,
  ProvenanceFinding,
  Hypothesis,
} from "../types";

interface IncidentDetailViewProps {
  incidentId: string;
  onBack: () => void;
  onSelectIncident?: (incidentId: string) => void;
  onNavigateToReports?: () => void;
}

export const IncidentDetailView: React.FC<IncidentDetailViewProps> = ({
  incidentId,
  onBack,
  onNavigateToReports,
}) => {
  const [detail, setDetail] = useState<IncidentDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<"timeline" | "evidence" | "financial" | "response">("timeline");

  // Attach Evidence Modal State
  const [showAttachModal, setShowAttachModal] = useState(false);
  const [evidenceType, setEvidenceType] = useState("TELEMETRY_OBSERVATION");
  const [latencyMs, setLatencyMs] = useState(850.0);
  const [successRate, setSuccessRate] = useState(0.55);
  const [evidenceNotes, setEvidenceNotes] = useState("");
  const [attaching, setAttaching] = useState(false);

  // Proposal, Approval, Execution State
  const [proposingOptionId, setProposingOptionId] = useState<string | null>(null);
  const [approvingExecutionId, setApprovingExecutionId] = useState<string | null>(null);
  const [executingActionId, setExecutingActionId] = useState<string | null>(null);
  const [verifying, setVerifying] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccessMsg, setActionSuccessMsg] = useState<string | null>(null);

  const fetchDetail = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await AuraApi.getIncidentDetail(incidentId);
      setDetail(res);
    } catch (err: any) {
      setError(err.message || "Failed to load incident investigation details.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDetail();
  }, [incidentId]);

  const handleAttachEvidence = async (e: React.FormEvent) => {
    e.preventDefault();
    setAttaching(true);
    setActionError(null);
    try {
      const updated = await AuraApi.attachEvidence(incidentId, {
        evidence_type: evidenceType,
        target_gateway_id: detail?.incident.affected_service || "GATEWAY_ALPHA",
        metrics_json: evidenceType === "TELEMETRY_OBSERVATION" ? {
          latency_ms: Number(latencyMs),
          success_rate: Number(successRate),
          stale_fraction: 0.0,
          healthy_fraction: Number(successRate),
        } : undefined,
        notes: evidenceNotes.trim() || undefined,
      });
      setDetail(updated);
      setShowAttachModal(false);
      setEvidenceNotes("");
      setActionSuccessMsg("Evidence attached successfully and evaluated by investigation engine.");
    } catch (err: any) {
      setActionError(err.message || "Failed to attach evidence.");
    } finally {
      setAttaching(false);
    }
  };

  const handleProposeAction = async (opt: ResponseOption) => {
    if (!detail) return;
    setProposingOptionId(opt.option_id);
    setActionError(null);
    setActionSuccessMsg(null);
    try {
      await AuraApi.proposeAction({
        incident_id: detail.incident.id,
        instance_id: detail.incident.simulator_instance_id || detail.incident.instance_id || detail.incident.id,
        proposal_id: opt.option_id,
        proposing_agent: "RESPONSE_PLANNER",
        proposed_action: opt.action_type,
        target_resource: detail.incident.affected_account_id || detail.incident.affected_service || "GATEWAY_ALPHA",
        evidence_references: opt.evidence_references || ["BEA_ANALYSIS", "CPA_PROVENANCE", "MRC_SYNTHESIS"],
        risk_level: opt.risk_assessment?.risk_level || "HIGH",
        reversibility: opt.risk_assessment?.reversibility ?? true,
      });
      setActionSuccessMsg(`Action proposal for "${opt.title}" submitted. Policy validated under GovernanceGate.`);
      await fetchDetail();
    } catch (err: any) {
      setActionError(err.message || "Failed to submit proposal to GovernanceGate.");
    } finally {
      setProposingOptionId(null);
    }
  };

  const handleApproveAction = async (executionId: string) => {
    setApprovingExecutionId(executionId);
    setActionError(null);
    setActionSuccessMsg(null);
    try {
      await AuraApi.approveAction({ execution_id: executionId });
      setActionSuccessMsg("Human authorization granted. Single-use execution token unlocked.");
      await fetchDetail();
    } catch (err: any) {
      setActionError(err.message || "Failed to approve action proposal.");
    } finally {
      setApprovingExecutionId(null);
    }
  };

  const handleExecuteAction = async (execution: ActionExecutionSchema) => {
    setExecutingActionId(execution.id);
    setActionError(null);
    setActionSuccessMsg(null);
    try {
      await AuraApi.executeAction({
        execution_id: execution.id,
        single_use_token: execution.single_use_token,
      });
      setActionSuccessMsg(`Action "${execution.action_type}" executed successfully. Single-use token consumed and ledger containment applied.`);
      await fetchDetail();
    } catch (err: any) {
      setActionError(err.message || "Action execution failed.");
    } finally {
      setExecutingActionId(null);
    }
  };

  const handleVerifyRecovery = async () => {
    if (!detail?.incident.id) return;
    setVerifying(true);
    setActionError(null);
    setActionSuccessMsg(null);
    try {
      const executedAction = detail.executions?.find((e) => e.status === "EXECUTED");
      await AuraApi.verifyRecovery({
        instance_id: detail.incident.simulator_instance_id || detail.incident.instance_id || detail.incident.id,
        execution_id: executedAction?.id,
      });
      setActionSuccessMsg("Independent recovery verification evaluated from real-time post-remediation evidence.");
      await fetchDetail();
    } catch (err: any) {
      setActionError(err.message || "Verification probe failed.");
    } finally {
      setVerifying(false);
    }
  };

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[450px] p-12 text-slate-500 space-y-3">
        <RefreshCw className="w-6 h-6 animate-spin text-indigo-600" />
        <span className="text-xs font-semibold">Loading Investigation Workspace...</span>
      </div>
    );
  }

  if (error || !detail) {
    return (
      <div className="p-6 max-w-4xl mx-auto space-y-4">
        <button onClick={onBack} className="text-xs font-bold text-indigo-600 hover:text-indigo-800 flex items-center gap-1 cursor-pointer">
          <ArrowLeft className="w-4 h-4" /> Back to Incidents
        </button>
        <div className="p-6 bg-rose-50 border border-rose-200 rounded-2xl text-rose-700 text-xs font-medium space-y-2">
          <div className="flex items-center gap-2 font-bold text-rose-900">
            <AlertCircle className="w-4 h-4 text-rose-600" /> Investigation Context Error
          </div>
          <p>{error || "Incident details could not be loaded."}</p>
        </div>
      </div>
    );
  }

  const {
    incident,
    agent_statuses,
    evidence_timeline,
    bea_package,
    cpa_package,
    mrc_result,
    planner_result,
    executions,
    verifications,
    sandbox_ledger,
  } = detail;

  const isFinancialScenario =
    Boolean(incident.affected_account_id) ||
    Boolean(incident.scenario_id?.includes("PHISHING")) ||
    Boolean(incident.scenario_id?.includes("OTP")) ||
    Boolean(incident.scenario_id?.includes("TAKEOVER"));

  // 1. Authoritative 7-Stage Lifecycle Determination
  const LIFECYCLE_STAGES = [
    { key: "DETECTED", label: "Detected" },
    { key: "INVESTIGATING", label: "Investigating" },
    { key: "GOVERNED", label: "Governed" },
    { key: "CONTAINED", label: "Contained" },
    { key: "RECOVERING", label: "Recovering" },
    { key: "VERIFIED", label: "Verified" },
    { key: "RESOLVED", label: "Resolved" },
  ];

  const getAuthoritativeStageIndex = (): number => {
    const state = (incident.lifecycle_state || "").toUpperCase();
    const hasRecoveredVerif = verifications.some((v) => v.verification_outcome === "RECOVERED");

    if (state === "RESOLVED" || hasRecoveredVerif) return 6; // RESOLVED
    if (verifications.length > 0) return 5; // VERIFIED
    if (state === "RECOVERING") return 4; // RECOVERING
    if (state === "CONTAINED" || executions.some((e) => e.status === "EXECUTED")) return 3; // CONTAINED
    if (
      executions.some((e) => ["APPROVED", "AWAITING_APPROVAL", "PROPOSED"].includes(e.status)) ||
      state === "PROBED"
    ) {
      return 2; // GOVERNED
    }
    if (state === "INVESTIGATING" || evidence_timeline.length > 1) return 1; // INVESTIGATING
    return 0; // DETECTED
  };

  const authoritativeStageIdx = getAuthoritativeStageIndex();

  const getSeverityBadgeClass = (severity: string) => {
    switch (severity.toUpperCase()) {
      case "CRITICAL":
        return "bg-rose-100 text-rose-800 border-rose-200";
      case "HIGH":
        return "bg-amber-100 text-amber-800 border-amber-200";
      case "MEDIUM":
        return "bg-indigo-100 text-indigo-800 border-indigo-200";
      default:
        return "bg-slate-100 text-slate-700 border-slate-200";
    }
  };

  // 2. Data-Driven Attack Reconstruction Events Builder
  interface ReconstructionEvent {
    index: number;
    title: string;
    badge: string;
    badgeClass: string;
    timestamp?: string;
    details: string;
    metadata?: Record<string, any>;
    statusIcon?: "check" | "alert" | "clock" | "lock";
  }

  const buildReconstructionEvents = (): ReconstructionEvent[] => {
    const events: ReconstructionEvent[] = [];
    let counter = 0;

    // Step 0: Baseline state
    const baseBal =
      sandbox_ledger?.initial_balance !== undefined && sandbox_ledger?.initial_balance !== null
        ? `₹${Number(sandbox_ledger.initial_balance).toLocaleString()}`
        : null;
    const acctId = sandbox_ledger?.account_id || incident.affected_account_id;

    events.push({
      index: counter++,
      title: "Baseline State Verified",
      badge: "BASELINE",
      badgeClass: "bg-slate-100 text-slate-700 border-slate-200",
      timestamp: incident.time_detected,
      details: acctId
        ? `Target account ${acctId} baseline established. Initial ledger balance: ${baseBal || "Data unavailable"}. Telemetry parameters operating within nominal baseline.`
        : `Service ${incident.affected_service || "Data unavailable"} baseline established. Telemetry metrics operating within nominal limits.`,
      metadata: acctId ? { account_id: acctId, baseline_balance: baseBal || "Data unavailable" } : undefined,
    });

    // Evidence timeline events
    evidence_timeline.forEach((ev) => {
      let badgeType = "OBSERVED EVIDENCE";
      let badgeClass = "bg-indigo-50 text-indigo-700 border-indigo-200";
      let icon: "check" | "alert" | "clock" | "lock" = "clock";
      let title = ev.evidence_type.replace(/_/g, " ");

      if (ev.evidence_type.includes("DATASET_ANOMALY") || ev.evidence_type.includes("CANDIDATE")) {
        badgeType = "DATASET LEAD";
        badgeClass = "bg-purple-100 text-purple-800 border-purple-300";
        title = "Analyst-Selected Dataset Lead";
        icon = "alert";
      } else if (ev.evidence_type.includes("CSV_DATASET")) {
        badgeType = "DATASET INTAKE";
        badgeClass = "bg-purple-50 text-purple-700 border-purple-200";
        title = "CSV Dataset Profile Attached";
        icon = "clock";
      } else if (ev.evidence_type.includes("CREDENTIAL") || ev.evidence_type.includes("PHISHING")) {
        badgeType = "CREDENTIAL EXPOSURE";
        badgeClass = "bg-rose-100 text-rose-800 border-rose-300";
        title = "Phishing Credential Exposure";
        icon = "alert";
      } else if (ev.evidence_type.includes("LOGIN") || ev.evidence_type.includes("AUTH") || ev.evidence_type.includes("HIJACK")) {
        badgeType = "AUTH ANOMALY";
        badgeClass = "bg-rose-100 text-rose-800 border-rose-300";
        title = "Rogue Authentication Session";
        icon = "alert";
      } else if (ev.evidence_type.includes("TRANSFER") || ev.evidence_type.includes("TRANSACTION") || ev.evidence_type.includes("DEBIT")) {
        badgeType = "FINANCIAL DEBIT";
        badgeClass = "bg-rose-200 text-rose-900 border-rose-400";
        title = "Unauthorized Transfer Recorded";
        icon = "alert";
      } else if (ev.evidence_type.includes("LEDGER") || ev.evidence_type.includes("IMPACT")) {
        badgeType = "LEDGER MUTATION";
        badgeClass = "bg-purple-100 text-purple-800 border-purple-200";
        title = "Ledger Impact Recorded";
        icon = "lock";
      }

      let detailText = ev.notes || "Observed telemetry and audit trace evidence attached to incident record.";
      if (ev.audit_payload_json) {
        const p = ev.audit_payload_json;
        if (p.amount) {
          detailText += ` Transaction amount: ₹${Number(p.amount).toLocaleString()} from ${p.account_id || acctId || "Data unavailable"} to ${p.beneficiary_id || "Data unavailable"}.`;
        }
      }

      events.push({
        index: counter++,
        title,
        badge: badgeType,
        badgeClass,
        timestamp: ev.created_at,
        details: detailText,
        metadata: ev.metrics_json || ev.audit_payload_json || undefined,
        statusIcon: icon,
      });
    });

    // Executed response actions
    executions
      .filter((ex) => ex.status === "EXECUTED")
      .forEach((ex) => {
        events.push({
          index: counter++,
          title: `Governed Containment: ${ex.action_type.replace(/_/g, " ")}`,
          badge: "ACTION EXECUTED",
          badgeClass: "bg-emerald-100 text-emerald-800 border-emerald-300",
          timestamp: ex.executed_at || ex.updated_at,
          details: `Policy-validated containment executed with single-use token nonce ${ex.single_use_token ? ex.single_use_token.substring(0, 12) + "..." : "Data unavailable"}. Action: ${ex.action_type}.`,
          statusIcon: "check",
        });
      });

    // Prevented loss / blocked retries
    if (incident.prevented_loss && incident.prevented_loss > 0) {
      events.push({
        index: counter++,
        title: "Attacker Retry Blocked by Active Containment",
        badge: "BLOCKED RETRY",
        badgeClass: "bg-emerald-100 text-emerald-800 border-emerald-300",
        details: `Post-containment exfiltration attempt halted and rejected. Prevented loss verified at ₹${incident.prevented_loss.toLocaleString()}.`,
        statusIcon: "check",
      });
    }

    // Recovered amount / ledger reconciliation
    if (incident.recovered_amount && incident.recovered_amount > 0) {
      events.push({
        index: counter++,
        title: "Controlled Ledger Reversal & Restoration",
        badge: "LEDGER RESTORED",
        badgeClass: "bg-emerald-100 text-emerald-800 border-emerald-300",
        details: `Controlled compensation ledger entry executed. Reconciled recovery amount: ₹${incident.recovered_amount.toLocaleString()}. Restored account balance: ${sandbox_ledger?.current_balance !== undefined ? `₹${Number(sandbox_ledger.current_balance).toLocaleString()}` : "Data unavailable"}.`,
        statusIcon: "check",
      });
    }

    // Verifications
    verifications.forEach((v) => {
      events.push({
        index: counter++,
        title: `Independent Recovery Verification (${v.verification_outcome})`,
        badge: v.verification_outcome === "RECOVERED" ? "VERIFIED RECOVERED" : "VERIFICATION EVALUATED",
        badgeClass:
          v.verification_outcome === "RECOVERED"
            ? "bg-emerald-100 text-emerald-800 border-emerald-300"
            : "bg-amber-100 text-amber-800 border-amber-300",
        timestamp: v.verified_at,
        details:
          v.verification_outcome === "RECOVERED"
            ? "Multi-agent independent verification confirmed account restoration and SLA telemetry compliance."
            : "Verification probe recorded outcome: " + v.verification_outcome,
        metadata: v.evaluated_criteria || undefined,
        statusIcon: v.verification_outcome === "RECOVERED" ? "check" : "alert",
      });
    });

    return events;
  };

  const dynamicTimelineEvents = buildReconstructionEvents();

  // 3. Outstanding Loss Calculation
  const outstandingLoss = Math.max(
    0,
    (incident.confirmed_loss || 0) - (incident.recovered_amount || 0)
  );

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6">
      {/* 1. HERO HEADER */}
      <div className="flex flex-col md:flex-row md:items-start justify-between gap-4 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
        <div className="space-y-2">
          <button
            onClick={onBack}
            className="text-xs font-bold text-indigo-600 hover:text-indigo-800 transition flex items-center gap-1.5 cursor-pointer"
          >
            <ArrowLeft className="w-4 h-4" /> Back to Incidents Hub
          </button>
          
          <div className="flex flex-wrap items-center gap-2.5 pt-1">
            <span className="font-mono font-black text-sm text-indigo-700 bg-indigo-50 px-2.5 py-1 rounded-xl border border-indigo-200">
              {incident.incident_number}
            </span>
            <h1 className="text-xl font-black text-slate-900 tracking-tight">{incident.title}</h1>
            <span
              className={`text-[10px] font-extrabold px-2.5 py-0.5 rounded-full border ${getSeverityBadgeClass(
                incident.severity
              )}`}
            >
              {incident.severity}
            </span>
            {incident.is_simulated ? (
              <span className="text-[10px] font-extrabold px-2.5 py-0.5 rounded-full bg-purple-100 text-purple-700 border border-purple-200 flex items-center gap-1">
                <FlaskConical className="w-3 h-3" /> SIMULATED
              </span>
            ) : (
              <span className="text-[10px] font-extrabold px-2.5 py-0.5 rounded-full bg-emerald-100 text-emerald-700 border border-emerald-200">
                OPERATIONAL
              </span>
            )}
            {incident.scenario_id && (
              <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded bg-slate-100 text-slate-600 border border-slate-200">
                {incident.scenario_id}
              </span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500 pt-1">
            <span>
              Target Service:{" "}
              <strong className="text-slate-700 font-mono">
                {incident.affected_service || "Data unavailable"}
              </strong>
            </span>
            {(incident.simulator_instance_id || incident.instance_id) && (
              <span>
                Instance ID:{" "}
                <strong className="text-slate-700 font-mono text-[11px]">
                  {incident.simulator_instance_id || incident.instance_id}
                </strong>
              </span>
            )}
            <span>
              Detected:{" "}
              <strong className="text-slate-700">
                {incident.time_detected ? new Date(incident.time_detected).toLocaleString() : "Data unavailable"}
              </strong>
            </span>
          </div>
        </div>

        {/* Financial Exposure Header Chips & Actions */}
        <div className="flex flex-col sm:flex-row items-end md:items-center gap-3 shrink-0">
          {isFinancialScenario && (
            <div className="flex items-center gap-2 bg-slate-50 border border-slate-200 px-3 py-2 rounded-xl text-xs font-mono">
              <div>
                <span className="text-[10px] text-slate-400 block uppercase">Loss / Restored</span>
                <span className="font-bold text-rose-600">
                  {incident.confirmed_loss !== null && incident.confirmed_loss !== undefined
                    ? `₹${incident.confirmed_loss.toLocaleString()}`
                    : "Data unavailable"}
                </span>
                <span className="text-slate-300 mx-1">/</span>
                <span className="font-bold text-emerald-600">
                  {incident.recovered_amount !== null && incident.recovered_amount !== undefined
                    ? `₹${incident.recovered_amount.toLocaleString()}`
                    : "Data unavailable"}
                </span>
              </div>
            </div>
          )}

          <div className="flex items-center gap-2">
            {onNavigateToReports && (
              <button
                onClick={onNavigateToReports}
                className="px-3.5 py-2 bg-indigo-50 hover:bg-indigo-100 border border-indigo-200 text-indigo-700 font-bold text-xs rounded-xl shadow-sm transition flex items-center gap-1.5 cursor-pointer"
                title="View Comprehensive Incident Outcome Report"
              >
                <FileText className="w-4 h-4 text-indigo-600" />
                <span>View Incident Report</span>
              </button>
            )}
            <button
              onClick={() => setShowAttachModal(true)}
              className="px-3.5 py-2 bg-white border border-slate-200 hover:border-indigo-300 text-slate-700 font-bold text-xs rounded-xl shadow-sm transition flex items-center gap-1.5 cursor-pointer"
            >
              <Plus className="w-4 h-4 text-indigo-600" />
              <span>Attach Evidence</span>
            </button>
            <button
              onClick={fetchDetail}
              className="p-2 bg-white border border-slate-200 hover:bg-slate-50 rounded-xl text-slate-600 hover:text-slate-900 transition cursor-pointer shadow-sm"
              title="Refresh Investigation Context"
            >
              <RefreshCw className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      {/* 2. AUTHORITATIVE 7-STAGE LIFECYCLE PROGRESSION BAR */}
      <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm space-y-3">
        <div className="flex items-center justify-between text-xs pb-2 border-b border-slate-100">
          <span className="text-[10px] font-black uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
            <Activity className="w-3.5 h-3.5 text-indigo-600" />
            Authoritative Lifecycle Progression
          </span>
          <span className="text-xs font-bold font-mono text-indigo-600">
            Current Stage: {LIFECYCLE_STAGES[authoritativeStageIdx]?.label} ({authoritativeStageIdx + 1}/7)
          </span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-7 gap-2 pt-1">
          {LIFECYCLE_STAGES.map((stage, idx) => {
            const isCompleted = idx < authoritativeStageIdx;
            const isCurrent = idx === authoritativeStageIdx;

            return (
              <div
                key={stage.key}
                className={`p-2.5 rounded-xl border flex flex-col justify-between transition ${
                  isCompleted
                    ? "bg-emerald-50/70 border-emerald-200 text-emerald-900"
                    : isCurrent
                    ? "bg-indigo-50 border-indigo-300 text-indigo-900 shadow-sm ring-2 ring-indigo-500/20"
                    : "bg-slate-50/50 border-slate-200 text-slate-400"
                }`}
              >
                <div className="flex items-center justify-between mb-1">
                  <span className="text-[10px] font-mono font-bold">0{idx + 1}</span>
                  {isCompleted ? (
                    <Check className="w-3.5 h-3.5 text-emerald-600 stroke-[3]" />
                  ) : isCurrent ? (
                    <span className="w-2 h-2 rounded-full bg-indigo-600 animate-pulse" />
                  ) : (
                    <span className="w-1.5 h-1.5 rounded-full bg-slate-300" />
                  )}
                </div>
                <span className="text-xs font-black tracking-tight">{stage.label}</span>
              </div>
            );
          })}
        </div>
      </div>

      {/* 3. CONTEXT-AWARE PRIMARY ACTIONS BAR */}
      <div className="bg-gradient-to-r from-slate-900 via-indigo-950 to-slate-900 p-4 rounded-2xl text-white shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-xl bg-indigo-500/20 border border-indigo-400/30 flex items-center justify-center text-indigo-300">
            <Zap className="w-4 h-4" />
          </div>
          <div>
            <span className="text-[10px] font-black uppercase tracking-wider text-indigo-300 block">
              Context-Aware Investigation Directive
            </span>
            <span className="text-xs font-semibold text-slate-200">
              {authoritativeStageIdx >= 5
                ? "Recovery verified. Independent audit trail and evidence package available for compliance verification."
                : authoritativeStageIdx >= 3
                ? "Containment active. Trigger independent verification probe to validate ledger balance & SLA."
                : authoritativeStageIdx >= 2
                ? "Governed response synthesized. Review authorization tokens and grant human approval."
                : "Investigation ongoing. Correlate telemetry, inspect causal provenance, and evaluate response plans."}
            </span>
          </div>
        </div>

        <div className="flex items-center gap-2.5 shrink-0">
          {authoritativeStageIdx >= 5 ? (
            <>
              <button
                onClick={() => setActiveTab("response")}
                className="px-3.5 py-1.5 bg-emerald-600 hover:bg-emerald-500 text-white rounded-xl text-xs font-bold transition flex items-center gap-1.5 cursor-pointer shadow-sm"
              >
                <ShieldCheck className="w-3.5 h-3.5" />
                <span>View Recovery Verification</span>
              </button>
              {onNavigateToReports && (
                <button
                  onClick={onNavigateToReports}
                  className="px-3.5 py-1.5 bg-indigo-500 hover:bg-indigo-400 text-white rounded-xl text-xs font-bold transition flex items-center gap-1.5 cursor-pointer shadow-sm"
                >
                  <FileText className="w-3.5 h-3.5" />
                  <span>View Final Incident Report</span>
                </button>
              )}
              <button
                onClick={() => setActiveTab("timeline")}
                className="px-3.5 py-1.5 bg-white/10 hover:bg-white/20 text-white rounded-xl text-xs font-bold transition flex items-center gap-1.5 cursor-pointer"
              >
                <Clock className="w-3.5 h-3.5" />
                <span>View Audit Trail</span>
              </button>
            </>
          ) : authoritativeStageIdx >= 3 ? (
            <>
              <button
                onClick={handleVerifyRecovery}
                disabled={verifying}
                className="px-3.5 py-1.5 bg-indigo-600 hover:bg-indigo-500 text-white rounded-xl text-xs font-bold transition flex items-center gap-1.5 cursor-pointer shadow-sm disabled:opacity-50"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${verifying ? "animate-spin" : ""}`} />
                <span>{verifying ? "Verifying..." : "Run Independent Verification"}</span>
              </button>
              <button
                onClick={() => setActiveTab("timeline")}
                className="px-3.5 py-1.5 bg-white/10 hover:bg-white/20 text-white rounded-xl text-xs font-bold transition flex items-center gap-1.5 cursor-pointer"
              >
                <ShieldAlert className="w-3.5 h-3.5 text-emerald-400" />
                <span>Inspect Blocked Retry</span>
              </button>
            </>
          ) : authoritativeStageIdx >= 2 ? (
            <>
              <button
                onClick={() => setActiveTab("response")}
                className="px-3.5 py-1.5 bg-amber-500 hover:bg-amber-400 text-slate-950 rounded-xl text-xs font-bold transition flex items-center gap-1.5 cursor-pointer shadow-sm"
              >
                <UserCheck className="w-3.5 h-3.5" />
                <span>Review Governed Actions</span>
              </button>
              <button
                onClick={() => setActiveTab("evidence")}
                className="px-3.5 py-1.5 bg-white/10 hover:bg-white/20 text-white rounded-xl text-xs font-bold transition flex items-center gap-1.5 cursor-pointer"
              >
                <Eye className="w-3.5 h-3.5" />
                <span>Review Supporting Evidence</span>
              </button>
            </>
          ) : (
            <>
              <button
                onClick={() => setActiveTab("evidence")}
                className="px-3.5 py-1.5 bg-indigo-600 hover:bg-indigo-500 text-white rounded-xl text-xs font-bold transition flex items-center gap-1.5 cursor-pointer shadow-sm"
              >
                <Eye className="w-3.5 h-3.5" />
                <span>Inspect Grounded Evidence</span>
              </button>
              <button
                onClick={() => setActiveTab("response")}
                className="px-3.5 py-1.5 bg-white/10 hover:bg-white/20 text-white rounded-xl text-xs font-bold transition flex items-center gap-1.5 cursor-pointer"
              >
                <Zap className="w-3.5 h-3.5" />
                <span>View Governed Response</span>
              </button>
            </>
          )}
        </div>
      </div>

      {/* Action / Error Notices */}
      {actionSuccessMsg && (
        <div className="p-4 bg-emerald-50 border border-emerald-200 text-emerald-900 rounded-2xl text-xs font-semibold flex items-center justify-between">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
            <span>{actionSuccessMsg}</span>
          </div>
          <button onClick={() => setActionSuccessMsg(null)} className="text-emerald-700 font-bold cursor-pointer">
            ✕
          </button>
        </div>
      )}

      {actionError && (
        <div className="p-4 bg-rose-50 border border-rose-200 text-rose-900 rounded-2xl text-xs font-semibold flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
            <span>{actionError}</span>
          </div>
          <button onClick={() => setActionError(null)} className="text-rose-700 font-bold cursor-pointer">
            ✕
          </button>
        </div>
      )}

      {/* 4. MULTI-AGENT REASONING PIPELINE STATUS BAR */}
      <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm">
        <div className="flex items-center justify-between mb-3 pb-2 border-b border-slate-100">
          <span className="text-[10px] font-black uppercase tracking-wider text-slate-400">
            Multi-Agent Investigation Reasoning Pipeline
          </span>
          <span className="text-[11px] font-medium text-slate-500">
            Evidence-grounded causal evaluation chain
          </span>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3 text-xs">
          <div className="p-3 bg-indigo-50/50 rounded-xl border border-indigo-100 space-y-1">
            <div className="flex items-center justify-between">
              <span className="font-bold text-indigo-900 flex items-center gap-1.5">
                <Eye className="w-3.5 h-3.5 text-indigo-600" /> BEA (Behavioral)
              </span>
              <span className="text-[9px] font-extrabold px-1.5 py-0.5 rounded bg-indigo-100 text-indigo-800">
                {agent_statuses.bea_status}
              </span>
            </div>
            <p className="text-[11px] text-slate-600 leading-tight">
              {bea_package
                ? `${bea_package.measured_findings.length} metric anomalies detected`
                : "Waiting for telemetry evidence"}
            </p>
          </div>

          <div className="p-3 bg-purple-50/50 rounded-xl border border-purple-100 space-y-1">
            <div className="flex items-center justify-between">
              <span className="font-bold text-purple-900 flex items-center gap-1.5">
                <GitBranch className="w-3.5 h-3.5 text-purple-600" /> CPA (Provenance)
              </span>
              <span className="text-[9px] font-extrabold px-1.5 py-0.5 rounded bg-purple-100 text-purple-800">
                {agent_statuses.cpa_status}
              </span>
            </div>
            <p className="text-[11px] text-slate-600 leading-tight">
              {cpa_package ? `${cpa_package.status}` : "Waiting for audit traces"}
            </p>
          </div>

          <div className="p-3 bg-emerald-50/50 rounded-xl border border-emerald-100 space-y-1">
            <div className="flex items-center justify-between">
              <span className="font-bold text-emerald-900 flex items-center gap-1.5">
                <Target className="w-3.5 h-3.5 text-emerald-600" /> MRC (Mission)
              </span>
              <span className="text-[9px] font-extrabold px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-800">
                {agent_statuses.mrc_status}
              </span>
            </div>
            <p className="text-[11px] text-slate-600 leading-tight">
              {mrc_result ? `${mrc_result.hypotheses.length} grounded hypotheses` : "Waiting for specialist input"}
            </p>
          </div>

          <div className="p-3 bg-amber-50/50 rounded-xl border border-amber-100 space-y-1">
            <div className="flex items-center justify-between">
              <span className="font-bold text-amber-900 flex items-center gap-1.5">
                <ListChecks className="w-3.5 h-3.5 text-amber-600" /> Response Planner
              </span>
              <span className="text-[9px] font-extrabold px-1.5 py-0.5 rounded bg-amber-100 text-amber-800">
                {agent_statuses.planner_status}
              </span>
            </div>
            <p className="text-[11px] text-slate-600 leading-tight">
              {planner_result
                ? `${planner_result.options.length} governed options ready`
                : "Awaiting mission assessment"}
            </p>
          </div>
        </div>
      </div>

      {/* 5. FINANCIAL IMPACT OVERVIEW BANNER (IF APPLICABLE) */}
      {isFinancialScenario && (
        <div className="bg-gradient-to-r from-purple-900 via-indigo-950 to-slate-900 p-6 rounded-2xl text-white shadow-lg space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-white/10">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-xl bg-purple-500/20 border border-purple-400/30 flex items-center justify-center text-purple-300">
                <DollarSign className="w-4 h-4" />
              </div>
              <div>
                <h3 className="text-sm font-bold text-white tracking-wide">Financial Incident Impact & Ledger Exposure</h3>
                <p className="text-[11px] text-purple-200/70 font-mono">
                  Controlled Target Account: {incident.affected_account_id || sandbox_ledger?.account_id || "Data unavailable"}
                </p>
              </div>
            </div>
            <span className="text-[10px] font-bold px-2.5 py-1 rounded-full bg-white/10 border border-white/20 text-purple-200">
              Controlled Sandbox Ledger
            </span>
          </div>

          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            <div className="p-3.5 bg-white/5 rounded-xl border border-white/10">
              <span className="text-[10px] text-slate-300 font-bold block uppercase tracking-wider">Attempted Exposure</span>
              <span className="text-lg font-black text-white">
                {incident.potential_loss !== null && incident.potential_loss !== undefined
                  ? `₹${incident.potential_loss.toLocaleString()}`
                  : "Data unavailable"}
              </span>
            </div>
            <div className="p-3.5 bg-rose-500/10 rounded-xl border border-rose-500/30">
              <span className="text-[10px] text-rose-300 font-bold block uppercase tracking-wider">Confirmed Loss</span>
              <span className="text-lg font-black text-rose-400">
                {incident.confirmed_loss !== null && incident.confirmed_loss !== undefined
                  ? `₹${incident.confirmed_loss.toLocaleString()}`
                  : "Data unavailable"}
              </span>
            </div>
            <div className="p-3.5 bg-purple-500/10 rounded-xl border border-purple-500/30">
              <span className="text-[10px] text-purple-300 font-bold block uppercase tracking-wider">Prevented Loss</span>
              <span className="text-lg font-black text-purple-300">
                {incident.prevented_loss !== null && incident.prevented_loss !== undefined
                  ? `₹${incident.prevented_loss.toLocaleString()}`
                  : "Data unavailable"}
              </span>
            </div>
            <div className="p-3.5 bg-emerald-500/10 rounded-xl border border-emerald-500/30">
              <span className="text-[10px] text-emerald-300 font-bold block uppercase tracking-wider">Recovered Amount</span>
              <span className="text-lg font-black text-emerald-400">
                {incident.recovered_amount !== null && incident.recovered_amount !== undefined
                  ? `₹${incident.recovered_amount.toLocaleString()}`
                  : "Data unavailable"}
              </span>
            </div>
            <div className="p-3.5 bg-white/5 rounded-xl border border-white/10">
              <span className="text-[10px] text-slate-300 font-bold block uppercase tracking-wider">Outstanding Loss</span>
              <span className="text-lg font-black text-amber-300">
                {incident.confirmed_loss !== null && incident.confirmed_loss !== undefined
                  ? `₹${outstandingLoss.toLocaleString()}`
                  : "Data unavailable"}
              </span>
            </div>
          </div>
        </div>
      )}

      {/* 6. INVESTIGATION WORKSPACE NAVIGATION TABS */}
      <div className="flex items-center gap-2 border-b border-slate-200 pb-2">
        <button
          onClick={() => setActiveTab("timeline")}
          className={`px-4 py-2 rounded-xl text-xs font-bold transition flex items-center gap-2 cursor-pointer ${
            activeTab === "timeline"
              ? "bg-indigo-600 text-white shadow-sm"
              : "text-slate-600 hover:bg-slate-100"
          }`}
        >
          <Activity className="w-3.5 h-3.5" />
          <span>Attack Reconstruction Sequence</span>
        </button>

        <button
          onClick={() => setActiveTab("evidence")}
          className={`px-4 py-2 rounded-xl text-xs font-bold transition flex items-center gap-2 cursor-pointer ${
            activeTab === "evidence"
              ? "bg-indigo-600 text-white shadow-sm"
              : "text-slate-600 hover:bg-slate-100"
          }`}
        >
          <Eye className="w-3.5 h-3.5" />
          <span>Evidence & AI Findings Explorer</span>
        </button>

        {isFinancialScenario && (
          <button
            onClick={() => setActiveTab("financial")}
            className={`px-4 py-2 rounded-xl text-xs font-bold transition flex items-center gap-2 cursor-pointer ${
              activeTab === "financial"
                ? "bg-indigo-600 text-white shadow-sm"
                : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            <DollarSign className="w-3.5 h-3.5" />
            <span>Financial Impact & Ledger</span>
          </button>
        )}

        <button
          onClick={() => setActiveTab("response")}
          className={`px-4 py-2 rounded-xl text-xs font-bold transition flex items-center gap-2 cursor-pointer ${
            activeTab === "response"
              ? "bg-indigo-600 text-white shadow-sm"
              : "text-slate-600 hover:bg-slate-100"
          }`}
        >
          <Zap className="w-3.5 h-3.5" />
          <span>Governed Response & Recovery</span>
        </button>
      </div>

      {/* TAB 1: DATA-DRIVEN ATTACK RECONSTRUCTION TIMELINE */}
      {activeTab === "timeline" && (
        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-6">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100">
            <div>
              <h2 className="text-base font-bold text-slate-900 tracking-tight">Attack Reconstruction Sequence</h2>
              <p className="text-xs text-slate-500">
                Data-driven chronological sequence synthesized exclusively from persisted incident telemetry, audit events, executions, and verifications.
              </p>
            </div>
            <span className="text-xs font-mono font-semibold text-slate-500 bg-slate-50 px-2.5 py-1 rounded-lg border border-slate-200">
              Total Sequence Events: {dynamicTimelineEvents.length}
            </span>
          </div>

          <div className="relative pl-6 space-y-6 before:absolute before:left-3 before:top-2 before:bottom-2 before:w-0.5 before:bg-indigo-100">
            {dynamicTimelineEvents.map((evt) => (
              <div key={evt.index} className="relative flex items-start gap-4">
                <div
                  className={`absolute -left-6 top-1 w-6 h-6 rounded-full border-2 flex items-center justify-center text-[10px] font-black ${
                    evt.statusIcon === "check"
                      ? "bg-emerald-100 border-emerald-500 text-emerald-700"
                      : evt.statusIcon === "alert"
                      ? "bg-rose-100 border-rose-500 text-rose-700"
                      : "bg-slate-100 border-slate-400 text-slate-600"
                  }`}
                >
                  {evt.index}
                </div>
                <div className="flex-1 p-4 bg-slate-50/80 rounded-xl border border-slate-200 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-bold text-xs text-slate-900">{evt.title}</span>
                    <div className="flex items-center gap-2">
                      <span className={`text-[10px] font-extrabold px-2 py-0.5 rounded border ${evt.badgeClass}`}>
                        {evt.badge}
                      </span>
                      {evt.timestamp && (
                        <span className="text-[10px] font-mono text-slate-400">
                          {new Date(evt.timestamp).toLocaleTimeString()}
                        </span>
                      )}
                    </div>
                  </div>
                  <p className="text-xs text-slate-700 leading-relaxed">{evt.details}</p>

                  {/* Metadata preview if available */}
                  {evt.metadata && (
                    <div className="p-2 bg-white rounded-lg border border-slate-200 font-mono text-[10px] text-slate-600 flex flex-wrap gap-x-4 gap-y-1">
                      {Object.entries(evt.metadata).map(([k, v]) => (
                        <div key={k}>
                          <span className="text-slate-400">{k}:</span>{" "}
                          <span className="font-bold text-slate-800">
                            {typeof v === "object" ? JSON.stringify(v) : String(v)}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 2: STRICT SEPARATION: GROUND TRUTH EVIDENCE VS AI REASONING */}
      {activeTab === "evidence" && (
        <div className="space-y-4">
          {/* Architectural principle banner */}
          <div className="p-3.5 bg-indigo-50/60 border border-indigo-200 rounded-xl flex items-center justify-between text-xs text-indigo-900">
            <div className="flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-indigo-600 shrink-0" />
              <span>
                <strong>Architectural Boundary:</strong> Left column displays ground-truth persisted facts (telemetry observations, audit logs, raw numbers). Right column displays AI agent inferences (BEA anomaly tags, CPA causal provenance, MRC hypotheses, Planner options).
              </span>
            </div>
            <span className="text-[10px] font-bold px-2 py-0.5 bg-white text-indigo-700 rounded border border-indigo-200 shrink-0">
              AUDIT RECORDED
            </span>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* COLUMN 1: OBSERVED EVIDENCE (GROUND TRUTH FACTS) */}
            <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
              <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                <div className="flex items-center gap-2">
                  <Database className="w-4 h-4 text-indigo-600" />
                  <h3 className="text-sm font-black text-slate-900 uppercase tracking-wider">
                    Observed Evidence (Ground Truth Facts)
                  </h3>
                </div>
                <span className="text-[10px] font-extrabold px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 border border-indigo-200">
                  OBSERVED FACT
                </span>
              </div>

              {evidence_timeline.length === 0 ? (
                <div className="p-6 text-center text-slate-400 text-xs bg-slate-50 rounded-xl border border-slate-200">
                  No persisted evidence records attached to this incident.
                </div>
              ) : (
                <div className="space-y-3">
                  {evidence_timeline.map((item, idx) => {
                    if (item.evidence_type === "DATASET_ANOMALY_CANDIDATE") {
                      const p = item.audit_payload_json || {};
                      return (
                        <div
                          key={item.id || idx}
                          className="p-4 bg-purple-50/50 rounded-xl border border-purple-200 space-y-3 text-xs shadow-xs"
                        >
                          <div className="flex items-center justify-between">
                            <div className="flex items-center gap-2">
                              <span className="px-2 py-0.5 rounded text-[10px] font-black tracking-wide bg-purple-600 text-white uppercase">
                                DATASET LEAD
                              </span>
                              <span className="font-bold text-slate-800 font-mono">
                                {p.candidate_id || item.notes || "Anomaly Candidate"}
                              </span>
                            </div>
                            <span className="text-[10px] text-slate-400 font-mono">
                              {new Date(item.created_at).toLocaleTimeString()}
                            </span>
                          </div>

                          {item.notes && <p className="text-slate-700 font-medium">{item.notes}</p>}

                          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[11px]">
                            <div className="p-2 bg-white rounded-lg border border-purple-100">
                              <span className="text-slate-400 block text-[9px] uppercase font-bold">Dataset</span>
                              <span className="font-semibold text-slate-800 truncate block">{p.dataset_filename || "N/A"}</span>
                            </div>
                            <div className="p-2 bg-white rounded-lg border border-purple-100">
                              <span className="text-slate-400 block text-[9px] uppercase font-bold">CSV Row</span>
                              <span className="font-semibold text-slate-800">Row #{p.row_index ?? "N/A"}</span>
                            </div>
                            <div className="p-2 bg-white rounded-lg border border-purple-100">
                              <span className="text-slate-400 block text-[9px] uppercase font-bold">Anomaly Score</span>
                              <span className="font-bold text-purple-700">{Math.round((p.anomaly_score || 0) * 100)}%</span>
                            </div>
                            <div className="p-2 bg-white rounded-lg border border-purple-100">
                              <span className="text-slate-400 block text-[9px] uppercase font-bold">Correlated Entity</span>
                              <span className="font-semibold text-slate-800 truncate block">{p.affected_entity || p.primary_identifier || "N/A"}</span>
                            </div>
                          </div>

                          {p.detection_reasons && p.detection_reasons.length > 0 && (
                            <div className="p-2.5 bg-white rounded-lg border border-purple-100 space-y-1">
                              <span className="text-[10px] font-bold text-purple-900 block">Detection Reasons:</span>
                              <ul className="space-y-1">
                                {p.detection_reasons.map((r: string, rIdx: number) => (
                                  <li key={rIdx} className="text-[11px] text-slate-700 flex items-start gap-1.5">
                                    <span className="text-purple-500 font-bold">•</span>
                                    <span>{r}</span>
                                  </li>
                                ))}
                              </ul>
                            </div>
                          )}

                          {p.supporting_records && Object.keys(p.supporting_records).length > 0 && (
                            <div className="p-2.5 bg-white rounded-lg border border-purple-100 space-y-1 font-mono text-[10px]">
                              <span className="text-slate-500 font-sans font-bold block text-[10px]">Supporting Raw Row Record:</span>
                              <div className="grid grid-cols-2 gap-x-4 gap-y-1 max-h-32 overflow-y-auto p-1.5 bg-slate-50 rounded">
                                {Object.entries(p.supporting_records).map(([k, v]) => (
                                  <div key={k} className="truncate">
                                    <span className="text-slate-400">{k}:</span> <span className="text-slate-800 font-semibold">{String(v)}</span>
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}

                          <div className="flex items-center justify-between text-[10px] text-slate-400 pt-1 border-t border-purple-100/60">
                            <span>Analyst: <span className="font-semibold text-slate-600">{p.analyst_username || "Verified Analyst"}</span></span>
                            <span>Method: <span className="font-semibold text-slate-600">{p.analysis_method || "STATISTICAL_ZSCORE_AND_HEURISTIC_CORRELATION"}</span></span>
                          </div>
                        </div>
                      );
                    }

                    if (item.evidence_type === "CSV_DATASET_ANALYSIS") {
                      return (
                        <div
                          key={item.id || idx}
                          className="p-4 bg-indigo-50/40 rounded-xl border border-indigo-100 space-y-2 text-xs"
                        >
                          <div className="flex items-center justify-between">
                            <div className="flex items-center gap-2">
                              <span className="px-2 py-0.5 rounded text-[10px] font-black bg-indigo-600 text-white uppercase">
                                DATASET PROFILE
                              </span>
                              <span className="font-bold text-slate-800 font-mono">
                                {item.metrics_json?.filename || "CSV Dataset Analysis"}
                              </span>
                            </div>
                            <span className="text-[10px] text-slate-400 font-mono">
                              {new Date(item.created_at).toLocaleTimeString()}
                            </span>
                          </div>
                          {item.notes && <p className="text-slate-600">{item.notes}</p>}
                          {item.metrics_json && (
                            <div className="p-2 bg-white rounded-lg border border-indigo-100 font-mono text-[10px] text-slate-700">
                              <pre className="overflow-x-auto text-[10px] text-slate-800">
                                {JSON.stringify(item.metrics_json, null, 2)}
                              </pre>
                            </div>
                          )}
                        </div>
                      );
                    }

                    return (
                      <div
                        key={item.id || idx}
                        className="p-3.5 bg-slate-50/80 rounded-xl border border-slate-200 space-y-2 text-xs"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-slate-800 font-mono">
                            {item.evidence_type} {item.step !== null && `(Step ${item.step})`}
                          </span>
                          <span className="text-[10px] text-slate-400">
                            {new Date(item.created_at).toLocaleTimeString()}
                          </span>
                        </div>
                        {item.notes && <p className="text-slate-600">{item.notes}</p>}
                        {item.metrics_json && (
                          <div className="p-2.5 bg-white rounded-lg border border-slate-200 font-mono text-[10px] text-slate-700 grid grid-cols-2 gap-1.5">
                            <div>
                              <span className="text-slate-400">Latency:</span>{" "}
                              {item.metrics_json.latency_ms !== undefined
                                ? `${item.metrics_json.latency_ms}ms`
                                : "Data unavailable"}
                            </div>
                            <div>
                              <span className="text-slate-400">Success Rate:</span>{" "}
                              {item.metrics_json.success_rate !== undefined
                                ? `${(item.metrics_json.success_rate * 100).toFixed(0)}%`
                                : "Data unavailable"}
                            </div>
                            <div>
                              <span className="text-slate-400">Stale Frac:</span>{" "}
                              {item.metrics_json.stale_fraction ?? "Data unavailable"}
                            </div>
                            <div>
                              <span className="text-slate-400">Healthy Frac:</span>{" "}
                              {item.metrics_json.healthy_fraction !== undefined
                                ? `${(item.metrics_json.healthy_fraction * 100).toFixed(0)}%`
                                : "Data unavailable"}
                            </div>
                          </div>
                        )}
                        {item.audit_payload_json && (
                          <div className="p-2 bg-white rounded-lg border border-slate-200 font-mono text-[10px] text-slate-700">
                            <span className="text-slate-400 block mb-1">Audit Log Payload:</span>
                            <pre className="overflow-x-auto text-[10px] text-slate-800">
                              {JSON.stringify(item.audit_payload_json, null, 2)}
                            </pre>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {/* COLUMN 2: AURA INTERPRETATION & REASONING (AI INFERENCES) */}
            <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
              <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                <div className="flex items-center gap-2">
                  <Zap className="w-4 h-4 text-purple-600" />
                  <h3 className="text-sm font-black text-slate-900 uppercase tracking-wider">
                    AURA Interpretation & Reasoning (AI Inferences)
                  </h3>
                </div>
                <span className="text-[10px] font-extrabold px-2 py-0.5 rounded bg-purple-50 text-purple-700 border border-purple-200">
                  AI REASONING
                </span>
              </div>

              <div className="space-y-4 text-xs">
                {/* BEA Behavioral Findings */}
                {bea_package ? (
                  <div className="p-4 bg-indigo-50/40 rounded-xl border border-indigo-100 space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-indigo-900 flex items-center gap-1.5">
                        <Eye className="w-3.5 h-3.5 text-indigo-600" /> Behavioral Anomaly Inferences
                      </span>
                      <span className="text-[10px] font-bold text-indigo-700">{bea_package.status}</span>
                    </div>
                    <div className="space-y-1.5">
                      {bea_package.measured_findings.map((f: MetricFinding, idx: number) => (
                        <div
                          key={idx}
                          className="p-2 bg-white rounded-lg border border-indigo-100 flex items-center justify-between"
                        >
                          <div>
                            <span className="font-bold font-mono text-slate-800">{f.anomaly_type}</span>
                            <span className="text-[10px] text-slate-500 block">Metric: {f.metric_name}</span>
                          </div>
                          <div className="text-right font-mono text-[11px]">
                            <span className="text-rose-600 font-bold block">{f.observed_value}</span>
                            <span className="text-[10px] text-slate-400">Baseline: {f.baseline_value}</span>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                ) : (
                  <div className="p-3 bg-slate-50 rounded-xl border border-slate-200 text-slate-400">
                    BEA interpretation awaiting evidence.
                  </div>
                )}

                {/* CPA Provenance Correlations */}
                {cpa_package ? (
                  <div className="p-4 bg-purple-50/40 rounded-xl border border-purple-100 space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-purple-900 flex items-center gap-1.5">
                        <GitBranch className="w-3.5 h-3.5 text-purple-600" /> Causal Provenance Analysis
                      </span>
                      <span className="text-[10px] font-bold text-purple-700">{cpa_package.status}</span>
                    </div>
                    <div className="space-y-1.5">
                      {cpa_package.findings.map((f: ProvenanceFinding, idx: number) => (
                        <div key={idx} className="p-2 bg-white rounded-lg border border-purple-100 space-y-1">
                          <div className="flex items-center justify-between">
                            <span className="font-mono font-bold text-slate-800">{f.change.metric_name}</span>
                            <span className="text-[9px] font-extrabold px-1.5 py-0.5 rounded bg-rose-100 text-rose-800">
                              {f.provenance.classification}
                            </span>
                          </div>
                          <p className="text-[11px] text-slate-600">{f.provenance.explanation}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                ) : (
                  <div className="p-3 bg-slate-50 rounded-xl border border-slate-200 text-slate-400">
                    CPA interpretation awaiting telemetry traces.
                  </div>
                )}

                {/* MRC Mission Hypotheses */}
                {mrc_result ? (
                  <div className="p-4 bg-emerald-50/40 rounded-xl border border-emerald-100 space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-emerald-900 flex items-center gap-1.5">
                        <Target className="w-3.5 h-3.5 text-emerald-600" /> Grounded Incident Hypotheses
                      </span>
                      <span className="text-[10px] font-bold text-emerald-700">{mrc_result.status}</span>
                    </div>
                    <div className="space-y-2">
                      {mrc_result.hypotheses.map((h: Hypothesis, idx: number) => (
                        <div key={idx} className="p-2.5 bg-white rounded-lg border border-emerald-100 space-y-1">
                          <span className="font-bold text-slate-900 block">{h.statement}</span>
                          <p className="text-[11px] text-slate-600">{h.interpretation}</p>
                          {h.limitations_and_uncertainties && (
                            <p className="text-[10px] text-amber-700 italic">
                              Uncertainty: {h.limitations_and_uncertainties}
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                ) : (
                  <div className="p-3 bg-slate-50 rounded-xl border border-slate-200 text-slate-400">
                    MRC hypothesis synthesis awaiting upstream packages.
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: PROMINENT FINANCIAL IMPACT & CONTROLLED LEDGER */}
      {activeTab === "financial" && (
        <div className="space-y-6">
          <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <div className="flex items-center gap-2">
                <Database className="w-4 h-4 text-purple-600" />
                <h3 className="text-sm font-bold text-slate-900">Incident-Scoped Controlled Banking Ledger</h3>
              </div>
              <span className="text-xs font-mono font-bold px-2.5 py-0.5 rounded bg-purple-50 text-purple-800 border border-purple-200">
                Account ID: {sandbox_ledger?.account_id || incident.affected_account_id || "Data unavailable"}
              </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
              <div className="p-4 bg-slate-50 rounded-xl border border-slate-200 space-y-1">
                <span className="text-[10px] text-slate-400 font-bold uppercase">Initial Account Balance</span>
                <span className="text-xl font-black text-slate-900">
                  {sandbox_ledger?.initial_balance !== undefined && sandbox_ledger?.initial_balance !== null
                    ? `₹${Number(sandbox_ledger.initial_balance).toLocaleString()}`
                    : "Data unavailable"}
                </span>
              </div>
              <div className="p-4 bg-slate-50 rounded-xl border border-slate-200 space-y-1">
                <span className="text-[10px] text-slate-400 font-bold uppercase">Current Ledger Balance</span>
                <span className="text-xl font-black text-indigo-700">
                  {sandbox_ledger?.current_balance !== undefined && sandbox_ledger?.current_balance !== null
                    ? `₹${Number(sandbox_ledger.current_balance).toLocaleString()}`
                    : "Data unavailable"}
                </span>
              </div>
              <div className="p-4 bg-slate-50 rounded-xl border border-slate-200 space-y-1">
                <span className="text-[10px] text-slate-400 font-bold uppercase">Ledger Integrity State</span>
                <span
                  className={`text-xl font-black ${
                    sandbox_ledger?.status === "RECONCILED"
                      ? "text-emerald-600"
                      : sandbox_ledger?.status
                      ? "text-rose-600"
                      : "text-slate-500"
                  }`}
                >
                  {sandbox_ledger?.status || "Data unavailable"}
                </span>
              </div>
            </div>

            {/* Transactions Table */}
            <div className="space-y-2 pt-2">
              <h4 className="text-xs font-bold text-slate-900">Persisted Account Transactions</h4>
              {sandbox_ledger?.recent_transactions && sandbox_ledger.recent_transactions.length > 0 ? (
                <div className="overflow-x-auto border border-slate-200 rounded-xl">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 font-bold">
                      <tr>
                        <th className="p-3">TXN ID</th>
                        <th className="p-3">Type</th>
                        <th className="p-3">Amount</th>
                        <th className="p-3">Beneficiary</th>
                        <th className="p-3">Status</th>
                        <th className="p-3">Timestamp</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {sandbox_ledger.recent_transactions.map((tx: any, idx: number) => (
                        <tr key={tx.id || idx} className="hover:bg-slate-50/50">
                          <td className="p-3 font-mono font-bold text-slate-900">{tx.id}</td>
                          <td className="p-3 font-semibold text-slate-700">{tx.type}</td>
                          <td className="p-3 font-mono font-bold text-slate-900">₹{tx.amount.toLocaleString()}</td>
                          <td className="p-3 text-slate-600">
                            {tx.beneficiary_name} ({tx.beneficiary_id})
                          </td>
                          <td className="p-3">
                            <span
                              className={`text-[10px] font-extrabold px-2 py-0.5 rounded ${
                                tx.status === "BLOCKED"
                                  ? "bg-emerald-100 text-emerald-800"
                                  : tx.status === "SUSPICIOUS"
                                  ? "bg-rose-100 text-rose-800"
                                  : "bg-slate-100 text-slate-700"
                              }`}
                            >
                              {tx.status}
                            </span>
                          </td>
                          <td className="p-3 text-slate-400 text-[11px] font-mono">
                            {tx.timestamp ? new Date(tx.timestamp).toLocaleString() : "Recent"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="p-6 text-center text-slate-400 text-xs bg-slate-50 rounded-xl border border-slate-200">
                  No persisted transactions recorded yet for this incident.
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB 4: GOVERNED RESPONSE & RECOVERY ASSURANCE */}
      {activeTab === "response" && (
        <div className="space-y-6">
          {/* Governed Response Options */}
          <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <div>
                <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <Zap className="w-4 h-4 text-amber-500" /> Governed Response Options
                </h3>
                <p className="text-xs text-slate-500">
                  Synthesized response plans validated against GovernanceGate policy matrix with cryptographic single-use execution tokens.
                </p>
              </div>
            </div>

            {planner_result && planner_result.options.length > 0 ? (
              <div className="space-y-4">
                {planner_result.options.map((opt: ResponseOption) => {
                  const matchingExec = executions.find(
                    (e) => e.proposal_id === opt.option_id || e.action_type === opt.action_type
                  );

                  return (
                    <div
                      key={opt.option_id}
                      className="p-5 rounded-2xl border border-slate-200 bg-slate-50/60 space-y-4 text-xs"
                    >
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2.5">
                          <span className="font-black text-sm text-slate-900">{opt.title}</span>
                          <span className="text-[10px] font-extrabold px-2 py-0.5 rounded bg-indigo-100 text-indigo-800">
                            {opt.action_type}
                          </span>
                        </div>
                        <span
                          className={`text-[10px] font-extrabold px-2.5 py-0.5 rounded-full ${
                            opt.risk_assessment?.risk_level === "HIGH" ||
                            opt.risk_assessment?.risk_level === "CRITICAL"
                              ? "bg-rose-100 text-rose-800 border border-rose-300"
                              : "bg-emerald-100 text-emerald-800 border border-emerald-300"
                          }`}
                        >
                          Risk: {opt.risk_assessment?.risk_level || "HIGH"}
                        </span>
                      </div>

                      <p className="text-slate-700 leading-relaxed font-medium">{opt.rationale}</p>

                      {/* State Tracker & Buttons */}
                      <div className="pt-3 border-t border-slate-200 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-bold text-slate-600">Governance State:</span>
                          {!matchingExec ? (
                            <span className="text-slate-400 italic">Not submitted for governance authorization</span>
                          ) : (
                            <span
                              className={`font-mono font-bold px-2 py-0.5 rounded text-[11px] ${
                                matchingExec.status === "EXECUTED"
                                  ? "bg-emerald-100 text-emerald-800"
                                  : matchingExec.status === "APPROVED"
                                  ? "bg-indigo-100 text-indigo-800"
                                  : matchingExec.status === "AWAITING_APPROVAL"
                                  ? "bg-amber-100 text-amber-800"
                                  : "bg-slate-100 text-slate-700"
                              }`}
                            >
                              {matchingExec.status}
                            </span>
                          )}

                          {matchingExec?.single_use_token && (
                            <span className="text-[10px] font-mono bg-white px-2 py-0.5 rounded border border-slate-200 text-slate-600">
                              Nonce: {matchingExec.single_use_token.substring(0, 12)}...
                            </span>
                          )}
                        </div>

                        <div className="flex items-center gap-2 shrink-0">
                          {/* Case 1: Not proposed yet */}
                          {!matchingExec && (
                            <button
                              onClick={() => handleProposeAction(opt)}
                              disabled={proposingOptionId === opt.option_id}
                              className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-bold shadow-sm transition flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                            >
                              <Zap className="w-3.5 h-3.5" />
                              <span>
                                {proposingOptionId === opt.option_id
                                  ? "Validating Policy..."
                                  : "Propose Governed Response"}
                              </span>
                            </button>
                          )}

                          {/* Case 2: Awaiting Approval (High Risk) */}
                          {matchingExec && matchingExec.status === "AWAITING_APPROVAL" && (
                            <button
                              onClick={() => handleApproveAction(matchingExec.id)}
                              disabled={approvingExecutionId === matchingExec.id}
                              className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl text-xs font-bold shadow-md transition flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                            >
                              <UserCheck className="w-3.5 h-3.5" />
                              <span>
                                {approvingExecutionId === matchingExec.id
                                  ? "Authorizing..."
                                  : "Authorize / Human Approve"}
                              </span>
                            </button>
                          )}

                          {/* Case 3: Approved -> Ready to Execute */}
                          {matchingExec && matchingExec.status === "APPROVED" && (
                            <button
                              onClick={() => handleExecuteAction(matchingExec)}
                              disabled={executingActionId === matchingExec.id}
                              className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-bold shadow-md transition flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                            >
                              <Key className="w-3.5 h-3.5" />
                              <span>
                                {executingActionId === matchingExec.id
                                  ? "Executing..."
                                  : "Consume Token & Execute Action"}
                              </span>
                            </button>
                          )}

                          {/* Case 4: Executed */}
                          {matchingExec && matchingExec.status === "EXECUTED" && (
                            <span className="text-xs font-bold text-emerald-600 flex items-center gap-1">
                              <CheckCircle2 className="w-4 h-4" /> Executed & Token Consumed
                            </span>
                          )}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            ) : (
              <p className="text-xs text-slate-500 italic p-6 text-center bg-slate-50 rounded-xl border border-slate-200">
                No governed response options synthesized yet. Attach evidence or run multi-agent evaluation.
              </p>
            )}
          </div>

          {/* Independent Recovery Verification & 4-Point Scorecard */}
          <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <div>
                <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <ShieldCheck className="w-4 h-4 text-emerald-600" /> Independent Recovery Verification
                </h3>
                <p className="text-xs text-slate-500">
                  Evaluates post-remediation evidence against baseline criteria (balance restored & SLA met).
                </p>
              </div>

              <button
                onClick={handleVerifyRecovery}
                disabled={verifying}
                className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-bold rounded-xl shadow-sm transition flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${verifying ? "animate-spin" : ""}`} />
                <span>{verifying ? "Verifying Evidence..." : "Run Independent Verification"}</span>
              </button>
            </div>

            {verifications.length === 0 ? (
              <div className="p-8 text-center bg-slate-50 rounded-xl border border-slate-200 text-xs text-slate-500 space-y-1">
                <ShieldCheck className="w-6 h-6 text-slate-400 mx-auto mb-1" />
                <p className="font-semibold text-slate-700">No verification probes executed yet.</p>
                <p>Execute remediation and trigger verification to inspect recovery validation.</p>
              </div>
            ) : (
              <div className="space-y-4">
                {verifications.map((v) => (
                  <div key={v.id} className="p-5 rounded-2xl border border-slate-200 bg-slate-50/70 space-y-4 text-xs">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <CheckCircle2
                          className={`w-5 h-5 ${
                            v.verification_outcome === "RECOVERED" ? "text-emerald-600" : "text-rose-600"
                          }`}
                        />
                        <span className="font-black text-sm text-slate-900">
                          Verification Outcome: {v.verification_outcome}
                        </span>
                      </div>
                      <span className="text-[11px] font-mono text-slate-400">
                        {new Date(v.verified_at).toLocaleString()}
                      </span>
                    </div>

                    {/* 4-Point Verification Scorecard */}
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                      {/* Metric 1: Success Rate */}
                      <div className="p-3 bg-white rounded-xl border border-slate-200 space-y-1">
                        <span className="text-[10px] text-slate-400 block font-bold uppercase">Success Rate SLA</span>
                        <span className="font-bold text-slate-900 text-sm block">
                          {v.evaluated_criteria?.measured_success_rate !== undefined
                            ? `${(v.evaluated_criteria.measured_success_rate * 100).toFixed(1)}%`
                            : "Data unavailable"}
                        </span>
                        <span className="text-[10px] text-emerald-600 font-bold block">
                          {v.evaluated_criteria?.measured_success_rate !== undefined &&
                          v.evaluated_criteria.measured_success_rate >= 0.95
                            ? "PASSED (≥95%)"
                            : "EVALUATED"}
                        </span>
                      </div>

                      {/* Metric 2: Latency */}
                      <div className="p-3 bg-white rounded-xl border border-slate-200 space-y-1">
                        <span className="text-[10px] text-slate-400 block font-bold uppercase">Latency SLA</span>
                        <span className="font-bold text-slate-900 text-sm block">
                          {v.evaluated_criteria?.measured_latency_ms !== undefined
                            ? `${v.evaluated_criteria.measured_latency_ms}ms`
                            : "Data unavailable"}
                        </span>
                        <span className="text-[10px] text-emerald-600 font-bold block">
                          {v.evaluated_criteria?.measured_latency_ms !== undefined &&
                          v.evaluated_criteria.measured_latency_ms <= 100
                            ? "PASSED (≤100ms)"
                            : "EVALUATED"}
                        </span>
                      </div>

                      {/* Metric 3: Ledger Restoration */}
                      <div className="p-3 bg-white rounded-xl border border-slate-200 space-y-1">
                        <span className="text-[10px] text-slate-400 block font-bold uppercase">Ledger Restoration</span>
                        <span className="font-bold text-slate-900 text-sm block">
                          {sandbox_ledger?.current_balance !== undefined
                            ? `₹${Number(sandbox_ledger.current_balance).toLocaleString()}`
                            : "Data unavailable"}
                        </span>
                        <span
                          className={`text-[10px] font-bold block ${
                            v.evaluated_criteria?.balance_restored_pass ? "text-emerald-600" : "text-slate-500"
                          }`}
                        >
                          {v.evaluated_criteria?.balance_restored_pass ? "RESTORED (PASSED)" : "N/A"}
                        </span>
                      </div>

                      {/* Metric 4: Attacker Containment */}
                      <div className="p-3 bg-white rounded-xl border border-slate-200 space-y-1">
                        <span className="text-[10px] text-slate-400 block font-bold uppercase">Containment Status</span>
                        <span className="font-bold text-slate-900 text-sm block">
                          {incident.prevented_loss && incident.prevented_loss > 0
                            ? `₹${incident.prevented_loss.toLocaleString()} Blocked`
                            : executions.some((e) => e.status === "EXECUTED")
                            ? "Contained"
                            : "Data unavailable"}
                        </span>
                        <span className="text-[10px] text-emerald-600 font-bold block">
                          {executions.some((e) => e.status === "EXECUTED") ? "CONFIRMED BLOCKED" : "EVALUATED"}
                        </span>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Attach Evidence Modal */}
      {showAttachModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 space-y-4 shadow-2xl border border-slate-200">
            <h3 className="text-base font-bold text-slate-900">Attach Telemetry or Audit Log Evidence</h3>
            <form onSubmit={handleAttachEvidence} className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">Evidence Type</label>
                <select
                  value={evidenceType}
                  onChange={(e) => setEvidenceType(e.target.value)}
                  className="w-full p-2.5 bg-slate-50 border border-slate-200 rounded-xl text-xs font-medium"
                >
                  <option value="TELEMETRY_OBSERVATION">TELEMETRY_OBSERVATION</option>
                  <option value="AUDIT_LOG_TRACE">AUDIT_LOG_TRACE</option>
                  <option value="OPERATOR_NOTE">OPERATOR_NOTE</option>
                </select>
              </div>

              {evidenceType === "TELEMETRY_OBSERVATION" && (
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1">Measured Latency (ms)</label>
                    <input
                      type="number"
                      step="10"
                      value={latencyMs}
                      onChange={(e) => setLatencyMs(Number(e.target.value))}
                      className="w-full p-2 bg-slate-50 border border-slate-200 rounded-xl text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1">Success Rate (0-1.0)</label>
                    <input
                      type="number"
                      step="0.05"
                      min="0"
                      max="1.0"
                      value={successRate}
                      onChange={(e) => setSuccessRate(Number(e.target.value))}
                      className="w-full p-2 bg-slate-50 border border-slate-200 rounded-xl text-xs"
                    />
                  </div>
                </div>
              )}

              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">Evidence Description & Notes</label>
                <input
                  type="text"
                  value={evidenceNotes}
                  onChange={(e) => setEvidenceNotes(e.target.value)}
                  placeholder="e.g. Rogue session detected from unknown ASN"
                  className="w-full p-2 bg-slate-50 border border-slate-200 rounded-xl text-xs"
                />
              </div>

              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setShowAttachModal(false)}
                  className="px-4 py-2 border border-slate-200 rounded-xl text-xs font-semibold text-slate-600 cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={attaching}
                  className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-bold shadow-md cursor-pointer disabled:opacity-50"
                >
                  {attaching ? "Attaching..." : "Attach & Analyze"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
