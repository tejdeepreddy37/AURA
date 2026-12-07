import React, { useState } from 'react';
import {
  Layers,
  ChevronRight,
  ChevronDown,
  CheckCircle2,
  Clock,
  XCircle,
  Pause,
  Database,
  Sparkles,
  GitFork,
  Cpu,
  ShieldCheck,
  BrainCircuit,
  Activity,
} from 'lucide-react';
import type {
  WorkflowInvestigationView,
  WorkflowStageId,
} from '../types';

interface SixStageWorkflowPanelProps {
  workflowView: WorkflowInvestigationView | null;
  isLoading?: boolean;
}

const STAGE_ICONS: Record<WorkflowStageId, React.ReactNode> = {
  STAGE_01_DATA_INTELLIGENCE: <Database className="w-4 h-4" />,
  STAGE_02_DISCOVERY_EXPLORATION: <Sparkles className="w-4 h-4" />,
  STAGE_03_INVESTIGATION_PLANNING: <GitFork className="w-4 h-4" />,
  STAGE_04_ANALYTICAL_INVESTIGATION: <Cpu className="w-4 h-4" />,
  STAGE_05_EVIDENCE_VALIDATION: <ShieldCheck className="w-4 h-4" />,
  STAGE_06_INTELLIGENCE_SYNTHESIS: <BrainCircuit className="w-4 h-4" />,
};

const STAGE_SHORT_TITLES: Record<WorkflowStageId, string> = {
  STAGE_01_DATA_INTELLIGENCE: '01 Data Intel',
  STAGE_02_DISCOVERY_EXPLORATION: '02 Discovery',
  STAGE_03_INVESTIGATION_PLANNING: '03 Planning',
  STAGE_04_ANALYTICAL_INVESTIGATION: '04 Analysis',
  STAGE_05_EVIDENCE_VALIDATION: '05 Validation',
  STAGE_06_INTELLIGENCE_SYNTHESIS: '06 Synthesis',
};

export const SixStageWorkflowPanel: React.FC<SixStageWorkflowPanelProps> = ({
  workflowView,
  isLoading = false,
}) => {
  const [selectedStageId, setSelectedStageId] = useState<WorkflowStageId>(
    'STAGE_04_ANALYTICAL_INVESTIGATION'
  );
  const [expandedOperationId, setExpandedOperationId] = useState<string | null>(null);
  const [viewMode, setViewMode] = useState<'operations' | 'graph'>('operations');

  if (isLoading) {
    return (
      <div className="bg-white border border-slate-200 rounded-2xl p-6 shadow-sm flex items-center justify-center gap-3 text-slate-500">
        <Activity className="w-5 h-5 animate-spin text-indigo-600" />
        <span className="text-sm font-semibold">Synthesizing Six-Stage Workflow & Graph...</span>
      </div>
    );
  }

  if (!workflowView || !workflowView.stages || workflowView.stages.length === 0) {
    return null;
  }

  const selectedStage =
    workflowView.stages.find((s) => s.stage_id === selectedStageId) || workflowView.stages[0];

  const getStageBadge = (status: string) => {
    switch (status) {
      case 'COMPLETED':
        return (
          <span className="inline-flex items-center gap-1 text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
            <CheckCircle2 className="w-3 h-3 text-emerald-600" /> Done
          </span>
        );
      case 'ACTIVE':
        return (
          <span className="inline-flex items-center gap-1 text-[10px] font-bold px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700 border border-indigo-200 animate-pulse">
            <Activity className="w-3 h-3 text-indigo-600 animate-spin" /> Active
          </span>
        );
      case 'PAUSED':
        return (
          <span className="inline-flex items-center gap-1 text-[10px] font-bold px-2 py-0.5 rounded-full bg-amber-50 text-amber-700 border border-amber-200">
            <Pause className="w-3 h-3 text-amber-600" /> Paused
          </span>
        );
      case 'FAILED':
        return (
          <span className="inline-flex items-center gap-1 text-[10px] font-bold px-2 py-0.5 rounded-full bg-rose-50 text-rose-700 border border-rose-200">
            <XCircle className="w-3 h-3 text-rose-600" /> Failed
          </span>
        );
      case 'QUEUED':
        return (
          <span className="inline-flex items-center gap-1 text-[10px] font-bold px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 border border-slate-200">
            <Clock className="w-3 h-3" /> Queued
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center gap-1 text-[10px] font-medium px-2 py-0.5 rounded-full bg-slate-50 text-slate-400 border border-slate-200">
            Not Started
          </span>
        );
    }
  };

  const getOperationStatusBadge = (status: string) => {
    switch (status) {
      case 'COMPLETED':
        return (
          <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
            COMPLETED
          </span>
        );
      case 'RUNNING':
        return (
          <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700 border border-indigo-200 animate-pulse">
            RUNNING
          </span>
        );
      case 'REJECTED':
        return (
          <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-rose-50 text-rose-700 border border-rose-200">
            REJECTED
          </span>
        );
      case 'SKIPPED':
        return (
          <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-amber-50 text-amber-700 border border-amber-200">
            SKIPPED
          </span>
        );
      case 'PRUNED':
        return (
          <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-slate-100 text-slate-500 border border-slate-200">
            PRUNED
          </span>
        );
      default:
        return (
          <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 border border-slate-200">
            {status}
          </span>
        );
    }
  };

  return (
    <div className="bg-white border border-slate-200/90 rounded-2xl p-6 shadow-sm space-y-6">
      {/* Workflow Header & Mode Toggle */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-100 pb-4">
        <div>
          <div className="flex items-center gap-2">
            <Layers className="w-5 h-5 text-indigo-600" />
            <h3 className="text-base font-black text-slate-900 tracking-tight">
              Canonical Six-Stage Autonomous Workflow
            </h3>
            <span className="text-xs font-semibold px-2 py-0.5 bg-indigo-50 text-indigo-700 rounded-md border border-indigo-100">
              Mission 7 Architecture
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Dynamic operation records, causal lineage, and adaptive execution DAG across 6 canonical stages.
          </p>
        </div>

        <div className="flex items-center gap-2 bg-slate-100 p-1 rounded-xl self-start sm:self-auto">
          <button
            onClick={() => setViewMode('operations')}
            className={`px-3 py-1 text-xs font-bold rounded-lg transition cursor-pointer ${
              viewMode === 'operations'
                ? 'bg-white text-indigo-700 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Stage Operations ({workflowView.stages.reduce((acc, s) => acc + s.total_operations, 0)})
          </button>
          <button
            onClick={() => setViewMode('graph')}
            className={`px-3 py-1 text-xs font-bold rounded-lg transition cursor-pointer ${
              viewMode === 'graph'
                ? 'bg-white text-indigo-700 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Adaptive Graph ({workflowView.graph.nodes.length} Nodes)
          </button>
        </div>
      </div>

      {/* Six Canonical Stage Navigator Cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-2.5">
        {workflowView.stages.map((stage) => {
          const isSelected = stage.stage_id === selectedStageId;
          return (
            <button
              key={stage.stage_id}
              onClick={() => setSelectedStageId(stage.stage_id)}
              className={`p-3 rounded-xl border text-left transition cursor-pointer flex flex-col justify-between min-h-[96px] ${
                isSelected
                  ? 'border-indigo-600 bg-indigo-50/40 shadow-sm ring-1 ring-indigo-600'
                  : 'border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50/60'
              }`}
            >
              <div className="flex items-start justify-between gap-1 w-full">
                <div
                  className={`p-1.5 rounded-lg ${
                    isSelected ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-600'
                  }`}
                >
                  {STAGE_ICONS[stage.stage_id]}
                </div>
                {getStageBadge(stage.status)}
              </div>

              <div className="mt-2">
                <p className="text-[11px] font-bold text-slate-900 leading-tight">
                  {STAGE_SHORT_TITLES[stage.stage_id]}
                </p>
                <p className="text-[10px] text-slate-500 mt-0.5">
                  {stage.completed_operations}/{stage.total_operations} ops
                </p>
              </div>
            </button>
          );
        })}
      </div>

      {/* Active Stage Body */}
      {viewMode === 'operations' ? (
        <div className="space-y-4 pt-2">
          {/* Selected Stage Banner */}
          <div className="p-4 bg-slate-50 border border-slate-200 rounded-xl flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-bold text-slate-900">{selectedStage.title}</span>
                {getStageBadge(selectedStage.status)}
              </div>
              <p className="text-xs text-slate-600 mt-1">{selectedStage.description}</p>
            </div>
            <div className="flex items-center gap-4 text-xs font-semibold text-slate-600">
              <div>
                Total Operations:{' '}
                <span className="font-mono font-bold text-slate-900">
                  {selectedStage.total_operations}
                </span>
              </div>
              <div>
                Completed:{' '}
                <span className="font-mono font-bold text-emerald-600">
                  {selectedStage.completed_operations}
                </span>
              </div>
              {selectedStage.failed_operations > 0 && (
                <div>
                  Failed/Rejected:{' '}
                  <span className="font-mono font-bold text-rose-600">
                    {selectedStage.failed_operations}
                  </span>
                </div>
              )}
            </div>
          </div>

          {/* Operation List */}
          {selectedStage.operations.length === 0 ? (
            <div className="p-8 text-center border border-dashed border-slate-200 rounded-2xl bg-slate-50/50">
              <p className="text-xs font-semibold text-slate-500">
                No operations required or executed in this stage.
              </p>
              <p className="text-[11px] text-slate-400 mt-1">
                Stages only instantiate operations that are scientifically warranted by the dataset and investigation objective.
              </p>
            </div>
          ) : (
            <div className="space-y-2.5">
              {selectedStage.operations.map((op, idx) => {
                const isExpanded = expandedOperationId === op.operation_id;
                return (
                  <div
                    key={op.operation_id}
                    className="border border-slate-200 rounded-xl bg-white overflow-hidden shadow-xs transition hover:border-slate-300"
                  >
                    <div
                      onClick={() =>
                        setExpandedOperationId(isExpanded ? null : op.operation_id)
                      }
                      className="p-3.5 flex items-center justify-between gap-3 cursor-pointer select-none bg-slate-50/40 hover:bg-slate-50"
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <span className="font-mono text-[10px] text-slate-400 bg-slate-100 px-1.5 py-0.5 rounded">
                          OP-{idx + 1}
                        </span>
                        <div className="min-w-0">
                          <p className="text-xs font-bold text-slate-900 truncate">
                            {op.operation_name}
                          </p>
                          <p className="text-[11px] text-slate-500 truncate mt-0.5">
                            {op.purpose}
                          </p>
                        </div>
                      </div>

                      <div className="flex items-center gap-2.5 shrink-0">
                        {op.duration_ms !== undefined && op.duration_ms !== null && (
                          <span className="text-[10px] font-mono text-slate-500">
                            {op.duration_ms}ms
                          </span>
                        )}
                        {getOperationStatusBadge(op.execution_status)}
                        {isExpanded ? (
                          <ChevronDown className="w-4 h-4 text-slate-400" />
                        ) : (
                          <ChevronRight className="w-4 h-4 text-slate-400" />
                        )}
                      </div>
                    </div>

                    {/* Expandable Operation Details */}
                    {isExpanded && (
                      <div className="p-4 border-t border-slate-100 bg-white space-y-3.5 text-xs">
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 bg-slate-50/70 p-3 rounded-xl border border-slate-200/60">
                          <div>
                            <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                              Trigger Condition
                            </span>
                            <p className="text-slate-800 font-medium mt-0.5">{op.trigger}</p>
                          </div>
                          {op.method && (
                            <div>
                              <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                                Method
                              </span>
                              <p className="text-indigo-700 font-mono font-bold mt-0.5">
                                {op.method}
                              </p>
                            </div>
                          )}
                          {op.parent_operation_id && (
                            <div>
                              <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                                Parent Operation
                              </span>
                              <p className="text-slate-700 font-mono mt-0.5">
                                {op.parent_operation_id}
                              </p>
                            </div>
                          )}
                          {op.decision && (
                            <div className="md:col-span-2">
                              <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                                Decision / Conclusion
                              </span>
                              <p className="text-slate-900 font-semibold mt-0.5">{op.decision}</p>
                            </div>
                          )}
                        </div>

                        {op.metrics && Object.keys(op.metrics).length > 0 && (
                          <div>
                            <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                              Computed Statistical Metrics
                            </span>
                            <div className="flex flex-wrap gap-2 mt-1">
                              {Object.entries(op.metrics).map(([k, v]) => (
                                <div
                                  key={k}
                                  className="px-2.5 py-1 bg-slate-100 rounded-lg text-slate-800 font-mono text-[11px]"
                                >
                                  <span className="text-slate-500">{k}:</span>{' '}
                                  <span className="font-bold">
                                    {typeof v === 'number' ? v.toFixed(4) : String(v)}
                                  </span>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}

                        {op.sql_query && (
                          <div>
                            <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                              Executed Query
                            </span>
                            <pre className="p-2.5 bg-slate-900 text-slate-100 rounded-lg font-mono text-[11px] overflow-x-auto mt-1">
                              {op.sql_query}
                            </pre>
                          </div>
                        )}

                        {op.error_details && (
                          <div className="p-3 bg-rose-50 border border-rose-200 rounded-xl text-rose-800">
                            <span className="font-bold">Reason / Error:</span> {op.error_details}
                          </div>
                        )}

                        {op.results && Object.keys(op.results).length > 0 && (
                          <div>
                            <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                              Detailed Output Payload
                            </span>
                            <pre className="p-3 bg-slate-50 border border-slate-200 rounded-xl font-mono text-[10px] text-slate-700 overflow-x-auto mt-1 max-h-48">
                              {JSON.stringify(op.results, null, 2)}
                            </pre>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      ) : (
        /* Adaptive Graph View */
        <div className="space-y-4 pt-2">
          <div className="p-4 bg-slate-900 text-slate-100 rounded-2xl space-y-4">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <div className="flex items-center gap-2">
                <GitFork className="w-4 h-4 text-indigo-400" />
                <span className="text-xs font-bold uppercase tracking-wider text-slate-300">
                  Adaptive Investigation Graph Structure
                </span>
              </div>
              <span className="text-[10px] font-mono text-slate-400">
                {workflowView.graph.nodes.length} operations · {workflowView.graph.edges.length} edges
              </span>
            </div>

            {/* Structured Graph Trace */}
            <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
              {workflowView.graph.nodes.map((node) => {
                const incoming = workflowView.graph.edges.filter((e) => e.target === node.id);
                return (
                  <div
                    key={node.id}
                    className="p-3 bg-slate-800/80 border border-slate-700 rounded-xl space-y-2 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-[10px] text-indigo-400 bg-indigo-950/80 px-1.5 py-0.5 rounded border border-indigo-800/50">
                          {STAGE_SHORT_TITLES[node.stage_id]}
                        </span>
                        <span className="font-bold text-slate-100">{node.label}</span>
                      </div>
                      <span className="text-[10px] font-mono font-semibold px-2 py-0.5 rounded bg-slate-700 text-slate-300">
                        {node.status}
                      </span>
                    </div>

                    {incoming.length > 0 && (
                      <div className="text-[11px] text-slate-400 flex items-center gap-1.5 flex-wrap">
                        <span className="text-slate-500">Preceded by:</span>
                        {incoming.map((e) => (
                          <span
                            key={e.source}
                            className="font-mono text-[10px] bg-slate-900 px-1.5 py-0.2 rounded text-slate-300"
                          >
                            {e.source.split('_op_')[1] || e.source}
                          </span>
                        ))}
                      </div>
                    )}

                    {node.metrics_preview && (
                      <p className="text-[11px] font-mono text-emerald-400">
                        Metrics: {node.metrics_preview}
                      </p>
                    )}
                    {node.decision && (
                      <p className="text-[11px] text-slate-300">
                        <span className="text-slate-400">Decision:</span> {node.decision}
                      </p>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
