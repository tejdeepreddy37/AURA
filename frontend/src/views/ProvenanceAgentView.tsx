import React, { useState, useEffect } from 'react';
import {
  GitBranch,
  RefreshCw,
  AlertCircle,
  Activity,
  Search,
  Info,
  FileCode,
} from 'lucide-react';
import { AuraApi } from '../services/api';
import type { ProvenancePackage, UserProfile } from '../types';

interface ProvenanceAgentViewProps {
  currentUser: UserProfile | null;
}

export const ProvenanceAgentView: React.FC<ProvenanceAgentViewProps> = () => {
  const [instances, setInstances] = useState<string[]>([]);
  const [selectedInstanceId, setSelectedInstanceId] = useState<string>('');
  const [customInstanceId, setCustomInstanceId] = useState<string>('');
  const [packageData, setPackageData] = useState<ProvenancePackage | null>(null);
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

  const handleAnalyzeProvenance = async (instanceIdToRun?: string) => {
    const targetId = instanceIdToRun || selectedInstanceId || customInstanceId.trim();
    if (!targetId) {
      setError('Please select or specify a simulator instance ID.');
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const data = await AuraApi.analyzeProvenance({
        instance_id: targetId,
        window_size: 5,
        min_required_observations: 2,
      });
      setPackageData(data);
    } catch (err: any) {
      setError(err.message || 'Failed to analyze change provenance for target instance.');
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
              <GitBranch className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-slate-900 tracking-tight">Change & Provenance Agent</h1>
              <p className="text-xs text-slate-500">Read-only specialist agent: correlates step configuration changes with audit trail events to verify change authorization and provenance.</p>
            </div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-[10px] font-bold px-2.5 py-1 rounded-full bg-purple-50 text-purple-700 border border-purple-200">
            Audit Trace Specialist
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
          onClick={() => handleAnalyzeProvenance()}
          disabled={loading}
          className="px-4 py-2 rounded-xl bg-purple-600 hover:bg-purple-700 text-white text-xs font-semibold flex items-center gap-2 transition cursor-pointer shadow-sm disabled:opacity-50"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          Run Provenance Trace Analysis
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

      {/* Initial Empty State */}
      {!packageData && !loading && (
        <div className="bg-white rounded-2xl border border-slate-200 p-12 text-center shadow-sm max-w-2xl mx-auto my-8">
          <div className="w-12 h-12 rounded-full bg-purple-50 text-purple-600 flex items-center justify-center mx-auto mb-3 border border-purple-100">
            <Activity className="w-6 h-6" />
          </div>
          <h3 className="text-base font-bold text-slate-900 mb-1">No Provenance Trace Analysis Loaded</h3>
          <p className="text-xs text-slate-500 max-w-md mx-auto mb-6">
            Select an active simulator instance above to perform audit log change correlation and provenance verification.
          </p>
          {instances.length > 0 && (
            <button
              onClick={() => handleAnalyzeProvenance(instances[0])}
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
          <h3 className="text-sm font-bold text-slate-900">Correlating Audit Trail & Configuration Changes...</h3>
          <p className="text-xs text-slate-500 mt-1">Cross-referencing telemetry step transitions against system audit events...</p>
        </div>
      )}

      {/* Real Provenance Package View */}
      {packageData && !loading && (
        <div className="space-y-6">
          {/* Summary Card */}
          <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
              <div>
                <div className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Provenance Status & Fact Summary</div>
                <div className="text-base font-bold text-slate-900 mt-0.5">{packageData.fact_summary}</div>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <span className={`px-3 py-1 rounded-full text-xs font-bold border ${
                  packageData.status === 'PROVENANCE_VERIFIED'
                    ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                    : packageData.status === 'UNAUTHORIZED_CHANGES_DETECTED'
                    ? 'bg-rose-50 text-rose-700 border-rose-200'
                    : packageData.status === 'NO_CHANGES_DETECTED'
                    ? 'bg-slate-100 text-slate-700 border-slate-200'
                    : 'bg-amber-50 text-amber-700 border-amber-200'
                }`}>
                  Status: {packageData.status}
                </span>
              </div>
            </div>

            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-xs">
              <div className="p-3 bg-slate-50 rounded-xl border border-slate-200">
                <div className="text-[10px] text-slate-400 font-bold uppercase">Package ID</div>
                <div className="font-mono font-bold text-slate-900 mt-0.5">{packageData.package_id}</div>
              </div>
              <div className="p-3 bg-slate-50 rounded-xl border border-slate-200">
                <div className="text-[10px] text-slate-400 font-bold uppercase">Evaluated Observations</div>
                <div className="font-bold text-slate-900 mt-0.5">{packageData.evaluated_observation_count} steps</div>
              </div>
              <div className="p-3 bg-slate-50 rounded-xl border border-slate-200">
                <div className="text-[10px] text-slate-400 font-bold uppercase">Detected Findings</div>
                <div className="font-bold text-purple-600 mt-0.5">{packageData.findings.length} change traces</div>
              </div>
              <div className="p-3 bg-slate-50 rounded-xl border border-slate-200">
                <div className="text-[10px] text-slate-400 font-bold uppercase">Fingerprint</div>
                <div className="font-mono text-[10px] text-slate-700 mt-0.5 truncate">{packageData.initial_state_fingerprint || 'N/A'}</div>
              </div>
            </div>

            <div className="p-3 rounded-xl bg-amber-50/60 border border-amber-200 text-amber-900 text-xs flex items-start gap-2.5">
              <Info className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
              <span><strong className="font-bold">Fact vs. Interpretation Disclaimer:</strong> {packageData.hypothesis_disclaimer}</span>
            </div>
          </div>

          {/* Configuration Change Findings List */}
          <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
            <h3 className="text-base font-bold text-slate-900">Detected Configuration Changes & Provenance Traces</h3>

            {packageData.findings.length === 0 ? (
              <div className="p-8 text-center bg-slate-50 rounded-xl border border-slate-200 text-slate-500 text-xs">
                No configuration or route changes detected across evaluated step transitions.
              </div>
            ) : (
              <div className="space-y-4">
                {packageData.findings.map((f, idx) => (
                  <div key={idx} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-mono font-bold text-slate-900 text-xs flex items-center gap-2">
                        <FileCode className="w-4 h-4 text-purple-600" />
                        Step {f.change.step}: {f.change.metric_name} ({f.change.before_value} &rarr; {f.change.after_value})
                      </span>
                      <span className="font-mono text-[11px] font-bold px-2 py-0.5 rounded bg-purple-50 text-purple-700 border border-purple-200">
                        {f.provenance.classification}
                      </span>
                    </div>

                    <div className="p-3 bg-white rounded-lg border border-slate-200 space-y-1.5 text-slate-700">
                      <div><strong className="font-bold text-slate-900">Audit Explanation:</strong> {f.provenance.explanation}</div>
                      {f.provenance.traceable_audit_event_id && (
                        <div className="font-mono text-[11px] text-slate-500">
                          Linked Audit Event ID: <span className="text-slate-900 font-bold">{f.provenance.traceable_audit_event_id}</span>
                        </div>
                      )}
                      {f.provenance.initiator_identity && (
                        <div className="text-[11px] text-slate-500">
                          Initiator: <span className="text-slate-900 font-bold">{f.provenance.initiator_identity}</span>
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
