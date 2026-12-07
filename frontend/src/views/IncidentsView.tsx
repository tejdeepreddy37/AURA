import React, { useState, useEffect } from 'react';
import { 
  ShieldAlert, 
  Plus, 
  Search, 
  Filter, 
  ChevronRight, 
  FlaskConical,
  RefreshCw,
  Play
} from 'lucide-react';
import { AuraApi } from '../services/api';
import type { IncidentRecordSchema } from '../types';
import { CreateIncidentModal } from '../components/CreateIncidentModal';

interface IncidentsViewProps {
  onSelectIncident: (incidentId: string) => void;
  onNavigateToLiveDemo?: () => void;
}

export const IncidentsView: React.FC<IncidentsViewProps> = ({ onSelectIncident, onNavigateToLiveDemo }) => {
  const [incidents, setIncidents] = useState<IncidentRecordSchema[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  
  // Practical Triage Filters
  const [includeSimulated, setIncludeSimulated] = useState(true);
  const [selectedEnv, setSelectedEnv] = useState<'ALL' | 'OPERATIONAL' | 'SIMULATED'>('ALL');
  const [selectedSeverity, setSelectedSeverity] = useState<string>('ALL');
  const [selectedLifecycle, setSelectedLifecycle] = useState<string>('ALL');
  const [selectedRecovery, setSelectedRecovery] = useState<string>('ALL');
  const [searchQuery, setSearchQuery] = useState('');
  
  // Intake Modal
  const [isModalOpen, setIsModalOpen] = useState(false);

  const fetchIncidents = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await AuraApi.listIncidents({
        include_simulated: includeSimulated,
        severity: selectedSeverity !== 'ALL' ? selectedSeverity : undefined,
      });
      setIncidents(data);
    } catch (err: any) {
      setError(err.message || 'Failed to load incidents.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchIncidents();
  }, [includeSimulated, selectedSeverity]);

  const filteredIncidents = incidents.filter((inc) => {
    // 1. Text search
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      const match =
        inc.incident_number.toLowerCase().includes(q) ||
        inc.title.toLowerCase().includes(q) ||
        inc.affected_service.toLowerCase().includes(q) ||
        (inc.affected_account_id && inc.affected_account_id.toLowerCase().includes(q));
      if (!match) return false;
    }

    // 2. Environment filter
    if (selectedEnv === 'OPERATIONAL' && inc.is_simulated) return false;
    if (selectedEnv === 'SIMULATED' && !inc.is_simulated) return false;

    // 3. Lifecycle filter
    const stateUpper = inc.lifecycle_state?.toUpperCase() || '';
    if (selectedLifecycle === 'ACTIVE' && !['OPEN', 'ACTIVE', 'INVESTIGATING'].includes(stateUpper)) {
      return false;
    }
    if (selectedLifecycle === 'CONTAINED' && !['CONTAINED', 'RECOVERING'].includes(stateUpper)) {
      return false;
    }
    if (selectedLifecycle === 'RESOLVED' && stateUpper !== 'RESOLVED') {
      return false;
    }
    if (selectedLifecycle === 'ESCALATED' && stateUpper !== 'ESCALATED') {
      return false;
    }

    // 4. Recovery filter
    const hasRecovered = Boolean(inc.recovered_amount && inc.recovered_amount > 0);
    if (selectedRecovery === 'RECOVERED' && !hasRecovered) return false;
    if (selectedRecovery === 'PENDING' && hasRecovered) return false;

    return true;
  });

  const formatDateUnambiguous = (dateStr: string) => {
    const d = new Date(dateStr);
    if (isNaN(d.getTime())) return dateStr;
    const day = d.getDate().toString().padStart(2, '0');
    const month = d.toLocaleString('en-US', { month: 'short' });
    const year = d.getFullYear();
    const hours = d.getHours().toString().padStart(2, '0');
    const mins = d.getMinutes().toString().padStart(2, '0');
    return `${day} ${month} ${year}, ${hours}:${mins}`;
  };

  const getSeverityBadgeClass = (severity: string) => {
    switch (severity.toUpperCase()) {
      case 'CRITICAL':
        return 'bg-rose-100 text-rose-800 border-rose-200';
      case 'HIGH':
        return 'bg-amber-100 text-amber-800 border-amber-200';
      case 'MEDIUM':
        return 'bg-indigo-100 text-indigo-800 border-indigo-200';
      default:
        return 'bg-slate-100 text-slate-700 border-slate-200';
    }
  };

  const getLifecycleBadgeClass = (state: string) => {
    switch (state.toUpperCase()) {
      case 'OPEN':
        return 'bg-amber-500/10 text-amber-600 border-amber-200';
      case 'INVESTIGATING':
        return 'bg-indigo-500/10 text-indigo-600 border-indigo-200';
      case 'APPROVED':
      case 'RESOLVED':
        return 'bg-emerald-500/10 text-emerald-600 border-emerald-200';
      case 'ESCALATED':
        return 'bg-rose-500/10 text-rose-600 border-rose-200';
      default:
        return 'bg-slate-500/10 text-slate-600 border-slate-200';
    }
  };

  return (
    <div className="p-6 space-y-6 max-w-7xl mx-auto">
      {/* Top Banner */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-black tracking-tight text-slate-900 flex items-center gap-2.5">
            <ShieldAlert className="w-6 h-6 text-indigo-600" />
            <span>Operational Incident Command</span>
          </h1>
          <p className="text-xs text-slate-500 font-medium mt-1">
            Real-world incident intake, evidence timeline, and multi-agent recovery authorization
          </p>
        </div>
        <div className="flex items-center gap-3">
          {onNavigateToLiveDemo && (
            <button
              onClick={onNavigateToLiveDemo}
              className="px-4 py-2.5 bg-gradient-to-r from-emerald-500 to-teal-600 hover:from-emerald-600 hover:to-teal-700 text-white rounded-xl font-bold text-xs shadow-md shadow-emerald-500/20 transition flex items-center gap-2 cursor-pointer border border-emerald-400/30"
            >
              <Play className="w-4 h-4 fill-current text-emerald-100" />
              <span>Live Incident Demo</span>
            </button>
          )}
          <button
            onClick={fetchIncidents}
            className="p-2.5 bg-white border border-slate-200 rounded-xl text-slate-600 hover:text-slate-900 hover:bg-slate-50 transition cursor-pointer shadow-sm"
            title="Refresh Incidents"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
          <button
            onClick={() => setIsModalOpen(true)}
            className="px-4 py-2.5 bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-700 hover:to-purple-700 text-white rounded-xl font-bold text-xs shadow-md shadow-indigo-500/20 transition flex items-center gap-2 cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            <span>Create Incident</span>
          </button>
        </div>
      </div>

      {/* Filter Toolbar */}
      <div className="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-sm flex flex-wrap items-center justify-between gap-4">
        {/* Search */}
        <div className="relative flex-1 min-w-[240px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search by INC number, title, or service..."
            className="w-full pl-10 pr-4 py-2 bg-slate-50 border border-slate-200 rounded-xl text-xs font-medium text-slate-900 focus:bg-white focus:border-indigo-500 focus:outline-none transition"
          />
        </div>

        {/* Environment Filter */}
        <div className="flex items-center gap-2">
          <span className="text-xs font-bold text-slate-500 uppercase tracking-wider flex items-center gap-1">
            <FlaskConical className="w-3.5 h-3.5" /> Scope:
          </span>
          <div className="flex items-center gap-1 bg-slate-100 p-1 rounded-xl">
            {(['ALL', 'OPERATIONAL', 'SIMULATED'] as const).map((env) => (
              <button
                key={env}
                onClick={() => {
                  setSelectedEnv(env);
                  if (env === 'OPERATIONAL') setIncludeSimulated(false);
                  else if (env === 'SIMULATED') setIncludeSimulated(true);
                  else setIncludeSimulated(true);
                }}
                className={`px-2.5 py-1 rounded-lg text-[11px] font-bold transition cursor-pointer ${
                  selectedEnv === env
                    ? 'bg-white text-indigo-700 shadow-sm'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {env === 'ALL' ? 'All' : env === 'OPERATIONAL' ? 'Operational' : 'Simulated'}
              </button>
            ))}
          </div>
        </div>

        {/* Severity Filter */}
        <div className="flex items-center gap-2">
          <span className="text-xs font-bold text-slate-500 uppercase tracking-wider flex items-center gap-1">
            <Filter className="w-3.5 h-3.5" /> Severity:
          </span>
          <div className="flex items-center gap-1 bg-slate-100 p-1 rounded-xl">
            {['ALL', 'CRITICAL', 'HIGH', 'MEDIUM', 'LOW'].map((sev) => (
              <button
                key={sev}
                onClick={() => setSelectedSeverity(sev)}
                className={`px-2.5 py-1 rounded-lg text-[11px] font-bold transition cursor-pointer ${
                  selectedSeverity === sev
                    ? 'bg-white text-indigo-700 shadow-sm'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {sev}
              </button>
            ))}
          </div>
        </div>

        {/* Lifecycle Filter */}
        <div className="flex items-center gap-2">
          <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">Lifecycle:</span>
          <select
            value={selectedLifecycle}
            onChange={(e) => setSelectedLifecycle(e.target.value)}
            className="px-2.5 py-1.5 bg-slate-100 border border-slate-200 rounded-xl text-xs font-bold text-slate-700 focus:bg-white focus:outline-none transition cursor-pointer"
          >
            <option value="ALL">All Lifecycles</option>
            <option value="ACTIVE">Active / Investigating</option>
            <option value="CONTAINED">Contained / Recovering</option>
            <option value="RESOLVED">Resolved</option>
            <option value="ESCALATED">Escalated</option>
          </select>
        </div>

        {/* Recovery Filter */}
        <div className="flex items-center gap-2">
          <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">Recovery:</span>
          <select
            value={selectedRecovery}
            onChange={(e) => setSelectedRecovery(e.target.value)}
            className="px-2.5 py-1.5 bg-slate-100 border border-slate-200 rounded-xl text-xs font-bold text-slate-700 focus:bg-white focus:outline-none transition cursor-pointer"
          >
            <option value="ALL">All Recovery States</option>
            <option value="RECOVERED">Recovered</option>
            <option value="PENDING">Pending Recovery</option>
          </select>
        </div>
      </div>

      {/* Incidents Table */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-slate-500 text-xs font-medium">
            Loading operational incidents...
          </div>
        ) : error ? (
          <div className="p-12 text-center text-rose-600 text-xs font-medium">
            {error}
          </div>
        ) : filteredIncidents.length === 0 ? (
          <div className="p-12 text-center space-y-3">
            <div className="w-12 h-12 rounded-full bg-slate-100 text-slate-400 flex items-center justify-center mx-auto">
              <ShieldAlert className="w-6 h-6" />
            </div>
            <h3 className="text-sm font-bold text-slate-800">No Operational Incidents Found</h3>
            <p className="text-xs text-slate-500 max-w-sm mx-auto font-medium">
              No operational incidents match your filters. Click &ldquo;Create Incident&rdquo; or toggle &ldquo;Include Simulation Data&rdquo;.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-slate-50/80 text-[11px] font-extrabold text-slate-400 uppercase tracking-wider border-b border-slate-200/60">
                  <th className="py-3.5 px-5">Incident Reference</th>
                  <th className="py-3.5 px-4">Title & Attack Context</th>
                  <th className="py-3.5 px-4">Environment</th>
                  <th className="py-3.5 px-4">Affected Resource</th>
                  <th className="py-3.5 px-4">Financial Exposure</th>
                  <th className="py-3.5 px-4">Lifecycle State</th>
                  <th className="py-3.5 px-4">Recovery Status</th>
                  <th className="py-3.5 px-4">Detected At</th>
                  <th className="py-3.5 px-5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-xs font-medium">
                {filteredIncidents.map((inc) => {
                  const humanTitle = inc.title?.includes("PHISHING_UNAUTHORIZED_TRANSFER")
                    ? "Phishing → Unauthorized Transfer"
                    : inc.title?.includes("INSIDER_DATA_EXFILTRATION")
                    ? "Insider Threat → Unauthorized Exfiltration"
                    : inc.title?.includes("RANSOMWARE")
                    ? "Ransomware Encryption Attack"
                    : inc.title?.includes("CREDENTIAL_STUFFING")
                    ? "Credential Stuffing & Account Takeover"
                    : inc.title;

                  const hasRecovery = (inc.recovered_amount ?? 0) > 0;
                  const hasPrevented = (inc.prevented_loss ?? 0) > 0;

                  return (
                    <tr
                      key={inc.id}
                      onClick={() => onSelectIncident(inc.id)}
                      className="hover:bg-violet-50/50 transition cursor-pointer group"
                    >
                      <td className="py-4 px-5">
                        <div className="flex flex-col gap-1">
                          <span className="font-mono font-bold text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded border border-indigo-100 whitespace-nowrap">
                            {inc.incident_number}
                          </span>
                          <span className={`text-[10px] font-extrabold px-1.5 py-0.5 rounded text-center border ${getSeverityBadgeClass(inc.severity)}`}>
                            {inc.severity}
                          </span>
                        </div>
                      </td>
                      <td className="py-4 px-4 max-w-sm">
                        <p className="font-bold text-slate-900 group-hover:text-indigo-600 transition truncate">
                          {humanTitle}
                        </p>
                        <div className="flex items-center gap-1.5 mt-1 flex-wrap">
                          {inc.scenario_id && (
                            <span className="font-mono text-[9px] text-slate-500 bg-slate-100 px-1.5 py-0.5 rounded">
                              {inc.scenario_id}
                            </span>
                          )}
                          {inc.source && (
                            <span className="text-[10px] text-slate-400">
                              via {inc.source}
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="py-4 px-4 whitespace-nowrap">
                        {inc.is_simulated ? (
                          <span className="text-[10px] font-extrabold px-2 py-0.5 rounded bg-purple-100 text-purple-700 border border-purple-200 inline-flex items-center gap-1">
                            <FlaskConical className="w-3 h-3" /> SIMULATED
                          </span>
                        ) : (
                          <span className="text-[10px] font-extrabold px-2 py-0.5 rounded bg-emerald-100 text-emerald-700 border border-emerald-200">
                            OPERATIONAL
                          </span>
                        )}
                      </td>
                      <td className="py-4 px-4 whitespace-nowrap">
                        <span className="font-mono text-slate-700 bg-slate-100 px-2 py-0.5 rounded text-[11px] block truncate max-w-[140px]">
                          {inc.affected_service}
                        </span>
                        {inc.affected_account_id && (
                          <span className="font-mono text-[10px] text-purple-700 bg-purple-50 px-1.5 py-0.2 rounded border border-purple-200 mt-0.5 inline-block">
                            {inc.affected_account_id}
                          </span>
                        )}
                      </td>
                      <td className="py-4 px-4 whitespace-nowrap">
                        {((inc.confirmed_loss ?? 0) > 0 || (inc.potential_loss ?? 0) > 0) ? (
                          <div className="space-y-0.5">
                            <div className="text-[11px] font-bold text-rose-600">
                              ₹{(inc.confirmed_loss || inc.potential_loss || 0).toLocaleString()}
                            </div>
                            {hasPrevented && (
                              <div className="text-[10px] font-semibold text-purple-700">
                                ₹{inc.prevented_loss!.toLocaleString()} prevented
                              </div>
                            )}
                          </div>
                        ) : (
                          <span className="text-slate-400 text-[11px]">N/A</span>
                        )}
                      </td>
                      <td className="py-4 px-4 whitespace-nowrap">
                        <span className={`px-2.5 py-1 rounded-full font-bold text-[11px] border ${getLifecycleBadgeClass(inc.lifecycle_state)}`}>
                          {inc.lifecycle_state}
                        </span>
                      </td>
                      <td className="py-4 px-4 whitespace-nowrap">
                        {hasRecovery ? (
                          <span className="text-[10px] font-extrabold px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 border border-emerald-300 inline-flex items-center gap-1">
                            ✓ ₹{inc.recovered_amount!.toLocaleString()} RESTORED
                          </span>
                        ) : inc.lifecycle_state === 'CONTAINED' || inc.lifecycle_state === 'RECOVERING' ? (
                          <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 border border-indigo-200">
                            IN PROGRESS
                          </span>
                        ) : (
                          <span className="text-slate-400 text-[11px]">Pending</span>
                        )}
                      </td>
                      <td className="py-4 px-4 text-slate-500 text-[11px] whitespace-nowrap">
                        {formatDateUnambiguous(inc.time_detected)}
                      </td>
                      <td className="py-4 px-5 text-right whitespace-nowrap">
                        <span className="inline-flex items-center gap-1 text-indigo-600 font-bold text-xs group-hover:translate-x-0.5 transition">
                          Investigate <ChevronRight className="w-3.5 h-3.5" />
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Intake Modal */}
      <CreateIncidentModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        onSuccess={(created) => {
          fetchIncidents();
          onSelectIncident(created.incident.id);
        }}
      />
    </div>
  );
};
