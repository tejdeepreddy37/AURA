import React from 'react';
import {
  ArrowRight,
  BarChart3,
  Database,
  GitBranch,
  Layers,
  ShieldCheck,
  Sparkles,
  FileSearch,
  Lock,
  Users,
  Search,
  Cpu,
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
      title: 'Five Agent Architecture',
      description: 'Collaborative, autonomous agents',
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
      description: 'Role-based, secure and compliant',
    },
  ];

  const scrollToSection = (id: string) => {
    const el = document.getElementById(id);
    if (el) el.scrollIntoView({ behavior: 'smooth' });
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-[#F7F4FF] via-[#EFEAFF] to-[#E6DDFF] text-[#24213A] flex flex-col">
      {/* Top Navigation */}
      <header className="w-full border-b border-[#E6DFF5] bg-white/90 backdrop-blur-md sticky top-0 z-20">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 shrink-0">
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

          <nav aria-label="Section links" className="hidden lg:flex items-center gap-6 text-xs font-bold text-[#62577C]">
            <button type="button" onClick={() => scrollToSection('hero')} className="text-[#24213A] border-b-2 border-[#7650D8] pb-0.5 cursor-pointer">
              Home
            </button>
            <button type="button" onClick={() => scrollToSection('platform')} className="hover:text-[#5B35B5] transition-colors cursor-pointer">
              Platform
            </button>
            <button type="button" onClick={() => scrollToSection('agents')} className="hover:text-[#5B35B5] transition-colors cursor-pointer">
              Agents
            </button>
            <button type="button" onClick={() => scrollToSection('workflow')} className="hover:text-[#5B35B5] transition-colors cursor-pointer">
              Workflow
            </button>
            <button type="button" onClick={() => scrollToSection('use-cases')} className="hover:text-[#5B35B5] transition-colors cursor-pointer">
              Use Cases
            </button>
          </nav>

          <nav aria-label="Primary actions" className="flex items-center gap-2 sm:gap-2.5 shrink-0">
            <button
              type="button"
              onClick={onNavigateLogin}
              className="px-3.5 sm:px-4 py-2 rounded-xl text-xs sm:text-sm font-bold text-[#24213A] bg-white border border-[#E6DFF5] hover:bg-[#EDE5FF]/60 transition-colors cursor-pointer"
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={onNavigateRegister}
              className="px-3.5 sm:px-4 py-2 rounded-xl text-xs sm:text-sm font-bold text-white bg-gradient-to-r from-[#7650D8] to-[#8B5CF6] hover:opacity-95 shadow-sm shadow-[#7650D8]/25 transition-all cursor-pointer inline-flex items-center gap-1.5"
            >
              <span>Create Account</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </nav>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-6xl mx-auto w-full px-4 sm:px-6 py-8 sm:py-10 space-y-8">
        {/* Hero Card (Top-Left Reference) */}
        <section
          id="hero"
          className="bg-gradient-to-br from-white via-[#F9F6FF] to-[#EAE0FF] rounded-[32px] border border-white shadow-[0_24px_60px_-20px_rgba(109,40,217,0.18)] p-6 sm:p-10 lg:p-12 grid grid-cols-1 lg:grid-cols-12 gap-8 items-center relative overflow-hidden"
        >
          <div className="lg:col-span-7 space-y-5 relative z-10">
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-[#EDE5FF] border border-[#DDD0FA] text-[#5B35B5] text-xs font-bold">
              <Sparkles className="w-3.5 h-3.5" />
              <span>Enterprise Data Analytics &amp; Investigation Platform</span>
            </div>

            <h1 className="text-3xl sm:text-4xl lg:text-[44px] font-black text-[#24213A] tracking-tight leading-[1.12]">
              AURA —{' '}
              <span className="bg-gradient-to-r from-[#7650D8] to-[#5B35B5] bg-clip-text text-transparent">
                Agentic Unified Reasoning Assistance
              </span>
            </h1>

            <p className="text-sm sm:text-base text-[#62577C] leading-relaxed max-w-xl">
              An autonomous, multi-agent intelligence workspace to profile datasets, plan
              investigations, run statistical and relational SQL analyses, and synthesize
              auditable evidence for decisions.
            </p>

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
                onClick={() => scrollToSection('platform')}
                className="px-6 py-3 rounded-xl text-sm font-bold text-[#24213A] bg-white border border-[#E6DFF5] hover:bg-[#EDE5FF]/50 shadow-2xs transition-all cursor-pointer"
              >
                View Platform
              </button>
            </div>

            <p className="text-[11px] sm:text-xs text-[#62577C] flex items-center gap-1.5 pt-1">
              <Lock className="w-3.5 h-3.5 text-[#7650D8] shrink-0" />
              <span>
                <strong className="text-[#24213A]">Workspace Account Required</strong> to access datasets and investigations · Self-registration assigns <strong className="text-[#5B35B5]">ANALYST</strong>.
              </span>
            </p>
          </div>

          {/* Right: Glowing Pedestal + AURA Robot + 4 Floating Glass Icon Badges */}
          <div className="lg:col-span-5 flex items-center justify-center relative py-4">
            <div className="relative w-64 h-64 sm:w-80 sm:h-80 flex items-center justify-center">
              {/* Ambient glowing rings & pedestal */}
              <div className="absolute inset-2 rounded-full bg-gradient-to-br from-[#EDE5FF] via-[#DCCEFF] to-[#CBB4FA] opacity-80 blur-xl" />
              <div className="absolute bottom-3 w-52 sm:w-64 h-12 rounded-full bg-gradient-to-r from-[#7650D8]/25 via-[#8B5CF6]/35 to-[#7650D8]/25 blur-md" />
              <div className="relative w-52 h-52 sm:w-64 sm:h-64 rounded-full overflow-hidden border-4 border-white/80 shadow-[0_24px_60px_-15px_rgba(118,80,216,0.38)] bg-[#EDE5FF]">
                <img
                  src={auraRobotImg}
                  alt="AURA Assistant Robot"
                  className="w-full h-full object-cover select-none"
                />
              </div>

              {/* 4 Floating Glassmorphic Icon Pills */}
              <div className="absolute top-3 left-2 sm:left-0 w-11 h-11 rounded-2xl bg-white/90 backdrop-blur-md border border-[#E6DFF5] shadow-md flex items-center justify-center text-[#7650D8]">
                <BarChart3 className="w-5 h-5" />
              </div>
              <div className="absolute top-6 right-1 sm:right-0 w-11 h-11 rounded-2xl bg-white/90 backdrop-blur-md border border-[#E6DFF5] shadow-md flex items-center justify-center text-[#5B35B5]">
                <Database className="w-5 h-5" />
              </div>
              <div className="absolute bottom-8 left-0 w-11 h-11 rounded-2xl bg-white/90 backdrop-blur-md border border-[#E6DFF5] shadow-md flex items-center justify-center text-[#7650D8]">
                <Search className="w-5 h-5" />
              </div>
              <div className="absolute bottom-6 right-2 sm:right-0 w-11 h-11 rounded-2xl bg-white/90 backdrop-blur-md border border-[#E6DFF5] shadow-md flex items-center justify-center text-[#5B35B5]">
                <ShieldCheck className="w-5 h-5" />
              </div>
            </div>
          </div>
        </section>

        {/* 4 Feature Highlights Row */}
        <section id="platform" aria-labelledby="capabilities-heading" className="space-y-4">
          <h2 id="capabilities-heading" className="sr-only">
            Core Platform Capabilities
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {capabilities.map((cap) => {
              const Icon = cap.icon;
              return (
                <div
                  key={cap.title}
                  className="bg-white/95 rounded-2xl border border-[#E6DFF5] p-4 shadow-2xs flex items-center gap-3.5 hover:border-[#CBB4FA] transition-colors"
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

        {/* Agents, Workflow & Use Cases Overview */}
        <section id="agents" className="bg-white/95 rounded-3xl border border-[#E6DFF5] p-6 sm:p-8 shadow-2xs space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
            <div>
              <h2 className="text-lg font-black text-[#24213A]">Platform Architecture &amp; Investigation Lifecycle</h2>
              <p className="text-xs text-[#62577C]">
                Deterministic multi-agent reasoning across structured datasets and relational tables.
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
            <div id="workflow" className="p-4 rounded-2xl bg-[#F6F3FF] border border-[#E6DFF5] space-y-1.5">
              <div className="flex items-center gap-2 font-bold text-[#24213A]">
                <Layers className="w-4 h-4 text-[#7650D8]" />
                <span>Six-Stage Canonical Workflow</span>
              </div>
              <p>
                Data Intelligence, Discovery &amp; Exploration, Investigation Planning, Analytical
                Investigation, Evidence &amp; Validation, and Intelligence Synthesis.
              </p>
            </div>
            <div className="p-4 rounded-2xl bg-[#F6F3FF] border border-[#E6DFF5] space-y-1.5">
              <div className="flex items-center gap-2 font-bold text-[#24213A]">
                <Cpu className="w-4 h-4 text-[#7650D8]" />
                <span>Five Canonical Agents</span>
              </div>
              <p>
                Orchestrator, Data Intelligence, Analysis &amp; Model Intelligence, Reasoning &amp;
                Decision, and Evidence &amp; Outcome with RBAC governance.
              </p>
            </div>
            <div id="use-cases" className="p-4 rounded-2xl bg-[#F6F3FF] border border-[#E6DFF5] space-y-1.5">
              <div className="flex items-center gap-2 font-bold text-[#24213A]">
                <Database className="w-4 h-4 text-[#7650D8]" />
                <span>Enterprise Analytical Use Cases</span>
              </div>
              <p>
                Anomaly investigation, attrition and risk factor modeling, multi-table SQL cohort
                checks, and continuous version-drift monitoring.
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
