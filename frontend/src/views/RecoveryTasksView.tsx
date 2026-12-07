import React from 'react';
import {
  ClipboardList,
  ShieldCheck,
  Info,
} from 'lucide-react';
import type { UserProfile } from '../types';

interface RecoveryTasksViewProps {
  currentUser: UserProfile | null;
}

export const RecoveryTasksView: React.FC<RecoveryTasksViewProps> = () => {
  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
        <div>
          <div className="flex items-center gap-3 mb-1">
            <div className="w-10 h-10 rounded-xl bg-purple-50 border border-purple-100 flex items-center justify-center text-purple-600">
              <ClipboardList className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-slate-900 tracking-tight">Recovery Tasks</h1>
              <p className="text-xs text-slate-500">Autonomous and governed recovery task queue, execution authorization, and consequence tracking.</p>
            </div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-[10px] font-bold px-2.5 py-1 rounded-full bg-slate-100 text-slate-700 border border-slate-200">
            Task Queue Status
          </span>
        </div>
      </div>

      {/* Main Content Area */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-8 space-y-6">
        {/* Genuine Empty State */}
        <div className="text-center max-w-md mx-auto space-y-3 py-6">
          <div className="w-12 h-12 rounded-full bg-purple-50 text-purple-600 flex items-center justify-center mx-auto border border-purple-100">
            <ClipboardList className="w-6 h-6" />
          </div>
          <h3 className="text-base font-bold text-slate-900">No active recovery tasks.</h3>
          <p className="text-xs text-slate-500 leading-relaxed">
            There are currently no active automated recovery tasks in progress. Automated multi-step task execution workflows are scheduled for v2.1.
          </p>
        </div>

        {/* Supported Remediation Actions in Engine */}
        <div className="bg-slate-50 p-6 rounded-xl border border-slate-200 space-y-4 text-xs">
          <div className="font-bold text-slate-900 text-sm flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-purple-600" />
            <span>Supported Sandbox Remediation Operations</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="bg-white p-4 rounded-xl border border-slate-200 space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-bold text-slate-900 font-mono">CANARY_PROBE</span>
                <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200">
                  Autonomous Executable
                </span>
              </div>
              <p className="text-[11px] text-slate-600 leading-relaxed">
                Diverts a fraction of payment traffic (<code className="font-mono">probe_fraction</code>) from stale routes to test healthy gateway routes math-engine.
              </p>
            </div>

            <div className="bg-white p-4 rounded-xl border border-slate-200 space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-bold text-slate-900 font-mono">FULL_REMEDIATION</span>
                <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-amber-50 text-amber-700 border border-amber-200">
                  Requires Human Approval
                </span>
              </div>
              <p className="text-[11px] text-slate-600 leading-relaxed">
                Completely cuts off degraded gateway routes (<code className="font-mono">stale_fraction = 0.0</code>). Restricted by GovernanceGate from autonomous execution.
              </p>
            </div>
          </div>
        </div>

        <div className="p-4 rounded-xl bg-purple-50/50 border border-purple-200 text-xs text-purple-900 flex items-start gap-2.5">
          <Info className="w-4 h-4 text-purple-600 shrink-0 mt-0.5" />
          <span>
            To view governed proposal creation and policy validation for CANARY_PROBE, navigate to the <strong className="font-bold">Mission Coordinator</strong> page.
          </span>
        </div>
      </div>
    </div>
  );
};
