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
  Users,
} from 'lucide-react';
import auraRobotImg from '../assets/aura_agent_robot.jpg';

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
      icon: Users,
      title: 'Five-Agent Architecture',
      description: 'Collaborative, deterministic specialist agents',
    },
    {
      icon: GitBranch,
      title: 'Six-Stage Workflow',
      description: 'End-to-end investigation lifecycle',
    },
    {
      icon: FileSearch,
      title: 'Evidence & Provenance',
      description: 'Auditable and verifiable results',
    },
    {
      icon: ShieldCheck,
      title: 'Governance & Control',
      description: 'Role-based, secure and auditable',
    },
  ];

  const scrollToSection = (id: string) => {
    const el = document.getElementById(id);
    if (el) el.scrollIntoView({ behavior: 'smooth' });
  };

  return (
    <div className="min-h-screen bg-[#F6F3FF] text-[#24213A] flex flex-col">
      {/* Top Navigation */}
      <header className="w-full border-b border-[#E6DFF5] bg-white/90 backdrop-blur-md sticky top-0 z-20">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#7650D8] to-[#5B35B5] flex items-center justify-center text-white shadow-sm">
              <Sparkles className="w-5 h-5" />
            </div>
            <div>
              <span className="text-lg font-black tracking-tight text-[#24213A] block leading-none">
                AURA
              </span>
              <span className="text-[10px] font-bold tracking-wider uppercase text-[#5B35B5] block mt-0.5">
                Agentic Unified Reasoning Assistance
              </span>
            </div>
          </div>

          <div className="hidden md:flex items-center gap-5 text-xs font-bold text-[#62577C]">
            <button type="button" onClick={() => scrollToSection('hero')} className="text-[#24213A] border-b-2 border-[#7650D8] pb-0.5 cursor-pointer">
              Home
            </button>
            <button type="button" onClick={() => scrollToSection('capabilities-heading')} className="hover:text-[#5B35B5] transition-colors cursor-pointer">
              Platform
            </button>
            <button type="button" onClick={() => scrollToSection('architecture-panel')} className="hover:text-[#5B35B5] transition-colors cursor-pointer">
              Agents &amp; Workflow
            </button>
          </div>

          <nav aria-label="Primary actions" className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={onNavigateLogin}
              className="px-4 py-2 rounded-xl text-xs sm:text-sm font-bold text-[#24213A] bg-white border border-[#E6DFF5] hover:bg-[#EDE5FF]/60 transition-colors cursor-pointer"
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={onNavigateRegister}
              className="px-4 py-2 rounded-xl text-xs sm:text-sm font-bold text-white bg-gradient-to-r from-[#7650D8] to-[#8B5CF6] hover:opacity-95 shadow-sm shadow-[#7650D8]/25 transition-all cursor-pointer inline-flex items-center gap-1.5"
            >
              <span>Create Account</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </nav>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-6xl mx-auto w-full px-4 sm:px-6 py-10 sm:py-12 space-y-10">
        {/* Hero Section (Image 2 Top-Left) */}
        <section id="hero" className="bg-gradient-to-br from-white via-[#F6F3FF] to-[#EDE5FF] rounded-3xl border border-[#E6DFF5] p-6 sm:p-10 shadow-sm grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
          <div className="lg:col-span-7 space-y-5">
            <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-[#EDE5FF] border border-[#E6DFF5] text-[#5B35B5] text-xs font-bold">
              <Sparkles className="w-3.5 h-3.5" />
              <span>Enterprise Data Analytics &amp; Investigation Platform</span>
            </div>

            <h1 className="text-3xl sm:text-4xl lg:text-[42px] font-black text-[#24213A] tracking-tight leading-[1.15]">
              AURA —{' '}
              <span className="bg-gradient-to-r from-[#7650D8] to-[#5B35B5] bg-clip-text text-transparent">
                Agentic Unified Reasoning Assistance
              </span>
            </h1>

            <p className="text-sm sm:text-base text-[#62577C] leading-relaxed max-w-2xl">
              An autonomous, multi-agent intelligence workspace to profile datasets, plan
              investigations, run statistical and relational SQL analyses, and synthesize
              auditable evidence for decisions.
            </p>

            {/* Account Requirement Callout */}
            <div className="p-3.5 rounded-2xl bg-white/80 border border-[#E6DFF5] flex items-start gap-3 max-w-2xl">
              <Lock className="w-4 h-4 text-[#7650D8] shrink-0 mt-0.5" />
              <div className="text-xs sm:text-sm text-[#62577C] leading-relaxed">
                <span className="font-bold text-[#24213A]">Workspace Account Required:</span>{' '}
                An authenticated AURA account is required to access datasets, analytics, and
                investigations. Public self-registration assigns the{' '}
                <span className="font-semibold text-[#5B35B5]">ANALYST</span> role.
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <button
                type="button"
                onClick={onNavigateRegister}
                className="px-6 py-3 rounded-xl text-sm font-bold text-white bg-gradient-to-r from-[#7650D8] via-[#835CE6] to-[#936BF4] hover:opacity-95 shadow-md shadow-[#7650D8]/30 transition-all cursor-pointer inline-flex items-center gap-2"
              >
                <span>Get Started</span>
                <ArrowRight className="w-4 h-4" />
              </button>
              <button
                type="button"
                onClick={() => scrollToSection('architecture-panel')}
                className="px-6 py-3 rounded-xl text-sm font-bold text-[#24213A] bg-white border border-[#E6DFF5] hover:bg-[#EDE5FF]/50 transition-all cursor-pointer"
              >
                View Platform
              </button>
            </div>
          </div>

          {/* Right: Friendly AURA Robot Visual */}
          <div className="lg:col-span-5 flex flex-col items-center justify-center">
            <div className="relative w-64 h-64 sm:w-72 sm:h-72 rounded-3xl overflow-hidden bg-[#EDE5FF] border border-[#E6DFF5] shadow-[0_20px_50px_-15px_rgba(118,80,216,0.28)] flex items-center justify-center">
              <img
                src={auraRobotImg}
                alt="AURA Assistant Robot"
                className="w-full h-full object-cover select-none"
              />
            </div>
          </div>
        </section>

        {/* 4 Capability Highlights Row (Image 2 Bottom Strip) */}
        <section aria-labelledby="capabilities-heading" className="space-y-4">
          <h2 id="capabilities-heading" className="sr-only">
            Core Platform Capabilities
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {capabilities.map((cap) => {
              const Icon = cap.icon;
              return (
                <div
                  key={cap.title}
                  className="bg-white rounded-2xl border border-[#E6DFF5] p-4 shadow-2xs flex items-center gap-3.5"
                >
                  <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#EDE5FF] to-[#DDD0FA] text-[#5B35B5] border border-[#E6DFF5] flex items-center justify-center shrink-0">
                    <Icon className="w-4 h-4" />
                  </div>
                  <div className="min-w-0">
                    <h3 className="text-xs sm:text-sm font-bold text-[#24213A] leading-tight">
                      {cap.title}
                    </h3>
                    <p className="text-[11px] text-[#62577C] leading-snug mt-0.5">
                      {cap.description}
                    </p>
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        {/* Investigation Architecture Detail */}
        <section id="architecture-panel" className="bg-white rounded-3xl border border-[#E6DFF5] p-6 sm:p-8 shadow-2xs space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
            <div>
              <h2 className="text-lg font-black text-[#24213A]">Investigation Architecture</h2>
              <p className="text-xs text-[#62577C]">
                Structured progression from dataset ingestion to verified, evidence-backed decision briefs.
              </p>
            </div>
            <button
              type="button"
              onClick={onNavigateLogin}
              className="inline-flex items-center gap-1.5 text-xs font-bold text-[#7650D8] hover:text-[#5B35B5] cursor-pointer"
            >
              <span>Sign In to Workspace</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs text-[#62577C]">
            <div className="p-4 rounded-2xl bg-[#F6F3FF] border border-[#E6DFF5] space-y-1">
              <div className="flex items-center gap-2 font-bold text-[#24213A]">
                <Database className="w-4 h-4 text-[#7650D8]" />
                <span>Dataset Intelligence</span>
              </div>
              <p>
                Profiles uploaded CSV and Excel datasets, evaluates schema and quality readiness,
                and tracks immutable versions with SHA-256 lineage.
              </p>
            </div>
            <div className="p-4 rounded-2xl bg-[#F6F3FF] border border-[#E6DFF5] space-y-1">
              <div className="flex items-center gap-2 font-bold text-[#24213A]">
                <Layers className="w-4 h-4 text-[#7650D8]" />
                <span>Six-Stage Canonical Workflow</span>
              </div>
              <p>
                Data Intelligence, Discovery &amp; Exploration, Investigation Planning, Analytical
                Investigation, Evidence &amp; Validation, and Intelligence Synthesis.
              </p>
            </div>
            <div className="p-4 rounded-2xl bg-[#F6F3FF] border border-[#E6DFF5] space-y-1">
              <div className="flex items-center gap-2 font-bold text-[#24213A]">
                <ShieldCheck className="w-4 h-4 text-[#7650D8]" />
                <span>Five Canonical Agents</span>
              </div>
              <p>
                Orchestrator, Data Intelligence, Analysis &amp; Model Intelligence, Reasoning &amp;
                Decision, and Evidence &amp; Outcome with role-based access control.
              </p>
            </div>
          </div>
        </section>
      </main>

      {/* Public Footer with Legal & Support Links */}
      <footer className="border-t border-[#E6DFF5] bg-white/90">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-5 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-[#62577C]">
          <span>AURA AI — Agentic Unified Reasoning Assistance</span>
          <div className="flex items-center gap-5 font-semibold">
            <button
              type="button"
              onClick={onNavigatePrivacy}
              className="text-[#62577C] hover:text-[#5B35B5] transition-colors cursor-pointer"
            >
              Privacy Policy
            </button>
            <button
              type="button"
              onClick={onNavigateTerms}
              className="text-[#62577C] hover:text-[#5B35B5] transition-colors cursor-pointer"
            >
              Terms of Service
            </button>
            <button
              type="button"
              onClick={onNavigateContact}
              className="text-[#62577C] hover:text-[#5B35B5] transition-colors cursor-pointer"
            >
              Contact &amp; Support
            </button>
          </div>
        </div>
      </footer>
    </div>
  );
};
