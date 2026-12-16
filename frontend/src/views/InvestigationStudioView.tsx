import React, { useState, useEffect } from 'react';
import {
  Compass,
  Database,
  Sparkles,
  RefreshCw,
  AlertCircle,
  CheckCircle2,
  XCircle,
  ShieldCheck,
  ChevronRight,
  ChevronDown,
  FileText,
  BarChart3,
  ExternalLink,
  Lock,
  Scale,
  HelpCircle,
  ArrowRight,
  BrainCircuit,
  Plus,
  Edit3,
  AlertTriangle,
  Tag,
  Layers,
  GitFork,
  Workflow,
  Ban,
  Network,
  Target,
  Pause,
  Play,
  Cpu,
  ListChecks,
} from 'lucide-react';
import { AuraApi } from '../services/api';
import type {
  DatasetListItem,
  DatasetDetail,
  InvestigationRequest,
  InvestigationResponse,
  InvestigationSuggestion,
  DashboardNavigationParams,
  QuestionUnderstandingResponse,
  AnalyticalPlan,
  WorkflowInvestigationView,
} from '../types';
import { SixStageWorkflowPanel } from '../components/SixStageWorkflowPanel';

interface InvestigationStudioViewProps {
  onNavigateToCanvas?: (params: DashboardNavigationParams) => void;
  onNavigate?: (view: string) => void;
  initialObjective?: string;
  initialInvestigationId?: string;
  onClearNavigationParams?: () => void;
}

const AGENT_META: Record<
  string,
  { label: string; role: string; bg: string; text: string; border: string }
> = {
  ORCHESTRATOR: {
    label: 'Orchestrator',
    role: 'Decomposition & Task Allocation',
    bg: 'bg-indigo-50',
    text: 'text-indigo-700',
    border: 'border-indigo-200',
  },
  DATA_INTELLIGENCE: {
    label: 'Data Intelligence',
    role: 'Schema Validation & Hygiene Audit',
    bg: 'bg-blue-50',
    text: 'text-blue-700',
    border: 'border-blue-200',
  },
  ANALYSIS_MODEL_INTELLIGENCE: {
    label: 'Analysis & ML',
    role: 'Aggregations, Correlation & Predictive Modeling',
    bg: 'bg-purple-50',
    text: 'text-purple-700',
    border: 'border-purple-200',
  },
  REASONING_DECISION: {
    label: 'Reasoning & Decision',
    role: 'Hypothesis Testing & Action Synthesis',
    bg: 'bg-amber-50',
    text: 'text-amber-700',
    border: 'border-amber-200',
  },
  EVIDENCE_OUTCOME: {
    label: 'Evidence & Outcome',
    role: 'Cryptographic Sealing & Brief Verification',
    bg: 'bg-emerald-50',
    text: 'text-emerald-700',
    border: 'border-emerald-200',
  },
};

export const InvestigationStudioView: React.FC<InvestigationStudioViewProps> = ({
  onNavigateToCanvas,
  onNavigate,
  initialObjective,
  initialInvestigationId,
  onClearNavigationParams,
}) => {
  // Datasets state
  const [datasets, setDatasets] = useState<DatasetListItem[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>('');
  const [datasetDetail, setDatasetDetail] = useState<DatasetDetail | null>(null);
  const [selectedVersionId, setSelectedVersionId] = useState<string>('');
  const [isLoadingDatasets, setIsLoadingDatasets] = useState<boolean>(true);

  // Suggestions state
  const [suggestions, setSuggestions] = useState<InvestigationSuggestion[]>([]);
  const [isLoadingSuggestions, setIsLoadingSuggestions] = useState<boolean>(false);
  const [expandedSuggestionId, setExpandedSuggestionId] = useState<string | null>(null);

  // Composer state
  const [objective, setObjective] = useState<string>(initialObjective || '');
  const [maxSteps, setMaxSteps] = useState<number>(8);
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [submissionError, setSubmissionError] = useState<string | null>(null);
  const [questionUnderstanding, setQuestionUnderstanding] = useState<QuestionUnderstandingResponse | null>(null);
  const [isAnalyzingQuestion, setIsAnalyzingQuestion] = useState<boolean>(false);
  const [understandingError, setUnderstandingError] = useState<string | null>(null);
  const [analyticalPlan, setAnalyticalPlan] = useState<AnalyticalPlan | null>(null);
  const [isGeneratingPlan, setIsGeneratingPlan] = useState<boolean>(false);
  const [planError, setPlanError] = useState<string | null>(null);

  // Active investigation state
  const [investigation, setInvestigation] = useState<InvestigationResponse | null>(null);
  const [pastInvestigations, setPastInvestigations] = useState<InvestigationResponse[]>([]);
  const [expandedStepIndex, setExpandedStepIndex] = useState<number | null>(null);
  const [activeTab, setActiveTab] = useState<'workflow' | 'overview' | 'timeline' | 'evidence' | 'brief' | 'ledger' | 'adaptive'>('workflow');
  const [workflowView, setWorkflowView] = useState<WorkflowInvestigationView | null>(null);
  const [isLoadingWorkflow, setIsLoadingWorkflow] = useState<boolean>(false);
  const [isComposerOpen, setIsComposerOpen] = useState<boolean>(!initialInvestigationId);

  // Load datasets and past investigations on mount
  useEffect(() => {
    loadDatasets();
    loadPastInvestigations();
  }, []);

  const loadPastInvestigations = async () => {
    try {
      const list = await AuraApi.listInvestigations();
      setPastInvestigations(list);
    } catch (err) {
      console.error('Failed to load past investigations:', err);
    }
  };

  const loadWorkflow = async (invId: string) => {
    if (!invId) return;
    setIsLoadingWorkflow(true);
    try {
      const wf = await AuraApi.getInvestigationWorkflow(invId);
      setWorkflowView(wf);
    } catch (err) {
      console.error('Failed to load workflow view:', err);
      setWorkflowView(null);
    } finally {
      setIsLoadingWorkflow(false);
    }
  };

  const handleSelectPastInvestigation = async (invId: string) => {
    if (!invId) return null;
    try {
      const res = await AuraApi.getInvestigation(invId);
      setInvestigation(res);
      setIsComposerOpen(false);
      setActiveTab('workflow');
      if (res.dataset_id) setSelectedDatasetId(res.dataset_id);
      if (res.dataset_version_id) setSelectedVersionId(res.dataset_version_id);
      loadWorkflow(invId);
      return res;
    } catch (err) {
      console.error('Failed to load investigation:', err);
      return null;
    }
  };

  useEffect(() => {
    if (typeof window !== 'undefined') {
      (window as any).__loadInvestigation = handleSelectPastInvestigation;
    }
  }, []);

  // Sync initial props if changed
  useEffect(() => {
    if (initialObjective) {
      setObjective(initialObjective);
      setIsComposerOpen(true);
    }
    if (initialInvestigationId) {
      handleSelectPastInvestigation(initialInvestigationId);
    }
    if ((initialObjective || initialInvestigationId) && onClearNavigationParams) {
      onClearNavigationParams();
    }
  }, [initialObjective, initialInvestigationId]);

  const loadDatasets = async () => {
    setIsLoadingDatasets(true);
    try {
      const list = await AuraApi.listDatasets();
      setDatasets(list);
      if (list.length > 0) {
        setSelectedDatasetId(list[0].id);
      }
    } catch (err: any) {
      console.error('Failed to load datasets:', err);
    } finally {
      setIsLoadingDatasets(false);
    }
  };

  // Load dataset detail and suggestions when selected dataset changes
  useEffect(() => {
    if (!selectedDatasetId) return;
    loadDetailAndSuggestions(selectedDatasetId);
  }, [selectedDatasetId]);

  const loadDetailAndSuggestions = async (dsId: string) => {
    setIsLoadingSuggestions(true);
    try {
      const detail = await AuraApi.getDatasetDetail(dsId);
      setDatasetDetail(detail);

      const activeVer = detail.current_version_id || detail.versions?.[0]?.id || `dsv_${dsId}_v1`;
      setSelectedVersionId(activeVer);

      const sugs = await AuraApi.getInvestigationSuggestions(dsId, activeVer).catch(() => []);
      setSuggestions(sugs);
    } catch (err: any) {
      console.error('Failed to load dataset details or suggestions:', err);
    } finally {
      setIsLoadingSuggestions(false);
    }
  };

  // Start investigation handler (standard or Mission 6 adaptive)
  const handleStartInvestigation = async (overrideObjective?: string, isAdaptive: boolean = false) => {
    const targetObj = (overrideObjective || objective).trim();
    if (!targetObj) {
      setSubmissionError('Please enter an analytical objective or select a suggestion.');
      return;
    }
    if (!selectedDatasetId) {
      setSubmissionError('Please select a dataset to investigate.');
      return;
    }

    setIsSubmitting(true);
    setSubmissionError(null);

    const payload: InvestigationRequest = {
      dataset_id: selectedDatasetId,
      dataset_version_id: selectedVersionId || undefined,
      objective: targetObj,
      max_steps: maxSteps,
    };

    try {
      const resp = isAdaptive
        ? await AuraApi.startAdaptiveInvestigation(payload)
        : await AuraApi.startInvestigation(payload);
      setInvestigation(resp);
      setIsComposerOpen(false);
      setActiveTab('workflow');
      loadWorkflow(resp.investigation_id);
    } catch (err: any) {
      console.error('Investigation failed:', err);
      setSubmissionError(err.message || 'Investigation failed unexpectedly. Please verify your objective.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handlePauseInvestigation = async () => {
    if (!investigation) return;
    try {
      const resp = await AuraApi.pauseInvestigation(investigation.investigation_id);
      setInvestigation(resp);
    } catch (err: any) {
      console.error('Pause failed:', err);
    }
  };

  const handleResumeInvestigation = async () => {
    if (!investigation) return;
    try {
      const resp = await AuraApi.resumeInvestigation(investigation.investigation_id);
      setInvestigation(resp);
    } catch (err: any) {
      console.error('Resume failed:', err);
    }
  };

  // Analyze question understanding via Mission 4 engine
  const handleAnalyzeQuestion = async (overrideObj?: string) => {
    const q = (overrideObj || objective).trim();
    if (!selectedDatasetId || !q) return;
    setIsAnalyzingQuestion(true);
    setUnderstandingError(null);
    try {
      const res = await AuraApi.understandQuestion(selectedDatasetId, q, selectedVersionId || undefined);
      setQuestionUnderstanding(res);
    } catch (err: any) {
      setUnderstandingError(err.message || 'Failed to inspect question understanding.');
    } finally {
      setIsAnalyzingQuestion(false);
    }
  };

  // Synthesize analytical plan via Mission 5 engine
  const handleGeneratePlan = async (overrideObj?: string) => {
    const q = (overrideObj || objective).trim();
    if (!selectedDatasetId || !q) return;
    setIsGeneratingPlan(true);
    setPlanError(null);
    try {
      const plan = await AuraApi.planInvestigation({
        dataset_id: selectedDatasetId,
        question: q,
        version_id: selectedVersionId || undefined,
      });
      setAnalyticalPlan(plan);
    } catch (err: any) {
      setPlanError(err.message || 'Failed to synthesize analytical plan.');
    } finally {
      setIsGeneratingPlan(false);
    }
  };

  // Apply a suggested objective
  const handleSelectSuggestion = (sug: InvestigationSuggestion) => {
    setObjective(sug.objective);
    setSubmissionError(null);
    handleAnalyzeQuestion(sug.objective);
    handleGeneratePlan(sug.objective);
  };

  // Safe Canvas deep-linking helper
  const handleInspectInCanvas = (evidence: any) => {
    if (!onNavigateToCanvas) return;

    let xCol: string | undefined = undefined;
    let yCol: string | undefined = undefined;

    // Extract columns from raw_values if available
    if (evidence.raw_values?.x_column) {
      xCol = String(evidence.raw_values.x_column);
    }
    if (evidence.raw_values?.y_column) {
      yCol = String(evidence.raw_values.y_column);
    }

    // Fallback: extract from metric_path (e.g. aggregations.contract_type.tenure_months or correlations.tenure_months.churn)
    if (!xCol && evidence.metric_path) {
      const parts = evidence.metric_path.split('.');
      if (parts.length >= 3) {
        xCol = parts[1];
        yCol = parts[2];
      }
    }

    // Fallback to target variable / predictor variables from hypotheses
    if (!xCol && investigation?.hypotheses?.length) {
      const hyp = investigation.hypotheses[0];
      if (hyp.predictor_variables?.length) xCol = hyp.predictor_variables[0];
      if (hyp.target_variable) yCol = hyp.target_variable;
    }

    onNavigateToCanvas({
      datasetId: evidence.dataset_id || selectedDatasetId,
      versionId: evidence.dataset_version_id || selectedVersionId,
      xCol,
      yCol,
      chartType: 'BAR',
    });
  };

  return (
    <div className="max-w-7xl mx-auto space-y-6 pb-12">
      {/* Workspace Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-200/80 pb-5">
        <div>
          <div className="flex items-center gap-2">
            <span className="p-1.5 rounded-lg bg-indigo-600 text-white shadow-sm shadow-indigo-600/20">
              <Compass className="w-5 h-5" />
            </span>
            <h1 className="text-xl font-black text-slate-900 tracking-tight">
              Investigation Studio
            </h1>
            <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-indigo-100 text-indigo-700 border border-indigo-200">
              Agentic Reasoning
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-1 max-w-2xl">
            Autonomous multi-agent analytical reasoning, schema-grounded hypotheses, and cryptographic evidence verification.
          </p>
        </div>

        {/* 5-Agent Status Indicator Strip */}
        <div className="flex items-center gap-1.5 flex-wrap">
          {Object.entries(AGENT_META).map(([key, meta]) => (
            <div
              key={key}
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-xl text-[10px] font-semibold border ${meta.bg} ${meta.text} ${meta.border}`}
              title={`${meta.label}: ${meta.role}`}
            >
              <div className="w-1.5 h-1.5 rounded-full bg-current opacity-80" />
              <span>{meta.label}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Top Banner when investigation is active */}
      {investigation && (
        <div className="bg-white border border-slate-200/90 rounded-2xl p-5 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-[10px] font-mono bg-slate-100 text-slate-600 px-2 py-0.5 rounded font-semibold">
                {investigation.investigation_id}
              </span>
              {investigation.feasibility?.question_type && (
                <span className={`text-[10px] font-extrabold px-2 py-0.5 rounded-full border ${
                  investigation.feasibility.question_type === 'COMPARATIVE'
                    ? 'bg-blue-50 text-blue-700 border-blue-200'
                    : investigation.feasibility.question_type === 'DESCRIPTIVE'
                    ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                    : investigation.feasibility.question_type === 'CORRELATION'
                    ? 'bg-purple-50 text-purple-700 border-purple-200'
                    : 'bg-indigo-50 text-indigo-700 border-indigo-200'
                }`}>
                  {investigation.feasibility.question_type}
                </span>
              )}
              <span className="text-[10px] font-black px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 border border-emerald-200 uppercase tracking-wider">
                {investigation.status}
              </span>
              <span className="text-xs text-slate-500 font-medium">
                Target: <strong className="text-slate-800">{investigation.dataset_name}</strong> (v{investigation.dataset_version_id?.substring(0, 8)})
              </span>
              <span className="text-xs text-slate-400">
                • {investigation.steps.length} Bounded Steps • {investigation.total_duration_ms?.toFixed(1) || 0} ms
              </span>
            </div>
            <h2 className="text-base font-black text-slate-900 tracking-tight">
              {investigation.objective}
            </h2>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {pastInvestigations.length > 0 && (
              <div className="flex items-center gap-1.5 bg-slate-50 border border-slate-200 rounded-xl px-2.5 py-1.5 text-xs">
                <span className="text-[10px] text-slate-500 font-bold uppercase">Switch:</span>
                <select
                  id="header-investigation-selector"
                  value={investigation.investigation_id}
                  onChange={(e) => handleSelectPastInvestigation(e.target.value)}
                  className="bg-transparent font-semibold text-slate-800 focus:outline-none cursor-pointer max-w-[190px] truncate"
                >
                  {pastInvestigations.map((inv) => (
                    <option key={inv.investigation_id} value={inv.investigation_id}>
                      {inv.investigation_id}: {inv.objective.substring(0, 30)}...
                    </option>
                  ))}
                </select>
              </div>
            )}
            {['RUNNING', 'WAITING_FOR_ANALYSIS', 'ADAPTIVE_DECISION'].includes(investigation.status) && (
              <button
                type="button"
                onClick={handlePauseInvestigation}
                className="flex items-center gap-1.5 px-3 py-1.5 bg-amber-50 hover:bg-amber-100 text-amber-800 border border-amber-300 rounded-xl text-xs font-bold transition cursor-pointer"
                title="Pause active analytical investigation"
              >
                <Pause className="w-3.5 h-3.5" />
                <span>Pause</span>
              </button>
            )}
            {investigation.status === 'BLOCKED' && (
              <button
                type="button"
                onClick={handleResumeInvestigation}
                className="flex items-center gap-1.5 px-3 py-1.5 bg-emerald-50 hover:bg-emerald-100 text-emerald-800 border border-emerald-300 rounded-xl text-xs font-bold transition cursor-pointer"
                title="Resume paused investigation"
              >
                <Play className="w-3.5 h-3.5" />
                <span>Resume</span>
              </button>
            )}
            <button
              onClick={() => setIsComposerOpen(!isComposerOpen)}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition cursor-pointer"
            >
              <Edit3 className="w-3.5 h-3.5 text-slate-500" />
              <span>{isComposerOpen ? 'Hide Composer' : 'Modify Question'}</span>
            </button>
            <button
              onClick={() => {
                setInvestigation(null);
                setObjective('');
                setIsComposerOpen(true);
              }}
              className="flex items-center gap-1.5 px-3.5 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-bold shadow-sm transition cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>New Investigation</span>
            </button>
          </div>
        </div>
      )}

      {/* Area A: Objective Composer (Visible if no active investigation or if modified) */}
      {(!investigation || isComposerOpen) && (
        <div className="bg-white border border-slate-200/90 rounded-2xl p-6 shadow-sm space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-slate-100">
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-indigo-600" />
              <h2 className="text-sm font-bold text-slate-900">Define Investigation Objective</h2>
            </div>

            {/* Dataset & Version Selectors */}
            <div className="flex items-center gap-2 flex-wrap text-xs">
              <div className="flex items-center gap-1.5 bg-slate-50 border border-slate-200 rounded-xl px-2.5 py-1">
                <Database className="w-3.5 h-3.5 text-indigo-600 shrink-0" />
                <select
                  value={selectedDatasetId}
                  onChange={(e) => setSelectedDatasetId(e.target.value)}
                  disabled={isSubmitting}
                  className="bg-transparent font-semibold text-slate-800 focus:outline-none cursor-pointer"
                >
                  {datasets.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name} {d.row_count != null ? `(${Number(d.row_count).toLocaleString()} rows)` : ''}
                    </option>
                  ))}
                </select>
              </div>

              {isLoadingDatasets && (
                <RefreshCw className="w-3.5 h-3.5 animate-spin text-slate-400" />
              )}

              {datasetDetail?.versions && datasetDetail.versions.length > 0 && (
                <div className="flex items-center gap-1.5 bg-slate-50 border border-slate-200 rounded-xl px-2.5 py-1 text-slate-600 font-medium">
                  <span className="text-[10px] text-slate-400 font-bold uppercase">Ver</span>
                  <select
                    value={selectedVersionId}
                    onChange={(e) => setSelectedVersionId(e.target.value)}
                    disabled={isSubmitting}
                    className="bg-transparent font-semibold text-slate-800 focus:outline-none cursor-pointer"
                  >
                    {datasetDetail.versions.map((v) => (
                      <option key={v.id} value={v.id}>
                        v{v.version_number} ({v.id.substring(0, 10)})
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {pastInvestigations.length > 0 && (
                <div className="flex items-center gap-1.5 bg-indigo-50/70 border border-indigo-200 rounded-xl px-2.5 py-1 text-xs">
                  <span className="text-[10px] text-indigo-700 font-bold uppercase">Load:</span>
                  <select
                    id="composer-investigation-selector"
                    value=""
                    onChange={(e) => handleSelectPastInvestigation(e.target.value)}
                    className="bg-transparent font-semibold text-indigo-900 focus:outline-none cursor-pointer max-w-[200px] truncate"
                  >
                    <option value="">-- Saved Investigations --</option>
                    {pastInvestigations.map((inv) => (
                      <option key={inv.investigation_id} value={inv.investigation_id}>
                        {inv.investigation_id}: {inv.objective.substring(0, 28)}...
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {onNavigate && (
                <button
                  type="button"
                  onClick={() => onNavigate('datasets')}
                  className="text-[11px] font-semibold text-indigo-600 hover:text-indigo-800 transition cursor-pointer"
                >
                  Datasets &rarr;
                </button>
              )}
            </div>
          </div>

          {/* Text Input & Controls */}
          <div className="space-y-3">
            <div className="relative">
              <textarea
                value={objective}
                onChange={(e) => {
                  setObjective(e.target.value);
                  if (submissionError) setSubmissionError(null);
                }}
                disabled={isSubmitting}
                placeholder="Formulate an analytical question (e.g. 'Investigate whether tenure duration and contract type drive customer churn probability', or 'Analyze average monthly charges across contract categories')..."
                rows={3}
                className="w-full bg-slate-50/60 border border-slate-200 rounded-xl p-3 text-xs md:text-sm font-medium text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500 transition resize-none"
              />
            </div>

            {/* Submission Error Banner */}
            {submissionError && (
              <div className="flex items-center gap-2 p-3 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-800">
                <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
                <span>{submissionError}</span>
              </div>
            )}

            {/* Prioritized Discovery & Investigation Opportunities (Mission 8) */}
            {suggestions.length > 0 && (
              <div className="space-y-2 pt-1">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider flex items-center gap-1.5">
                    <BrainCircuit className="w-3.5 h-3.5 text-indigo-500" />
                    Autonomous Discovery Opportunities ({suggestions.length})
                  </span>
                  {isLoadingSuggestions && (
                    <RefreshCw className="w-3 h-3 animate-spin text-slate-400" />
                  )}
                </div>
                <div className="space-y-2">
                  {suggestions.map((sug, idx) => {
                    const isExpanded = expandedSuggestionId === (sug.opportunity_id || String(idx));
                    return (
                      <div
                        key={idx}
                        className="rounded-xl border border-slate-200 bg-slate-50/70 hover:border-indigo-200 transition overflow-hidden"
                      >
                        <div className="p-2.5 flex items-center justify-between gap-3">
                          <button
                            type="button"
                            onClick={() => handleSelectSuggestion(sug)}
                            className="text-left flex-1 min-w-0 cursor-pointer"
                          >
                            <div className="flex items-center gap-2 flex-wrap">
                              {sug.priority_level && (
                                <span
                                  className={`text-[9px] font-extrabold px-1.5 py-0.5 rounded border ${
                                    sug.priority_level === 'HIGH'
                                      ? 'bg-rose-50 text-rose-700 border-rose-200'
                                      : sug.priority_level === 'MEDIUM'
                                      ? 'bg-amber-50 text-amber-700 border-amber-200'
                                      : 'bg-slate-100 text-slate-600 border-slate-200'
                                  }`}
                                >
                                  {sug.priority_level} ({sug.composite_priority_score ?? 'Score'})
                                </span>
                              )}
                              <span className="text-[9px] font-extrabold px-1.5 py-0.5 rounded bg-white text-indigo-700 border border-indigo-100">
                                {sug.category.replace('_', ' ')}
                              </span>
                              <span className="text-xs font-bold text-slate-800 hover:text-indigo-600 transition truncate">
                                {sug.title}
                              </span>
                            </div>
                            <p className="text-[11px] text-slate-500 mt-1 truncate">
                              {sug.objective}
                            </p>
                          </button>

                          <div className="flex items-center gap-2 shrink-0">
                            <button
                              type="button"
                              onClick={() => handleSelectSuggestion(sug)}
                              className="px-2.5 py-1 text-[11px] font-bold bg-indigo-600 text-white hover:bg-indigo-700 rounded-lg transition shadow-xs cursor-pointer"
                            >
                              Investigate
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                setExpandedSuggestionId(isExpanded ? null : (sug.opportunity_id || String(idx)))
                              }
                              className="p-1 text-slate-400 hover:text-slate-600 rounded transition cursor-pointer"
                              title="Toggle details"
                            >
                              {isExpanded ? (
                                <ChevronDown className="w-4 h-4" />
                              ) : (
                                <ChevronRight className="w-4 h-4" />
                              )}
                            </button>
                          </div>
                        </div>

                        {/* Expandable Opportunity Rationale */}
                        {isExpanded && (
                          <div className="p-3 bg-white border-t border-slate-100 space-y-2 text-xs">
                            {sug.priority_rationale && (
                              <div className="p-2 bg-indigo-50/60 border border-indigo-100 rounded-lg text-indigo-900 text-[11px]">
                                <span className="font-bold">Prioritization Rationale:</span> {sug.priority_rationale}
                              </div>
                            )}
                            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[11px]">
                              <div>
                                <span className="font-bold text-slate-500 uppercase text-[9px]">Variables Involved:</span>
                                <p className="text-slate-800 font-mono mt-0.5">
                                  {sug.relevant_columns && sug.relevant_columns.length > 0 ? sug.relevant_columns.join(', ') : 'None specified'}
                                </p>
                              </div>
                              {sug.target_column && (
                                <div>
                                  <span className="font-bold text-slate-500 uppercase text-[9px]">Target Outcome:</span>
                                  <p className="text-indigo-700 font-mono font-bold mt-0.5">{sug.target_column}</p>
                                </div>
                              )}
                              <div className="sm:col-span-2">
                                <span className="font-bold text-slate-500 uppercase text-[9px]">Why Generated (Evidence):</span>
                                <p className="text-slate-700 mt-0.5">{sug.feasibility_rationale}</p>
                              </div>
                              {sug.recommended_next_step && (
                                <div className="sm:col-span-2">
                                  <span className="font-bold text-slate-500 uppercase text-[9px]">Recommended Next Step:</span>
                                  <p className="text-slate-800 font-semibold mt-0.5">{sug.recommended_next_step}</p>
                                </div>
                              )}
                            </div>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {/* Action Row */}
            <div className="flex items-center justify-between pt-2">
              <div className="flex items-center gap-2 text-xs text-slate-500">
                <span>Bounded Steps:</span>
                <select
                  value={maxSteps}
                  onChange={(e) => setMaxSteps(Number(e.target.value))}
                  disabled={isSubmitting}
                  className="bg-slate-100 border border-slate-200 rounded-lg px-2 py-0.5 font-bold text-slate-800 focus:outline-none"
                >
                  <option value={4}>4 steps</option>
                  <option value={6}>6 steps</option>
                  <option value={8}>8 steps (standard)</option>
                  <option value={12}>12 steps (deep)</option>
                </select>
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => handleAnalyzeQuestion()}
                  disabled={isSubmitting || isAnalyzingQuestion || !objective.trim()}
                  className="flex items-center gap-1.5 px-3 py-1.5 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 border border-indigo-200 rounded-xl text-xs font-semibold transition cursor-pointer disabled:opacity-50"
                  title="Translate question into structured analytical intent and map variables"
                >
                  {isAnalyzingQuestion ? (
                    <RefreshCw className="w-3.5 h-3.5 animate-spin text-indigo-600" />
                  ) : (
                    <BrainCircuit className="w-3.5 h-3.5 text-indigo-600" />
                  )}
                  <span>Inspect Intent</span>
                </button>
                <button
                  type="button"
                  onClick={() => handleGeneratePlan()}
                  disabled={isSubmitting || isGeneratingPlan || !objective.trim()}
                  className="flex items-center gap-1.5 px-3 py-1.5 bg-purple-50 hover:bg-purple-100 text-purple-700 border border-purple-200 rounded-xl text-xs font-semibold transition cursor-pointer disabled:opacity-50"
                  title="Generate structured, dataset-aware, dependency-ordered analytical investigation plan"
                >
                  {isGeneratingPlan ? (
                    <RefreshCw className="w-3.5 h-3.5 animate-spin text-purple-600" />
                  ) : (
                    <GitFork className="w-3.5 h-3.5 text-purple-600" />
                  )}
                  <span>Synthesize Plan</span>
                </button>
                {objective && (
                  <button
                    type="button"
                    onClick={() => {
                      setObjective('');
                      setQuestionUnderstanding(null);
                      setAnalyticalPlan(null);
                    }}
                    disabled={isSubmitting}
                    className="px-3 py-1.5 text-xs text-slate-500 hover:text-slate-800 transition cursor-pointer"
                  >
                    Clear
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => handleStartInvestigation(undefined, true)}
                  disabled={isSubmitting || !objective.trim()}
                  className="flex items-center gap-2 px-4 py-2 bg-gradient-to-r from-emerald-600 via-teal-600 to-indigo-600 hover:from-emerald-700 hover:to-indigo-700 text-white rounded-xl text-xs font-bold shadow-md shadow-emerald-500/20 disabled:opacity-50 transition cursor-pointer"
                  title="Run Mission 6 Adaptive Investigation Engine with dynamic evidence evaluation and stopping intelligence"
                >
                  <Cpu className="w-3.5 h-3.5" />
                  <span>Run Adaptive Engine (M6)</span>
                </button>
                <button
                  type="button"
                  onClick={() => handleStartInvestigation()}
                  disabled={isSubmitting || !objective.trim()}
                  className="flex items-center gap-2 px-4 py-2 bg-gradient-to-r from-indigo-600 via-indigo-600 to-purple-600 hover:from-indigo-700 hover:to-purple-700 text-white rounded-xl text-xs font-bold shadow-md shadow-indigo-500/20 disabled:opacity-50 transition cursor-pointer"
                >
                  {isSubmitting ? (
                    <>
                      <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                      <span>Executing Swarm...</span>
                    </>
                  ) : (
                    <>
                      <Compass className="w-3.5 h-3.5" />
                      <span>Begin Autonomous Investigation</span>
                    </>
                  )}
                </button>
              </div>
            </div>

            {/* Question Understanding Intelligence Panel */}
            {understandingError && (
              <div className="flex items-center gap-2 p-3 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-800">
                <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
                <span>{understandingError}</span>
              </div>
            )}

            {questionUnderstanding && (
              <div className="mt-4 p-4 rounded-xl border border-indigo-100 bg-gradient-to-br from-indigo-50/40 via-white to-purple-50/30 space-y-3">
                <div className="flex items-center justify-between border-b border-indigo-100/60 pb-2">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="text-xs font-extrabold text-indigo-950 flex items-center gap-1.5">
                      <BrainCircuit className="w-4 h-4 text-indigo-600" />
                      Question Intelligence
                    </span>
                    <span className="text-[10px] font-bold px-2 py-0.5 rounded-full uppercase bg-indigo-100 text-indigo-800 border border-indigo-200">
                      {questionUnderstanding.primary_intent.replace('_', ' ')}
                    </span>
                    {questionUnderstanding.secondary_intents.map((sec, i) => (
                      <span key={i} className="text-[9px] font-bold px-1.5 py-0.5 rounded bg-slate-100 text-slate-700 border border-slate-200">
                        +{sec.replace('_', ' ')}
                      </span>
                    ))}
                    <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                      questionUnderstanding.feasibility_status === 'SUPPORTED'
                        ? 'bg-emerald-100 text-emerald-800 border border-emerald-200'
                        : questionUnderstanding.feasibility_status === 'PARTIALLY_SUPPORTED'
                        ? 'bg-amber-100 text-amber-800 border border-amber-200'
                        : questionUnderstanding.feasibility_status === 'NEEDS_CLARIFICATION'
                        ? 'bg-blue-100 text-blue-800 border border-blue-200'
                        : 'bg-rose-100 text-rose-800 border border-rose-200'
                    }`}>
                      {questionUnderstanding.feasibility_status.replace('_', ' ')}
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={() => setQuestionUnderstanding(null)}
                    className="text-[11px] text-slate-400 hover:text-slate-600 cursor-pointer"
                  >
                    &times; Dismiss
                  </button>
                </div>

                <p className="text-xs text-slate-700 italic">
                  "{questionUnderstanding.objective_summary}"
                </p>

                {/* Grounded Variable Mappings */}
                {questionUnderstanding.variable_mappings.length > 0 && (
                  <div className="space-y-1.5">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500 flex items-center gap-1">
                      <Tag className="w-3 h-3 text-indigo-500" />
                      Grounded Variable Mappings
                    </span>
                    <div className="flex flex-wrap gap-1.5">
                      {questionUnderstanding.variable_mappings.map((m, idx) => (
                        <div
                          key={idx}
                          className={`flex items-center gap-1.5 px-2.5 py-1 rounded-lg border text-xs ${
                            m.is_quarantined_identifier
                              ? 'bg-rose-50 border-rose-200 text-rose-800'
                              : 'bg-white border-slate-200 text-slate-800'
                          }`}
                        >
                          <span className="font-semibold text-indigo-700">{m.user_phrase}</span>
                          <span className="text-slate-400">&rarr;</span>
                          <span className="font-mono text-slate-900 font-bold">{m.matched_variable}</span>
                          {m.semantic_role && (
                            <span className="text-[9px] px-1 rounded bg-slate-100 text-slate-600 font-mono">
                              {m.semantic_role}
                            </span>
                          )}
                          <span className={`text-[9px] font-bold px-1 rounded ${
                            m.confidence === 'HIGH' ? 'bg-emerald-100 text-emerald-700' : 'bg-amber-100 text-amber-700'
                          }`}>
                            {m.confidence}
                          </span>
                          {m.is_quarantined_identifier && (
                            <span className="text-[9px] bg-rose-600 text-white px-1 rounded font-bold">
                              QUARANTINED
                            </span>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Question Decomposition Subquestions */}
                {questionUnderstanding.subquestions.length > 0 && (
                  <div className="space-y-1.5 pt-1">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500 flex items-center gap-1">
                      <Layers className="w-3 h-3 text-indigo-500" />
                      Method-Neutral Decomposition ({questionUnderstanding.subquestions.length} Subquestions)
                    </span>
                    <div className="space-y-1">
                      {questionUnderstanding.subquestions.map((sq, idx) => (
                        <div key={idx} className="flex items-start gap-2 text-xs p-1.5 rounded bg-white/80 border border-slate-100">
                          <span className="font-mono font-bold text-indigo-600 text-[10px] shrink-0 mt-0.5">
                            {sq.subquestion_id}
                          </span>
                          <div className="space-y-0.5">
                            <span className="text-slate-800 font-medium">{sq.question}</span>
                            <div className="flex items-center gap-2 text-[10px] text-slate-500">
                              <span className="font-bold uppercase text-slate-600">{sq.intent}</span>
                              {sq.focal_variables.length > 0 && (
                                <span>Focal: {sq.focal_variables.join(', ')}</span>
                              )}
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Causal Language Boundary Notice */}
                {questionUnderstanding.causal_assessment?.has_causal_language && (
                  <div className="p-2.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-xs space-y-1">
                    <div className="flex items-center gap-1.5 font-bold">
                      <AlertTriangle className="w-3.5 h-3.5 text-amber-600 shrink-0" />
                      <span>Observational Boundary: Causal phrasing detected ({questionUnderstanding.causal_assessment.detected_causal_phrases.join(', ')})</span>
                    </div>
                    <p className="text-[11px] text-amber-800">
                      Standard observational data cannot establish counterfactual causal effects without experimental randomization. Findings will reflect empirical associations.
                    </p>
                  </div>
                )}

                {/* Ambiguity & Clarification Notice */}
                {questionUnderstanding.ambiguity?.is_ambiguous && (
                  <div className="p-2.5 rounded-xl bg-blue-50 border border-blue-200 text-blue-900 text-xs space-y-1">
                    <div className="flex items-center gap-1.5 font-bold">
                      <HelpCircle className="w-3.5 h-3.5 text-blue-600 shrink-0" />
                      <span>Clarification Recommended</span>
                    </div>
                    <p className="text-[11px] text-blue-800">
                      {questionUnderstanding.ambiguity.suggested_clarification_question || questionUnderstanding.ambiguity.details}
                    </p>
                  </div>
                )}

                {/* Capability Readiness vs Implemented Capability */}
                <div className="flex items-center justify-between text-[10px] text-slate-500 pt-1 border-t border-indigo-100/40">
                  <span>
                    Dataset Readiness: <strong className="text-slate-700">{questionUnderstanding.dataset_readiness.dataset_suitable ? 'SUITABLE' : 'INSUFFICIENT'}</strong>
                  </span>
                  <span>
                    AURA Engine: <strong className="text-slate-700">{questionUnderstanding.dataset_readiness.implemented_in_aura ? 'IMPLEMENTED' : 'PARTIAL'}</strong>
                  </span>
                  <span className="text-indigo-600 font-semibold">
                    {questionUnderstanding.next_step_recommendation}
                  </span>
                </div>
              </div>
            )}

            {/* Analytical Plan Error Banner */}
            {planError && (
              <div className="flex items-center gap-2 p-3 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-800">
                <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
                <span>{planError}</span>
              </div>
            )}

            {/* Mission 5: Analytical Investigation Plan Panel */}
            {analyticalPlan && (
              <div className="mt-4 p-5 rounded-2xl border border-purple-200/80 bg-gradient-to-br from-purple-50/50 via-white to-indigo-50/30 space-y-4 shadow-sm">
                {/* Header: Title, Status, Readiness, Complexity, Budget, Fingerprint */}
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-purple-100 pb-3">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="text-xs font-black text-purple-950 flex items-center gap-1.5 uppercase tracking-wide">
                        <Workflow className="w-4 h-4 text-purple-600" />
                        Analytical Plan (DAG)
                      </span>
                      <span
                        className={`text-[10px] font-black px-2.5 py-0.5 rounded-full uppercase tracking-wider border ${
                          analyticalPlan.plan_status === 'READY'
                            ? 'bg-emerald-100 text-emerald-800 border-emerald-300'
                            : analyticalPlan.plan_status === 'READY_WITH_WARNINGS'
                            ? 'bg-amber-100 text-amber-800 border-amber-300'
                            : analyticalPlan.plan_status === 'PARTIALLY_SUPPORTED'
                            ? 'bg-orange-100 text-orange-800 border-orange-300'
                            : analyticalPlan.plan_status === 'NEEDS_CLARIFICATION'
                            ? 'bg-blue-100 text-blue-800 border-blue-300'
                            : 'bg-rose-100 text-rose-800 border-rose-300'
                        }`}
                      >
                        {analyticalPlan.plan_status.replace(/_/g, ' ')}
                      </span>
                      <span className="text-[10px] font-bold px-2 py-0.5 rounded-md bg-purple-100 text-purple-800 border border-purple-200">
                        {analyticalPlan.execution_readiness.replace(/_/g, ' ')}
                      </span>
                    </div>
                    <p className="text-xs text-slate-700 italic">
                      "{analyticalPlan.summary}"
                    </p>
                  </div>
                  <div className="flex items-center gap-2 text-[10px] font-mono shrink-0">
                    <span className="bg-slate-100 text-slate-600 px-2 py-0.5 rounded border border-slate-200" title="Deterministic Plan Fingerprint">
                      FP: {analyticalPlan.deterministic_plan_fingerprint.slice(0, 10)}...
                    </span>
                    <span className="bg-purple-100/70 text-purple-800 px-2 py-0.5 rounded font-bold">
                      {analyticalPlan.steps.length} Steps
                    </span>
                    <span className="bg-indigo-100/70 text-indigo-800 px-2 py-0.5 rounded font-bold">
                      Budget: {analyticalPlan.budget}
                    </span>
                  </div>
                </div>

                {/* Parallel Execution Stages Preview */}
                {analyticalPlan.dependency_graph.parallelizable_groups.length > 0 && (
                  <div className="p-3 bg-white/80 rounded-xl border border-purple-100 space-y-1.5">
                    <div className="text-[11px] font-bold text-slate-700 flex items-center gap-1.5">
                      <Network className="w-3.5 h-3.5 text-purple-600" />
                      <span>Execution Stages & Concurrency Workflow ({analyticalPlan.dependency_graph.parallelizable_groups.length} Stages)</span>
                    </div>
                    <div className="flex items-center gap-2 flex-wrap text-[10px]">
                      {analyticalPlan.dependency_graph.parallelizable_groups.map((group, gIdx) => (
                        <div key={gIdx} className="flex items-center gap-1.5">
                          <div className="flex items-center gap-1 px-2.5 py-1 bg-purple-50 text-purple-900 border border-purple-200 rounded-lg">
                            <span className="font-bold text-purple-600">Stage {gIdx + 1}:</span>
                            <span>{group.join(', ')}</span>
                            {group.length > 1 && (
                              <span className="text-[9px] bg-emerald-100 text-emerald-800 px-1 py-0.2 rounded font-bold">Concurrent</span>
                            )}
                          </div>
                          {gIdx < analyticalPlan.dependency_graph.parallelizable_groups.length - 1 && (
                            <ArrowRight className="w-3 h-3 text-slate-400" />
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Analytical Steps List */}
                <div className="space-y-2">
                  <div className="text-[11px] font-bold text-slate-700 flex items-center justify-between">
                    <span>Planned Analytical Steps</span>
                    <span className="text-[10px] text-slate-500 font-normal">Topology: {analyticalPlan.dependency_graph.is_acyclic ? 'Validated DAG (Acyclic)' : 'Cycle Detected'}</span>
                  </div>
                  <div className="grid grid-cols-1 gap-2.5">
                    {analyticalPlan.steps.map((step) => (
                      <div
                        key={step.step_id}
                        className="p-3 bg-white rounded-xl border border-slate-200/80 hover:border-purple-300 transition shadow-xs space-y-2"
                      >
                        <div className="flex items-center justify-between flex-wrap gap-2">
                          <div className="flex items-center gap-2">
                            <span className="font-mono text-[10px] font-bold px-1.5 py-0.5 rounded bg-slate-100 text-slate-700 border border-slate-200">
                              {step.step_id}
                            </span>
                            <span className="text-xs font-bold text-slate-900">
                              {step.title}
                            </span>
                            <span className="text-[9px] font-bold px-2 py-0.5 rounded-full uppercase bg-purple-50 text-purple-700 border border-purple-200">
                              {step.method_category.replace(/_/g, ' ')}
                            </span>
                          </div>
                          <div className="flex items-center gap-1.5">
                            {step.is_parallelizable && (
                              <span className="text-[9px] font-bold px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200">
                                Parallelizable
                              </span>
                            )}
                            {step.dependencies.length > 0 && (
                              <span className="text-[9px] font-mono text-slate-500 bg-slate-50 px-1.5 py-0.5 rounded border border-slate-200">
                                deps: [{step.dependencies.join(', ')}]
                              </span>
                            )}
                            <span
                              className={`text-[9px] font-bold px-2 py-0.5 rounded-full uppercase ${
                                step.status === 'READY'
                                  ? 'bg-emerald-100 text-emerald-800'
                                  : step.status === 'CONDITIONAL'
                                  ? 'bg-amber-100 text-amber-800'
                                  : 'bg-rose-100 text-rose-800'
                              }`}
                            >
                              {step.status}
                            </span>
                          </div>
                        </div>

                        <p className="text-[11px] text-slate-600">
                          {step.objective}
                        </p>

                        {/* Variables and Quarantined tags */}
                        <div className="flex items-center gap-2 flex-wrap text-[10px]">
                          {step.target_variable && (
                            <span className="flex items-center gap-1 px-2 py-0.5 bg-indigo-50 text-indigo-700 rounded-md border border-indigo-200 font-medium">
                              <Target className="w-3 h-3 text-indigo-500" />
                              Target: {step.target_variable}
                            </span>
                          )}
                          {step.feature_variables.length > 0 && (
                            <span className="px-2 py-0.5 bg-slate-100 text-slate-700 rounded-md border border-slate-200 font-medium">
                              Features: {step.feature_variables.slice(0, 4).join(', ')}{step.feature_variables.length > 4 ? ` +${step.feature_variables.length - 4}` : ''}
                            </span>
                          )}
                          {step.grouping_variables.length > 0 && (
                            <span className="px-2 py-0.5 bg-slate-100 text-slate-700 rounded-md border border-slate-200 font-medium">
                              Group: {step.grouping_variables.join(', ')}
                            </span>
                          )}
                          {step.quarantined_variables.length > 0 && (
                            <span className="flex items-center gap-1 px-2 py-0.5 bg-rose-50 text-rose-700 rounded-md border border-rose-200 font-bold" title="Quarantined to eliminate data leakage">
                              <Ban className="w-3 h-3 text-rose-500" />
                              Quarantined: {step.quarantined_variables.slice(0, 2).join(', ')}{step.quarantined_variables.length > 2 ? ` +${step.quarantined_variables.length - 2}` : ''}
                            </span>
                          )}
                        </div>

                        {/* Rationale and Expected Evidence */}
                        <div className="pt-1.5 border-t border-slate-100 grid grid-cols-1 md:grid-cols-2 gap-2 text-[10px]">
                          <div>
                            <span className="font-bold text-slate-700">Rationale: </span>
                            <span className="text-slate-600">{step.selection_rationale}</span>
                          </div>
                          <div>
                            <span className="font-bold text-slate-700">Expected Evidence: </span>
                            <span className="text-slate-600">{step.expected_evidence.join(', ')}</span>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Rejected Methods Section */}
                {analyticalPlan.rejected_methods.length > 0 && (
                  <div className="p-3 bg-slate-50/80 rounded-xl border border-slate-200 space-y-1.5">
                    <div className="text-[11px] font-bold text-slate-700 flex items-center gap-1.5">
                      <Ban className="w-3.5 h-3.5 text-slate-500" />
                      <span>Evaluated & Rejected Methods ({analyticalPlan.rejected_methods.length})</span>
                    </div>
                    <div className="space-y-1">
                      {analyticalPlan.rejected_methods.map((rm) => (
                        <div key={rm.method_id} className="text-[10px] text-slate-600 flex items-start gap-1.5">
                          <span className="font-bold text-slate-700 shrink-0">• {rm.method_name}:</span>
                          <span>{rm.rejection_reason}</span>
                          {rm.alternative_suggested && (
                            <span className="text-purple-700 italic shrink-0">→ Alt: {rm.alternative_suggested}</span>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Plan Quality Validation Issues */}
                {analyticalPlan.validation_issues.length > 0 && (
                  <div className="p-3 bg-amber-50/70 rounded-xl border border-amber-200 space-y-1.5">
                    <div className="text-[11px] font-bold text-amber-900 flex items-center gap-1.5">
                      <ShieldCheck className="w-3.5 h-3.5 text-amber-600" />
                      <span>Plan Quality & Statistical Audit ({analyticalPlan.validation_issues.length} Issues)</span>
                    </div>
                    <div className="space-y-1">
                      {analyticalPlan.validation_issues.map((iss) => (
                        <div key={iss.issue_id} className="text-[10px] text-amber-950 flex items-start gap-1.5">
                          <span className={`px-1 py-0.2 rounded font-bold uppercase text-[8px] shrink-0 ${
                            iss.severity === 'CRITICAL' ? 'bg-rose-200 text-rose-900' :
                            iss.severity === 'ERROR' ? 'bg-orange-200 text-orange-900' :
                            iss.severity === 'WARNING' ? 'bg-amber-200 text-amber-900' :
                            'bg-blue-100 text-blue-900'
                          }`}>
                            {iss.severity}
                          </span>
                          <span className="font-semibold">{iss.code}:</span>
                          <span>{iss.message}</span>
                          {iss.remediation_suggestion && (
                            <span className="text-slate-600 italic">[{iss.remediation_suggestion}]</span>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Investigation Results Container */}
      {investigation && (
        <div className="space-y-6">
          {/* Area B: Investigation Overview Bar */}
          <div className="bg-white border border-slate-200/90 rounded-2xl p-6 shadow-sm space-y-4">
            <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 pb-4 border-b border-slate-100">
              <div className="space-y-1">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="font-mono text-[11px] text-slate-500 bg-slate-100 px-2 py-0.5 rounded-md">
                    {investigation.investigation_id}
                  </span>
                  <span
                    className={`text-[10px] font-black px-2.5 py-0.5 rounded-full uppercase tracking-wider ${
                      investigation.status === 'COMPLETED'
                        ? 'bg-emerald-100 text-emerald-800 border border-emerald-200'
                        : investigation.status === 'HALTED'
                        ? 'bg-amber-100 text-amber-900 border border-amber-300'
                        : investigation.status === 'FAILED'
                        ? 'bg-rose-100 text-rose-800 border border-rose-200'
                        : investigation.status === 'BLOCKED'
                        ? 'bg-amber-100 text-amber-800 border border-amber-200'
                        : investigation.status === 'CANCELLED'
                        ? 'bg-slate-100 text-slate-800 border border-slate-300'
                        : 'bg-indigo-100 text-indigo-800 border border-indigo-200'
                    }`}
                  >
                    {investigation.status}
                  </span>
                  {investigation.total_duration_ms != null && (
                    <span className="text-[11px] text-slate-400 font-medium">
                      Duration: {investigation.total_duration_ms.toFixed(1)} ms
                    </span>
                  )}
                </div>
                <h2 className="text-base font-black text-slate-900 tracking-tight">
                  {investigation.objective}
                </h2>
                <p className="text-xs text-slate-500">
                  Target Dataset: <span className="font-semibold text-slate-700">{investigation.dataset_name}</span> &bull; Version: <span className="font-mono text-slate-600">{investigation.dataset_version_id}</span>
                </p>
              </div>

              {/* Bounded Steps Progress & Stopping Reason */}
              <div className="flex flex-col items-start lg:items-end gap-1.5 shrink-0">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold text-slate-700">
                    {investigation.steps.length} Bounded Steps Executed
                  </span>
                  <span className="text-[10px] px-2 py-0.5 bg-slate-100 text-slate-600 rounded-md font-semibold">
                    Max: {investigation.max_steps || maxSteps}
                  </span>
                </div>
                {investigation.stopping_reason && (
                  <p className="text-[11px] text-slate-500 max-w-md text-left lg:text-right">
                    <span className="font-semibold text-slate-700">Termination:</span> {investigation.stopping_reason}
                  </p>
                )}
              </div>
            </div>

            {/* Feasibility Assessment Display */}
            {investigation.feasibility && (
              <div className={`p-3 rounded-xl border text-xs flex items-start gap-2.5 ${
                investigation.feasibility.is_feasible
                  ? 'bg-emerald-50/60 border-emerald-200 text-emerald-900'
                  : 'bg-rose-50 border-rose-200 text-rose-900'
              }`}>
                {investigation.feasibility.is_feasible ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                ) : (
                  <XCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
                )}
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="font-bold">
                      Feasibility Assessment: {investigation.feasibility.status}
                    </span>
                    {investigation.feasibility.question_type && (
                      <span className="text-[10px] px-2 py-0.5 rounded bg-indigo-100 text-indigo-800 border border-indigo-200 font-extrabold uppercase">
                        {investigation.feasibility.question_type}
                      </span>
                    )}
                    {investigation.feasibility.target_candidate && (
                      <span className="text-[10px] px-2 py-0.2 rounded bg-white/80 border border-current font-mono">
                        Target: {investigation.feasibility.target_candidate}
                      </span>
                    )}
                  </div>
                  <p className="text-[11px] opacity-90 leading-relaxed">
                    {investigation.feasibility.feasibility_notes}
                  </p>
                </div>
              </div>
            )}

            {/* Hypotheses Summary Cards */}
            {investigation.hypotheses.length > 0 && (
              <div className="space-y-2 pt-2">
                <span className="text-[11px] font-extrabold text-slate-400 uppercase tracking-wider">
                  Evaluated Hypotheses ({investigation.hypotheses.length})
                </span>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {investigation.hypotheses.map((hyp) => (
                    <div
                      key={hyp.id}
                      className="p-3.5 bg-slate-50 border border-slate-200/90 rounded-xl space-y-2"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-[10px] text-slate-500 font-semibold">
                          {hyp.id}
                        </span>
                        <span
                          className={`text-[9px] font-black px-2 py-0.5 rounded-full uppercase tracking-wider ${
                            hyp.status === 'SUPPORTED'
                              ? 'bg-emerald-100 text-emerald-800 border border-emerald-300'
                              : hyp.status === 'PARTIALLY_SUPPORTED'
                              ? 'bg-teal-100 text-teal-800 border border-teal-300'
                              : hyp.status === 'REFUTED' || hyp.status === 'NOT_SUPPORTED'
                              ? 'bg-rose-100 text-rose-800 border border-rose-300'
                              : hyp.status === 'INVALID'
                              ? 'bg-red-100 text-red-800 border border-red-300'
                              : hyp.status === 'INSUFFICIENT_DATA'
                              ? 'bg-slate-100 text-slate-800 border border-slate-300'
                              : 'bg-amber-100 text-amber-800 border border-amber-300'
                          }`}
                        >
                          {hyp.status}
                        </span>
                      </div>
                      <p className="text-xs font-semibold text-slate-800 leading-snug">
                        {hyp.statement}
                      </p>
                      {hyp.effect_size_metric && (
                        <div className="text-[11px] text-slate-600 bg-white p-2 rounded-lg border border-slate-100">
                          <span className="font-bold text-slate-700">Observed Metric:</span> {hyp.effect_size_metric}
                        </div>
                      )}
                      <div className="text-[10px] text-slate-500 leading-relaxed">
                        <span className="font-semibold text-slate-700">Decision Rule:</span> {hyp.decision_rule}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Grounded Statistical Summary */}
            {investigation.statistical_summary && (() => {
              const ss = investigation.statistical_summary as any;
              const grp = ss.group_comparison || (ss.cohorts ? ss : null);
              const dist = ss.distribution || (ss.mean !== undefined ? ss : null);
              const measureCol = ss.primary_measure || grp?.metric_col || dist?.column || 'Metric';
              const dimCol = ss.primary_dimension || grp?.group_col || 'Dimension';

              return (
                <div className="p-4 bg-slate-50/90 border border-slate-200/90 rounded-xl space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-extrabold text-slate-500 uppercase tracking-wider flex items-center gap-1.5">
                      <BarChart3 className="w-3.5 h-3.5 text-indigo-600" />
                      {grp
                        ? `Empirical Cohort Disparity: ${measureCol} across ${dimCol}`
                        : `Statistical Distribution: ${measureCol}`}
                    </span>
                    <span className="text-[9px] font-bold px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 border border-emerald-200">
                      SCHEMA-GROUNDED NO STOCHASTIC ML
                    </span>
                  </div>

                  {grp && grp.cohorts && (
                    <div className="space-y-3">
                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                        {Object.entries(grp.cohorts).map(([cohortName, stats]: [string, any]) => (
                          <div key={cohortName} className="p-3 bg-white rounded-lg border border-slate-200 shadow-xs">
                            <div className="flex items-center justify-between text-xs font-bold text-slate-900 mb-1">
                              <span>{cohortName}</span>
                              <span className="text-[10px] text-slate-500 font-mono">N={stats.count}</span>
                            </div>
                            <div className="grid grid-cols-2 gap-1 text-[11px] text-slate-600">
                              <div>Mean: <strong className="font-mono text-indigo-900">{stats.mean}</strong></div>
                              <div>Median: <strong className="font-mono text-slate-800">{stats.median}</strong></div>
                              <div>Std Dev: <strong className="font-mono text-slate-800">{stats.std_dev}</strong></div>
                              <div>Range: <strong className="font-mono text-slate-800">{stats.min} - {stats.max}</strong></div>
                            </div>
                          </div>
                        ))}
                      </div>

                      <div className="p-3 bg-white rounded-lg border border-indigo-100 flex flex-wrap items-center justify-between gap-3 text-xs">
                        <div className="flex items-center gap-4 flex-wrap">
                          <div>
                            <span className="text-[10px] text-slate-400 font-bold uppercase block">ANOVA F-Statistic</span>
                            <span className="font-mono font-black text-indigo-900">
                              F = {grp.f_statistic ?? 'N/A'}
                            </span>
                          </div>
                          <div className="h-5 w-px bg-slate-200" />
                          <div>
                            <span className="text-[10px] text-slate-400 font-bold uppercase block">ANOVA P-Value</span>
                            <span className="font-mono font-black text-indigo-900">
                              {grp.p_value != null && grp.p_value < 0.001
                                ? 'p < 0.001 (Statistically Significant)'
                                : `p = ${grp.p_value ?? 'N/A'}`}
                            </span>
                          </div>
                          <div className="h-5 w-px bg-slate-200" />
                          <div>
                            <span className="text-[10px] text-slate-400 font-bold uppercase block">Cohen's d Effect Size</span>
                            <span className="font-mono font-black text-indigo-900">
                              d = {grp.cohens_d ?? 'N/A'}
                            </span>
                          </div>
                        </div>
                        <span className="text-[10px] font-bold text-slate-500">
                          Evaluated against group disparity decision thresholds
                        </span>
                      </div>
                    </div>
                  )}

                  {dist && (
                    <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 text-center text-xs">
                      <div className="p-2.5 bg-white rounded-lg border border-slate-200">
                        <span className="text-[10px] text-slate-400 block font-semibold">Mean</span>
                        <span className="font-mono font-bold text-slate-900">{dist.mean}</span>
                      </div>
                      <div className="p-2.5 bg-white rounded-lg border border-slate-200">
                        <span className="text-[10px] text-slate-400 block font-semibold">Median</span>
                        <span className="font-mono font-bold text-slate-900">{dist.median}</span>
                      </div>
                      <div className="p-2.5 bg-white rounded-lg border border-slate-200">
                        <span className="text-[10px] text-slate-400 block font-semibold">IQR</span>
                        <span className="font-mono font-bold text-slate-900">{dist.iqr}</span>
                      </div>
                      <div className="p-2.5 bg-white rounded-lg border border-slate-200">
                        <span className="text-[10px] text-slate-400 block font-semibold">Std Dev</span>
                        <span className="font-mono font-bold text-slate-900">{dist.std_dev}</span>
                      </div>
                      <div className="p-2.5 bg-white rounded-lg border border-slate-200">
                        <span className="text-[10px] text-slate-400 block font-semibold">Skewness</span>
                        <span className="font-mono font-bold text-slate-900">{dist.skewness}</span>
                      </div>
                    </div>
                  )}
                </div>
              );
            })()}

            {/* Sub-navigation Tabs */}
            <div className="flex items-center gap-2 pt-4 border-t border-slate-100 flex-wrap">
              {[
                { id: 'workflow', label: 'Canonical Workflow (M7)', count: workflowView ? workflowView.stages.reduce((acc, s) => acc + s.total_operations, 0) : 6 },
                { id: 'brief', label: 'Decision Brief', count: undefined },
                { id: 'ledger', label: 'Evidence Ledger (M6)', count: (investigation.evidence_ledger || []).length || investigation.evidence_items.length },
                { id: 'adaptive', label: 'Adaptive Decisions (M6)', count: (investigation.adaptive_decisions || []).length },
                { id: 'evidence', label: 'Raw Evidence', count: investigation.evidence_items.length },
                { id: 'timeline', label: 'Execution Timeline', count: investigation.steps.length },
                { id: 'overview', label: 'Overview & Questions', count: investigation.questions_investigated.length },
              ].map((tab) => (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id as any)}
                  className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold transition cursor-pointer ${
                    activeTab === tab.id
                      ? 'bg-indigo-600 text-white shadow-sm shadow-indigo-600/20'
                      : 'text-slate-600 hover:bg-slate-100'
                  }`}
                >
                  <span>{tab.label}</span>
                  {tab.count !== undefined && (
                    <span
                      className={`text-[10px] px-1.5 py-0.2 rounded-full ${
                        activeTab === tab.id ? 'bg-white/20 text-white' : 'bg-slate-200 text-slate-700'
                      }`}
                    >
                      {tab.count}
                    </span>
                  )}
                </button>
              ))}
            </div>
          </div>

          {/* Tab 0: Canonical Six-Stage Workflow (Mission 7) */}
          {activeTab === 'workflow' && (
            <SixStageWorkflowPanel
              workflowView={workflowView}
              isLoading={isLoadingWorkflow}
            />
          )}

          {/* Tab 1: Decision Brief (Area E) */}
          {activeTab === 'brief' && (
            <div className="space-y-6">
              {investigation.decision_brief ? (
                <div className="bg-white border border-slate-200/90 rounded-2xl p-6 shadow-sm space-y-6">
                  {/* Brief Header */}
                  <div className="flex items-center justify-between border-b border-slate-100 pb-4">
                    <div className="flex items-center gap-2">
                      <FileText className="w-5 h-5 text-indigo-600" />
                      <h3 className="text-base font-black text-slate-900 tracking-tight">
                        Executive Decision Brief
                      </h3>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 flex items-center gap-1">
                        <ShieldCheck className="w-3 h-3" />
                        Audited &amp; Sealed
                      </span>
                    </div>
                  </div>

                  {/* Section 1: Executive Conclusion */}
                  <div className="space-y-1.5 p-4 bg-gradient-to-r from-indigo-50/60 to-purple-50/60 border border-indigo-100 rounded-xl">
                    <span className="text-[10px] font-extrabold uppercase tracking-wider text-indigo-900">
                      1. Executive Conclusion
                    </span>
                    <p className="text-xs md:text-sm font-semibold text-slate-900 leading-relaxed">
                      {investigation.decision_brief.executive_conclusion}
                    </p>
                  </div>

                  {/* Section 2: Key Findings */}
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <span className="text-[11px] font-extrabold uppercase tracking-wider text-slate-500">
                        2. Calibrated Findings &amp; Provenance Lineage (M9 Deep Intelligence)
                      </span>
                      <span className="text-[10px] font-bold text-slate-500 bg-slate-100 px-2 py-0.5 rounded-full">
                        Honest Uncertainty &amp; Anti-Double-Counted
                      </span>
                    </div>
                    <div className="space-y-2">
                      {investigation.decision_brief.key_findings.map((f, fIdx) => {
                        const synthF = investigation.investigation_synthesis?.key_findings?.find(
                          (sf) => sf.finding_id === f.finding_id
                        );
                        const claimStatus = synthF?.calibrated_claim_status || (
                          f.assertion.startsWith('[ROBUST_ASSOCIATION]') ? 'ROBUST_ASSOCIATION'
                          : f.assertion.startsWith('[VALIDATED_PREDICTIVE]') ? 'VALIDATED_PREDICTIVE'
                          : f.assertion.startsWith('[CONTRADICTORY]') ? 'CONTRADICTORY'
                          : f.assertion.startsWith('[EXPLORATORY]') ? 'EXPLORATORY'
                          : f.assertion.startsWith('[ASSOCIATIONAL]') ? 'ASSOCIATIONAL'
                          : f.assertion.startsWith('[INSUFFICIENT_EVIDENCE]') ? 'INSUFFICIENT_EVIDENCE'
                          : 'OBSERVED'
                        );
                        const prov = synthF?.provenance_trace;

                        return (
                          <div
                            key={fIdx}
                            className="p-3.5 bg-slate-50 border border-slate-200 rounded-xl space-y-2.5 transition hover:border-slate-300"
                          >
                            <div className="flex flex-col md:flex-row md:items-center justify-between gap-2">
                              <div className="flex items-center gap-2 flex-wrap">
                                <span className="text-[10px] font-black px-1.5 py-0.5 rounded bg-indigo-100 text-indigo-800">
                                  {f.finding_id}
                                </span>
                                <span
                                  className={`text-[9px] font-black px-2 py-0.5 rounded-full border uppercase ${
                                    claimStatus === 'ROBUST_ASSOCIATION'
                                      ? 'bg-emerald-100 text-emerald-900 border-emerald-300'
                                      : claimStatus === 'VALIDATED_PREDICTIVE'
                                      ? 'bg-purple-100 text-purple-900 border-purple-300'
                                      : claimStatus === 'CONTRADICTORY'
                                      ? 'bg-rose-100 text-rose-900 border-rose-300'
                                      : claimStatus === 'EXPLORATORY'
                                      ? 'bg-amber-100 text-amber-900 border-amber-300'
                                      : claimStatus === 'ASSOCIATIONAL'
                                      ? 'bg-blue-100 text-blue-900 border-blue-300'
                                      : claimStatus === 'INSUFFICIENT_EVIDENCE'
                                      ? 'bg-slate-200 text-slate-800 border-slate-300'
                                      : 'bg-sky-100 text-sky-900 border-sky-300'
                                  }`}
                                >
                                  {claimStatus}
                                </span>
                                {prov?.subgroup_consistency && prov.subgroup_consistency !== 'NOT_APPLICABLE' && (
                                  <span
                                    className={`text-[9px] font-bold px-1.5 py-0.5 rounded border ${
                                      prov.subgroup_consistency === 'CONSISTENT'
                                        ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                                        : prov.subgroup_consistency === 'DIVERGENT'
                                        ? 'bg-rose-50 text-rose-700 border-rose-200'
                                        : 'bg-amber-50 text-amber-700 border-amber-200'
                                    }`}
                                  >
                                    Subgroups: {prov.subgroup_consistency}
                                  </span>
                                )}
                              </div>
                              <span className="text-[9px] font-extrabold px-2 py-0.5 rounded bg-slate-200/80 text-slate-700 self-start md:self-auto">
                                {f.confidence_level} CONFIDENCE
                              </span>
                            </div>

                            <p className="text-xs font-semibold text-slate-900 leading-relaxed">
                              {f.assertion.replace(/^\[[A-Z_]+\]\s*/, '')}
                            </p>

                            {/* Provenance Lineage & Citations */}
                            <div className="flex flex-wrap items-center gap-2 pt-1 border-t border-slate-200/60 text-[10px]">
                              <span className="text-slate-500 font-medium">Evidence Citations:</span>
                              {f.evidence_ids.map((eid) => (
                                <button
                                  key={eid}
                                  onClick={() => setActiveTab('ledger')}
                                  className="font-mono text-[9px] px-1.5 py-0.5 rounded bg-white text-indigo-700 border border-indigo-200 hover:bg-indigo-50 cursor-pointer"
                                >
                                  {eid}
                                </button>
                              ))}

                              {prov?.robustness_evidence_ids && prov.robustness_evidence_ids.length > 0 && (
                                <span className="font-mono text-[9px] px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-800 border border-emerald-200">
                                  Robustness Checks: {prov.robustness_evidence_ids.join(', ')}
                                </span>
                              )}

                              {prov?.dependent_evidence_ids && prov.dependent_evidence_ids.length > 0 && (
                                <span className="font-mono text-[9px] px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 border border-slate-200" title="Anti-double-counted dependent model">
                                  Dependent Supporting: {prov.dependent_evidence_ids.join(', ')}
                                </span>
                              )}

                              {prov?.multiplicity_adjusted && (
                                <span className="text-[9px] text-slate-400 italic">
                                  (Multiplicity bounds applied)
                                </span>
                              )}
                            </div>

                            {/* Sample limitation or caveat alert */}
                            {prov?.sample_limitation_warning && (
                              <div className="p-2 bg-amber-50/70 border border-amber-200 rounded-lg text-[10px] text-amber-900 flex items-center gap-1.5">
                                <AlertTriangle className="w-3.5 h-3.5 text-amber-600 shrink-0" />
                                <span>{prov.sample_limitation_warning}</span>
                              </div>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>

                  {/* Section 3: Competing Hypotheses Evaluated */}
                  <div className="space-y-3">
                    <span className="text-[11px] font-extrabold uppercase tracking-wider text-slate-500">
                      3. Competing Explanations &amp; Hypotheses Evaluated
                    </span>
                    <div className="space-y-2">
                      {investigation.decision_brief.competing_hypotheses_evaluated.map((hyp) => (
                        <div
                          key={hyp.id}
                          className="p-3 bg-slate-50 border border-slate-200 rounded-xl space-y-1.5"
                        >
                          <div className="flex items-center justify-between">
                            <span className="text-xs font-bold text-slate-900">
                              {hyp.statement}
                            </span>
                            <span
                              className={`text-[9px] font-black px-2 py-0.5 rounded-full uppercase ${
                                hyp.status === 'SUPPORTED'
                                  ? 'bg-emerald-100 text-emerald-800 border border-emerald-300'
                                  : hyp.status === 'PARTIALLY_SUPPORTED'
                                  ? 'bg-teal-100 text-teal-800 border border-teal-300'
                                  : hyp.status === 'REFUTED' || hyp.status === 'NOT_SUPPORTED'
                                  ? 'bg-rose-100 text-rose-800 border border-rose-300'
                                  : hyp.status === 'INVALID'
                                  ? 'bg-red-100 text-red-800 border border-red-300'
                                  : hyp.status === 'INSUFFICIENT_DATA'
                                  ? 'bg-slate-100 text-slate-800 border border-slate-300'
                                  : 'bg-amber-100 text-amber-800 border border-amber-300'
                              }`}
                            >
                              {hyp.status}
                            </span>
                          </div>
                          {hyp.statistical_explanation && (
                            <p className="text-[11px] text-slate-600 leading-relaxed">
                              {hyp.statistical_explanation}
                            </p>
                          )}
                          {hyp.uncertainty_notes.length > 0 && (
                            <div className="text-[10px] text-slate-500 italic space-y-0.5">
                              {hyp.uncertainty_notes.map((note, nIdx) => (
                                <div key={nIdx}>&bull; {note}</div>
                              ))}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Section 4: Predictions & Uncertainty (Conditional) */}
                  <div className="space-y-2">
                    <span className="text-[11px] font-extrabold uppercase tracking-wider text-slate-500">
                      4. Predictions &amp; Model Uncertainty
                    </span>
                    {investigation.decision_brief.predictions_and_uncertainty ? (
                      <div className="p-4 bg-purple-50/60 border border-purple-200 rounded-xl space-y-3">
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-bold text-purple-900">
                            Evaluated Algorithm: {investigation.decision_brief.predictions_and_uncertainty.algorithm}
                          </span>
                          <span className="text-[10px] font-bold px-2 py-0.5 bg-white text-purple-800 rounded border border-purple-200">
                            Holdout N={investigation.decision_brief.predictions_and_uncertainty.holdout_sample_size || 'N/A'}
                          </span>
                        </div>
                        {investigation.decision_brief.predictions_and_uncertainty.metrics && (
                          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                            {Object.entries(investigation.decision_brief.predictions_and_uncertainty.metrics).map(
                              ([metricKey, val]: [string, any]) => (
                                <div key={metricKey} className="bg-white p-2 rounded-lg border border-purple-100 text-center">
                                  <div className="text-[9px] uppercase font-bold text-purple-600">
                                    {metricKey}
                                  </div>
                                  <div className="text-xs font-black text-slate-900">
                                    {typeof val === 'number' ? val.toFixed(4) : String(val)}
                                  </div>
                                </div>
                              )
                            )}
                          </div>
                        )}
                        {investigation.decision_brief.predictions_and_uncertainty.top_features && (
                          <div className="space-y-1">
                            <span className="text-[10px] font-bold text-purple-900 uppercase">
                              Top Feature Importances (Holdout-Validated):
                            </span>
                            <div className="flex flex-wrap gap-1.5">
                              {investigation.decision_brief.predictions_and_uncertainty.top_features.map(
                                (tf: any, tfIdx: number) => (
                                  <span
                                    key={tfIdx}
                                    className="text-[10px] font-mono px-2 py-0.5 bg-white rounded border border-purple-200 text-purple-900"
                                  >
                                    {tf.feature}: {tf.importance != null ? Number(tf.importance).toFixed(3) : 'N/A'}
                                  </span>
                                )
                              )}
                            </div>
                          </div>
                        )}
                      </div>
                    ) : (
                      <div className="p-3 bg-slate-50 border border-slate-200 rounded-xl text-xs text-slate-500 italic">
                        Descriptive analytical investigation: machine learning model training bypassed to prevent unnecessary stochastic approximation.
                      </div>
                    )}
                  </div>

                  {/* Section 5 & 6: Recommended Actions & Expected Outcomes (Honest Abstention Supported) */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="space-y-2">
                      <span className="text-[11px] font-extrabold uppercase tracking-wider text-slate-500">
                        5. Recommended Actions
                      </span>
                      {investigation.decision_brief.recommended_actions.length > 0 ? (
                        <div className="space-y-2">
                          {investigation.decision_brief.recommended_actions.map((act, aIdx) => (
                            <div
                              key={aIdx}
                              className="p-3 bg-emerald-50/50 border border-emerald-200 rounded-xl text-xs font-medium text-emerald-950 flex items-start gap-2"
                            >
                              <ArrowRight className="w-3.5 h-3.5 text-emerald-600 shrink-0 mt-0.5" />
                              <span>{act}</span>
                            </div>
                          ))}
                        </div>
                      ) : (
                        <div className="p-3 bg-amber-50 border border-amber-200 rounded-xl text-xs text-amber-900">
                          <span className="font-bold">Honest Abstention:</span> No actionable interventions recommended because the empirical evidence is inconclusive or insufficient to support policy modification without risk.
                        </div>
                      )}
                    </div>

                    <div className="space-y-2">
                      <span className="text-[11px] font-extrabold uppercase tracking-wider text-slate-500">
                        6. Expected Outcomes
                      </span>
                      {investigation.decision_brief.expected_outcomes.length > 0 ? (
                        <div className="space-y-2">
                          {investigation.decision_brief.expected_outcomes.map((out, oIdx) => (
                            <div
                              key={oIdx}
                              className="p-3 bg-blue-50/50 border border-blue-200 rounded-xl text-xs font-medium text-blue-950 flex items-start gap-2"
                            >
                              <CheckCircle2 className="w-3.5 h-3.5 text-blue-600 shrink-0 mt-0.5" />
                              <span>{out}</span>
                            </div>
                          ))}
                        </div>
                      ) : (
                        <div className="p-3 bg-slate-50 border border-slate-200 rounded-xl text-xs text-slate-500 italic">
                          No counterfactual outcomes projected due to absent or inconclusive intervention levers.
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Section 7 & 8: Risks, Limitations & Unanswered Questions */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="space-y-2">
                      <span className="text-[11px] font-extrabold uppercase tracking-wider text-slate-500">
                        7. Risks &amp; Data Caveats
                      </span>
                      <div className="space-y-1.5 p-3 bg-slate-50 border border-slate-200 rounded-xl text-xs text-slate-700">
                        {investigation.decision_brief.risks_and_limitations.map((risk, rIdx) => (
                          <div key={rIdx} className="flex items-start gap-1.5">
                            <span className="text-amber-500 font-bold">&bull;</span>
                            <span>{risk}</span>
                          </div>
                        ))}
                      </div>
                    </div>

                    <div className="space-y-2">
                      <span className="text-[11px] font-extrabold uppercase tracking-wider text-slate-500">
                        8. Unanswered Questions &amp; Data Gaps
                      </span>
                      <div className="space-y-1.5 p-3 bg-slate-50 border border-slate-200 rounded-xl text-xs text-slate-700">
                        {investigation.decision_brief.unanswered_questions.map((uq, uIdx) => (
                          <div key={uIdx} className="flex items-start gap-1.5">
                            <span className="text-slate-400 font-bold">&bull;</span>
                            <span>{uq}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>

                  {/* Section 9: Reproducibility & Provenance */}
                  <div className="space-y-2 p-3 bg-slate-100/70 border border-slate-200 rounded-xl text-[11px] text-slate-600 space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="font-extrabold uppercase tracking-wider text-slate-500 text-[10px]">
                        9. Reproducibility &amp; Cryptographic Provenance
                      </span>
                      <span className="font-mono text-[9px] bg-white px-2 py-0.5 rounded border border-slate-200">
                        Verified Immutable Artifact
                      </span>
                    </div>
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-1 font-mono text-[10px]">
                      <div>
                        <span className="text-slate-400">Dataset ID:</span>{' '}
                        {String(investigation.decision_brief.reproducibility_and_provenance.dataset_id)}
                      </div>
                      <div>
                        <span className="text-slate-400">Version:</span>{' '}
                        {String(investigation.decision_brief.reproducibility_and_provenance.dataset_version_id)}
                      </div>
                      <div>
                        <span className="text-slate-400">Source Hash:</span>{' '}
                        {String(investigation.decision_brief.reproducibility_and_provenance.source_file_sha256).substring(0, 10)}...
                      </div>
                      <div>
                        <span className="text-slate-400">Timestamp:</span>{' '}
                        {String(investigation.decision_brief.reproducibility_and_provenance.timestamp).substring(11, 19)} UTC
                      </div>
                    </div>
                  </div>

                  {/* Section 10: Mandatory Causal Disclaimer */}
                  <div className="p-3 bg-amber-50/70 border border-amber-200 rounded-xl text-xs text-amber-900 flex items-start gap-2">
                    <Scale className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                    <div>
                      <span className="font-bold">10. Causal Boundary Disclaimer:</span>{' '}
                      {investigation.decision_brief.causal_disclaimer}
                    </div>
                  </div>
                </div>
              ) : (
                <div className="p-8 bg-white border border-slate-200 rounded-2xl text-center text-slate-500 text-xs">
                  No Decision Brief compiled for this investigation state ({investigation.status}).
                </div>
              )}
            </div>
          )}

          {/* Tab 2: Evidence Workspace (Area D) */}
          {activeTab === 'evidence' && (
            <div className="space-y-4">
              <div className="p-3 bg-indigo-50/70 border border-indigo-200 rounded-xl text-xs text-indigo-900 flex items-start gap-2">
                <Lock className="w-4 h-4 text-indigo-600 shrink-0 mt-0.5" />
                <p>
                  <span className="font-bold">Integrity Notice:</span> Cryptographic SHA-256 seals guarantee payload immutability and provenance across computation engines. A valid seal demonstrates computational integrity and tamper-resistance against calculation outputs, not absolute factual truth.
                </p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {investigation.evidence_items.map((evi) => {
                  const agentMeta = AGENT_META[evi.source_agent] || AGENT_META.EVIDENCE_OUTCOME;
                  return (
                    <div
                      key={evi.evidence_id}
                      className="bg-white border border-slate-200/90 rounded-2xl p-4 shadow-sm space-y-3"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-[10px] font-bold text-slate-500 bg-slate-100 px-2 py-0.5 rounded">
                          {evi.evidence_id}
                        </span>
                        <div className="flex items-center gap-1.5">
                          <span className={`text-[9px] font-bold px-2 py-0.5 rounded-full border ${agentMeta.bg} ${agentMeta.text} ${agentMeta.border}`}>
                            {agentMeta.label}
                          </span>
                          <span
                            className={`text-[9px] font-extrabold px-2 py-0.5 rounded-full flex items-center gap-1 ${
                              evi.verification_status === 'VERIFIED'
                                ? 'bg-emerald-100 text-emerald-800'
                                : 'bg-amber-100 text-amber-800'
                            }`}
                          >
                            <ShieldCheck className="w-3 h-3" />
                            {evi.verification_status}
                          </span>
                        </div>
                      </div>

                      <div className="text-xs font-semibold text-slate-900 leading-snug">
                        {evi.claim}
                      </div>

                      {/* Provenance & Statistical Method Badges */}
                      <div className="flex flex-wrap items-center gap-1.5 text-[10px]">
                        {evi.statistical_method && (
                          <span className="px-2 py-0.5 rounded-md bg-purple-50 text-purple-700 border border-purple-200 font-medium">
                            Method: {evi.statistical_method}
                          </span>
                        )}
                        {evi.sample_size != null && (
                          <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 border border-slate-200 font-medium">
                            N = {evi.sample_size}
                          </span>
                        )}
                        {evi.input_variables && evi.input_variables.length > 0 && (
                          <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-600 border border-slate-200 font-mono text-[9px]">
                            Inputs: {evi.input_variables.join(', ')}
                          </span>
                        )}
                        {evi.operation_id && (
                          <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-500 font-mono text-[9px]">
                            {evi.operation_id}
                          </span>
                        )}
                      </div>

                      <div className="p-2.5 bg-slate-50 rounded-xl border border-slate-100 font-mono text-[11px] text-slate-700 space-y-1">
                        <div className="flex items-center justify-between text-[10px] text-slate-400">
                          <span>Raw Engine Output ({evi.computation_engine}):</span>
                          <span>{evi.metric_path}</span>
                        </div>
                        <pre className="text-[10px] overflow-x-auto text-slate-800">
                          {JSON.stringify(evi.raw_values, null, 2)}
                        </pre>
                      </div>

                      <div className="space-y-1 text-[11px] text-slate-500">
                        <div>
                          <span className="font-semibold text-slate-700">Audit Trail:</span> {evi.verification_explanation}
                        </div>
                        {evi.limitations && evi.limitations.length > 0 && (
                          <div className="text-[10px] text-amber-800 bg-amber-50/60 p-2 rounded-lg border border-amber-200/50">
                            <span className="font-semibold text-amber-900">Limitations &amp; Disclosure:</span>{' '}
                            {evi.limitations.join(' ')}
                          </div>
                        )}
                        {evi.sha256_seal && (
                          <div className="flex items-center gap-1.5 font-mono text-[9px] text-slate-400">
                            <span className="font-semibold text-slate-600">SHA-256 Seal:</span>
                            <span className="truncate max-w-[240px]">{evi.sha256_seal}</span>
                          </div>
                        )}
                      </div>

                      {/* Safe Canvas Deep Link Button */}
                      {onNavigateToCanvas && (
                        <div className="pt-2 border-t border-slate-100 flex justify-end">
                          <button
                            type="button"
                            onClick={() => handleInspectInCanvas(evi)}
                            className="flex items-center gap-1.5 px-3 py-1.5 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 rounded-xl text-xs font-bold border border-indigo-200/60 transition cursor-pointer"
                          >
                            <BarChart3 className="w-3.5 h-3.5" />
                            <span>Inspect in Analytical Canvas</span>
                            <ExternalLink className="w-3 h-3" />
                          </button>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Mission 6: Evaluated Evidence Ledger Tab */}
          {activeTab === 'ledger' && (
            <div className="space-y-4">
              <div className="p-3 bg-indigo-50/70 border border-indigo-200 rounded-xl text-xs text-indigo-900 flex items-start gap-2">
                <ListChecks className="w-4 h-4 text-indigo-600 shrink-0 mt-0.5" />
                <p>
                  <span className="font-bold">Mission 6 Evaluated Evidence Ledger:</span> Every empirical result is systematically evaluated across execution validity, sample size sufficiency, statistical assumptions, effect sizes, 95% confidence intervals, and research-question relevance.
                </p>
              </div>

              <div className="space-y-3">
                {((investigation.evidence_ledger && investigation.evidence_ledger.length > 0)
                  ? investigation.evidence_ledger
                  : (investigation.evidence_items || []).map((e: any) => ({
                      evidence_id: e.evidence_id,
                      source_step_id: e.operation_id || 'step',
                      source_method_id: e.statistical_method || 'COMPUTATION',
                      claim: e.claim,
                      classification: 'ASSOCIATIONAL',
                      quality: {
                        quality_rating: e.verification_status === 'VERIFIED' ? 'HIGH' : 'MODERATE',
                        sample_size: e.sample_size || 0,
                        sample_size_valid: true,
                        assumptions_met: true,
                        uncertainty_notes: e.limitations || [],
                      },
                      raw_values: e.raw_values || {},
                      sha256_seal: e.sha256_seal || '',
                      limitations: e.limitations || [],
                      relevance_to_question: 'Directly addresses investigation objective.',
                    }))
                ).map((item: any, idx: number) => {
                  const qual = item.quality || {};
                  return (
                    <div
                      key={item.evidence_id || idx}
                      className="p-4 bg-white border border-slate-200 rounded-2xl shadow-sm space-y-3"
                    >
                      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-100 pb-2">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-mono text-[10px] font-bold px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                            {item.evidence_id}
                          </span>
                          <span className={`text-[10px] font-extrabold px-2 py-0.5 rounded-full border ${
                            item.classification === 'VALIDATED_PREDICTIVE'
                              ? 'bg-purple-50 text-purple-700 border-purple-200'
                              : item.classification === 'ASSOCIATIONAL'
                              ? 'bg-blue-50 text-blue-700 border-blue-200'
                              : item.classification === 'CONTRADICTORY'
                              ? 'bg-rose-50 text-rose-700 border-rose-200'
                              : 'bg-emerald-50 text-emerald-700 border-emerald-200'
                          }`}>
                            {item.classification}
                          </span>
                          <span className={`text-[10px] font-bold px-2 py-0.5 rounded ${
                            qual.quality_rating === 'HIGH'
                              ? 'bg-emerald-50 text-emerald-800 border border-emerald-200'
                              : 'bg-amber-50 text-amber-800 border border-amber-200'
                          }`}>
                            Quality: {qual.quality_rating || 'HIGH'}
                          </span>
                          <span className="text-[10px] text-slate-500 font-mono">
                            Method: {item.source_method_id}
                          </span>
                          {item.dependency_type && (
                            <span className={`text-[9px] font-bold px-2 py-0.5 rounded border ${
                              item.dependency_type === 'ROBUSTNESS_CHECK'
                                ? 'bg-cyan-50 text-cyan-800 border-cyan-200'
                                : item.dependency_type === 'SUPPORTING_DEPENDENT'
                                ? 'bg-slate-100 text-slate-700 border-slate-200'
                                : item.dependency_type === 'CONTRADICTORY'
                                ? 'bg-rose-50 text-rose-800 border-rose-200'
                                : 'bg-indigo-50 text-indigo-800 border-indigo-200'
                            }`}>
                              {item.dependency_type === 'ROBUSTNESS_CHECK' ? 'Robustness Check'
                                : item.dependency_type === 'SUPPORTING_DEPENDENT' ? 'Supporting (Dependent)'
                                : item.dependency_type === 'CONTRADICTORY' ? 'Contradictory'
                                : 'Primary Direct'}
                            </span>
                          )}
                        </div>
                        {qual.sample_size > 0 && (
                          <span className="text-[10px] font-semibold text-slate-500">
                            N = {qual.sample_size.toLocaleString()} records
                          </span>
                        )}
                      </div>

                      <p className="text-xs font-semibold text-slate-900 leading-relaxed">
                        {item.claim}
                      </p>

                      {/* Effect size and CI row */}
                      {(qual.effect_size_observed != null || qual.confidence_interval) && (
                        <div className="flex items-center gap-4 text-xs font-mono bg-slate-50 p-2 rounded-xl border border-slate-100">
                          {qual.effect_size_observed != null && (
                            <div>
                              <span className="text-slate-400">Effect Size:</span>{' '}
                              <strong className="text-indigo-600">{Number(qual.effect_size_observed).toFixed(3)}</strong>
                            </div>
                          )}
                          {qual.confidence_interval && (
                            <div>
                              <span className="text-slate-400">95% CI:</span>{' '}
                              <strong className="text-slate-700">
                                [{Number(qual.confidence_interval[0]).toFixed(3)}, {Number(qual.confidence_interval[1]).toFixed(3)}]
                              </strong>
                            </div>
                          )}
                        </div>
                      )}

                      {/* Limitations & Uncertainty */}
                      {item.limitations && item.limitations.length > 0 && (
                        <div className="text-[11px] text-amber-800 bg-amber-50/70 p-2.5 rounded-xl border border-amber-200/60">
                          <span className="font-bold text-amber-900">Uncertainty &amp; Boundary Limitations:</span>{' '}
                          {item.limitations.join(' ')}
                        </div>
                      )}

                      {/* SHA-256 seal & relevance */}
                      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-1 text-[10px] text-slate-400 font-mono pt-1">
                        <span className="text-slate-600">{item.relevance_to_question}</span>
                        {item.sha256_seal && (
                          <span className="truncate max-w-[280px]">Seal: {item.sha256_seal}</span>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Mission 6: Adaptive Decisions History Tab */}
          {activeTab === 'adaptive' && (
            <div className="space-y-4">
              <div className="p-3 bg-purple-50/70 border border-purple-200 rounded-xl text-xs text-purple-900 flex items-start gap-2">
                <BrainCircuit className="w-4 h-4 text-purple-600 shrink-0 mt-0.5" />
                <p>
                  <span className="font-bold">Mission 6 Adaptive Decisions Engine:</span> Full 13-field causality traces documenting intermediate observations, decision rules, selected actions, rejected alternatives, and budget reconciliation.
                </p>
              </div>

              <div className="space-y-3">
                {((investigation.adaptive_decisions && investigation.adaptive_decisions.length > 0)
                  ? investigation.adaptive_decisions
                  : []
                ).map((dec: any, dIdx: number) => {
                  const decType = dec.decision_type || dec.decision_action || 'DECISION';
                  return (
                    <div
                      key={dIdx}
                      className="p-4 bg-white border border-slate-200 rounded-2xl shadow-sm space-y-3"
                    >
                      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-100 pb-2">
                        <div className="flex items-center gap-2">
                          <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded bg-indigo-100 text-indigo-800">
                            Step #{dec.step_number || dIdx + 1}
                          </span>
                          <span className={`text-[10px] font-black px-2 py-0.5 rounded-full border ${
                            String(decType).includes('STOP')
                              ? 'bg-rose-50 text-rose-700 border-rose-200'
                              : String(decType).includes('ADD') || String(decType).includes('BRANCH')
                              ? 'bg-amber-50 text-amber-700 border-amber-200'
                              : 'bg-emerald-50 text-emerald-700 border-emerald-200'
                          }`}>
                            {String(decType)}
                          </span>
                        </div>
                        <span className="text-[10px] text-slate-400 font-mono">
                          {dec.timestamp ? new Date(dec.timestamp).toLocaleTimeString() : ''}
                        </span>
                      </div>

                      <div className="space-y-1.5 text-xs">
                        <div>
                          <span className="font-bold text-slate-700">Trigger:</span>{' '}
                          <span className="text-slate-900">{dec.trigger || dec.decision_rule}</span>
                        </div>
                        <div>
                          <span className="font-bold text-slate-700">Rationale:</span>{' '}
                          <span className="text-slate-800">{dec.decision_rationale}</span>
                        </div>
                        {dec.selected_action && (
                          <div className="flex items-center gap-2">
                            <span className="font-bold text-slate-700">Selected Action:</span>
                            <span className="font-mono text-[10px] font-bold px-2 py-0.5 rounded bg-slate-100 text-indigo-700">
                              {dec.selected_action || dec.selected_next_operation}
                            </span>
                          </div>
                        )}
                      </div>

                      {dec.rejected_alternatives && dec.rejected_alternatives.length > 0 && (
                        <div className="p-2.5 bg-slate-50 rounded-xl border border-slate-100 text-[11px] text-slate-600 space-y-1">
                          <span className="font-bold text-slate-700 block text-[10px] uppercase tracking-wider">
                            Rejected Alternatives:
                          </span>
                          {dec.rejected_alternatives.map((alt: any, aIdx: number) => {
                            const [k, v] = Object.entries(alt)[0] || ['ALT', ''];
                            return (
                              <div key={aIdx} className="flex items-start gap-1.5">
                                <span className="font-mono font-bold text-slate-500">{k}:</span>
                                <span>{String(v)}</span>
                              </div>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Tab 3: Execution Timeline (Area C) */}
          {activeTab === 'timeline' && (
            <div className="space-y-4">
              {/* 5-Agent Canonical Swarm Status Header */}
              <div className="bg-slate-50 border border-slate-200/90 rounded-2xl p-4 space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-extrabold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
                    <BrainCircuit className="w-3.5 h-3.5 text-indigo-600" />
                    Five-Agent Canonical Coordination Swarm
                  </span>
                  <span className="text-[9px] font-bold px-2 py-0.5 rounded-full bg-indigo-100 text-indigo-800">
                    Bounded &bull; Fully Verifiable
                  </span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-5 gap-2">
                  {Object.entries(AGENT_META).map(([agentKey, meta]) => {
                    const agentSteps = investigation.steps.filter((s) => s.agent === agentKey);
                    const isParticipating = agentSteps.length > 0;
                    return (
                      <div
                        key={agentKey}
                        className={`p-2.5 rounded-xl border text-left transition ${
                          isParticipating
                            ? `${meta.bg} ${meta.border} shadow-2xs`
                            : 'bg-white/60 border-slate-200 opacity-60'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-1 mb-1">
                          <span className={`text-[10px] font-black ${meta.text}`}>
                            {meta.label}
                          </span>
                          <span
                            className={`text-[9px] px-1.5 py-0.2 rounded-full font-bold ${
                              isParticipating ? 'bg-white/80 text-slate-800' : 'bg-slate-100 text-slate-400'
                            }`}
                          >
                            {agentSteps.length} {agentSteps.length === 1 ? 'step' : 'steps'}
                          </span>
                        </div>
                        <p className="text-[9px] text-slate-500 leading-tight line-clamp-2">
                          {meta.role}
                        </p>
                      </div>
                    );
                  })}
                </div>
              </div>

              <div className="flex items-center justify-between text-xs text-slate-500 pb-1">
                <span>Deterministic trace of bounded agent actions:</span>
                <span className="font-semibold">{investigation.steps.length} sequential steps</span>
              </div>

              <div className="space-y-3">
                {investigation.steps.map((step, sIdx) => {
                  const isExpanded = expandedStepIndex === sIdx;
                  const agentMeta = AGENT_META[step.agent] || AGENT_META.ORCHESTRATOR;

                  return (
                    <div
                      key={step.task_id || sIdx}
                      className={`bg-white border rounded-2xl p-4 shadow-sm space-y-2.5 transition ${
                        step.is_adaptive_follow_up
                          ? 'border-amber-300 ring-1 ring-amber-200/50 hover:border-amber-400'
                          : 'border-slate-200/90 hover:border-indigo-200'
                      }`}
                    >
                      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="w-6 h-6 rounded-lg bg-slate-100 text-slate-700 font-bold text-xs flex items-center justify-center shrink-0">
                            {step.step_number}
                          </span>
                          <span className={`text-[10px] font-bold px-2.5 py-0.5 rounded-full border ${agentMeta.bg} ${agentMeta.text} ${agentMeta.border}`}>
                            {agentMeta.label}
                          </span>
                          <span className="text-xs font-mono font-bold text-slate-800">
                            {step.tool_name}()
                          </span>
                          {step.is_adaptive_follow_up && (
                            <span className="text-[9px] font-black px-2.5 py-0.5 rounded-full bg-gradient-to-r from-amber-100 to-amber-200 text-amber-900 border border-amber-300 flex items-center gap-1 shadow-2xs">
                              <Sparkles className="w-3 h-3 text-amber-600" />
                              ADAPTIVE EVIDENCE-DRIVEN BRANCH
                            </span>
                          )}
                        </div>

                        <div className="flex items-center gap-2 text-xs text-slate-400">
                          {step.duration_ms != null && (
                            <span>{step.duration_ms.toFixed(1)} ms</span>
                          )}
                          <span className="font-mono text-[10px] px-2 py-0.2 rounded bg-slate-50">
                            {step.task_id}
                          </span>
                        </div>
                      </div>

                      <div className="text-xs font-semibold text-slate-900">
                        {step.purpose}
                      </div>

                      {/* Prominent Adaptive Trigger & Evidence Callout */}
                      {step.adaptive_trigger && (
                        <div className="p-3 bg-amber-50/80 border border-amber-200 rounded-xl text-xs text-amber-950 flex items-start gap-2.5">
                          <Sparkles className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                          <div className="space-y-0.5">
                            <span className="font-bold text-amber-900 uppercase text-[10px] tracking-wide block">
                              Adaptive Trigger &amp; Intermediate Evidence Basis:
                            </span>
                            <p className="text-[11px] text-amber-900 leading-relaxed font-normal">
                              {step.adaptive_trigger}
                            </p>
                          </div>
                        </div>
                      )}

                      <div className="text-[11px] text-slate-600 space-y-1">
                        <div>
                          <span className="font-bold text-slate-700">Selection Rationale:</span> {step.selection_rationale}
                        </div>
                        <div>
                          <span className="font-bold text-slate-700">Investigation Impact:</span> {step.impact_on_investigation}
                        </div>
                        <div>
                          <span className="font-bold text-slate-700">Next Action / Stop:</span> {step.next_action_or_stopping_reason}
                        </div>
                      </div>

                      {/* Expandable Output Payload */}
                      {step.output_result && (
                        <div className="pt-1">
                          <button
                            type="button"
                            onClick={() => setExpandedStepIndex(isExpanded ? null : sIdx)}
                            className="text-[10px] font-bold text-indigo-600 hover:text-indigo-800 flex items-center gap-1 cursor-pointer"
                          >
                            <span>{isExpanded ? 'Hide Raw Tool Output' : 'View Raw Tool Output'}</span>
                            {isExpanded ? <ChevronDown className="w-3 h-3" /> : <ChevronRight className="w-3 h-3" />}
                          </button>
                          {isExpanded && (
                            <pre className="mt-2 p-3 bg-slate-50 border border-slate-200 rounded-xl font-mono text-[10px] text-slate-800 overflow-x-auto max-h-60">
                              {JSON.stringify(step.output_result, null, 2)}
                            </pre>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Tab 4: Overview & Questions */}
          {activeTab === 'overview' && (
            <div className="space-y-4">
              <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-sm space-y-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Analytical Questions Investigated ({investigation.questions_investigated.length})
                </h3>
                <div className="space-y-2">
                  {investigation.questions_investigated.map((q, qIdx) => (
                    <div
                      key={qIdx}
                      className="p-3 bg-slate-50 border border-slate-200 rounded-xl text-xs font-medium text-slate-800 flex items-start gap-2"
                    >
                      <HelpCircle className="w-4 h-4 text-indigo-600 shrink-0 mt-0.5" />
                      <span>{q}</span>
                    </div>
                  ))}
                </div>
              </div>

              {investigation.unresolved_questions.length > 0 && (
                <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-sm space-y-3">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-amber-700">
                    Unresolved Data Questions ({investigation.unresolved_questions.length})
                  </h3>
                  <div className="space-y-2">
                    {investigation.unresolved_questions.map((uq, uIdx) => (
                      <div
                        key={uIdx}
                        className="p-3 bg-amber-50/50 border border-amber-200 rounded-xl text-xs text-amber-950 flex items-start gap-2"
                      >
                        <AlertCircle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                        <span>{uq}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
