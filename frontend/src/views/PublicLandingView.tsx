import React from 'react';
import {
  ArrowRight,
  Database,
  GitBranch,
  Layers,
  ShieldCheck,
  Sparkles,
  FileSearch,
  Lock,
} from 'lucide-react';

interface PublicLandingViewProps {
  onNavigateLogin: () => void;
  onNavigateRegister: () => void;
  onNavigatePrivacy: () => void;
  onNavigateTerms: () => void;
  onNavigateContact: () => void;
}

export const PublicLandingView: React.FC<PublicLandingViewProps> = ({
  onNavigateLogin,
  onNavigateRegister,
  onNavigatePrivacy,
  onNavigateTerms,
  onNavigateContact,
}) => {
  const capabilities = [
    {
      icon: Database,
      title: 'Dataset Intelligence',
      description:
        'Profiles uploaded datasets, evaluates schema and quality readiness, and detects structural changes across versions.',
    },
    {
      icon: Layers,
      title: 'Analytical Planning',
      description:
        'Translates analytical questions into capability-verified, dependency-aware investigation plans grounded in your data.',
    },
    {
      icon: GitBranch,
      title: 'Adaptive Investigation',
      description:
        'Executes statistical and relational SQL analyses, evaluates evidence, detects contradictions, and synthesizes findings.',
    },
    {
      icon: FileSearch,
      title: 'Evidence & Provenance',
      description:
        'Maintains auditable investigation trails, dataset version lineage, and structured analytical reports.',
    },
  ];

  return (
    <div className="min-h-screen bg-gradient-to-br from-[#f6f3ff] via-[#ffffff] to-[#eef2ff] text-slate-900 flex flex-col">
      {/* Top Navigation */}
      <header className="w-full border-b border-purple-100/80 bg-white/85 backdrop-blur-md sticky top-0 z-20">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-[#6d28d9] via-[#7c3aed] to-[#8b5cf6] flex items-center justify-center text-white shadow-sm">
              <svg
                className="w-5 h-5 text-white"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.5"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71" />
                <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71" />
              </svg>
            </div>
            <div>
              <span className="text-lg font-black tracking-tight text-slate-900 block leading-none">
                AURA AI
              </span>
              <span className="text-[10px] font-bold tracking-wider uppercase text-indigo-700 block mt-0.5">
                Agentic Unified Reasoning Assistance
              </span>
            </div>
          </div>

          <nav aria-label="Primary actions" className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={onNavigateLogin}
              className="px-4 py-2 rounded-xl text-xs sm:text-sm font-bold text-slate-700 hover:text-purple-700 hover:bg-purple-50 transition-colors cursor-pointer"
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={onNavigateRegister}
              className="px-4 py-2 rounded-xl text-xs sm:text-sm font-bold text-white bg-gradient-to-r from-[#6d28d9] via-[#7c3aed] to-[#8b5cf6] hover:opacity-95 shadow-sm shadow-purple-600/25 transition-all cursor-pointer inline-flex items-center gap-1.5"
            >
              <span>Create Account</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </nav>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-6xl mx-auto w-full px-4 sm:px-6 py-10 sm:py-14 space-y-12">
        {/* Hero Section */}
        <section className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
          <div className="lg:col-span-7 space-y-5">
            <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-purple-100/80 border border-purple-200 text-purple-800 text-xs font-bold">
              <Sparkles className="w-3.5 h-3.5" />
              <span>Enterprise Data Analytics &amp; Investigation Platform</span>
            </div>

            <h1 className="text-3xl sm:text-4xl lg:text-5xl font-black text-[#1e1b4b] tracking-tight leading-tight">
              AURA — Agentic Unified{' '}
              <span className="bg-gradient-to-r from-[#6d28d9] via-[#7c3aed] to-[#9333ea] bg-clip-text text-transparent">
                Reasoning Assistance
              </span>
            </h1>

            <p className="text-sm sm:text-base text-slate-600 leading-relaxed max-w-2xl">
              AURA is an analytical intelligence workspace designed to profile datasets, plan
              scientifically grounded investigations, run statistical and relational SQL analyses,
              and synthesize auditable evidence for decision support.
            </p>

            {/* Account Requirement Callout */}
            <div className="p-4 rounded-2xl bg-indigo-50/70 border border-indigo-200/80 flex items-start gap-3 max-w-2xl">
              <Lock className="w-4 h-4 text-indigo-700 shrink-0 mt-0.5" />
              <div className="text-xs sm:text-sm text-slate-700 leading-relaxed">
                <span className="font-bold text-slate-900">Workspace Account Required:</span>{' '}
                An authenticated AURA account is required to access datasets, analytics workspaces,
                and investigation tools. New public accounts are automatically assigned the{' '}
                <span className="font-semibold text-indigo-800">ANALYST</span> role.
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <button
                type="button"
                onClick={onNavigateLogin}
                className="px-6 py-3 rounded-xl text-sm font-bold text-white bg-gradient-to-r from-[#6d28d9] via-[#7c3aed] to-[#6d28d9] hover:opacity-95 shadow-md shadow-purple-600/25 transition-all cursor-pointer inline-flex items-center gap-2"
              >
                <span>Sign In to Workspace</span>
                <ArrowRight className="w-4 h-4" />
              </button>
              <button
                type="button"
                onClick={onNavigateRegister}
                className="px-6 py-3 rounded-xl text-sm font-bold text-purple-700 bg-white border border-purple-200 hover:bg-purple-50 transition-all cursor-pointer"
              >
                Create Analyst Account
              </button>
            </div>
          </div>

          {/* Architecture Summary Card */}
          <div className="lg:col-span-5">
            <div className="bg-white rounded-3xl border border-purple-100 shadow-[0_20px_50px_-15px_rgba(109,40,217,0.14)] p-6 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-extrabold text-slate-900 uppercase tracking-wider">
                  Investigation Architecture
                </h2>
                <ShieldCheck className="w-4 h-4 text-purple-600" />
              </div>

              <div className="space-y-2.5 text-xs text-slate-600">
                <div className="p-3 rounded-xl bg-purple-50/60 border border-purple-100">
                  <span className="font-bold text-slate-900 block">Six-Stage Canonical Workflow</span>
                  <span>
                    Structured progression from dataset profiling and planning through adaptive
                    execution, evidence evaluation, and final synthesis.
                  </span>
                </div>
                <div className="p-3 rounded-xl bg-indigo-50/60 border border-indigo-100">
                  <span className="font-bold text-slate-900 block">Five Canonical Agents</span>
                  <span>
                    Orchestrator, Data Intelligence, Analysis &amp; Model Intelligence, Reasoning
                    &amp; Decision, and Evidence &amp; Outcome.
                  </span>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200/80">
                  <span className="font-bold text-slate-900 block">Role-Based Access Control</span>
                  <span>
                    Independent workspace accounts with scoped permissions for dataset inspection,
                    investigation execution, and governance.
                  </span>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Capabilities Grid */}
        <section aria-labelledby="capabilities-heading" className="space-y-5">
          <div>
            <h2
              id="capabilities-heading"
              className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight"
            >
              Core Platform Capabilities
            </h2>
            <p className="text-xs sm:text-sm text-slate-500 mt-1">
              Built for evidence-grounded data investigation and reproducible analytical workflows.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {capabilities.map((cap) => {
              const Icon = cap.icon;
              return (
                <div
                  key={cap.title}
                  className="bg-white rounded-2xl border border-purple-100/90 p-5 shadow-xs space-y-2.5"
                >
                  <div className="w-9 h-9 rounded-xl bg-purple-100 text-purple-700 flex items-center justify-center">
                    <Icon className="w-4 h-4" />
                  </div>
                  <h3 className="text-sm font-bold text-slate-900">{cap.title}</h3>
                  <p className="text-xs text-slate-600 leading-relaxed">{cap.description}</p>
                </div>
              );
            })}
          </div>
        </section>
      </main>

      {/* Public Footer with Legal & Support Links */}
      <footer className="border-t border-purple-100 bg-white/90">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-5 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-slate-500">
          <span>AURA AI — Agentic Unified Reasoning Assistance</span>
          <div className="flex items-center gap-5 font-semibold">
            <button
              type="button"
              onClick={onNavigatePrivacy}
              className="text-slate-600 hover:text-purple-700 transition-colors cursor-pointer"
            >
              Privacy Policy
            </button>
            <button
              type="button"
              onClick={onNavigateTerms}
              className="text-slate-600 hover:text-purple-700 transition-colors cursor-pointer"
            >
              Terms of Service
            </button>
            <button
              type="button"
              onClick={onNavigateContact}
              className="text-slate-600 hover:text-purple-700 transition-colors cursor-pointer"
            >
              Contact &amp; Support
            </button>
          </div>
        </div>
      </footer>
    </div>
  );
};
