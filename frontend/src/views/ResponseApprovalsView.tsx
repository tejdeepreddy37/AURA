import React, { useState, useEffect } from 'react';
import {
  CheckCircle2,
  ShieldAlert,
  UserCheck,
  RefreshCw,
  Lock,
  Zap,
  Key,
  ArrowRight,
  ChevronDown,
} from 'lucide-react';
import { AuraApi } from '../services/api';
import type { IncidentLifecycleResponse, ActionExecutionSchema, IncidentRecordSchema } from '../types';

interface ResponseApprovalsViewProps {
  selectedIncidentId?: string | null;
  onNavigateToIncident?: (incidentId: string) => void;
}

export const ResponseApprovalsView: React.FC<ResponseApprovalsViewProps> = ({
  selectedIncidentId: propIncidentId,
  onNavigateToIncident,
}) => {
  const [incidents, setIncidents] = useState<IncidentRecordSchema[]>([]);
  const [selectedId, setSelectedId] = useState<string>(() => {
    if (propIncidentId) return propIncidentId;
    if (typeof window !== 'undefined') {
      return sessionStorage.getItem('aura_active_incident_id') || sessionStorage.getItem('aura_active_instance_id') || '';
    }
    return '';
  });

  const [lifecycle, setLifecycle] = useState<IncidentLifecycleResponse | null>(null);
  const [latestActions, setLatestActions] = useState<ActionExecutionSchema[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [actionLoadingId, setActionLoadingId] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Sync prop changes
  useEffect(() => {
    if (propIncidentId && propIncidentId !== selectedId) {
      setSelectedId(propIncidentId);
    }
  }, [propIncidentId]);

  const loadIncidents = async () => {
    try {
      const data = await AuraApi.listIncidents({ include_simulated: true });
      setIncidents(data);
    } catch (e) {
      console.warn('Failed to load incidents list:', e);
    }
  };

  const fetchQueue = async () => {
    setLoading(true);
    setError(null);
    try {
      const [latestRes, lifecycleRes] = await Promise.all([
        AuraApi.getLatestActions(20).catch(() => []),
        selectedId ? AuraApi.getIncidentLifecycle(selectedId).catch(() => null) : Promise.resolve(null),
      ]);
      setLatestActions(latestRes);
      setLifecycle(lifecycleRes);
    } catch (err: any) {
      setError(err.message || 'Failed to load approvals queue.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadIncidents();
  }, []);

  useEffect(() => {
    fetchQueue();
  }, [selectedId]);

  const handleSelectIncident = (id: string) => {
    setSelectedId(id);
    if (typeof window !== 'undefined') {
      sessionStorage.setItem('aura_active_incident_id', id);
    }
  };

  const handleApprove = async (executionId: string) => {
    setActionLoadingId(executionId);
    setError(null);
    setMsg(null);
    try {
      await AuraApi.approveAction({ execution_id: executionId });
      setMsg(`Action proposal '${executionId.substring(0, 8)}' approved. Single-use token unlocked for authorized execution.`);
      await fetchQueue();
    } catch (err: any) {
      setError(err.message || 'Approval failed.');
    } finally {
      setActionLoadingId(null);
    }
  };

  const handleExecute = async (execution: ActionExecutionSchema) => {
    setActionLoadingId(execution.id);
    setError(null);
    setMsg(null);
    try {
      await AuraApi.executeAction({
        execution_id: execution.id,
        single_use_token: execution.single_use_token,
      });
      setMsg(`Action '${execution.action_type}' executed successfully. Single-use token consumed.`);
      await fetchQueue();
    } catch (err: any) {
      setError(err.message || 'Execution failed.');
    } finally {
      setActionLoadingId(null);
    }
  };

  // Determine actions to display
  const isScoped = Boolean(selectedId);
  const activeIncident = incidents.find((i) => i.id === selectedId) || lifecycle?.incident;
  
  // Pending actions
  const displayPending = isScoped
    ? (lifecycle?.executions || []).filter((e) => e.status === 'AWAITING_APPROVAL' || e.status === 'APPROVED')
    : latestActions.filter((e) => e.status === 'AWAITING_APPROVAL' || e.status === 'APPROVED');

  // Historical or executed actions
  const displayExecuted = isScoped
    ? (lifecycle?.executions || []).filter((e) => e.status !== 'AWAITING_APPROVAL' && e.status !== 'APPROVED')
    : latestActions.filter((e) => e.status !== 'AWAITING_APPROVAL' && e.status !== 'APPROVED');

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6">
      {/* Top Banner & Incident Selector */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-black tracking-tight text-slate-900 flex items-center gap-2.5">
            <CheckCircle2 className="w-6 h-6 text-indigo-600" />
            <span>Response & Governed Approvals</span>
          </h1>
          <p className="text-xs text-slate-500 font-medium mt-1">
            Governed authorization gate, single-use tokenized nonces, and human approval tracking
          </p>
        </div>

        <div className="flex items-center gap-3">
          {/* Incident Selector Dropdown */}
          <div className="flex items-center gap-2">
            <span className="text-xs font-bold text-slate-500">Incident:</span>
            <div className="relative">
              <select
                value={selectedId}
                onChange={(e) => handleSelectIncident(e.target.value)}
                className="pl-3 pr-8 py-2 bg-white border border-slate-200 rounded-xl text-xs font-semibold text-slate-800 appearance-none cursor-pointer focus:outline-none focus:ring-2 focus:ring-indigo-500/20 shadow-sm"
              >
                <option value="">All Incidents / Global Queue</option>
                {incidents.map((inc) => (
                  <option key={inc.id} value={inc.id}>
                    {inc.incident_number} — {inc.title} ({inc.lifecycle_state})
                  </option>
                ))}
              </select>
              <ChevronDown className="w-3.5 h-3.5 text-slate-400 absolute right-2.5 top-3 pointer-events-none" />
            </div>
          </div>

          <button
            onClick={fetchQueue}
            disabled={loading}
            className="p-2.5 bg-white border border-slate-200 text-slate-700 rounded-xl hover:bg-slate-50 transition flex items-center gap-2 cursor-pointer shadow-sm disabled:opacity-50"
            title="Refresh Queue"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {msg && (
        <div className="p-4 bg-emerald-50 border border-emerald-200 text-emerald-900 rounded-xl text-xs font-semibold flex items-center justify-between">
          <span>{msg}</span>
          <button onClick={() => setMsg(null)} className="text-emerald-700 font-bold cursor-pointer">✕</button>
        </div>
      )}

      {error && (
        <div className="p-4 bg-rose-50 border border-rose-200 text-rose-800 rounded-xl text-xs font-semibold flex items-center justify-between">
          <span>{error}</span>
          <button onClick={() => setError(null)} className="text-rose-700 font-bold cursor-pointer">✕</button>
        </div>
      )}

      {/* Scoped Context Banner */}
      {isScoped && (
        <div className="p-3.5 bg-indigo-50 border border-indigo-200 rounded-xl flex flex-wrap items-center justify-between gap-3 text-xs text-indigo-900 shadow-sm">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-indigo-600 shrink-0" />
            <span>
              Viewing governance approvals scoped to incident{' '}
              <strong>{activeIncident?.incident_number || selectedId.substring(0, 8)}</strong>{' '}
              ({activeIncident?.title || 'Active Incident'})
            </span>
          </div>
          {onNavigateToIncident && (
            <button
              onClick={() => onNavigateToIncident(selectedId)}
              className="text-xs font-bold text-indigo-700 hover:text-indigo-900 flex items-center gap-1 cursor-pointer"
            >
              <span>Open in Investigation Workspace</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      )}

      {/* Governance Explanatory Notice */}
      <div className="p-4 bg-slate-900 text-slate-200 rounded-2xl border border-slate-800 flex items-start gap-3 text-xs leading-relaxed">
        <ShieldAlert className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" />
        <div className="space-y-1">
          <p className="font-bold text-white">
            GovernanceGate Authorization Invariant: Single-Use Tokens Require Prior Human Approval
          </p>
          <p className="text-slate-400 text-[11px]">
            High-impact containment and remediation actions (such as credential revocation or ledger rollback) are gated by policy. 
            A generated single-use nonce is locked and cannot be executed until an authorized human operator grants explicit approval.
            Once approved, the token can be consumed exactly once.
          </p>
        </div>
      </div>

      {/* 1. PRIMARY QUEUE: ACTION PROPOSALS AWAITING REVIEW & EXECUTION */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-black text-slate-900 uppercase tracking-wide flex items-center gap-2">
            <span>Pending & Approved Action Proposals</span>
            <span className="px-2 py-0.5 rounded-full bg-indigo-100 text-indigo-800 text-[11px] font-bold">
              {displayPending.length}
            </span>
          </h2>
          {isScoped && (
            <button
              onClick={() => setSelectedId('')}
              className="text-xs font-semibold text-slate-500 hover:text-slate-800 underline cursor-pointer"
            >
              View Global Queue
            </button>
          )}
        </div>

        {displayPending.length === 0 ? (
          <div className="p-8 text-center bg-white rounded-2xl border border-slate-200/80 shadow-sm space-y-2">
            <UserCheck className="w-8 h-8 text-emerald-500 mx-auto" />
            <h3 className="text-xs font-bold text-slate-800 uppercase tracking-wide">
              {isScoped ? `No Actions Awaiting Approval for ${activeIncident?.incident_number || selectedId}` : 'No Pending Approvals in Queue'}
            </h3>
            <p className="text-xs text-slate-500 max-w-sm mx-auto font-medium">
              All high-risk response proposals have been evaluated, approved, or executed.
            </p>
            {isScoped && onNavigateToIncident && (
              <button
                onClick={() => onNavigateToIncident(selectedId)}
                className="mt-2 px-3 py-1.5 bg-indigo-600 text-white text-xs font-semibold rounded-lg hover:bg-indigo-700 transition cursor-pointer"
              >
                Go to Investigation Workspace
              </button>
            )}
          </div>
        ) : (
          <div className="space-y-4">
            {displayPending.map((exec) => {
              const isLoading = actionLoadingId === exec.id;
              const targetIncidentId = exec.incident_id || selectedId;
              const matchingInc = incidents.find((i) => i.id === targetIncidentId);
              const isApproved = Boolean(exec.approved_by_user_id || exec.status === 'APPROVED');
              const isExecuted = exec.status === 'EXECUTED';

              return (
                <div
                  key={exec.id}
                  className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-4 text-xs"
                >
                  {/* Card Header */}
                  <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-slate-100">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-bold text-sm text-slate-900">{exec.action_type}</span>
                      <span
                        className={`text-[10px] font-extrabold px-2 py-0.5 rounded border ${
                          isExecuted
                            ? 'bg-emerald-100 text-emerald-800 border-emerald-200'
                            : isApproved
                            ? 'bg-indigo-100 text-indigo-800 border-indigo-200'
                            : 'bg-amber-100 text-amber-800 border-amber-200'
                        }`}
                      >
                        {exec.status}
                      </span>
                      {matchingInc && (
                        <span className="font-mono text-[11px] bg-slate-100 text-slate-700 px-2 py-0.5 rounded font-bold">
                          {matchingInc.incident_number}
                        </span>
                      )}
                    </div>

                    <div className="flex items-center gap-3">
                      <span className="font-mono text-[10px] text-slate-400">
                        Proposal ID: {exec.id.substring(0, 12)}...
                      </span>
                      {targetIncidentId && onNavigateToIncident && (
                        <button
                          onClick={() => onNavigateToIncident(targetIncidentId)}
                          className="text-xs font-bold text-indigo-600 hover:text-indigo-800 hover:underline flex items-center gap-1 cursor-pointer"
                        >
                          <span>Investigation Workspace</span>
                          <ArrowRight className="w-3 h-3" />
                        </button>
                      )}
                    </div>
                  </div>

                  {/* 5-Point Governance Information Architecture */}
                  <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-5 gap-3 bg-slate-50/70 p-3.5 rounded-xl border border-slate-200/80">
                    <div>
                      <span className="text-slate-400 block text-[10px] font-bold uppercase tracking-wider">
                        Incident ID
                      </span>
                      <span className="font-mono font-bold text-slate-800 truncate block mt-0.5">
                        {matchingInc?.incident_number || targetIncidentId || 'GLOBAL'}
                      </span>
                    </div>

                    <div>
                      <span className="text-slate-400 block text-[10px] font-bold uppercase tracking-wider">
                        Proposed Action
                      </span>
                      <span className="font-bold text-indigo-700 block mt-0.5">{exec.action_type}</span>
                    </div>

                    <div>
                      <span className="text-slate-400 block text-[10px] font-bold uppercase tracking-wider">
                        Governance Decision
                      </span>
                      <span className="font-bold text-slate-800 block mt-0.5">
                        {exec.governance_reason_code || 'REQUIRE_HUMAN_APPROVAL'}
                      </span>
                    </div>

                    <div>
                      <span className="text-slate-400 block text-[10px] font-bold uppercase tracking-wider">
                        Human Approval Status
                      </span>
                      <span
                        className={`font-bold block mt-0.5 ${
                          isApproved ? 'text-emerald-700' : 'text-amber-700'
                        }`}
                      >
                        {isApproved ? 'APPROVED (Operator)' : 'AWAITING APPROVAL'}
                      </span>
                    </div>

                    <div>
                      <span className="text-slate-400 block text-[10px] font-bold uppercase tracking-wider">
                        Execution Status
                      </span>
                      <span
                        className={`font-bold block mt-0.5 ${
                          isExecuted ? 'text-emerald-700' : 'text-slate-700'
                        }`}
                      >
                        {exec.status}
                      </span>
                    </div>
                  </div>

                  {/* Policy Reasoning */}
                  {exec.explanation && (
                    <p className="text-[11px] text-slate-600 leading-relaxed bg-slate-50 p-3 rounded-xl border border-slate-100">
                      <strong>Policy Rationale:</strong> {exec.explanation}
                    </p>
                  )}

                  {/* Explicit Token Nonce State */}
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-3 bg-purple-50/50 rounded-xl border border-purple-200">
                    <div className="flex items-center gap-2">
                      <Key className="w-4 h-4 text-purple-600 shrink-0" />
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="text-[11px] font-mono text-purple-900 font-bold">
                            Token: {exec.single_use_token || 'TOKEN_PENDING_GENERATION'}
                          </span>
                          <span
                            className={`text-[10px] font-bold px-1.5 py-0.5 rounded ${
                              exec.token_used
                                ? 'bg-slate-200 text-slate-700'
                                : isApproved
                                ? 'bg-emerald-100 text-emerald-800'
                                : 'bg-amber-100 text-amber-800'
                            }`}
                          >
                            {exec.token_used ? 'CONSUMED' : isApproved ? 'UNLOCKED (Ready)' : 'LOCKED (Approval Required)'}
                          </span>
                        </div>
                        <p className="text-[10px] text-purple-700 mt-0.5">
                          {isApproved
                            ? 'Single-use cryptographic nonce unlocked. Ready to execute authorized response.'
                            : 'Single-use nonce is locked. A generated token does not grant execution rights without human approval.'}
                        </p>
                      </div>
                    </div>

                    {/* Operational Action Buttons */}
                    <div className="flex items-center gap-2 shrink-0">
                      {exec.status === 'AWAITING_APPROVAL' && (
                        <button
                          onClick={() => handleApprove(exec.id)}
                          disabled={isLoading}
                          className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white font-bold text-xs rounded-xl transition flex items-center gap-2 cursor-pointer disabled:opacity-50 shadow-sm"
                        >
                          {isLoading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Lock className="w-3.5 h-3.5" />}
                          <span>Grant Human Approval</span>
                        </button>
                      )}

                      {exec.status === 'APPROVED' && !exec.token_used && (
                        <button
                          onClick={() => handleExecute(exec)}
                          disabled={isLoading}
                          className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs rounded-xl transition flex items-center gap-2 cursor-pointer disabled:opacity-50 shadow-sm"
                        >
                          {isLoading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Zap className="w-3.5 h-3.5" />}
                          <span>Execute with Single-Use Token</span>
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* 2. RECENT EXECUTED GOVERNED ACTIONS HISTORY */}
      {displayExecuted.length > 0 && (
        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm p-6 space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100">
            <h3 className="text-xs font-black uppercase tracking-wider text-slate-700 flex items-center gap-2">
              <span>Executed & Completed Response History</span>
              <span className="text-[10px] px-2 py-0.5 rounded bg-slate-100 text-slate-600 font-bold">
                {displayExecuted.length}
              </span>
            </h3>
            <span className="text-[11px] text-slate-400">Audit trail logged to database</span>
          </div>

          <div className="divide-y divide-slate-100">
            {displayExecuted.slice(0, 10).map((exec) => (
              <div key={exec.id} className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
                <div className="space-y-0.5">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-slate-900">{exec.action_type}</span>
                    <span className="text-[10px] font-extrabold px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200">
                      {exec.status}
                    </span>
                    <span className="font-mono text-[10px] text-slate-400">
                      Incident: {exec.incident_id?.substring(0, 10) || exec.instance_id}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-500">{exec.explanation || 'Remediation completed.'}</p>
                </div>

                <div className="flex items-center gap-3 shrink-0 text-right">
                  <div className="text-[10px] text-slate-400 font-mono">
                    Token Consumed &bull; {new Date(exec.created_at).toLocaleString()}
                  </div>
                  {exec.incident_id && onNavigateToIncident && (
                    <button
                      onClick={() => onNavigateToIncident(exec.incident_id as string)}
                      className="text-xs font-bold text-indigo-600 hover:text-indigo-800 cursor-pointer"
                    >
                      Workspace &rarr;
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
