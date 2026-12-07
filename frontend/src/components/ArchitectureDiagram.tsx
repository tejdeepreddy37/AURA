import React from 'react';
import { Target, Eye, GitBranch, ListChecks, ArrowRight } from 'lucide-react';

interface AgentNode {
  number: number;
  name: string;
  desc: string;
  icon: React.ReactNode;
  bg: string;
  border: string;
  iconBg: string;
}

const agents: AgentNode[] = [
  {
    number: 1,
    name: 'Mission & Recovery Coordinator',
    desc: 'Orchestrates investigation missions and coordinates recovery',
    icon: <Target className="w-3.5 h-3.5 text-indigo-600" />,
    bg: 'bg-indigo-50/50',
    border: 'border-indigo-100',
    iconBg: 'bg-indigo-100/80',
  },
  {
    number: 2,
    name: 'Behavioral Evidence Agent',
    desc: 'Analyzes behavioral patterns and collects forensic evidence',
    icon: <Eye className="w-3.5 h-3.5 text-purple-600" />,
    bg: 'bg-purple-50/50',
    border: 'border-purple-100',
    iconBg: 'bg-purple-100/80',
  },
  {
    number: 3,
    name: 'Change & Provenance Agent',
    desc: 'Tracks changes and maintains data provenance records',
    icon: <GitBranch className="w-3.5 h-3.5 text-violet-600" />,
    bg: 'bg-violet-50/50',
    border: 'border-violet-100',
    iconBg: 'bg-violet-100/80',
  },
  {
    number: 4,
    name: 'Response Planner',
    desc: 'Plans and validates incident response strategies',
    icon: <ListChecks className="w-3.5 h-3.5 text-amber-600" />,
    bg: 'bg-amber-50/40',
    border: 'border-amber-100',
    iconBg: 'bg-amber-100/80',
  },
];

const AgentCard: React.FC<{ agent: AgentNode }> = ({ agent }) => (
  <div
    className={`relative ${agent.bg} border ${agent.border} rounded-xl px-2.5 py-2.5 flex flex-col items-center text-center h-full shadow-2xs transition-all hover:shadow-sm`}
  >
    {/* Number badge */}
    <span className="absolute top-2 left-2 w-3.5 h-3.5 rounded-full bg-indigo-100 text-indigo-700 text-[8.5px] font-extrabold flex items-center justify-center border border-indigo-200/60">
      {agent.number}
    </span>
    {/* Icon */}
    <div
      className={`w-8 h-8 rounded-lg ${agent.iconBg} flex items-center justify-center mb-1.5 mt-0.5 shadow-2xs`}
    >
      {agent.icon}
    </div>
    {/* Name */}
    <span className="text-[10.5px] font-bold text-slate-800 leading-tight mb-1">
      {agent.name}
    </span>
    {/* Description */}
    <span className="text-[9px] text-slate-500 leading-tight flex-1 mb-1.5">
      {agent.desc}
    </span>
    {/* Configured Status Badge */}
    <span className="inline-flex items-center gap-1 text-[8.5px] font-bold text-indigo-600 bg-indigo-50 px-2 py-0.5 rounded-full border border-indigo-200/50">
      <span className="w-1.5 h-1.5 rounded-full bg-indigo-500" />
      Defined
    </span>
  </div>
);

export const ArchitectureDiagram: React.FC = () => {
  return (
    <div className="w-full">
      {/* Desktop: flex row with arrows */}
      <div className="hidden lg:flex items-stretch gap-1.5">
        {agents.map((agent, idx) => (
          <React.Fragment key={agent.number}>
            <div className="flex-1 min-w-0">
              <AgentCard agent={agent} />
            </div>
            {idx < agents.length - 1 && (
              <div className="flex items-center justify-center shrink-0">
                <ArrowRight className="w-3 h-3 text-indigo-300" />
              </div>
            )}
          </React.Fragment>
        ))}
      </div>

      {/* Tablet/Mobile: grid */}
      <div className="lg:hidden grid grid-cols-1 sm:grid-cols-2 gap-2">
        {agents.map((agent) => (
          <AgentCard key={agent.number} agent={agent} />
        ))}
      </div>

      {/* Connector arrow */}
      <div className="flex justify-center py-1">
        <svg width="18" height="18" viewBox="0 0 24 24" className="block">
          <line x1="12" y1="0" x2="12" y2="16" stroke="#a5b4fc" strokeWidth="2" strokeDasharray="3 3" />
          <polygon points="7,14 12,22 17,14" fill="#6366f1" />
        </svg>
      </div>

      {/* Core */}
      <div className="flex justify-center">
        <div className="border border-purple-200/80 bg-gradient-to-r from-purple-50/80 via-indigo-50/80 to-purple-50/80 rounded-xl px-4 py-2 text-center max-w-md w-full shadow-2xs">
          <div className="flex items-center justify-center gap-1.5 mb-0.5">
            <span className="w-1.5 h-1.5 rounded-full bg-purple-500" />
            <span className="text-[8px] font-extrabold text-purple-600 uppercase tracking-widest">
              Core Engine
            </span>
            <span className="w-1.5 h-1.5 rounded-full bg-purple-500" />
          </div>
          <span className="text-[10.5px] font-extrabold text-purple-900 leading-snug block">
            Deterministic Governance & Execution Core
          </span>
        </div>
      </div>
    </div>
  );
};
