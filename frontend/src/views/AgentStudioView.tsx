import React, { useState, useEffect } from 'react';
import {
  Database,
  Send,
  RefreshCw,
  Sparkles,
  ShieldCheck,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Lightbulb,
  TrendingUp,
  AlertCircle,
  Cpu,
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
import type {
  DatasetListItem,
  DatasetDetailResponse,
  ColumnProfile,
  AgentQueryResponse,
} from '../types';

interface AgentStudioViewProps {
  onNavigate?: (view: string, id?: string) => void;
}

const AGENT_COLORS: Record<string, { bg: string; text: string; border: string }> = {
  ORCHESTRATOR: { bg: 'bg-indigo-50', text: 'text-indigo-700', border: 'border-indigo-200' },
  DATA_INTELLIGENCE: { bg: 'bg-blue-50', text: 'text-blue-700', border: 'border-blue-200' },
  ANALYSIS_MODEL_INTELLIGENCE: { bg: 'bg-purple-50', text: 'text-purple-700', border: 'border-purple-200' },
  REASONING_DECISION: { bg: 'bg-amber-50', text: 'text-amber-800', border: 'border-amber-200' },
  EVIDENCE_OUTCOME: { bg: 'bg-emerald-50', text: 'text-emerald-700', border: 'border-emerald-200' },
};

function getDynamicSuggestedQueries(detail: DatasetDetailResponse | null): string[] {
  if (!detail || !detail.profile || !detail.profile.columns || detail.profile.columns.length === 0) {
    return [
      'Profile this dataset and highlight quality issues and outliers',
      'What are the key distributions across categories?',
      'Compute summary statistics for numeric features',
      'Generate an executive summary of this dataset',
    ];
  }

  const cols = detail.profile.columns;
  const totalRows = detail.profile.total_rows || 1;

  // Categorical columns with sensible cardinality (not IDs, 2 <= unique_count <= 50)
  const catCols = cols.filter((c: ColumnProfile) => {
    const isId = c.name.toLowerCase().endsWith('_id') || c.name.toLowerCase() === 'id';
    const isCategorical = c.semantic_type === 'CATEGORICAL' || c.semantic_type === 'STRING';
    const unique = c.unique_count || 0;
    const ratio = unique / totalRows;
    return isCategorical && !isId && unique >= 2 && (unique <= 50 || ratio <= 0.5);
  });

  // Numeric columns with variance (FLOAT or INTEGER, not IDs)
  const numCols = cols.filter(
    (c: ColumnProfile) =>
      (c.semantic_type === 'FLOAT' || c.semantic_type === 'INTEGER') &&
      !(c.name.toLowerCase().endsWith('_id') || c.name.toLowerCase() === 'id')
  );

  // Valid classification targets:
  // Strictly inspect semantic type, cardinality (2 to 10 unique classes), and not unique ID
  const classificationTargets = cols.filter((c: ColumnProfile) => {
    const isId = c.name.toLowerCase().endsWith('_id') || c.name.toLowerCase() === 'id';
    const unique = c.unique_count || 0;
    return (
      !isId &&
      unique >= 2 &&
      unique <= 10 &&
      (c.semantic_type === 'BOOLEAN' || c.semantic_type === 'CATEGORICAL' || c.semantic_type === 'INTEGER')
    );
  });

  // Valid continuous regression targets:
  const regressionTargets = numCols.filter((c: ColumnProfile) => (c.unique_count || 0) > 10);

  const primaryCat = catCols[0]?.name || cols.find((c: ColumnProfile) => !c.name.toLowerCase().endsWith('_id'))?.name || cols[0].name;
  const secondaryCat = catCols[1]?.name;
  const primaryNum = numCols[0]?.name;
  const secondaryNum = numCols[1]?.name;

  const queries: string[] = [];

  // 1. Descriptive Query 1 (skips ML, computes aggregation)
  if (primaryNum && primaryCat) {
    queries.push(`What is the average ${primaryNum.replace(/_/g, ' ')} grouped by ${primaryCat.replace(/_/g, ' ')}?`);
  } else if (primaryCat) {
    queries.push(`What is the record count distribution across ${primaryCat.replace(/_/g, ' ')}?`);
  } else {
    queries.push(`What is the distribution across categories in this dataset?`);
  }

  // 2. Descriptive Query 2 (quality, correlations or feature distribution)
  if (primaryNum && secondaryNum) {
    queries.push(`Which features correlate highest with ${primaryNum.replace(/_/g, ' ')}?`);
  } else if (primaryCat && secondaryCat) {
    queries.push(`Compare the breakdown of ${primaryCat.replace(/_/g, ' ')} across ${secondaryCat.replace(/_/g, ' ')}`);
  } else {
    queries.push(`Profile this dataset and highlight data quality issues and outliers`);
  }

  // 3. Predictive Query (triggers ML modeling pipeline)
  if (classificationTargets.length > 0) {
    const target =
      classificationTargets.find((c: ColumnProfile) => /churn|status|risk|target|label|flag/i.test(c.name)) ||
      classificationTargets[0];
    queries.push(`Build a predictive classification model to predict ${target.name.replace(/_/g, ' ')}`);
  } else if (regressionTargets.length > 0) {
    const target = regressionTargets[0];
    queries.push(`Build a machine learning regression model to predict ${target.name.replace(/_/g, ' ')}`);
  } else {
    queries.push(`Train a predictive model for this dataset`);
  }

  // 4. Prescriptive / Executive Query (triggers five-agent DAG & report generation)
  queries.push(`Audit data quality in ${primaryNum ? primaryNum.replace(/_/g, ' ') : 'metrics'} and generate an executive report`);

  return queries;
}

export const AgentStudioView: React.FC<AgentStudioViewProps> = () => {
  const [datasets, setDatasets] = useState<DatasetListItem[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>('');
  const [selectedDatasetDetail, setSelectedDatasetDetail] = useState<DatasetDetailResponse | null>(null);
  const [query, setQuery] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(true);
  const [executing, setExecuting] = useState<boolean>(false);
  const [response, setResponse] = useState<AgentQueryResponse | null>(null);
  const [expandedSteps, setExpandedSteps] = useState<Record<number, boolean>>({});

  useEffect(() => {
    loadDatasets();
  }, []);

  useEffect(() => {
    if (!selectedDatasetId) {
      setSelectedDatasetDetail(null);
      return;
    }
    AuraApi.getDatasetDetail(selectedDatasetId)
      .then((d) => setSelectedDatasetDetail(d))
      .catch((err) => console.error('Failed to load dataset detail in Agent Studio:', err));
  }, [selectedDatasetId]);

  const loadDatasets = async () => {
    setLoading(true);
    try {
      const list = await AuraApi.listDatasets();
      setDatasets(list);
      if (list.length > 0) {
        setSelectedDatasetId(list[0].id);
      }
    } catch (err) {
      console.error('Failed to load datasets:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleRunQuery = async (e?: React.FormEvent, customQuery?: string) => {
    if (e) e.preventDefault();
    const queryText = customQuery || query;
    if (!selectedDatasetId || !queryText.trim()) return;

    setExecuting(true);
    try {
      const res = await AuraApi.queryDataset(queryText, selectedDatasetId);
      setResponse(res);
      if (customQuery) setQuery(customQuery);
    } catch (err) {
      console.error('Execution failed:', err);
    } finally {
      setExecuting(false);
    }
  };

  const toggleStepExpand = (stepNumber: number) => {
    setExpandedSteps((prev) => ({
      ...prev,
      [stepNumber]: !prev[stepNumber],
    }));
  };

  const SUGGESTED_QUERIES = getDynamicSuggestedQueries(selectedDatasetDetail);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-96 gap-3 text-slate-500">
        <RefreshCw className="w-5 h-5 animate-spin text-indigo-600" />
        <span className="font-semibold text-sm">Initializing Five-Agent Studio...</span>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      {/* Top Header */}
      <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-sm flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2 py-0.5 text-[10px] font-extrabold bg-gradient-to-r from-indigo-600 to-purple-600 text-white rounded-md uppercase tracking-wider">
              5-Agent Autonomous Swarm
            </span>
            <span className="text-xs text-slate-400 font-medium">Meta-Cognitive DAG Architecture</span>
          </div>
          <h1 className="text-xl font-bold text-slate-900 mt-1">
            Agent Studio &amp; Multi-Agent Reasoning Trace
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Collaborative DAG execution across Orchestrator, Data Intelligence, Analysis, Reasoning, and Evidence Verification.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2 bg-slate-50 border border-slate-200 rounded-xl px-3 py-1.5">
            <Database className="w-4 h-4 text-indigo-600" />
            <select
              value={selectedDatasetId}
              onChange={(e) => setSelectedDatasetId(e.target.value)}
              className="bg-transparent text-sm font-semibold text-slate-800 focus:outline-none cursor-pointer"
            >
              {datasets.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name} ({d.row_count} rows)
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {/* Query Input Box */}
      <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-sm space-y-3">
        <form onSubmit={handleRunQuery} className="flex gap-3">
          <div className="relative flex-1">
            <input
              type="text"
              placeholder="Ask an analytical question, request a predictive model, or explore drivers..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="w-full bg-slate-50 border border-slate-200 rounded-xl px-4 py-3 text-sm font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
            />
          </div>
          <button
            type="submit"
            disabled={executing || !query.trim()}
            className="px-5 py-3 bg-gradient-to-r from-indigo-600 to-purple-600 hover:opacity-95 disabled:opacity-50 text-white rounded-xl text-sm font-semibold shadow-sm transition flex items-center gap-2 shrink-0 cursor-pointer"
          >
            {executing ? (
              <>
                <RefreshCw className="w-4 h-4 animate-spin" />
                <span>Coordinating 5 Agents...</span>
              </>
            ) : (
              <>
                <Send className="w-4 h-4" />
                <span>Run Analysis</span>
              </>
            )}
          </button>
        </form>

        {/* Suggested Queries */}
        <div className="flex items-center gap-2 flex-wrap pt-1">
          <span className="text-[11px] font-bold text-slate-400">Suggestions:</span>
          {SUGGESTED_QUERIES.map((sq, idx) => (
            <button
              key={idx}
              onClick={() => handleRunQuery(undefined, sq)}
              className="px-2.5 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-600 text-xs transition cursor-pointer"
            >
              {sq}
            </button>
          ))}
        </div>
      </div>

      {/* Execution Results & Trace Grid */}
      {response && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Left Column: Live Multi-Agent Execution Trace ("How AURA Reasoned") */}
          <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-sm space-y-4 lg:col-span-1">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <div className="flex items-center gap-2">
                <Cpu className="w-5 h-5 text-indigo-600" />
                <div>
                  <h3 className="text-sm font-bold text-slate-900">How AURA Reasoned</h3>
                  <p className="text-[10px] text-slate-400">5-Agent Collaborative Execution Trace</p>
                </div>
              </div>
              <span className="px-2 py-0.5 rounded text-[10px] font-extrabold bg-emerald-100 text-emerald-800">
                {response.execution_plan?.status || 'SUCCESS'}
              </span>
            </div>

            {/* Trace Timeline Steps */}
            <div className="space-y-3">
              {(response.execution_plan?.steps || []).map((step) => {
                const colors = AGENT_COLORS[step.agent] || { bg: 'bg-slate-50', text: 'text-slate-700', border: 'border-slate-200' };
                const isExpanded = expandedSteps[step.step_number];

                return (
                  <div
                    key={step.step_number}
                    className="p-3 rounded-xl border border-slate-200 bg-slate-50/50 space-y-2 text-xs"
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <span className="w-5 h-5 rounded-full bg-slate-800 text-white flex items-center justify-center font-bold text-[10px]">
                          {step.step_number}
                        </span>
                        <span
                          className={`px-1.5 py-0.5 rounded font-extrabold text-[9px] border ${colors.bg} ${colors.text} ${colors.border}`}
                        >
                          {step.agent}
                        </span>
                      </div>

                      <div className="flex items-center gap-2">
                        {step.latency_ms && (
                          <span className="text-[10px] font-mono text-slate-400">
                            {step.latency_ms}ms
                          </span>
                        )}
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" />
                      </div>
                    </div>

                    <div className="font-semibold text-slate-800 flex items-center justify-between">
                      <span>{step.action}</span>
                      <button
                        onClick={() => toggleStepExpand(step.step_number)}
                        aria-label="Toggle Step Details"
                        className="step-accordion-toggle text-slate-400 hover:text-slate-600 p-1 cursor-pointer"
                      >
                        {isExpanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                      </button>
                    </div>

                    {step.output_summary && (
                      <p className="text-[11px] text-slate-600">{step.output_summary}</p>
                    )}

                    {isExpanded && (
                      <div className="pt-2 border-t border-slate-200 space-y-1.5">
                        <div className="font-mono text-[10px] text-slate-500">
                          <span className="font-bold">Tool: </span>
                          <code>{step.tool}</code>
                        </div>
                        <div className="bg-slate-900 text-slate-200 p-2 rounded-lg font-mono text-[9px] overflow-x-auto max-h-24">
                          {JSON.stringify(step.input_params, null, 2)}
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>

          {/* Right Column: Executive Answer, Insights, Chart & Verification */}
          <div className="space-y-6 lg:col-span-2">
            {/* Executive Summary Card */}
            <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-sm space-y-4">
              <div className="flex items-center gap-2 text-indigo-600 font-bold text-xs uppercase tracking-wide">
                <Sparkles className="w-4 h-4" />
                Executive Decision Intelligence
              </div>

              <div className="text-sm font-medium text-slate-800 leading-relaxed bg-indigo-50/40 p-4 rounded-xl border border-indigo-100">
                {response.answer}
              </div>

              {/* Drivers & Recommendations */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
                {/* Key Drivers */}
                <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-2">
                  <h4 className="font-bold text-slate-900 flex items-center gap-1.5">
                    <TrendingUp className="w-3.5 h-3.5 text-indigo-600" />
                    Key Analytical Drivers
                  </h4>
                  <div className="space-y-1 text-slate-600 text-[11px]">
                    {(response.reasoning_trace?.key_drivers || []).map((kd, idx) => (
                      <div key={idx}>&bull; {kd}</div>
                    ))}
                  </div>
                </div>

                {/* Actionable Recommendations */}
                <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-2">
                  <h4 className="font-bold text-slate-900 flex items-center gap-1.5">
                    <Lightbulb className="w-3.5 h-3.5 text-amber-600" />
                    Actionable Recommendations
                  </h4>
                  <div className="space-y-1 text-slate-600 text-[11px]">
                    {(response.reasoning_trace?.actionable_recommendations || []).map((ar, idx) => (
                      <div key={idx}>&bull; {ar}</div>
                    ))}
                  </div>
                </div>
              </div>

              {/* Risks & Limitations */}
              {((response.reasoning_trace?.risks_limitations || []).length > 0) && (
                <div className="p-3 bg-amber-50/70 border border-amber-200 rounded-xl text-xs text-amber-800 flex items-start gap-2">
                  <AlertCircle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                  <div className="space-y-0.5 text-[11px]">
                    <span className="font-bold">Risks &amp; Limitations:</span>
                    {(response.reasoning_trace?.risks_limitations || []).map((rl, idx) => (
                      <div key={idx}>&bull; {rl}</div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Visual Chart if Available */}
            {response.chart_data && response.chart_data.data.length > 0 && (
              <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-sm space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-bold text-slate-900">
                    Aggregated Visual Evidence ({response.chart_data.x_column})
                  </h3>
                  <span className="text-[11px] font-mono text-slate-400">
                    {response.chart_data.provenance}
                  </span>
                </div>

                <div className="h-56 w-full pt-2">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={response.chart_data.data}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                      <XAxis dataKey="x" tick={{ fontSize: 11, fill: '#64748b' }} />
                      <YAxis tick={{ fontSize: 11, fill: '#64748b' }} />
                      <Tooltip
                        contentStyle={{ backgroundColor: '#ffffff', borderRadius: '12px', border: '1px solid #e2e8f0' }}
                      />
                      <Bar dataKey="y" fill="#6366f1" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}

            {/* Independent Evidence Verification Card */}
            <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-sm space-y-3">
              <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                <div className="flex items-center gap-2">
                  <ShieldCheck className="w-5 h-5 text-emerald-600" />
                  <div>
                    <h3 className="text-sm font-bold text-slate-900">
                      Independent Evidence &amp; Integrity Seal
                    </h3>
                    <p className="text-[10px] text-slate-400">
                      Audited by EVIDENCE_OUTCOME agent
                    </p>
                  </div>
                </div>

                <span className="px-2 py-0.5 rounded text-[10px] font-extrabold bg-emerald-100 text-emerald-800">
                  {response.evidence_validation.status}
                </span>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                <div>
                  <span className="text-slate-500">Verification Receipt ID:</span>
                  <p className="font-mono text-slate-800 font-bold mt-0.5">
                    {response.evidence_validation.receipt_id}
                  </p>
                </div>
                <div>
                  <span className="text-slate-500">Mathematical Tolerance:</span>
                  <p className="font-semibold text-slate-800 mt-0.5">
                    {response.evidence_validation.tolerance_boundary}
                  </p>
                </div>
              </div>

              <div>
                <span className="text-xs text-slate-500">Cryptographic Seal (SHA-256):</span>
                <p className="mt-1 font-mono text-[10px] text-slate-500 bg-slate-50 p-2 rounded-xl border border-slate-200 break-all">
                  {response.evidence_validation.sha256_seal}
                </p>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
