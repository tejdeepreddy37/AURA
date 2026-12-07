import React, { useState } from 'react';
import {
  ShieldCheck,
  Award,
  ScrollText,
  Settings as SettingsIcon,
  Users,
  Copy,
  Lock,
} from 'lucide-react';
import type { UserProfile } from '../types';
import { AuditLogsView } from './AuditLogsView';
import { BenchmarkView } from './BenchmarkView';
import { SettingsView } from './SettingsView';
import { UserManagementView } from './UserManagementView';

interface GovernanceViewProps {
  currentUser: UserProfile | null;
  onLogout: () => void;
  initialTab?: 'audit' | 'benchmarks' | 'integrity' | 'settings' | 'users';
}

export const GovernanceView: React.FC<GovernanceViewProps> = ({
  currentUser,
  onLogout,
  initialTab = 'audit',
}) => {
  const [activeTab, setActiveTab] = useState<'audit' | 'benchmarks' | 'integrity' | 'settings' | 'users'>(initialTab);
  const [hashInput, setHashInput] = useState<string>('');
  const [hashOutput, setHashOutput] = useState<string | null>(null);

  const isAdmin =
    currentUser?.roles?.includes('SUPER_ADMIN') ||
    currentUser?.primary_role === 'ADMIN' ||
    currentUser?.primary_role === 'SUPER_ADMIN';

  const handleComputeSha256 = async () => {
    if (!hashInput.trim()) return;
    try {
      const msgBuffer = new TextEncoder().encode(hashInput);
      const hashBuffer = await crypto.subtle.digest('SHA-256', msgBuffer);
      const hashArray = Array.from(new Uint8Array(hashBuffer));
      const hashHex = hashArray.map((b) => b.toString(16).padStart(2, '0')).join('');
      setHashOutput(hashHex);
    } catch {
      setHashOutput('Error generating SHA-256 seal');
    }
  };

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      {/* Top Banner */}
      <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-sm flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2 py-0.5 text-[10px] font-extrabold bg-slate-100 text-slate-700 rounded-md uppercase tracking-wider">
              Platform Governance
            </span>
            <span className="text-xs text-slate-400 font-medium">Immutable Audits &amp; Zero-Fabrication Controls</span>
          </div>
          <h1 className="text-xl font-bold text-slate-900 mt-1">
            Enterprise Governance, Audit &amp; Controls
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Cryptographic ledger tracking, automated empirical benchmarks, system settings, and RBAC authorization.
          </p>
        </div>

        {/* Tab Controls */}
        <div className="flex items-center gap-1.5 bg-slate-100 p-1 rounded-xl">
          <button
            onClick={() => setActiveTab('audit')}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold transition cursor-pointer ${
              activeTab === 'audit'
                ? 'bg-white text-slate-900 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <ScrollText className="w-3.5 h-3.5 text-indigo-600" />
            <span>Audit Logs</span>
          </button>

          <button
            onClick={() => setActiveTab('benchmarks')}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold transition cursor-pointer ${
              activeTab === 'benchmarks'
                ? 'bg-white text-slate-900 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Award className="w-3.5 h-3.5 text-indigo-600" />
            <span>Benchmark Suite</span>
          </button>

          <button
            onClick={() => setActiveTab('integrity')}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold transition cursor-pointer ${
              activeTab === 'integrity'
                ? 'bg-white text-slate-900 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Lock className="w-3.5 h-3.5 text-indigo-600" />
            <span>Cryptography</span>
          </button>

          <button
            onClick={() => setActiveTab('settings')}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold transition cursor-pointer ${
              activeTab === 'settings'
                ? 'bg-white text-slate-900 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <SettingsIcon className="w-3.5 h-3.5 text-indigo-600" />
            <span>Settings</span>
          </button>

          {isAdmin && (
            <button
              onClick={() => setActiveTab('users')}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold transition cursor-pointer ${
                activeTab === 'users'
                  ? 'bg-white text-slate-900 shadow-sm'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Users className="w-3.5 h-3.5 text-indigo-600" />
              <span>User Management</span>
            </button>
          )}
        </div>
      </div>

      {/* Tab 1: Audit Logs */}
      {activeTab === 'audit' && (
        <div className="space-y-4">
          <AuditLogsView currentUser={currentUser} />
        </div>
      )}

      {/* Tab 2: Empirical Benchmark */}
      {activeTab === 'benchmarks' && (
        <div className="space-y-4">
          <BenchmarkView />
        </div>
      )}

      {/* Tab 3: Cryptography & Integrity */}
      {activeTab === 'integrity' && (
        <div className="space-y-6">
          <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-sm space-y-4">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-indigo-50 border border-indigo-100 text-indigo-600 flex items-center justify-center shrink-0">
                <ShieldCheck className="w-5 h-5" />
              </div>
              <div>
                <h3 className="text-base font-bold text-slate-900">Cryptographic Seal Verification</h3>
                <p className="text-xs text-slate-500">
                  AURA uses SHA-256 content hashes to prove that evidence items, dataset versions, and decision briefs have not been modified after generation.
                </p>
              </div>
            </div>

            <div className="p-4 rounded-xl bg-amber-50/70 border border-amber-200/70 text-xs text-amber-900 space-y-1.5 leading-relaxed">
              <p className="font-bold flex items-center gap-1.5 text-amber-950">
                <Lock className="w-4 h-4 text-amber-700" />
                Artifact Integrity vs Factual Truth
              </p>
              <p>
                A SHA-256 seal proves <strong>computational immutability and provenance</strong> — verifying that the stored payload exactly matches what the analytical engine produced without tampering. It does <em>not</em> prove empirical factual validity. Factual validity requires a supported business objective, verified statistical calculations, and representative data.
              </p>
            </div>

            {/* Interactive Hash Calculator */}
            <div className="pt-2 border-t border-slate-100 space-y-3">
              <label className="text-xs font-bold text-slate-700">Compute / Verify SHA-256 Hash</label>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={hashInput}
                  onChange={(e) => setHashInput(e.target.value)}
                  placeholder="Enter text or JSON string to compute canonical SHA-256 hash..."
                  className="flex-1 bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs font-mono text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                />
                <button
                  onClick={handleComputeSha256}
                  className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-semibold shadow-sm transition shrink-0 cursor-pointer"
                >
                  Compute Hash
                </button>
              </div>

              {hashOutput && (
                <div className="p-3 bg-slate-50 rounded-xl border border-slate-200/80 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">SHA-256 Hash Digest:</span>
                    <span className="font-mono text-xs text-indigo-700 font-bold break-all select-all">{hashOutput}</span>
                  </div>
                  <button
                    onClick={() => navigator.clipboard.writeText(hashOutput)}
                    className="p-1.5 rounded-lg hover:bg-slate-200 text-slate-500 hover:text-slate-800 transition cursor-pointer shrink-0"
                    title="Copy hash"
                  >
                    <Copy className="w-4 h-4" />
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Tab 4: Settings */}
      {activeTab === 'settings' && (
        <div className="space-y-4">
          <SettingsView currentUser={currentUser} onLogout={onLogout} />
        </div>
      )}

      {/* Tab 5: User Management */}
      {activeTab === 'users' && isAdmin && (
        <div className="space-y-4">
          <UserManagementView currentUser={currentUser} />
        </div>
      )}
    </div>
  );
};
