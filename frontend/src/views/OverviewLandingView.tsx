import React, { useState, useEffect } from 'react';
import {
  Sparkles,
  Database,
  CheckCircle2,
  AlertTriangle,
  ArrowRight,
  Clock,
  Users,
  ClipboardList,
  ShieldCheck,
  BarChart3,
  Check,
  Loader2,
} from 'lucide-react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts';
import { AuraApi } from '../services/api';
import auraRobotImg from '../assets/aura_agent_robot.jpg';
import type {
  DatasetListItem,
  InvestigationResponse,
  InvestigationSuggestion,
  WorkflowInvestigationView,
  AuditLogEvent,
  DashboardNavigationParams,
  AggregationResponse,
} from '../types';

interface OverviewLandingViewProps {
  onNavigateToInvestigation: (params?: { objective?: string; investigationId?: string }) => void;
  onNavigateToCanvas: (params?: DashboardNavigationParams) => void;
  onNavigate: (view: string) => void;
}

const CANONICAL_STAGES = [
  { id: 'STAGE_01_DATA_INTELLIGENCE', num: 1, shortLabel: 'Data Intel' },
  { id: 'STAGE_02_DISCOVERY_EXPLORATION', num: 2, shortLabel: 'Discovery' },
  { id: 'STAGE_03_INVESTIGATION_PLANNING', num: 3, shortLabel: 'Planning' },
  { id: 'STAGE_04_ANALYTICAL_INVESTIGATION', num: 4, shortLabel: 'Analysis' },
  { id: 'STAGE_05_EVIDENCE_VALIDATION', num: 5, shortLabel: 'Validation' },
  { id: 'STAGE_06_INTELLIGENCE_SYNTHESIS', num: 6, shortLabel: 'Synthesis' },
];

export const OverviewLandingView: React.FC<OverviewLandingViewProps> = ({
  onNavigateToInvestigation,
  onNavigateToCanvas,
  onNavigate,
}) => {
  const [datasets, setDatasets] = useState<DatasetListItem[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>('');
  const [recentInvestigations, setRecentInvestigations] = useState<InvestigationResponse[]>([]);
  const [suggestions, setSuggestions] = useState<InvestigationSuggestion[]>([]);
  const [latestWorkflow, setLatestWorkflow] = useState<WorkflowInvestigationView | null>(null);
  const [auditEvents, setAuditEvents] = useState<AuditLogEvent[]>([]);
  const [agentCount, setAgentCount] = useState<number>(5);
  const [previewAggregation, setPreviewAggregation] = useState<AggregationResponse | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isLoadingPreview, setIsLoadingPreview] = useState<boolean>(false);

  useEffect(() => {
    loadInitialData();
  }, []);

  useEffect(() => {
    if (selectedDatasetId) {
      loadDatasetContext(selectedDatasetId);
    }
  }, [selectedDatasetId]);

  const loadInitialData = async () => {
    setIsLoading(true);
    try {
      const [dsList, invList, agentsRes, logsRes] = await Promise.all([
        AuraApi.listDatasets().catch(() => []),
        AuraApi.listInvestigations().catch(() => []),
        AuraApi.getFiveAgents().catch(() => ({ registered_agents: [], count: 5 })),
        AuraApi.listAuditLogs({ limit: 4 }).catch(() => []),
      ]);

      setDatasets(dsList || []);
      setRecentInvestigations(invList || []);
      if (agentsRes && typeof agentsRes.count === 'number' && agentsRes.count > 0) {
        setAgentCount(agentsRes.count);
      }
      setAuditEvents(Array.isArray(logsRes) ? logsRes.slice(0, 4) : []);

      if (dsList && dsList.length > 0) {
        setSelectedDatasetId(dsList[0].id);
      }
      if (invList && invList.length > 0) {
        const wf = await AuraApi.getInvestigationWorkflow(invList[0].investigation_id).catch(() => null);
        setLatestWorkflow(wf);
      }
    } catch (err) {
      console.error('Failed to load overview command center:', err);
    } finally {
      setIsLoading(false);
    }
  };

  const loadDatasetContext = async (id: string) => {
    try {
      setIsLoadingPreview(true);
      const [detail, sugList] = await Promise.all([
        AuraApi.getDatasetDetail(id),
        AuraApi.getInvestigationSuggestions(id).catch(() => []),
      ]);
      setSuggestions(Array.isArray(sugList) ? sugList.slice(0, 4) : []);

      const cols = detail.profile?.columns || [];
      const totalRows = detail.profile?.total_rows || 1;
      const catCols = cols.filter((c) => c.semantic_type === 'CATEGORICAL' || c.semantic_type === 'STRING');
      const sensibleCatCol =
        catCols.find((c) => {
          const isId = c.name.toLowerCase().endsWith('_id') || c.name.toLowerCase() === 'id';
          const ratio = (c.unique_count || 0) / totalRows;
          return !isId && ratio <= 0.8;
        }) || catCols[0];

      const xColName = sensibleCatCol ? sensibleCatCol.name : cols[0]?.name;
      if (xColName) {
        const numCol = cols.find((c) => c.semantic_type === 'FLOAT' || c.semantic_type === 'INTEGER');
        const aggRes = await AuraApi.computeAggregation(id, {
          x_col: xColName,
          y_col: numCol ? numCol.name : undefined,
          agg_func: numCol ? 'mean' : 'count',
          top_n: 7,
        }).catch(() => null);
        setPreviewAggregation(aggRes);
      } else {
        setPreviewAggregation(null);
      }
    } catch (err) {
      console.error('Failed to load dataset context:', err);
    } finally {
      setIsLoadingPreview(false);
    }
  };

  const completedCount = recentInvestigations.filter((i) => i.status === 'COMPLETED').length;
  const inProgressCount = recentInvestigations.filter(
    (i) => i.status === 'PLANNING' || i.status === 'RUNNING' || i.status === 'VALIDATING' || i.status === 'QUEUED' || i.status === 'ADAPTIVE_DECISION'
  ).length;
  const totalEvidenceCount = recentInvestigations.reduce(
    (sum, inv) => sum + ((inv.evidence_ledger?.length ?? inv.evidence_items?.length) || 0),
    0
  );
  const activeDataset = datasets.find((d) => d.id === selectedDatasetId);

  const stageStatusMap = new Map<string, string>();
  if (latestWorkflow?.stages) {
    for (const st of latestWorkflow.stages) {
      stageStatusMap.set(st.stage_id, st.status);
    }
  }

  const chartData = (previewAggregation?.data || []).slice(0, 7).map((row) => ({
    label: String(row.x ?? '').slice(0, 10),
    value: Number(row.y ?? 0),
  }));

  const topSuggestionObjective = suggestions[0]?.objective;

  return (
    <div className="max-w-7xl mx-auto space-y-6 text-[#24213A]">
      {/* Command Center Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-[28px] font-black tracking-tight text-[#24213A] leading-tight">
            AURA Command Center
          </h1>
          <p className="text-xs sm:text-sm text-[#62577C] font-medium mt-0.5">
            Your intelligent investigation workspace
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {datasets.length > 0 && (
            <select
              aria-label="Active dataset"
              value={selectedDatasetId}
              onChange={(e) => setSelectedDatasetId(e.target.value)}
              className="px-3.5 py-2.5 rounded-xl bg-white border border-[#E6DFF5] text-xs font-bold text-[#24213A] focus:outline-none focus:ring-2 focus:ring-[#7650D8]/25 shadow-2xs"
            >
              {datasets.map((ds) => (
                <option key={ds.id} value={ds.id}>
                  {ds.name} ({ds.row_count} rows)
                </option>
              ))}
            </select>
          )}

          <button
            type="button"
            onClick={() => onNavigate('datasets')}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-white hover:bg-[#EDE5FF]/60 border border-[#E6DFF5] text-xs font-bold text-[#24213A] shadow-2xs transition cursor-pointer"
          >
            <Database className="w-3.5 h-3.5 text-[#7650D8]" />
            <span>New Dataset</span>
          </button>

          <button
            type="button"
            onClick={() => onNavigateToInvestigation(topSuggestionObjective ? { objective: topSuggestionObjective } : undefined)}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-[#7650D8] via-[#835CE6] to-[#936BF4] hover:opacity-95 text-xs font-bold text-white shadow-[0_8px_20px_-6px_rgba(118,80,216,0.55)] transition cursor-pointer"
          >
            <span>Start Investigation</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Summary Metrics Row (100% Real Backend Data) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Card 1: Canonical Agents */}
        <div className="bg-white rounded-2xl border border-[#E6DFF5] p-5 shadow-2xs flex flex-col justify-between">
          <div className="w-9 h-9 rounded-xl bg-[#EDE5FF] text-[#7650D8] flex items-center justify-center mb-3">
            <Users className="w-4 h-4" />
          </div>
          <div className="flex items-baseline justify-between gap-2">
            <div>
              <span className="text-2xl font-black text-[#24213A] block leading-none">{agentCount}</span>
              <span className="text-xs font-semibold text-[#62577C] mt-1.5 block">Canonical Agents</span>
            </div>
            <span className="text-[11px] font-bold text-emerald-600 bg-emerald-50 px-2 py-0.5 rounded-full">
              Active
            </span>
          </div>
        </div>

        {/* Card 2: Investigations */}
        <div className="bg-white rounded-2xl border border-[#E6DFF5] p-5 shadow-2xs flex flex-col justify-between">
          <div className="w-9 h-9 rounded-xl bg-[#EDE5FF] text-[#5B35B5] flex items-center justify-center mb-3">
            <ClipboardList className="w-4 h-4" />
          </div>
          <div className="flex items-baseline justify-between gap-2">
            <div>
              <span className="text-2xl font-black text-[#24213A] block leading-none">
                {recentInvestigations.length}
              </span>
              <span className="text-xs font-semibold text-[#62577C] mt-1.5 block">Investigations</span>
            </div>
            <span className="text-[11px] font-bold text-[#5B35B5] bg-[#EDE5FF] px-2 py-0.5 rounded-full">
              {inProgressCount > 0 ? `${inProgressCount} In Progress` : `${completedCount} Completed`}
            </span>
          </div>
        </div>

        {/* Card 3: Datasets */}
        <div className="bg-white rounded-2xl border border-[#E6DFF5] p-5 shadow-2xs flex flex-col justify-between">
          <div className="w-9 h-9 rounded-xl bg-[#EDE5FF] text-[#7650D8] flex items-center justify-center mb-3">
            <Database className="w-4 h-4" />
          </div>
          <div className="flex items-baseline justify-between gap-2">
            <div>
              <span className="text-2xl font-black text-[#24213A] block leading-none">{datasets.length}</span>
              <span className="text-xs font-semibold text-[#62577C] mt-1.5 block">Registered Datasets</span>
            </div>
            {activeDataset && (
              <span className="text-[11px] font-bold text-[#62577C] bg-[#F6F3FF] border border-[#E6DFF5] px-2 py-0.5 rounded-full">
                {activeDataset.row_count} rows
              </span>
            )}
          </div>
        </div>

        {/* Card 4: Evidence Records */}
        <div className="bg-white rounded-2xl border border-[#E6DFF5] p-5 shadow-2xs flex flex-col justify-between">
          <div className="w-9 h-9 rounded-xl bg-[#EDE5FF] text-[#5B35B5] flex items-center justify-center mb-3">
            <ShieldCheck className="w-4 h-4" />
          </div>
          <div className="flex items-baseline justify-between gap-2">
            <div>
              <span className="text-2xl font-black text-[#24213A] block leading-none">
                {totalEvidenceCount}
              </span>
              <span className="text-xs font-semibold text-[#62577C] mt-1.5 block">Evidence Records</span>
            </div>
            <span className="text-[11px] font-bold text-[#62577C] bg-[#F6F3FF] border border-[#E6DFF5] px-2 py-0.5 rounded-full">
              Persisted
            </span>
          </div>
        </div>
      </div>

      {/* Middle Row: Agent Recommendations + Recent Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Agent Recommendations Card (7 cols) */}
        <div className="lg:col-span-7 bg-gradient-to-br from-white via-[#F6F3FF] to-[#E9DCFF] rounded-3xl border border-[#E6DFF5] p-6 shadow-2xs flex flex-col justify-between relative overflow-hidden">
          <div className="flex items-center gap-2.5 mb-4 relative z-10">
            <span className="w-7 h-7 rounded-full bg-gradient-to-br from-[#7650D8] to-[#5B35B5] text-white flex items-center justify-center shadow-xs">
              <Sparkles className="w-3.5 h-3.5" />
            </span>
            <h2 className="text-base font-extrabold text-[#24213A]">Agent Recommendations</h2>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-12 gap-4 items-end">
            {/* Real Data-Grounded Suggestions */}
            <div className="sm:col-span-7 space-y-2 z-10 self-center">
              {isLoading ? (
                <div className="flex items-center gap-2 text-xs text-[#62577C] py-4">
                  <Loader2 className="w-4 h-4 animate-spin text-[#7650D8]" />
                  <span>Loading schema-grounded suggestions...</span>
                </div>
              ) : suggestions.length > 0 ? (
                suggestions.map((sug, idx) => (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => onNavigateToInvestigation({ objective: sug.objective })}
                    className="w-full flex items-start gap-2.5 text-left p-2 rounded-xl hover:bg-white/80 transition cursor-pointer group"
                  >
                    <span className="w-5 h-5 rounded-full bg-emerald-100 text-emerald-700 flex items-center justify-center shrink-0 mt-0.5">
                      <Check className="w-3 h-3" />
                    </span>
                    <span className="text-xs font-semibold text-[#24213A] group-hover:text-[#5B35B5] leading-snug">
                      {sug.title || sug.objective}
                    </span>
                  </button>
                ))
              ) : (
                <div className="flex items-start gap-2.5 p-3 rounded-xl bg-white/75 border border-[#E6DFF5]">
                  <AlertTriangle className="w-4 h-4 text-[#7650D8] shrink-0 mt-0.5" />
                  <p className="text-xs text-[#62577C] leading-relaxed">
                    {datasets.length === 0
                      ? 'Upload a CSV or Excel dataset in Data to generate schema-grounded investigation priorities.'
                      : 'Select a dataset or start an analytical investigation to evaluate evidence.'}
                  </p>
                </div>
              )}
            </div>

            {/* Friendly 3D Robot Asset blended cleanly + Action CTA */}
            <div className="sm:col-span-5 flex flex-col items-center sm:items-end justify-end relative">
              <div className="relative w-36 h-36 sm:w-44 sm:h-44 rounded-full overflow-hidden flex items-center justify-center">
                <div className="absolute inset-0 rounded-full bg-radial from-[#DCCEFF]/70 via-[#EDE5FF]/30 to-transparent blur-md pointer-events-none" />
                <img
                  src={auraRobotImg}
                  alt="AURA Assistant Robot"
                  className="w-full h-full object-cover rounded-full mix-blend-multiply select-none"
                />
              </div>
              <button
                type="button"
                onClick={() =>
                  onNavigateToInvestigation(topSuggestionObjective ? { objective: topSuggestionObjective } : undefined)
                }
                className="-mt-4 relative z-10 inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#492899] hover:bg-[#3A1E7E] text-white text-xs font-bold shadow-md transition cursor-pointer"
              >
                <span>Run Suggestions</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        </div>

        {/* Recent Activity Card (5 cols — Audit Logs or Recent Investigations) */}
        <div className="lg:col-span-5 bg-white rounded-3xl border border-[#E6DFF5] p-6 shadow-2xs flex flex-col justify-between">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-extrabold text-[#24213A]">Recent Activity</h2>
            <button
              type="button"
              onClick={() => onNavigate(auditEvents.length > 0 ? 'governance' : 'reports')}
              className="inline-flex items-center gap-1 px-3 py-1 rounded-full bg-[#F6F3FF] hover:bg-[#EDE5FF] border border-[#E6DFF5] text-[11px] font-bold text-[#5B35B5] transition cursor-pointer"
            >
              <span>View All</span>
              <ArrowRight className="w-3 h-3" />
            </button>
          </div>

          <div className="space-y-3 flex-1">
            {auditEvents.length > 0 ? (
              auditEvents.map((ev) => {
                const actor = String(ev.details_json?.username || ev.user_id || 'system');
                const initials = actor.slice(0, 2).toUpperCase();
                return (
                  <div key={ev.id} className="flex items-start gap-3">
                    <div className="w-8 h-8 rounded-full bg-[#EDE5FF] text-[#5B35B5] flex items-center justify-center text-[11px] font-extrabold shrink-0">
                      {initials}
                    </div>
                    <div className="min-w-0 flex-1">
                      <p className="text-xs font-semibold text-[#24213A] truncate">
                        <span className="font-bold">{actor}</span> · {ev.event_type}
                      </p>
                      <p className="text-[11px] text-[#62577C] truncate">
                        {String(ev.details_json?.summary || ev.resource_type || ev.resource_id || ev.action_status)}
                      </p>
                    </div>
                  </div>
                );
              })
            ) : recentInvestigations.length > 0 ? (
              recentInvestigations.slice(0, 4).map((inv) => (
                <button
                  key={inv.investigation_id}
                  type="button"
                  onClick={() => onNavigateToInvestigation({ investigationId: inv.investigation_id })}
                  className="w-full flex items-start gap-3 text-left p-1.5 rounded-xl hover:bg-[#F6F3FF] transition cursor-pointer"
                >
                  <div className="w-8 h-8 rounded-full bg-[#EDE5FF] text-[#5B35B5] flex items-center justify-center text-[10px] font-extrabold shrink-0">
                    INV
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="text-xs font-bold text-[#24213A] truncate">{inv.objective}</p>
                    <p className="text-[11px] text-[#62577C] flex items-center gap-1.5 mt-0.5">
                      <span>{inv.status}</span>
                      <span>·</span>
                      <span>{inv.dataset_name || inv.dataset_id}</span>
                    </p>
                  </div>
                </button>
              ))
            ) : (
              <div className="py-6 text-center text-xs text-[#62577C]">
                No recent investigations or audit events recorded yet.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Bottom Row: Authoritative 6-Stage Investigation Flow + Real Dataset Distribution */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Investigation Flow (7 cols) */}
        <div className="lg:col-span-7 bg-white rounded-3xl border border-[#E6DFF5] p-6 shadow-2xs flex flex-col justify-between">
          <div className="flex items-center justify-between mb-5">
            <div>
              <h2 className="text-base font-extrabold text-[#24213A]">Investigation Flow</h2>
              <p className="text-[11px] text-[#62577C] mt-0.5">
                {latestWorkflow
                  ? `Latest: ${latestWorkflow.objective}`
                  : 'Six-stage canonical workflow (start an investigation to track live progress)'}
              </p>
            </div>
            <button
              type="button"
              onClick={() =>
                onNavigateToInvestigation(
                  latestWorkflow ? { investigationId: latestWorkflow.investigation_id } : undefined
                )
              }
              className="inline-flex items-center gap-1 px-3 py-1 rounded-full bg-[#F6F3FF] hover:bg-[#EDE5FF] border border-[#E6DFF5] text-[11px] font-bold text-[#5B35B5] transition cursor-pointer shrink-0"
            >
              <span>View All</span>
              <ArrowRight className="w-3 h-3" />
            </button>
          </div>

          {/* 6-Stage Horizontal Stepper */}
          <div className="grid grid-cols-3 sm:grid-cols-6 gap-2 items-start relative">
            <div className="hidden sm:block absolute top-[18px] left-[8%] right-[8%] h-[2px] bg-[#E6DFF5] z-0" aria-hidden="true" />
            {CANONICAL_STAGES.map((stage) => {
              const rawStatus = stageStatusMap.get(stage.id) || 'PENDING';
              const isDone = rawStatus === 'COMPLETED';
              const isRunning = rawStatus === 'IN_PROGRESS' || rawStatus === 'RUNNING';
              const isFailed = rawStatus === 'FAILED' || rawStatus === 'BLOCKED';

              return (
                <div key={stage.id} className="flex flex-col items-center text-center space-y-2 relative z-10">
                  <div
                    className={`w-9 h-9 rounded-full flex items-center justify-center text-xs font-black transition-all ${
                      isDone
                        ? 'bg-[#7650D8] text-white shadow-sm'
                        : isRunning
                        ? 'bg-[#EDE5FF] text-[#5B35B5] ring-2 ring-[#7650D8]'
                        : isFailed
                        ? 'bg-rose-100 text-rose-700 ring-2 ring-rose-400'
                        : 'bg-[#F6F3FF] text-[#62577C] border border-[#E6DFF5]'
                    }`}
                  >
                    {isDone ? <CheckCircle2 className="w-4 h-4" /> : stage.num}
                  </div>
                  <div>
                    <span className="text-[11px] font-bold text-[#24213A] block leading-tight">
                      {stage.shortLabel}
                    </span>
                    <span
                      className={`inline-block text-[10px] font-bold px-2 py-0.5 rounded-full mt-1 ${
                        isDone
                          ? 'text-emerald-700 bg-emerald-50'
                          : isRunning
                          ? 'text-[#5B35B5] bg-[#EDE5FF]'
                          : isFailed
                          ? 'text-rose-700 bg-rose-50'
                          : 'text-[#62577C] bg-[#F6F3FF]'
                      }`}
                    >
                      {isDone ? 'Done' : isRunning ? 'In Progress' : isFailed ? 'Attention' : 'Pending'}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Dataset Distribution Preview (5 cols — Real Data Chart) */}
        <div className="lg:col-span-5 bg-white rounded-3xl border border-[#E6DFF5] p-6 shadow-2xs flex flex-col justify-between">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h2 className="text-base font-extrabold text-[#24213A]">Dataset Distribution</h2>
              <p className="text-[11px] text-[#62577C]">
                {activeDataset ? activeDataset.name : 'No dataset selected'}
              </p>
            </div>
            <button
              type="button"
              onClick={() =>
                onNavigateToCanvas(
                  selectedDatasetId ? { datasetId: selectedDatasetId } : undefined
                )
              }
              className="inline-flex items-center gap-1 px-3 py-1 rounded-full bg-[#F6F3FF] hover:bg-[#EDE5FF] border border-[#E6DFF5] text-[11px] font-bold text-[#5B35B5] transition cursor-pointer"
            >
              <BarChart3 className="w-3 h-3" />
              <span>Analytical Canvas</span>
            </button>
          </div>

          <div className="h-[135px] w-full">
            {isLoadingPreview ? (
              <div className="h-full flex items-center justify-center text-xs text-[#62577C]">
                <Loader2 className="w-4 h-4 animate-spin text-[#7650D8] mr-2" />
                <span>Loading distribution...</span>
              </div>
            ) : chartData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 6, right: 4, left: -24, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#EDE5FF" />
                  <XAxis dataKey="label" tick={{ fontSize: 10, fill: '#62577C' }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fontSize: 10, fill: '#62577C' }} axisLine={false} tickLine={false} />
                  <Tooltip
                    contentStyle={{
                      borderRadius: '12px',
                      border: '1px solid #E6DFF5',
                      fontSize: '11px',
                    }}
                  />
                  <Bar dataKey="value" fill="#7650D8" radius={[8, 8, 4, 4]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex flex-col items-center justify-center text-center text-xs text-[#62577C] bg-[#F6F3FF]/60 rounded-2xl border border-dashed border-[#E6DFF5] p-4">
                <Clock className="w-4 h-4 text-[#7650D8] mb-1.5" />
                <span>Upload or select a dataset to preview category distributions.</span>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
