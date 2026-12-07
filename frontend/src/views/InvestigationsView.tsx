import React, { useState, useEffect } from 'react';
import {
  Search,
  RefreshCw,
  AlertCircle,
  ShieldCheck,
  ShieldAlert,
  Calendar,
  User,
  Info,
} from 'lucide-react';
import { AuraApi } from '../services/api';
import type { AuditLogEvent, UserProfile } from '../types';

interface InvestigationsViewProps {
  currentUser: UserProfile | null;
}

export const InvestigationsView: React.FC<InvestigationsViewProps> = ({ currentUser }) => {
  const [auditRecords, setAuditRecords] = useState<AuditLogEvent[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [isForbidden, setIsForbidden] = useState<boolean>(false);

  const hasAuditPermission =
    currentUser?.permissions?.includes('audit:view') ||
    currentUser?.roles?.includes('SUPER_ADMIN') ||
    currentUser?.roles?.includes('OPERATOR') ||
    currentUser?.roles?.includes('ANALYST') ||
    currentUser?.roles?.includes('DECISION_MAKER') ||
    currentUser?.primary_role === 'ADMIN' ||
    currentUser?.primary_role === 'SUPER_ADMIN';

  const fetchRecords = async () => {
    if (!hasAuditPermission) {
      setIsForbidden(true);
      setLoading(false);
      return;
    }

    setLoading(true);
    setError(null);
    setIsForbidden(false);
    try {
      const data = await AuraApi.listAuditLogs({ limit: 20 });
      setAuditRecords(data);
    } catch (err: any) {
      if (err.statusCode === 403 || err.errorCode === 'FORBIDDEN') {
        setIsForbidden(true);
      } else {
        setError(err.message || 'Failed to fetch investigation activity ledger.');
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRecords();
  }, [hasAuditPermission]);

  if (isForbidden || (currentUser && !hasAuditPermission)) {
    return (
      <div className="max-w-4xl mx-auto my-12">
        <div className="bg-rose-50 border border-rose-200 rounded-2xl p-8 text-center shadow-sm">
          <ShieldAlert className="w-12 h-12 text-rose-600 mx-auto mb-3" />
          <h3 className="text-base font-bold text-rose-900 mb-1">Access Restricted</h3>
          <p className="text-xs text-rose-700 max-w-md mx-auto">
            Viewing investigation activity ledger requires <code className="font-mono font-bold bg-rose-100 px-1 py-0.5 rounded">audit:view</code> permission. Access denied (HTTP 403 Forbidden).
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
        <div>
          <div className="flex items-center gap-3 mb-1">
            <div className="w-10 h-10 rounded-xl bg-purple-50 border border-purple-100 flex items-center justify-center text-purple-600">
              <Search className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-slate-900 tracking-tight">System Investigations</h1>
              <p className="text-xs text-slate-500">Security event investigation activity ledger, anomaly traces, and operational audit queries.</p>
            </div>
          </div>
        </div>
        <button
          onClick={fetchRecords}
          disabled={loading}
          className="px-4 py-2 rounded-xl border border-slate-200 bg-white text-slate-700 text-xs font-semibold hover:bg-slate-50 flex items-center gap-2 transition cursor-pointer disabled:opacity-50"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh Activity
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

      {/* Main Content Area */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden p-6 space-y-4">
        <div className="flex items-center justify-between pb-3 border-b border-slate-100">
          <h3 className="text-sm font-bold text-slate-900">Recent Investigation & Audit Activity</h3>
          <span className="text-xs text-slate-500 font-medium">Ledger Records: {auditRecords.length}</span>
        </div>

        {loading ? (
          <div className="py-12 text-center text-slate-400 text-xs">
            <RefreshCw className="w-6 h-6 animate-spin mx-auto mb-2 text-purple-500" />
            Querying investigation record ledger...
          </div>
        ) : auditRecords.length === 0 ? (
          <div className="py-12 text-center space-y-2">
            <ShieldCheck className="w-10 h-10 text-slate-400 mx-auto" />
            <h4 className="text-sm font-bold text-slate-900">No investigation records available.</h4>
            <p className="text-xs text-slate-500 max-w-sm mx-auto">
              No security event records or audit entries are currently registered in the database ledger.
            </p>
          </div>
        ) : (
          <div className="space-y-3">
            {auditRecords.map((record) => (
              <div key={record.id} className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-slate-900 font-mono text-xs">{record.event_type}</span>
                    <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                      record.action_status === 'SUCCESS' || record.action_status === 'ALLOWED'
                        ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                        : 'bg-rose-50 text-rose-700 border border-rose-200'
                    }`}>
                      {record.action_status}
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-500 flex items-center gap-3">
                    <span className="flex items-center gap-1"><User className="w-3 h-3 text-slate-400" /> {record.user_id ? record.user_id.substring(0, 16) : 'Autonomous System'}</span>
                    <span className="flex items-center gap-1"><Calendar className="w-3 h-3 text-slate-400" /> {new Date(record.timestamp).toLocaleString()}</span>
                  </div>
                </div>
                <div className="font-mono text-[11px] text-slate-600 bg-white px-3 py-1.5 rounded-lg border border-slate-200 self-start sm:self-center">
                  Session: {record.session_id.substring(0, 12)}...
                </div>
              </div>
            ))}
          </div>
        )}

        <div className="pt-3 border-t border-slate-100 p-3 rounded-xl bg-purple-50/50 text-purple-900 text-[11px] flex items-center gap-2">
          <Info className="w-4 h-4 text-purple-600 shrink-0" />
          <span>Detailed behavioral metric anomalies can be evaluated on the <strong className="font-bold">Evidence Agent</strong> page.</span>
        </div>
      </div>
    </div>
  );
};
