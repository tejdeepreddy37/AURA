import React from 'react';
import { ShieldCheck, Database, CheckCircle2, Server } from 'lucide-react';
import type { UserProfile } from '../types';

interface DashboardPlaceholderViewProps {
  currentUser: UserProfile | null;
}

export const DashboardPlaceholderView: React.FC<DashboardPlaceholderViewProps> = ({ currentUser: _currentUser }) => {
  return (
    <div className="max-w-5xl mx-auto space-y-6 font-sans">
      {/* Banner */}
      <div className="bg-gradient-to-r from-[#0a1024] to-[#162044] border border-[#23315a] rounded-2xl p-6 text-white shadow-xl">
        <div className="flex items-center gap-3 mb-2">
          <span className="text-xs font-bold uppercase tracking-widest px-2.5 py-1 rounded-full bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
            Clean Architecture Foundation
          </span>
          <span className="text-xs text-slate-400">AURA AI System State</span>
        </div>
        <h1 className="text-2xl font-black tracking-tight text-white mb-2">
          System Initialized & Ready for Next-Gen Architecture
        </h1>
        <p className="text-xs text-slate-300 max-w-2xl leading-relaxed">
          Legacy analytical pipelines, ML frameworks, and superseded diagnostic recovery structures have been completely removed.
          The environment is in a verified, clean state awaiting the new autonomous recovery specification.
        </p>
      </div>

      {/* Grid of Verified Core Subsystems */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-2xs space-y-2">
          <div className="w-9 h-9 rounded-lg bg-emerald-50 border border-emerald-200 flex items-center justify-center text-emerald-600">
            <ShieldCheck className="w-5 h-5" />
          </div>
          <h3 className="text-sm font-bold text-slate-900">Security & RBAC</h3>
          <p className="text-xs text-slate-500">
            Multi-tier role authorization (Super Admin, Analyst, Decision Maker, Viewer) active with PBKDF2 cryptography.
          </p>
          <div className="pt-2 flex items-center gap-1.5 text-[11px] font-semibold text-emerald-600">
            <CheckCircle2 className="w-3.5 h-3.5" /> Verified & Operational
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-2xs space-y-2">
          <div className="w-9 h-9 rounded-lg bg-indigo-50 border border-indigo-200 flex items-center justify-center text-indigo-600">
            <Database className="w-5 h-5" />
          </div>
          <h3 className="text-sm font-bold text-slate-900">Domain-Neutral DB</h3>
          <p className="text-xs text-slate-500">
            SQLite database wiped of legacy models; normalized core audit, authentication, and session schema active.
          </p>
          <div className="pt-2 flex items-center gap-1.5 text-[11px] font-semibold text-indigo-600">
            <CheckCircle2 className="w-3.5 h-3.5" /> Schema Sanitized
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-2xs space-y-2">
          <div className="w-9 h-9 rounded-lg bg-purple-50 border border-purple-200 flex items-center justify-center text-purple-600">
            <Server className="w-5 h-5" />
          </div>
          <h3 className="text-sm font-bold text-slate-900">API & Infrastructure</h3>
          <p className="text-xs text-slate-500">
            FastAPI application shell running with clean routers, CORS, request tracking, and audit logging.
          </p>
          <div className="pt-2 flex items-center gap-1.5 text-[11px] font-semibold text-purple-600">
            <CheckCircle2 className="w-3.5 h-3.5" /> Ready for Next Task
          </div>
        </div>
      </div>
    </div>
  );
};
