import React, { useState, useEffect } from 'react';
import {
  ScrollText,
  RefreshCw,
  AlertCircle,
  Search,
  Filter,
  Eye,
  ShieldAlert,
  Calendar,
  User,
  KeyRound,
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  X,
} from 'lucide-react';
import { AuraApi } from '../services/api';
import type { AuditLogEvent, UserProfile } from '../types';

interface AuditLogsViewProps {
  currentUser: UserProfile | null;
}

export const AuditLogsView: React.FC<AuditLogsViewProps> = ({ currentUser }) => {
  const [logs, setLogs] = useState<AuditLogEvent[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [isForbidden, setIsForbidden] = useState<boolean>(false);

  // Filters & Pagination
  const [categoryFilter, setCategoryFilter] = useState<'operational' | 'legacy_cyber' | 'all'>('operational');
  const [eventTypeFilter, setEventTypeFilter] = useState<string>('');
  const [userSearchQuery, setUserSearchQuery] = useState<string>('');
  const [offset, setOffset] = useState<number>(0);
  const limit = 20;

  // Selected Log Inspect Modal
  const [selectedLog, setSelectedLog] = useState<AuditLogEvent | null>(null);

  // Collapsible Attacker Steps Grouping
  const [expandedAttackerGroups, setExpandedAttackerGroups] = useState<Record<string, boolean>>({});

  const toggleAttackerGroup = (groupId: string) => {
    setExpandedAttackerGroups((prev) => ({
      ...prev,
      [groupId]: !prev[groupId],
    }));
  };

  const hasAuditPermission =
    currentUser?.permissions?.includes('audit:view') ||
    currentUser?.roles?.includes('SUPER_ADMIN') ||
    currentUser?.roles?.includes('OPERATOR') ||
    currentUser?.roles?.includes('ANALYST') ||
    currentUser?.roles?.includes('DECISION_MAKER') ||
    currentUser?.primary_role === 'ADMIN' ||
    currentUser?.primary_role === 'SUPER_ADMIN';

  const fetchLogs = async () => {
    if (!hasAuditPermission) {
      setIsForbidden(true);
      setLoading(false);
      return;
    }

    setLoading(true);
    setError(null);
    setIsForbidden(false);

    try {
      const data = await AuraApi.listAuditLogs({
        eventType: eventTypeFilter.trim() || undefined,
        category: categoryFilter,
        limit,
        offset,
      });
      setLogs(data);
    } catch (err: any) {
      if (err.statusCode === 403 || err.errorCode === 'FORBIDDEN') {
        setIsForbidden(true);
      } else {
        setError(err.message || 'Failed to retrieve system audit logs.');
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLogs();
  }, [categoryFilter, eventTypeFilter, offset, hasAuditPermission]);

  if (isForbidden || !hasAuditPermission) {
    return (
      <div className="max-w-4xl mx-auto my-12">
        <div className="bg-rose-50 border border-rose-200 rounded-2xl p-8 text-center shadow-sm">
          <ShieldAlert className="w-12 h-12 text-rose-600 mx-auto mb-3" />
          <h3 className="text-base font-bold text-rose-900 mb-1">Access Restricted</h3>
          <p className="text-xs text-rose-700 max-w-md mx-auto">
            Viewing enterprise audit logs requires <code className="font-mono font-bold bg-rose-100 px-1 py-0.5 rounded">audit:view</code> permission. Access denied (HTTP 403 Forbidden).
          </p>
        </div>
      </div>
    );
  }

  const filteredLogs = logs.filter((log) => {
    if (!userSearchQuery.trim()) return true;
    const q = userSearchQuery.toLowerCase();
    const matchesUser = log.user_id?.toLowerCase().includes(q) || false;
    const matchesSession = log.session_id.toLowerCase().includes(q);
    const matchesType = log.event_type.toLowerCase().includes(q);
    const matchesResource = log.resource_id?.toLowerCase().includes(q) || false;
    return matchesUser || matchesSession || matchesType || matchesResource;
  });

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
        <div>
          <div className="flex items-center gap-3 mb-1">
            <div className="w-10 h-10 rounded-xl bg-purple-50 border border-purple-100 flex items-center justify-center text-purple-600">
              <ScrollText className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-slate-900 tracking-tight">Audit Logs</h1>
              <p className="text-xs text-slate-500">Immutable system event ledger, authorization decisions, and agent activity logs.</p>
            </div>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={fetchLogs}
            disabled={loading}
            className="px-4 py-2 rounded-xl border border-slate-200 bg-white text-slate-700 text-xs font-semibold hover:bg-slate-50 flex items-center gap-2 transition cursor-pointer disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh Logs
          </button>
        </div>
      </div>

      {/* Error Notice */}
      {error && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs font-medium flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0" />
            <span>{error}</span>
          </div>
          <button onClick={() => setError(null)} className="text-rose-700 font-bold cursor-pointer">✕</button>
        </div>
      )}

      {/* Category Selection Tabs */}
      <div className="flex items-center gap-2 border-b border-slate-200 pb-2 flex-wrap">
        <button
          onClick={() => {
            setCategoryFilter('operational');
            setOffset(0);
          }}
          className={`px-3.5 py-1.5 rounded-xl text-xs font-bold transition flex items-center gap-1.5 cursor-pointer ${
            categoryFilter === 'operational'
              ? 'bg-purple-600 text-white shadow-sm'
              : 'bg-white text-slate-600 hover:bg-slate-100 border border-slate-200'
          }`}
        >
          <span>Operational &amp; Security</span>
          <span className="text-[10px] opacity-80">(Default)</span>
        </button>
        <button
          onClick={() => {
            setCategoryFilter('legacy_cyber');
            setOffset(0);
          }}
          className={`px-3.5 py-1.5 rounded-xl text-xs font-bold transition flex items-center gap-1.5 cursor-pointer ${
            categoryFilter === 'legacy_cyber'
              ? 'bg-purple-600 text-white shadow-sm'
              : 'bg-white text-slate-600 hover:bg-slate-100 border border-slate-200'
          }`}
        >
          <span>Archived Cyber Scenarios</span>
        </button>
        <button
          onClick={() => {
            setCategoryFilter('all');
            setOffset(0);
          }}
          className={`px-3.5 py-1.5 rounded-xl text-xs font-bold transition flex items-center gap-1.5 cursor-pointer ${
            categoryFilter === 'all'
              ? 'bg-purple-600 text-white shadow-sm'
              : 'bg-white text-slate-600 hover:bg-slate-100 border border-slate-200'
          }`}
        >
          <span>All Records</span>
        </button>
      </div>

      {/* Filter and Search Bar */}
      <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex flex-col sm:flex-row items-center justify-between gap-3">
        <div className="flex flex-col sm:flex-row items-center gap-3 w-full sm:w-auto">
          {/* Event Type Filter */}
          <div className="relative w-full sm:w-56">
            <Filter className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder="Filter by event type..."
              value={eventTypeFilter}
              onChange={(e) => {
                setOffset(0);
                setEventTypeFilter(e.target.value);
              }}
              className="w-full pl-9 pr-4 py-2 rounded-lg border border-slate-200 text-xs text-slate-900 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-purple-500"
            />
          </div>

          {/* User/Session Search */}
          <div className="relative w-full sm:w-64">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder="Search user ID, session, resource..."
              value={userSearchQuery}
              onChange={(e) => setUserSearchQuery(e.target.value)}
              className="w-full pl-9 pr-4 py-2 rounded-lg border border-slate-200 text-xs text-slate-900 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-purple-500"
            />
          </div>
        </div>

        {/* Security Redaction Notice */}
        <div className="text-[11px] text-slate-500 flex items-center gap-1.5 self-end sm:self-center">
          <KeyRound className="w-3.5 h-3.5 text-purple-600" />
          <span>Sensitive authentication values auto-redacted</span>
        </div>
      </div>

      {/* Audit Log Table */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-50/80 border-b border-slate-200 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                <th className="py-3.5 px-4">Timestamp (UTC)</th>
                <th className="py-3.5 px-4">Event Type</th>
                <th className="py-3.5 px-4">Status</th>
                <th className="py-3.5 px-4">Initiator / User</th>
                <th className="py-3.5 px-4">Resource</th>
                <th className="py-3.5 px-4 text-right">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-xs">
              {loading ? (
                <tr>
                  <td colSpan={6} className="py-12 text-center text-slate-400">
                    <RefreshCw className="w-6 h-6 animate-spin mx-auto mb-2 text-purple-500" />
                    Fetching audit logs from system ledger...
                  </td>
                </tr>
              ) : filteredLogs.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-12 text-center text-slate-500 font-medium">
                    No audit records available matching current criteria.
                  </td>
                </tr>
              ) : (
                (() => {
                  // Group consecutive or repeated ATTACKER_SCENARIO_STEP records
                  type GroupedItem =
                    | { type: 'single'; log: AuditLogEvent }
                    | { type: 'attacker_group'; id: string; logs: AuditLogEvent[] };

                  const items: GroupedItem[] = [];
                  let currentGroup: AuditLogEvent[] = [];

                  filteredLogs.forEach((log) => {
                    if (log.event_type === 'ATTACKER_SCENARIO_STEP') {
                      currentGroup.push(log);
                    } else {
                      if (currentGroup.length > 0) {
                        items.push({
                          type: 'attacker_group',
                          id: `grp_${currentGroup[0].id}`,
                          logs: [...currentGroup],
                        });
                        currentGroup = [];
                      }
                      items.push({ type: 'single', log });
                    }
                  });

                  if (currentGroup.length > 0) {
                    items.push({
                      type: 'attacker_group',
                      id: `grp_${currentGroup[0].id}`,
                      logs: [...currentGroup],
                    });
                  }

                  const getBadgeClass = (eventType: string) => {
                    const et = eventType.toUpperCase();
                    if (
                      et.includes('CREDENTIAL') ||
                      et.includes('LOGIN') ||
                      et.includes('UNAUTHORIZED') ||
                      et.includes('DEBIT') ||
                      et.includes('EXPOSURE')
                    ) {
                      return 'bg-rose-100 text-rose-800 border border-rose-300';
                    }
                    if (et.includes('GOVERNANCE') || et.includes('APPROVAL')) {
                      return 'bg-indigo-100 text-indigo-800 border border-indigo-200';
                    }
                    if (et.includes('RECOVERY') || et.includes('RETRY_BLOCKED') || et.includes('ACTION_EXECUTED')) {
                      return 'bg-emerald-100 text-emerald-800 border border-emerald-300';
                    }
                    if (et.includes('LEDGER')) {
                      return 'bg-purple-100 text-purple-800 border border-purple-200';
                    }
                    return 'bg-slate-100 text-slate-800';
                  };

                  return items.map((item) => {
                    if (item.type === 'attacker_group') {
                      const isExpanded = Boolean(expandedAttackerGroups[item.id]);
                      const firstLog = item.logs[0];

                      return (
                        <React.Fragment key={item.id}>
                          <tr className="bg-purple-50/40 hover:bg-purple-50/70 transition border-y border-purple-100/80">
                            <td className="py-3 px-4 font-mono text-[11px] text-purple-800">
                              <div className="flex items-center gap-1.5">
                                <Calendar className="w-3.5 h-3.5 text-purple-500 shrink-0" />
                                <span>{new Date(firstLog.timestamp).toISOString().replace('T', ' ').substring(0, 19)}</span>
                              </div>
                            </td>
                            <td className="py-3 px-4" colSpan={2}>
                              <div className="flex items-center gap-2">
                                <span className="font-extrabold text-[11px] font-mono px-2 py-0.5 rounded bg-purple-100 text-purple-800 border border-purple-200">
                                  ATTACK SIMULATION
                                </span>
                                <span className="text-xs text-purple-900 font-semibold">
                                  {item.logs.length} underlying scenario steps executed
                                </span>
                              </div>
                            </td>
                            <td className="py-3 px-4 text-purple-700 text-xs font-medium">
                              Simulation Engine
                            </td>
                            <td className="py-3 px-4 font-mono text-[11px] text-purple-600">
                              {firstLog.resource_type || 'sandbox'}
                            </td>
                            <td className="py-3 px-4 text-right">
                              <button
                                onClick={() => toggleAttackerGroup(item.id)}
                                className="px-2.5 py-1 rounded-lg bg-white border border-purple-200 hover:bg-purple-100 text-purple-700 text-xs font-bold inline-flex items-center gap-1 cursor-pointer transition shadow-xs"
                              >
                                {isExpanded ? (
                                  <>
                                    <span>Collapse</span>
                                    <ChevronDown className="w-3.5 h-3.5" />
                                  </>
                                ) : (
                                  <>
                                    <span>Expand ({item.logs.length})</span>
                                    <ChevronRight className="w-3.5 h-3.5" />
                                  </>
                                )}
                              </button>
                            </td>
                          </tr>

                          {/* Expanded Group Rows */}
                          {isExpanded &&
                            item.logs.map((log) => (
                              <tr key={log.id} className="bg-white/60 hover:bg-purple-50/30 transition pl-6 text-slate-600">
                                <td className="py-2.5 px-4 font-mono text-[10px] text-slate-500 pl-8">
                                  ↳ {new Date(log.timestamp).toISOString().replace('T', ' ').substring(11, 19)}
                                </td>
                                <td className="py-2.5 px-4 font-medium text-[11px]">
                                  <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-mono text-[10px]">
                                    {log.event_type}
                                  </span>
                                </td>
                                <td className="py-2.5 px-4">
                                  <span className="text-[10px] font-bold text-emerald-600">
                                    {log.action_status}
                                  </span>
                                </td>
                                <td className="py-2.5 px-4 text-[11px] text-slate-500">
                                  {log.user_id ? log.user_id.substring(0, 16) : 'Simulator'}
                                </td>
                                <td className="py-2.5 px-4 font-mono text-[10px] text-slate-500">
                                  {log.resource_type ? `${log.resource_type}:${log.resource_id || 'all'}` : '—'}
                                </td>
                                <td className="py-2.5 px-4 text-right">
                                  <button
                                    onClick={() => setSelectedLog(log)}
                                    className="px-2 py-0.5 rounded bg-slate-100 hover:bg-slate-200 text-slate-600 text-[10px] font-semibold cursor-pointer"
                                  >
                                    Inspect
                                  </button>
                                </td>
                              </tr>
                            ))}
                        </React.Fragment>
                      );
                    }

                    // Single (Non-Grouped) Security & Operational Event
                    const log = item.log;
                    return (
                      <tr key={log.id} className="hover:bg-purple-50/20 transition">
                        {/* Timestamp */}
                        <td className="py-3.5 px-4 font-mono text-[11px] text-slate-600">
                          <div className="flex items-center gap-1.5">
                            <Calendar className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                            <span>{new Date(log.timestamp).toISOString().replace('T', ' ').substring(0, 19)}</span>
                          </div>
                        </td>

                        {/* Event Type */}
                        <td className="py-3.5 px-4 font-bold text-slate-900">
                          <span className={`px-2.5 py-1 rounded-lg text-[11px] font-mono ${getBadgeClass(log.event_type)}`}>
                            {log.event_type}
                          </span>
                        </td>

                        {/* Status */}
                        <td className="py-3.5 px-4">
                          <span
                            className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-bold ${
                              log.action_status === 'SUCCESS' || log.action_status === 'ALLOWED'
                                ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                                : log.action_status === 'DENIED' || log.action_status === 'FAILURE'
                                ? 'bg-rose-50 text-rose-700 border border-rose-200'
                                : 'bg-amber-50 text-amber-700 border border-amber-200'
                            }`}
                          >
                            {log.action_status}
                          </span>
                        </td>

                        {/* User / Initiator */}
                        <td className="py-3.5 px-4 text-slate-700 font-medium">
                          <div className="flex items-center gap-1.5">
                            <User className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                            <span>{log.user_id ? log.user_id.substring(0, 16) : 'System / Autonomous'}</span>
                          </div>
                        </td>

                        {/* Resource */}
                        <td className="py-3.5 px-4 text-slate-600 font-mono text-[11px]">
                          {log.resource_type ? `${log.resource_type}:${log.resource_id || 'all'}` : '—'}
                        </td>

                        {/* Inspect Details */}
                        <td className="py-3.5 px-4 text-right">
                          <button
                            onClick={() => setSelectedLog(log)}
                            className="px-2.5 py-1 rounded-lg bg-purple-50 text-purple-700 hover:bg-purple-100 border border-purple-200 text-xs font-semibold flex items-center gap-1.5 ml-auto transition cursor-pointer"
                          >
                            <Eye className="w-3.5 h-3.5" />
                            <span>Inspect</span>
                          </button>
                        </td>
                      </tr>
                    );
                  });
                })()
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination Footer */}
        <div className="px-6 py-3.5 bg-slate-50/80 border-t border-slate-200 flex items-center justify-between text-xs text-slate-600">
          <div>
            Showing offset {offset} to {offset + logs.length}
          </div>
          <div className="flex items-center gap-2">
            <button
              disabled={offset === 0 || loading}
              onClick={() => setOffset(Math.max(0, offset - limit))}
              className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-700 hover:bg-slate-100 disabled:opacity-40 flex items-center gap-1 cursor-pointer font-semibold"
            >
              <ChevronLeft className="w-3.5 h-3.5" />
              Previous
            </button>
            <button
              disabled={logs.length < limit || loading}
              onClick={() => setOffset(offset + limit)}
              className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-700 hover:bg-slate-100 disabled:opacity-40 flex items-center gap-1 cursor-pointer font-semibold"
            >
              Next
              <ChevronRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </div>

      {/* Inspect Event Modal */}
      {selectedLog && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-2xl w-full shadow-2xl border border-slate-200 overflow-hidden animate-scale-in">
            <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="p-2 rounded-xl bg-purple-50 text-purple-600 border border-purple-100">
                  <ScrollText className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-slate-900">Audit Log Event Detail</h3>
                  <p className="text-[11px] text-slate-500 font-mono">Event ID: {selectedLog.id}</p>
                </div>
              </div>
              <button onClick={() => setSelectedLog(null)} className="text-slate-400 hover:text-slate-600 cursor-pointer p-1 rounded-lg">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-6 space-y-4 max-h-[70vh] overflow-y-auto">
              <div className="grid grid-cols-2 gap-4 text-xs">
                <div className="p-3 bg-slate-50 rounded-xl border border-slate-200">
                  <div className="text-[10px] uppercase font-bold text-slate-400">Event Type</div>
                  <div className="font-bold text-slate-900 mt-0.5">{selectedLog.event_type}</div>
                </div>
                <div className="p-3 bg-slate-50 rounded-xl border border-slate-200">
                  <div className="text-[10px] uppercase font-bold text-slate-400">Action Status</div>
                  <div className="font-bold text-slate-900 mt-0.5">{selectedLog.action_status}</div>
                </div>
                <div className="p-3 bg-slate-50 rounded-xl border border-slate-200">
                  <div className="text-[10px] uppercase font-bold text-slate-400">Session ID</div>
                  <div className="font-mono text-slate-700 mt-0.5 text-[11px]">{selectedLog.session_id}</div>
                </div>
                <div className="p-3 bg-slate-50 rounded-xl border border-slate-200">
                  <div className="text-[10px] uppercase font-bold text-slate-400">Timestamp (UTC)</div>
                  <div className="font-mono text-slate-700 mt-0.5 text-[11px]">{selectedLog.timestamp}</div>
                </div>
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">Details JSON Payload (Redacted)</label>
                <pre className="p-4 rounded-xl bg-slate-900 text-purple-300 text-xs font-mono overflow-x-auto leading-relaxed">
                  {JSON.stringify(selectedLog.details_json, null, 2)}
                </pre>
              </div>
            </div>

            <div className="px-6 py-3.5 bg-slate-50 border-t border-slate-100 flex justify-end">
              <button
                onClick={() => setSelectedLog(null)}
                className="px-4 py-2 rounded-xl bg-slate-200 hover:bg-slate-300 text-slate-800 text-xs font-semibold transition cursor-pointer"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
