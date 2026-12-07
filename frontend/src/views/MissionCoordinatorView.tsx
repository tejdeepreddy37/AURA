import React, { useState, useEffect } from 'react';
import {
  Target,
  RefreshCw,
  AlertCircle,
  ShieldCheck,
  FileCheck,
  Search,
  Activity,
  Info,
} from 'lucide-react';
import { AuraApi } from '../services/api';
import type { MissionResult, UserProfile } from '../types';

interface MissionCoordinatorViewProps {
  currentUser: UserProfile | null;
}

export const MissionCoordinatorView: React.FC<MissionCoordinatorViewProps> = () => {
  const [instances, setInstances] = useState<string[]>([]);
  const [selectedInstanceId, setSelectedInstanceId] = useState<string>('');
  const [customInstanceId, setCustomInstanceId] = useState<string>('');
  const [result, setResult] = useState<MissionResult | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const loadInstances = async () => {
    try {
      const activeList = await AuraApi.listActiveInstances();
      setInstances(activeList);
      const stored = sessionStorage.getItem('aura_active_instance_id');
      if (stored && activeList.includes(stored)) {
        setSelectedInstanceId(stored);
      } else if (activeList.length > 0 && !selectedInstanceId) {
        setSelectedInstanceId(activeList[0]);
        sessionStorage.setItem('aura_active_instance_id', activeList[0]);
      }
    } catch {
      // Ignore errors fetching instance list
    }
  };

  useEffect(() => {
    loadInstances();
  }, []);

  const handleCoordinateMission = async (instanceIdToRun?: string) => {
    const targetId = instanceIdToRun || selectedInstanceId || customInstanceId.trim();
    if (!targetId) {
      setError('Please select or specify a simulator instance ID.');
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const data = await AuraApi.coordinateMission({
        mission_id: `m_${Date.now().toString(36)}`,
        instance_id: targetId,
        window_size: 5,
        min_required_observations: 2,
      });
      setResult(data);
    } catch (err: any) {
      setError(err.message || 'Failed to coordinate mission for target instance.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
        <div>
          <div className="flex items-center gap-3 mb-1">
            <div className="w-10 h-10 rounded-xl bg-purple-50 border border-purple-100 flex items-center justify-center text-purple-600">
              <Target className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-slate-900 tracking-tight">Mission & Recovery Coordinator</h1>
              <p className="text-xs text-slate-500">Read-only orchestrator: synthesizes specialist findings, generates hypotheses, and validates proposals via GovernanceGate.</p>
            </div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-[10px] font-bold px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
            Read-Only Orchestrator
          </span>
        </div>
      </div>

      {/* Instance Target Selector Bar */}
      <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex flex-col sm:flex-row items-center justify-between gap-4">
        <div className="flex flex-col sm:flex-row items-center gap-3 w-full sm:w-auto">
          {instances.length > 0 ? (
            <div className="flex items-center gap-2">
              <label className="text-xs font-bold text-slate-700">Recorded Instance:</label>
              <select
                value={selectedInstanceId}
                onChange={(e) => setSelectedInstanceId(e.target.value)}
                className="px-3 py-1.5 rounded-lg border border-slate-200 text-xs font-mono font-semibold bg-slate-50 text-slate-800"
              >
                {instances.map((id) => (
                  <option key={id} value={id}>
                    {id}
                  </option>
                ))}
              </select>
            </div>
          ) : (
            <div className="relative w-full sm:w-72">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                placeholder="Enter instance ID (e.g. sim_123)..."
                value={customInstanceId}
                onChange={(e) => setCustomInstanceId(e.target.value)}
                className="w-full pl-9 pr-4 py-2 rounded-lg border border-slate-200 text-xs text-slate-900 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-purple-500 font-mono"
              />
            </div>
          )}
        </div>

        <button
          onClick={() => handleCoordinateMission()}
          disabled={loading}
          className="px-4 py-2 rounded-xl bg-purple-600 hover:bg-purple-700 text-white text-xs font-semibold flex items-center gap-2 transition cursor-pointer shadow-sm disabled:opacity-50"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          Run Mission Coordination
        </button>
      </div>

      {/* Error Alert */}
      {error && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs font-medium flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0" />
            <span>{error}</span>
          </div>
          <button onClick={() => setError(null)} className="text-rose-700 font-bold cursor-pointer">✕</button>
        </div>
      )}

      {/* No Analysis Run Yet State */}
      {!result && !loading && (
        <div className="bg-white rounded-2xl border border-slate-200 p-12 text-center shadow-sm max-w-2xl mx-auto my-8">
          <div className="w-12 h-12 rounded-full bg-purple-50 text-purple-600 flex items-center justify-center mx-auto mb-3 border border-purple-100">
            <Activity className="w-6 h-6" />
          </div>
          <h3 className="text-base font-bold text-slate-900 mb-1">No Active Mission Coordination Loaded</h3>
          <p className="text-xs text-slate-500 max-w-md mx-auto mb-6">
            Select a recorded simulation instance or input an instance ID above to run Mission & Recovery Coordination.
          </p>
          {instances.length > 0 && (
            <button
              onClick={() => handleCoordinateMission(instances[0])}
              className="px-4 py-2 rounded-xl bg-purple-600 text-white text-xs font-semibold hover:bg-purple-700 transition cursor-pointer"
            >
              Analyze Active Instance ({instances[0]})
            </button>
          )}
        </div>
      )}

      {/* Loading Spinner */}
      {loading && (
        <div className="bg-white rounded-2xl border border-slate-200 p-12 text-center shadow-sm max-w-xl mx-auto my-8">
          <RefreshCw className="w-8 h-8 animate-spin text-purple-600 mx-auto mb-3" />
          <h3 className="text-sm font-bold text-slate-900">Coordinating Mission & Aggregating Evidence...</h3>
          <p className="text-xs text-slate-500 mt-1">Calling BEA, CPA, and GovernanceGate services...</p>
        </div>
      )}

      {/* Real Mission Result View */}
      {result && !loading && (
        <div className="space-y-6">
          {/* Mission Result Summary Card */}
          <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
              <div>
                <div className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Mission Execution Summary</div>
                <div className="text-lg font-bold text-slate-900 mt-0.5">{result.summary}</div>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <span className={`px-3 py-1 rounded-full text-xs font-bold border ${
                  result.status === 'GOVERNANCE_APPROVED'
                    ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                    : result.status === 'REQUIRES_HUMAN_APPROVAL'
                    ? 'bg-amber-50 text-amber-700 border-amber-200'
                    : result.status === 'GOVERNANCE_DENIED'
                    ? 'bg-rose-50 text-rose-700 border-rose-200'
                    : 'bg-slate-100 text-slate-700 border-slate-200'
                }`}>
                  Status: {result.status}
                </span>
              </div>
            </div>

            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-xs">
              <div className="p-3 bg-slate-50 rounded-xl border border-slate-200">
                <div className="text-[10px] text-slate-400 font-bold uppercase">Mission ID</div>
                <div className="font-mono font-bold text-slate-900 mt-0.5">{result.mission_id}</div>
              </div>
              <div className="p-3 bg-slate-50 rounded-xl border border-slate-200">
                <div className="text-[10px] text-slate-400 font-bold uppercase">Instance ID</div>
                <div className="font-mono font-bold text-slate-900 mt-0.5">{result.instance_id}</div>
              </div>
              <div className="p-3 bg-slate-50 rounded-xl border border-slate-200">
                <div className="text-[10px] text-slate-400 font-bold uppercase">Hypotheses</div>
                <div className="font-bold text-purple-600 mt-0.5">{result.hypotheses.length} synthesized</div>
              </div>
              <div className="p-3 bg-slate-50 rounded-xl border border-slate-200">
                <div className="text-[10px] text-slate-400 font-bold uppercase">Proposal Status</div>
                <div className="font-bold text-slate-900 mt-0.5">{result.proposal ? result.proposal.proposed_action : 'None Created'}</div>
              </div>
            </div>
          </div>

          {/* Synthesized Hypotheses Section */}
          <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
            <div className="flex items-center gap-2">
              <FileCheck className="w-5 h-5 text-purple-600" />
              <h3 className="text-base font-bold text-slate-900">Synthesized Evidence Hypotheses</h3>
            </div>

            <div className="space-y-4">
              {result.hypotheses.map((hyp) => (
                <div key={hyp.hypothesis_id} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-[11px] font-bold text-purple-700 bg-purple-50 px-2 py-0.5 rounded border border-purple-200">
                      {hyp.hypothesis_id}
                    </span>
                    {hyp.supporting_evidence_references.length > 0 && (
                      <span className="text-[10px] font-mono text-slate-500">
                        Refs: {hyp.supporting_evidence_references.join(', ')}
                      </span>
                    )}
                  </div>
                  <div className="font-bold text-slate-900 text-sm">{hyp.statement}</div>
                  <div className="text-slate-600"><span className="font-bold text-slate-700">Interpretation:</span> {hyp.interpretation}</div>
                  <div className="p-2.5 rounded-lg bg-amber-50/60 border border-amber-200 text-amber-900 text-[11px] flex items-start gap-2">
                    <Info className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                    <span><strong className="font-bold">Limitations & Uncertainties:</strong> {hyp.limitations_and_uncertainties}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Governance Validation Result Section */}
          {result.proposal && result.governance_result && (
            <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
              <div className="flex items-center gap-2">
                <ShieldCheck className="w-5 h-5 text-emerald-600" />
                <h3 className="text-base font-bold text-slate-900">Governance Policy Validation</h3>
              </div>

              <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3 text-xs">
                <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
                  <div><span className="text-slate-400 font-medium">Proposed Action:</span> <strong className="text-slate-900 font-mono">{result.proposal.proposed_action}</strong></div>
                  <div><span className="text-slate-400 font-medium">Proposing Agent:</span> <strong className="text-slate-900">{result.proposal.proposing_agent}</strong></div>
                  <div><span className="text-slate-400 font-medium">Policy Allowed:</span> <strong className={result.governance_result.allowed ? 'text-emerald-600' : 'text-rose-600'}>{String(result.governance_result.allowed)}</strong></div>
                  <div><span className="text-slate-400 font-medium">Autonomous Executable:</span> <strong className={result.governance_result.executable ? 'text-emerald-600' : 'text-amber-600'}>{String(result.governance_result.executable)}</strong></div>
                  <div><span className="text-slate-400 font-medium">Requires Approval:</span> <strong className="text-slate-900">{String(result.governance_result.requires_approval)}</strong></div>
                  <div><span className="text-slate-400 font-medium">Reason Code:</span> <strong className="text-slate-900 font-mono">{result.governance_result.reason_code}</strong></div>
                </div>

                <div className="pt-2 border-t border-slate-200 text-slate-700">
                  <strong>Policy Explanation:</strong> {result.governance_result.explanation}
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
