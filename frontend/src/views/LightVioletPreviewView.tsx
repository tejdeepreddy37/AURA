import React, { useState } from 'react';
import {
  LayoutDashboard,
  Database,
  GitBranch,
  BarChart3,
  FileText,
  Shield,
  CheckCircle2,
  ArrowLeft,
  Sparkles,
} from 'lucide-react';

interface LightVioletPreviewViewProps {
  onNavigateHome?: () => void;
}

type PreviewScreenId =
  | 'overview'
  | 'datasets'
  | 'investigation'
  | 'analytics'
  | 'reports'
  | 'governance';

const SCREENS: { id: PreviewScreenId; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { id: 'overview', label: 'Workspace Overview', icon: LayoutDashboard },
  { id: 'datasets', label: 'Data Workspace', icon: Database },
  { id: 'investigation', label: 'Investigation Studio', icon: GitBranch },
  { id: 'analytics', label: 'Analytics & Modelling', icon: BarChart3 },
  { id: 'reports', label: 'Findings & Reports', icon: FileText },
  { id: 'governance', label: 'Governance', icon: Shield },
];

export const LightVioletPreviewView: React.FC<LightVioletPreviewViewProps> = ({ onNavigateHome }) => {
  const [activeScreen, setActiveScreen] = useState<PreviewScreenId>('overview');

  return (
    <div
      className="min-h-screen flex flex-col font-sans"
      style={{ backgroundColor: '#F6F3FF', color: '#24213A' }}
    >
      {/* Preview Banner */}
      <header
        className="px-6 py-3.5 flex flex-wrap items-center justify-between gap-3 border-b"
        style={{ backgroundColor: '#EDE5FF', borderColor: '#E6DFF5' }}
      >
        <div className="flex items-center gap-3">
          {onNavigateHome && (
            <button
              type="button"
              onClick={onNavigateHome}
              className="inline-flex items-center gap-1.5 text-xs font-bold px-3 py-1.5 rounded-lg bg-white border cursor-pointer"
              style={{ borderColor: '#E6DFF5', color: '#5B35B5' }}
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>Exit Preview</span>
            </button>
          )}
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4" style={{ color: '#7650D8' }} />
            <span className="text-sm font-extrabold" style={{ color: '#24213A' }}>
              AURA Light-Violet Workspace Preview
            </span>
          </div>
          <span
            className="text-[11px] font-bold px-2.5 py-0.5 rounded-full"
            style={{ backgroundColor: '#FFFFFF', color: '#5B35B5', border: '1px solid #E6DFF5' }}
          >
            Preview Only (#EDE5FF / #7650D8)
          </span>
        </div>

        <div className="flex items-center gap-2 text-xs" style={{ color: '#62577C' }}>
          <span>Main: #F6F3FF</span>
          <span>·</span>
          <span>Surface: #EDE5FF</span>
          <span>·</span>
          <span>Primary: #7650D8</span>
        </div>
      </header>

      {/* Main Preview Shell */}
      <div className="flex-1 max-w-7xl w-full mx-auto p-6 grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Sidebar */}
        <aside
          className="lg:col-span-3 rounded-2xl p-4 border space-y-1.5 h-fit"
          style={{ backgroundColor: '#EDE5FF', borderColor: '#E6DFF5' }}
        >
          <div className="px-2 py-1.5 text-[11px] font-bold uppercase tracking-wider" style={{ color: '#62577C' }}>
            Workspaces
          </div>
          {SCREENS.map((s) => {
            const Icon = s.icon;
            const isActive = activeScreen === s.id;
            return (
              <button
                key={s.id}
                type="button"
                onClick={() => setActiveScreen(s.id)}
                className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-xs font-bold transition-all cursor-pointer text-left"
                style={
                  isActive
                    ? { backgroundColor: '#7650D8', color: '#FFFFFF' }
                    : { backgroundColor: 'transparent', color: '#24213A' }
                }
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{s.label}</span>
              </button>
            );
          })}
        </aside>

        {/* Workspace Canvas */}
        <main className="lg:col-span-9 space-y-5">
          <div
            className="rounded-2xl p-6 border bg-white space-y-4"
            style={{ borderColor: '#E6DFF5' }}
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h1 className="text-xl font-black" style={{ color: '#24213A' }}>
                  {SCREENS.find((s) => s.id === activeScreen)?.label}
                </h1>
                <p className="text-xs mt-1" style={{ color: '#62577C' }}>
                  Consistent spacing, readable contrast, clean white cards over #F6F3FF and #EDE5FF surfaces.
                </p>
              </div>
              <button
                type="button"
                className="px-4 py-2 rounded-xl text-xs font-bold text-white cursor-pointer"
                style={{ backgroundColor: '#7650D8' }}
              >
                Primary Action
              </button>
            </div>

            {activeScreen === 'overview' && (
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2">
                {[
                  { title: 'Active Datasets', value: '18', sub: '30 immutable versions' },
                  { title: 'Canonical Agents', value: '5', sub: 'Orchestrator + 4 specialists' },
                  { title: 'Workflow Stages', value: '6', sub: 'Data to Decision Brief' },
                ].map((c) => (
                  <div
                    key={c.title}
                    className="p-4 rounded-xl border"
                    style={{ backgroundColor: '#F6F3FF', borderColor: '#E6DFF5' }}
                  >
                    <div className="text-xs font-bold" style={{ color: '#62577C' }}>{c.title}</div>
                    <div className="text-2xl font-black mt-1" style={{ color: '#5B35B5' }}>{c.value}</div>
                    <div className="text-[11px] mt-0.5" style={{ color: '#62577C' }}>{c.sub}</div>
                  </div>
                ))}
              </div>
            )}

            {activeScreen === 'datasets' && (
              <div className="space-y-3 pt-2">
                <div className="p-4 rounded-xl border flex items-center justify-between" style={{ borderColor: '#E6DFF5', backgroundColor: '#F6F3FF' }}>
                  <div>
                    <div className="text-sm font-bold">employee.xlsx (v1)</div>
                    <div className="text-xs" style={{ color: '#62577C' }}>Strict JSON normalization · ISO 8601 timestamps · SHA-256 verified</div>
                  </div>
                  <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-emerald-100 text-emerald-800">READY</span>
                </div>
              </div>
            )}

            {activeScreen === 'investigation' && (
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 pt-2">
                {[
                  '1. Data Intelligence',
                  '2. Discovery & Exploration',
                  '3. Investigation Planning',
                  '4. Analytical Investigation',
                  '5. Evidence & Validation',
                  '6. Intelligence Synthesis',
                ].map((stage) => (
                  <div
                    key={stage}
                    className="p-3 rounded-xl border flex items-center gap-2 text-xs font-bold"
                    style={{ borderColor: '#E6DFF5', backgroundColor: '#EDE5FF', color: '#5B35B5' }}
                  >
                    <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                    <span>{stage}</span>
                  </div>
                ))}
              </div>
            )}

            {activeScreen === 'analytics' && (
              <div className="p-4 rounded-xl border text-xs space-y-1.5" style={{ borderColor: '#E6DFF5', backgroundColor: '#F6F3FF' }}>
                <div className="font-bold text-sm">Zero-Leakage Evaluation &amp; Statistical Tests</div>
                <div style={{ color: '#62577C' }}>
                  Classification (Accuracy, Weighted F1, Confusion Matrix, CV) · Regression (R², RMSE, MAE) · Welch t-test, ANOVA, Chi-Square, Pearson.
                </div>
              </div>
            )}

            {activeScreen === 'reports' && (
              <div className="p-4 rounded-xl border text-xs space-y-1.5" style={{ borderColor: '#E6DFF5', backgroundColor: '#F6F3FF' }}>
                <div className="font-bold text-sm">Evidence-Backed Decision Briefs</div>
                <div style={{ color: '#62577C' }}>
                  Every claim links to computed test outputs, dataset version hashes, and limitation disclosures.
                </div>
              </div>
            )}

            {activeScreen === 'governance' && (
              <div className="p-4 rounded-xl border text-xs space-y-1.5" style={{ borderColor: '#E6DFF5', backgroundColor: '#F6F3FF' }}>
                <div className="font-bold text-sm">RBAC &amp; Audit Trail</div>
                <div style={{ color: '#62577C' }}>
                  SUPER_ADMIN · ANALYST (public default) · VIEWER · DECISION_MAKER — full audit log visibility.
                </div>
              </div>
            )}
          </div>
        </main>
      </div>
    </div>
  );
};
