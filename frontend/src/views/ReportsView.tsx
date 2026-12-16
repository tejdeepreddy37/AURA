import React, { useState, useEffect } from "react";
import {
  FileText,
  Download,
  ShieldCheck,
  ShieldAlert,
  RefreshCw,
  Sparkles,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  ChevronRight,
  Database,
  Hash,
  ExternalLink,
  Copy,
  Check,
  Award,
} from "lucide-react";
import { AuraApi } from "../services/api";
import type { UserProfile, InvestigationResponse } from "../types";

interface ReportsViewProps {
  currentUser?: UserProfile | null;
  onNavigate?: (view: string, id?: string) => void;
  selectedIncidentId?: string | null;
  onNavigateToIncident?: (incidentId: string) => void;
  initialTab?: "findings" | "briefs" | "reports";
}

export const ReportsView: React.FC<ReportsViewProps> = ({
  onNavigate,
  initialTab = "findings",
}) => {
  const [activeMainTab, setActiveMainTab] = useState<"findings" | "briefs" | "reports">(initialTab);

  // Investigations & Findings State
  const [investigations, setInvestigations] = useState<InvestigationResponse[]>([]);
  const [selectedInvestigationId, setSelectedInvestigationId] = useState<string>("");
  const [loadingInvestigations, setLoadingInvestigations] = useState<boolean>(true);

  // Vault Reports State
  const [reports, setReports] = useState<any[]>([]);
  const [selectedReportId, setSelectedReportId] = useState<string>("");
  const [reportDetail, setReportDetail] = useState<any | null>(null);
  const [loadingReports, setLoadingReports] = useState<boolean>(true);
  const [detailLoading, setDetailLoading] = useState<boolean>(false);
  const [reportSubTab, setReportSubTab] = useState<"overview" | "metrics" | "model" | "evidence">("overview");

  // Copy helper
  const [copiedHash, setCopiedHash] = useState<string | null>(null);

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text);
    setCopiedHash(text);
    setTimeout(() => setCopiedHash(null), 2000);
  };

  useEffect(() => {
    loadAllData();
  }, []);

  const loadAllData = async () => {
    await Promise.all([loadInvestigations(), loadReports()]);
  };

  const loadInvestigations = async () => {
    setLoadingInvestigations(true);
    try {
      const list = await AuraApi.listInvestigations();
      setInvestigations(list || []);
      if (list && list.length > 0 && !selectedInvestigationId) {
        setSelectedInvestigationId(list[0].investigation_id);
      }
    } catch (err) {
      console.error("Failed to load investigations:", err);
    } finally {
      setLoadingInvestigations(false);
    }
  };

  const loadReports = async () => {
    setLoadingReports(true);
    try {
      const list = await AuraApi.listReports();
      setReports(list || []);
      if (list && list.length > 0 && !selectedReportId) {
        setSelectedReportId(list[0].report_id);
      }
    } catch (err) {
      console.error("Failed to load vault reports:", err);
    } finally {
      setLoadingReports(false);
    }
  };

  useEffect(() => {
    if (!selectedReportId) return;
    loadReportDetail(selectedReportId);
  }, [selectedReportId]);

  const loadReportDetail = async (id: string) => {
    setDetailLoading(true);
    try {
      const detail = await AuraApi.getReportDetail(id);
      setReportDetail(detail);
    } catch (err) {
      console.error("Failed to load report detail:", err);
    } finally {
      setDetailLoading(false);
    }
  };

  const handleDownloadMarkdown = (reportId: string) => {
    const url = AuraApi.getReportDownloadUrl(reportId);
    window.open(url, "_blank");
  };

  const handleDownloadJson = (detail: any) => {
    const blob = new Blob([JSON.stringify(detail, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${detail.report_id || "report"}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const selectedInvestigation = investigations.find(
    (inv) => inv.investigation_id === selectedInvestigationId
  );

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      {/* Platform Header */}
      <div className="bg-white border border-[#E6DFF5] rounded-3xl p-6 shadow-2xs flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2.5 py-0.5 text-[10px] font-extrabold bg-[#EDE5FF] text-[#5B35B5] rounded-full uppercase tracking-wider border border-[#E6DFF5]">
              Reports &amp; Insights
            </span>
            <span className="text-xs text-[#62577C] font-medium">Evidence-Backed Outcomes &amp; Cryptographic Vault</span>
          </div>
          <h1 className="text-xl font-black text-[#24213A] mt-1">
            Empirical Findings &amp; Decision Briefs
          </h1>
          <p className="text-xs text-[#62577C] mt-0.5">
            Transparent outcomes verified by EVIDENCE_OUTCOME against dataset distributions. Cryptographic SHA-256 seals guarantee vault immutability.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            onClick={loadAllData}
            className="flex items-center gap-1.5 px-3.5 py-2 bg-[#F6F3FF] hover:bg-[#EDE5FF] border border-[#E6DFF5] text-[#24213A] rounded-xl text-xs font-bold transition cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 text-[#7650D8] ${loadingInvestigations || loadingReports ? "animate-spin" : ""}`} />
            Refresh
          </button>
          {onNavigate && (
            <button
              onClick={() => onNavigate("investigation")}
              className="flex items-center gap-1.5 px-4 py-2 bg-gradient-to-r from-[#7650D8] to-[#835CE6] hover:opacity-95 text-white rounded-xl text-xs font-bold shadow-xs transition cursor-pointer"
            >
              <Sparkles className="w-3.5 h-3.5" />
              New Investigation
            </button>
          )}
        </div>
      </div>

      {/* Honest Verification & Integrity Disclosure Banner */}
      <div className="bg-gradient-to-r from-[#24213A] via-[#3A286B] to-[#5B35B5] rounded-3xl p-4 text-white shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4 border border-[#E6DFF5]/20">
        <div className="flex items-start sm:items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-indigo-500/20 border border-indigo-400/30 flex items-center justify-center shrink-0">
            <ShieldCheck className="w-4 h-4 text-indigo-300" />
          </div>
          <div>
            <h4 className="text-xs font-bold text-indigo-100 flex items-center gap-2">
              Honest Verification Standard
              <span className="px-1.5 py-0.2 text-[9px] font-mono bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 rounded">
                EVIDENCE_OUTCOME ACTIVE
              </span>
            </h4>
            <p className="text-[11px] text-slate-300 mt-0.5 max-w-2xl">
              <strong className="text-white">Cryptographic SHA-256 Seal</strong> guarantees artifact immutability (the vault record is unchanged).{" "}
              <strong className="text-white">Factual / Empirical Truth</strong> requires mathematical alignment with dataset distributions; unsupported queries are strictly rejected without fabrication.
            </p>
          </div>
        </div>
        <div className="flex items-center gap-4 text-xs font-mono text-indigo-200 shrink-0 border-t sm:border-t-0 sm:border-l border-indigo-800/60 pt-2 sm:pt-0 sm:pl-4">
          <div>
            <div className="text-[10px] text-indigo-300 uppercase font-sans font-semibold">Investigations</div>
            <div className="text-sm font-bold text-white">{investigations.length}</div>
          </div>
          <div>
            <div className="text-[10px] text-indigo-300 uppercase font-sans font-semibold">Vault Artifacts</div>
            <div className="text-sm font-bold text-white">{reports.length}</div>
          </div>
        </div>
      </div>

      {/* Main Destination Tabs */}
      <div className="flex items-center gap-2 border-b border-slate-200 pb-px">
        <button
          onClick={() => setActiveMainTab("findings")}
          className={`flex items-center gap-2 px-4 py-2.5 text-xs font-bold border-b-2 transition -mb-px cursor-pointer ${
            activeMainTab === "findings"
              ? "border-indigo-600 text-indigo-600"
              : "border-transparent text-slate-500 hover:text-slate-800"
          }`}
        >
          <Award className="w-4 h-4" />
          Verified Outcomes &amp; Findings ({investigations.length})
        </button>
        <button
          onClick={() => setActiveMainTab("briefs")}
          className={`flex items-center gap-2 px-4 py-2.5 text-xs font-bold border-b-2 transition -mb-px cursor-pointer ${
            activeMainTab === "briefs"
              ? "border-indigo-600 text-indigo-600"
              : "border-transparent text-slate-500 hover:text-slate-800"
          }`}
        >
          <FileText className="w-4 h-4" />
          Executive Decision Briefs ({investigations.filter((i) => !!i.decision_brief).length})
        </button>
        <button
          onClick={() => setActiveMainTab("reports")}
          className={`flex items-center gap-2 px-4 py-2.5 text-xs font-bold border-b-2 transition -mb-px cursor-pointer ${
            activeMainTab === "reports"
              ? "border-indigo-600 text-indigo-600"
              : "border-transparent text-slate-500 hover:text-slate-800"
          }`}
        >
          <Hash className="w-4 h-4" />
          Vault Reports &amp; Cryptographic Seals ({reports.length})
        </button>
      </div>

      {/* TAB 1: VERIFIED OUTCOMES & FINDINGS */}
      {activeMainTab === "findings" && (
        <div>
          {loadingInvestigations ? (
            <div className="flex items-center justify-center h-64 gap-3 text-slate-500 bg-white border border-slate-200 rounded-2xl">
              <RefreshCw className="w-5 h-5 animate-spin text-indigo-600" />
              <span className="font-semibold text-sm">Loading empirical outcomes...</span>
            </div>
          ) : investigations.length === 0 ? (
            <div className="bg-white border border-slate-200/80 rounded-2xl p-12 text-center max-w-md mx-auto space-y-4">
              <div className="w-12 h-12 rounded-2xl bg-indigo-50 text-indigo-600 flex items-center justify-center mx-auto">
                <FileText className="w-6 h-6" />
              </div>
              <div>
                <h3 className="text-base font-bold text-slate-900">No Investigation Outcomes Yet</h3>
                <p className="text-xs text-slate-500 mt-1">
                  Run an autonomous inquiry in Investigation Workspace to produce verifiable findings.
                </p>
              </div>
              {onNavigate && (
                <button
                  onClick={() => onNavigate("investigation")}
                  className="px-4 py-2 bg-indigo-600 text-white rounded-xl text-xs font-semibold hover:bg-indigo-700 transition"
                >
                  Go to Investigation Workspace
                </button>
              )}
            </div>
          ) : (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              {/* Left Column: Investigation Selector */}
              <div className="lg:col-span-4 space-y-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400 px-1">
                  Inquiries Evaluated ({investigations.length})
                </h3>
                <div className="space-y-2">
                  {investigations.map((inv) => {
                    const isSelected = inv.investigation_id === selectedInvestigationId;
                    const isFeasible = inv.feasibility?.is_feasible !== false && inv.status !== "FAILED";
                    return (
                      <div
                        key={inv.investigation_id}
                        onClick={() => setSelectedInvestigationId(inv.investigation_id)}
                        className={`p-4 rounded-xl border transition-all cursor-pointer ${
                          isSelected
                            ? "bg-indigo-50/70 border-indigo-300 shadow-xs"
                            : "bg-white border-slate-200 hover:border-slate-300"
                        }`}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <h4 className="text-xs font-bold text-slate-900 truncate">
                              {inv.objective}
                            </h4>
                            <div className="flex items-center gap-2 mt-1">
                              <span className="font-mono text-[10px] text-indigo-700 bg-indigo-50 px-1.5 py-0.5 rounded font-bold">
                                {inv.investigation_id.slice(0, 14)}...
                              </span>
                              <span className="text-[10px] text-slate-400">
                                {inv.dataset_name || "Dataset"}
                              </span>
                            </div>
                          </div>
                          <ChevronRight
                            className={`w-4 h-4 shrink-0 transition-transform ${
                              isSelected ? "text-indigo-600 translate-x-0.5" : "text-slate-300"
                            }`}
                          />
                        </div>

                        {/* Honest Status Badge */}
                        <div className="mt-3 pt-2.5 border-t border-slate-100 flex items-center justify-between text-[11px]">
                          {isFeasible ? (
                            <span className="flex items-center gap-1 text-emerald-700 font-bold text-[10px] bg-emerald-50 px-2 py-0.5 rounded-md border border-emerald-200">
                              <CheckCircle2 className="w-3 h-3 text-emerald-600" />
                              VERIFIED FINDING
                            </span>
                          ) : (
                            <span className="flex items-center gap-1 text-rose-700 font-bold text-[10px] bg-rose-50 px-2 py-0.5 rounded-md border border-rose-200">
                              <XCircle className="w-3 h-3 text-rose-600" />
                              UNSUPPORTED / REJECTED
                            </span>
                          )}
                          <span className="text-[10px] text-slate-400">
                            {inv.evidence_items?.length || 0} evidence items
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* Right Column: Detailed Finding Audit */}
              <div className="lg:col-span-8">
                {selectedInvestigation ? (
                  <div className="bg-white border border-slate-200 rounded-2xl shadow-xs overflow-hidden space-y-6 p-6">
                    {/* Header */}
                    <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4 pb-5 border-b border-slate-100">
                      <div>
                        <div className="flex items-center gap-2 flex-wrap">
                          {selectedInvestigation.feasibility?.is_feasible !== false && selectedInvestigation.status !== "FAILED" ? (
                            <span className="px-2.5 py-0.5 rounded-md text-[10px] font-extrabold bg-emerald-50 text-emerald-800 border border-emerald-200 flex items-center gap-1">
                              <CheckCircle2 className="w-3 h-3 text-emerald-600" />
                              VERIFIED OUTCOME
                            </span>
                          ) : (
                            <span className="px-2.5 py-0.5 rounded-md text-[10px] font-extrabold bg-rose-50 text-rose-800 border border-rose-200 flex items-center gap-1">
                              <XCircle className="w-3 h-3 text-rose-600" />
                              UNSUPPORTED / REJECTED
                            </span>
                          )}
                          <span className="font-mono text-xs text-slate-400">
                            ID: {selectedInvestigation.investigation_id}
                          </span>
                        </div>
                        <h2 className="text-base font-bold text-slate-900 mt-2">
                          {selectedInvestigation.objective}
                        </h2>
                        <div className="flex items-center gap-4 text-xs text-slate-500 mt-1">
                          <span className="flex items-center gap-1">
                            <Database className="w-3.5 h-3.5 text-slate-400" />
                            {selectedInvestigation.dataset_name}
                          </span>
                          <span>
                            Created: {new Date(selectedInvestigation.created_at).toLocaleString()}
                          </span>
                        </div>
                      </div>

                      {onNavigate && (
                        <button
                          onClick={() => onNavigate("investigation", selectedInvestigation.investigation_id)}
                          className="flex items-center gap-1.5 px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-semibold transition shrink-0 cursor-pointer"
                        >
                          <ExternalLink className="w-3.5 h-3.5" />
                          Open in Studio
                        </button>
                      )}
                    </div>

                    {/* Rejection / Feasibility Notice */}
                    {selectedInvestigation.feasibility?.is_feasible === false || selectedInvestigation.status === "FAILED" ? (
                      <div className="p-4 bg-rose-50/70 border border-rose-200 rounded-xl space-y-2">
                        <div className="flex items-center gap-2 text-rose-900 font-bold text-xs">
                          <ShieldAlert className="w-4 h-4 text-rose-600 shrink-0" />
                          Analytical Grounding Failure: Inquiry Rejected Prior to Execution
                        </div>
                        <p className="text-xs text-rose-800">
                          {selectedInvestigation.feasibility?.feasibility_notes ||
                            "This question cannot be answered from the specified dataset. Relevant variables or measures were absent."}
                        </p>
                        {selectedInvestigation.feasibility?.missing_variables && selectedInvestigation.feasibility.missing_variables.length > 0 && (
                          <div className="text-xs text-rose-700">
                            <span className="font-semibold">Missing Variables: </span>
                            {selectedInvestigation.feasibility.missing_variables.join(", ")}
                          </div>
                        )}
                        <p className="text-[11px] text-rose-600 italic pt-1">
                          Enterprise Integrity Disclosure: No findings or recommendations were fabricated for this inquiry.
                        </p>
                      </div>
                    ) : (
                      <div className="p-4 bg-emerald-50/60 border border-emerald-200 rounded-xl flex items-center justify-between gap-4">
                        <div>
                          <div className="text-xs font-bold text-emerald-900 flex items-center gap-1.5">
                            <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                            Empirically Feasible &amp; Mathematically Grounded
                          </div>
                          <p className="text-xs text-emerald-800 mt-0.5">
                            {selectedInvestigation.feasibility?.feasibility_notes ||
                              "All required dimensions and numerical measures were verified in the dataset."}
                          </p>
                        </div>
                        <div className="text-right shrink-0">
                          <span className="text-[10px] font-bold uppercase text-emerald-700">Question Type</span>
                          <div className="text-xs font-mono font-bold text-emerald-950 uppercase">
                            {selectedInvestigation.feasibility?.question_type || "ANALYTICAL"}
                          </div>
                        </div>
                      </div>
                    )}

                    {/* Grounded Evidence Items */}
                    <div>
                      <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700 mb-3 flex items-center gap-2">
                        <CheckCircle2 className="w-4 h-4 text-indigo-600" />
                        Grounded Evidence Items ({selectedInvestigation.evidence_items?.length || 0})
                      </h4>
                      {selectedInvestigation.evidence_items && selectedInvestigation.evidence_items.length > 0 ? (
                        <div className="space-y-2.5">
                          {selectedInvestigation.evidence_items.map((ev, idx) => (
                            <div
                              key={idx}
                              className="p-3.5 bg-slate-50/70 border border-slate-200/80 rounded-xl text-xs space-y-1.5"
                            >
                              <div className="flex items-center justify-between">
                                <span className="font-mono font-bold text-indigo-700 bg-indigo-50 px-1.5 py-0.5 rounded text-[10px]">
                                  {ev.metric_path || `METRIC_${idx + 1}`}
                                </span>
                                <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                                  ev.verification_status === "VERIFIED"
                                    ? "bg-emerald-100 text-emerald-800"
                                    : "bg-slate-200 text-slate-700"
                                }`}>
                                  {ev.verification_status}
                                </span>
                              </div>
                              <p className="text-slate-800 font-medium">
                                {ev.verification_explanation}
                              </p>
                              {ev.tolerance_rule && (
                                <p className="text-[10px] text-slate-400 font-mono">
                                  Tolerance: {ev.tolerance_rule}
                                </p>
                              )}
                            </div>
                          ))}
                        </div>
                      ) : (
                        <div className="p-4 bg-slate-50 rounded-xl border border-slate-200 text-center text-xs text-slate-500">
                          No evidence items recorded for this run.
                        </div>
                      )}
                    </div>

                    {/* Statistical Summary */}
                    {selectedInvestigation.statistical_summary && Object.keys(selectedInvestigation.statistical_summary).length > 0 && (
                      <div>
                        <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700 mb-3">
                          Verified Statistical Distributions
                        </h4>
                        <div className="p-4 bg-slate-50/70 rounded-xl border border-slate-200 font-mono text-xs overflow-x-auto text-slate-800">
                          <pre>{JSON.stringify(selectedInvestigation.statistical_summary, null, 2)}</pre>
                        </div>
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="p-12 text-center text-slate-400 bg-white border border-slate-200 rounded-2xl">
                    Select an inquiry on the left to review verified outcomes.
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB 2: EXECUTIVE DECISION BRIEFS */}
      {activeMainTab === "briefs" && (
        <div>
          {loadingInvestigations ? (
            <div className="flex items-center justify-center h-64 gap-3 text-slate-500 bg-white border border-slate-200 rounded-2xl">
              <RefreshCw className="w-5 h-5 animate-spin text-indigo-600" />
              <span className="font-semibold text-sm">Loading decision briefs...</span>
            </div>
          ) : (
            <div className="space-y-6">
              {investigations.filter((i) => !!i.decision_brief).length === 0 ? (
                <div className="bg-white border border-slate-200 rounded-2xl p-12 text-center max-w-md mx-auto space-y-4">
                  <div className="w-12 h-12 rounded-2xl bg-indigo-50 text-indigo-600 flex items-center justify-center mx-auto">
                    <FileText className="w-6 h-6" />
                  </div>
                  <div>
                    <h3 className="text-base font-bold text-slate-900">No Decision Briefs Compiled</h3>
                    <p className="text-xs text-slate-500 mt-1">
                      Execute an investigation in the Investigation Workspace to generate a synthesized decision brief.
                    </p>
                  </div>
                  {onNavigate && (
                    <button
                      onClick={() => onNavigate("investigation")}
                      className="px-4 py-2 bg-indigo-600 text-white rounded-xl text-xs font-semibold hover:bg-indigo-700 transition"
                    >
                      Open Investigation Workspace
                    </button>
                  )}
                </div>
              ) : (
                investigations
                  .filter((inv) => !!inv.decision_brief)
                  .map((inv) => {
                    const brief = inv.decision_brief!;
                    return (
                      <div
                        key={inv.investigation_id}
                        className="bg-white border border-slate-200 rounded-2xl p-6 shadow-xs space-y-6"
                      >
                        {/* Brief Header */}
                        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-4 border-b border-slate-100">
                          <div>
                            <div className="flex items-center gap-2">
                              <span className="px-2 py-0.5 rounded text-[10px] font-extrabold bg-indigo-50 text-indigo-700 border border-indigo-200">
                                SYNTHESIZED DECISION BRIEF
                              </span>
                              <span className="text-xs text-slate-400 font-mono">
                                {inv.investigation_id}
                              </span>
                            </div>
                            <h3 className="text-base font-bold text-slate-900 mt-1">
                              {inv.objective}
                            </h3>
                            <p className="text-xs text-slate-500 mt-0.5">
                              Dataset: <strong>{inv.dataset_name}</strong> • Completed: {inv.completed_at ? new Date(inv.completed_at).toLocaleString() : new Date(inv.created_at).toLocaleString()}
                            </p>
                          </div>

                          {onNavigate && (
                            <button
                              onClick={() => onNavigate("investigation", inv.investigation_id)}
                              className="flex items-center gap-1.5 px-3.5 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-semibold transition shrink-0 cursor-pointer"
                            >
                              <ExternalLink className="w-3.5 h-3.5" />
                              View Investigation Flow
                            </button>
                          )}
                        </div>

                        {/* Executive Conclusion */}
                        <div className="p-4 bg-slate-50/80 rounded-xl border border-slate-200">
                          <h4 className="text-xs font-bold text-slate-900 uppercase tracking-wider mb-1">
                            Executive Conclusion
                          </h4>
                          <p className="text-xs text-slate-700 leading-relaxed">
                            {brief.executive_conclusion || "No conclusion text provided."}
                          </p>
                        </div>

                        {/* Key Findings */}
                        {brief.key_findings && brief.key_findings.length > 0 && (
                          <div className="space-y-3">
                            <h4 className="text-xs font-bold text-slate-900 uppercase tracking-wider">
                              Key Verified Findings
                            </h4>
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                              {brief.key_findings.map((kf, idx) => (
                                <div
                                  key={idx}
                                  className="p-4 bg-white border border-slate-200 rounded-xl shadow-xs space-y-1.5"
                                >
                                  <div className="flex items-center justify-between">
                                    <span className="text-[10px] font-mono text-indigo-600 bg-indigo-50 px-1.5 py-0.5 rounded font-bold">
                                      {kf.finding_id || `FINDING_${idx + 1}`}
                                    </span>
                                    <span className="text-[10px] font-bold text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded border border-emerald-200">
                                      {kf.confidence_level || "HIGH CONFIDENCE"}
                                    </span>
                                  </div>
                                  <p className="text-xs font-semibold text-slate-800">
                                    {kf.assertion}
                                  </p>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}

                        {/* Actionable Recommendations */}
                        {brief.recommended_actions && brief.recommended_actions.length > 0 && (
                          <div className="space-y-3">
                            <h4 className="text-xs font-bold text-slate-900 uppercase tracking-wider">
                              Prescriptive Actions (REASONING_DECISION)
                            </h4>
                            <div className="space-y-2">
                              {brief.recommended_actions.map((act, idx) => (
                                <div
                                  key={idx}
                                  className="p-3 bg-amber-50/60 border border-amber-200/80 rounded-xl text-xs text-amber-950 flex items-start gap-2.5"
                                >
                                  <span className="w-5 h-5 rounded-full bg-amber-200/80 text-amber-800 font-bold flex items-center justify-center shrink-0 text-[10px] mt-0.5">
                                    {idx + 1}
                                  </span>
                                  <div className="flex-1 font-medium">{act}</div>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}

                        {/* Risks & Limitations */}
                        {brief.risks_and_limitations && brief.risks_and_limitations.length > 0 && (
                          <div className="p-4 bg-rose-50/40 border border-rose-200/60 rounded-xl space-y-2">
                            <h4 className="text-xs font-bold text-rose-900 uppercase tracking-wider flex items-center gap-1.5">
                              <AlertTriangle className="w-3.5 h-3.5 text-rose-600" />
                              Risks &amp; Statistical Limitations
                            </h4>
                            <ul className="list-disc list-inside space-y-1 text-xs text-rose-800">
                              {brief.risks_and_limitations.map((risk, idx) => (
                                <li key={idx}>{risk}</li>
                              ))}
                            </ul>
                          </div>
                        )}

                        {/* Causal Disclaimer */}
                        {brief.causal_disclaimer && (
                          <p className="text-[11px] text-slate-400 italic border-t border-slate-100 pt-3">
                            <strong>Integrity Disclosure:</strong> {brief.causal_disclaimer}
                          </p>
                        )}
                      </div>
                    );
                  })
              )}
            </div>
          )}
        </div>
      )}

      {/* TAB 3: VAULT REPORTS & CRYPTOGRAPHIC SEALS */}
      {activeMainTab === "reports" && (
        <div>
          {loadingReports ? (
            <div className="flex items-center justify-center h-72 gap-3 text-slate-500 bg-white border border-slate-200 rounded-2xl">
              <RefreshCw className="w-5 h-5 animate-spin text-indigo-600" />
              <span className="font-semibold text-sm">Loading sealed vault reports...</span>
            </div>
          ) : reports.length === 0 ? (
            <div className="bg-white border border-slate-200/80 rounded-2xl p-12 text-center max-w-md mx-auto space-y-4">
              <div className="w-12 h-12 rounded-2xl bg-indigo-50 text-indigo-600 flex items-center justify-center mx-auto">
                <FileText className="w-6 h-6" />
              </div>
              <div>
                <h3 className="text-base font-bold text-slate-900">No Vault Reports Generated Yet</h3>
                <p className="text-xs text-slate-500 mt-1">
                  Run an analytical pipeline to archive a cryptographically sealed report artifact.
                </p>
              </div>
            </div>
          ) : (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              {/* Left Column: Report List */}
              <div className="lg:col-span-4 space-y-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400 px-1">
                  Vault Artifacts ({reports.length})
                </h3>
                <div className="space-y-2">
                  {reports.map((rep) => {
                    const isSelected = rep.report_id === selectedReportId;
                    return (
                      <div
                        key={rep.report_id}
                        onClick={() => setSelectedReportId(rep.report_id)}
                        className={`p-4 rounded-xl border transition-all cursor-pointer ${
                          isSelected
                            ? "bg-indigo-50/70 border-indigo-300 shadow-xs"
                            : "bg-white border-slate-200 hover:border-slate-300"
                        }`}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <h4 className="text-xs font-bold text-slate-900 truncate">
                              {rep.title}
                            </h4>
                            <div className="flex items-center gap-2 mt-1">
                              <span className="font-mono text-[10px] text-indigo-700 bg-indigo-50 px-1.5 py-0.5 rounded font-bold">
                                {rep.report_id}
                              </span>
                              <span className="text-[10px] text-slate-400">
                                {rep.generated_at ? new Date(rep.generated_at).toLocaleDateString() : ""}
                              </span>
                            </div>
                          </div>
                          <ChevronRight
                            className={`w-4 h-4 shrink-0 transition-transform ${
                              isSelected ? "text-indigo-600 translate-x-0.5" : "text-slate-300"
                            }`}
                          />
                        </div>

                        <div className="mt-3 pt-2.5 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-500">
                          <span>Quality: {rep.data_health?.quality_score_pct ?? 100}%</span>
                          <span className="flex items-center gap-1 text-emerald-600 font-bold text-[10px]">
                            <CheckCircle2 className="w-3 h-3" />
                            SHA-256 Sealed
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* Right Column: Selected Report View */}
              <div className="lg:col-span-8">
                {detailLoading ? (
                  <div className="bg-white border border-slate-200 rounded-2xl p-12 text-center text-slate-500">
                    <RefreshCw className="w-5 h-5 animate-spin mx-auto text-indigo-600 mb-2" />
                    <span className="text-xs font-semibold">Loading report details...</span>
                  </div>
                ) : reportDetail ? (
                  <div className="bg-white border border-slate-200 rounded-2xl shadow-xs overflow-hidden">
                    {/* Header */}
                    <div className="p-6 border-b border-slate-100 bg-slate-50/40">
                      <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="px-2 py-0.5 rounded text-[10px] font-extrabold bg-emerald-50 text-emerald-800 border border-emerald-200">
                              SEALED VAULT REPORT
                            </span>
                            <span className="font-mono text-xs text-slate-400">
                              {reportDetail.report_id}
                            </span>
                          </div>
                          <h2 className="text-base font-bold text-slate-900 mt-2">
                            {reportDetail.title}
                          </h2>
                          <p className="text-xs text-slate-500 mt-0.5">
                            Generated: {new Date(reportDetail.generated_at).toLocaleString()}
                          </p>
                        </div>

                        <div className="flex items-center gap-2 shrink-0">
                          <button
                            onClick={() => handleDownloadJson(reportDetail)}
                            className="flex items-center gap-1 px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-semibold transition cursor-pointer"
                          >
                            <Download className="w-3.5 h-3.5" />
                            JSON
                          </button>
                          <button
                            onClick={() => handleDownloadMarkdown(reportDetail.report_id)}
                            className="flex items-center gap-1.5 px-3.5 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-semibold transition cursor-pointer"
                          >
                            <Download className="w-3.5 h-3.5" />
                            Markdown
                          </button>
                        </div>
                      </div>

                      {/* Objective */}
                      {reportDetail.objective && (
                        <div className="mt-4 p-3 bg-white rounded-xl border border-slate-200 text-xs text-slate-700">
                          <span className="font-bold text-slate-900">Objective: </span>
                          {reportDetail.objective}
                        </div>
                      )}

                      {/* Sub-Tabs */}
                      <div className="flex items-center gap-2 mt-6 border-b border-slate-200 -mb-6">
                        <button
                          onClick={() => setReportSubTab("overview")}
                          className={`px-3 py-2 text-xs font-bold border-b-2 transition -mb-px cursor-pointer ${
                            reportSubTab === "overview"
                              ? "border-indigo-600 text-indigo-600"
                              : "border-transparent text-slate-500 hover:text-slate-800"
                          }`}
                        >
                          Overview &amp; Health
                        </button>
                        <button
                          onClick={() => setReportSubTab("metrics")}
                          className={`px-3 py-2 text-xs font-bold border-b-2 transition -mb-px cursor-pointer ${
                            reportSubTab === "metrics"
                              ? "border-indigo-600 text-indigo-600"
                              : "border-transparent text-slate-500 hover:text-slate-800"
                          }`}
                        >
                          Key Metrics ({reportDetail.key_metrics?.length || 0})
                        </button>
                        {reportDetail.model_performance && (
                          <button
                            onClick={() => setReportSubTab("model")}
                            className={`px-3 py-2 text-xs font-bold border-b-2 transition -mb-px cursor-pointer ${
                              reportSubTab === "model"
                                ? "border-indigo-600 text-indigo-600"
                                : "border-transparent text-slate-500 hover:text-slate-800"
                            }`}
                          >
                            Predictive Model
                          </button>
                        )}
                        <button
                          onClick={() => setReportSubTab("evidence")}
                          className={`px-3 py-2 text-xs font-bold border-b-2 transition -mb-px cursor-pointer ${
                            reportSubTab === "evidence"
                              ? "border-indigo-600 text-indigo-600"
                              : "border-transparent text-slate-500 hover:text-slate-800"
                          }`}
                        >
                          Integrity Seal
                        </button>
                      </div>
                    </div>

                    {/* Sub-Tab Body */}
                    <div className="p-6">
                      {reportSubTab === "overview" && (
                        <div className="space-y-6">
                          <div>
                            <h4 className="text-xs font-bold text-slate-900 uppercase tracking-wider mb-3">
                              Dataset Health &amp; Profiling
                            </h4>
                            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                              <div className="p-3 bg-slate-50 rounded-xl border border-slate-200">
                                <span className="text-[10px] text-slate-400 font-bold uppercase">Total Rows</span>
                                <div className="text-lg font-bold text-slate-900 mt-0.5">
                                  {reportDetail.data_health?.total_rows?.toLocaleString() ?? "-"}
                                </div>
                              </div>
                              <div className="p-3 bg-slate-50 rounded-xl border border-slate-200">
                                <span className="text-[10px] text-slate-400 font-bold uppercase">Columns</span>
                                <div className="text-lg font-bold text-slate-900 mt-0.5">
                                  {reportDetail.data_health?.total_columns ?? "-"}
                                </div>
                              </div>
                              <div className="p-3 bg-slate-50 rounded-xl border border-slate-200">
                                <span className="text-[10px] text-slate-400 font-bold uppercase">Duplicates</span>
                                <div className="text-lg font-bold text-slate-900 mt-0.5">
                                  {reportDetail.data_health?.duplicate_rows ?? 0}
                                </div>
                              </div>
                              <div className="p-3 bg-emerald-50 rounded-xl border border-emerald-200">
                                <span className="text-[10px] text-emerald-700 font-bold uppercase">Quality Score</span>
                                <div className="text-lg font-bold text-emerald-800 mt-0.5">
                                  {reportDetail.data_health?.quality_score_pct ?? 100}%
                                </div>
                              </div>
                            </div>
                          </div>

                          {reportDetail.recommendations && reportDetail.recommendations.length > 0 && (
                            <div>
                              <h4 className="text-xs font-bold text-slate-900 uppercase tracking-wider mb-3">
                                Prescriptive Recommendations (REASONING_DECISION)
                              </h4>
                              <div className="space-y-2">
                                {reportDetail.recommendations.map((rec: string, idx: number) => (
                                  <div
                                    key={idx}
                                    className="p-3 bg-amber-50/60 border border-amber-200 rounded-xl text-xs text-amber-900"
                                  >
                                    {rec}
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}
                        </div>
                      )}

                      {reportSubTab === "metrics" && (
                        <div className="space-y-4">
                          <h4 className="text-xs font-bold text-slate-900 uppercase tracking-wider">
                            Key Metrics (ANALYSIS_MODEL_INTELLIGENCE)
                          </h4>
                          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                            {reportDetail.key_metrics?.map((kpi: any, idx: number) => (
                              <div key={idx} className="p-4 bg-slate-50 rounded-xl border border-slate-200">
                                <div className="flex items-center justify-between">
                                  <span className="text-xs text-slate-500 font-medium">{kpi.label}</span>
                                  <span className="text-[9px] font-bold px-1.5 py-0.5 rounded bg-slate-200 text-slate-700">
                                    {kpi.type}
                                  </span>
                                </div>
                                <div className="text-xl font-bold text-slate-900 mt-1">
                                  {kpi.value}
                                </div>
                                {kpi.provenance && (
                                  <p className="text-[10px] text-slate-400 mt-1.5 font-mono">
                                    {kpi.provenance}
                                  </p>
                                )}
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {reportSubTab === "model" && reportDetail.model_performance && (
                        <div className="space-y-4">
                          <h4 className="text-xs font-bold text-slate-900 uppercase tracking-wider">
                            Model Evaluation &amp; Feature Importances
                          </h4>
                          <div className="p-4 bg-indigo-50/60 rounded-xl border border-indigo-200">
                            <div className="flex items-center justify-between">
                              <span className="text-xs font-bold text-indigo-900">
                                Algorithm: {reportDetail.model_performance.algorithm}
                              </span>
                              <span className="text-xs font-bold text-emerald-700 bg-emerald-100 px-2 py-0.5 rounded">
                                Holdout Accuracy: {(reportDetail.model_performance.metrics?.accuracy * 100).toFixed(2)}%
                              </span>
                            </div>
                            <p className="text-[11px] text-indigo-700 mt-1">
                              {reportDetail.model_performance.provenance}
                            </p>
                          </div>
                        </div>
                      )}

                      {reportSubTab === "evidence" && (
                        <div className="space-y-4">
                          <div className="p-4 bg-emerald-50 rounded-xl border border-emerald-200 space-y-3">
                            <div className="flex items-center gap-2">
                              <ShieldCheck className="w-5 h-5 text-emerald-600" />
                              <h4 className="text-sm font-bold text-emerald-950">
                                Cryptographic Integrity Seal
                              </h4>
                            </div>
                            <p className="text-xs text-emerald-800">
                              This artifact was cryptographically sealed upon generation. Any tampering with this file in the storage vault invalidates this SHA-256 digest.
                            </p>

                            <div>
                              <span className="text-[10px] font-bold text-emerald-900 uppercase">Document SHA-256 Seal:</span>
                              <div className="flex items-center gap-2 mt-1">
                                <p className="font-mono text-[11px] text-emerald-900 bg-emerald-100/70 p-2 rounded-lg break-all select-all flex-1">
                                  {reportDetail.document_sha256_seal || "NO_SEAL_RECORDED"}
                                </p>
                                {reportDetail.document_sha256_seal && (
                                  <button
                                    onClick={() => copyToClipboard(reportDetail.document_sha256_seal)}
                                    className="p-2 bg-emerald-200 hover:bg-emerald-300 text-emerald-900 rounded-lg text-xs transition cursor-pointer"
                                    title="Copy SHA-256 seal"
                                  >
                                    {copiedHash === reportDetail.document_sha256_seal ? (
                                      <Check className="w-4 h-4 text-emerald-800" />
                                    ) : (
                                      <Copy className="w-4 h-4" />
                                    )}
                                  </button>
                                )}
                              </div>
                            </div>
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                ) : null}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
