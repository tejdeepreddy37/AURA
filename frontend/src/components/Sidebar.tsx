import {
  Sparkles,
  Home,
  Database,
  BarChart3,
  ShieldCheck,
  Search,
  X,
} from 'lucide-react';
import type { SessionResponse, UserProfile } from '../types';

interface SidebarProps {
  session?: SessionResponse | null;
  currentUser?: UserProfile | null;
  activeView: string;
  setActiveView: (view: string) => void;
  mobileOpen?: boolean;
  onCloseMobile?: () => void;
}

interface NavItem {
  id: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

export const Sidebar: React.FC<SidebarProps> = ({
  activeView,
  setActiveView,
  mobileOpen = false,
  onCloseMobile,
}) => {
  const items: NavItem[] = [
    { id: 'overview', label: 'Overview', icon: Home },
    { id: 'datasets', label: 'Data', icon: Database },
    { id: 'investigation', label: 'Investigations', icon: Search },
    { id: 'reports', label: 'Reports & Insights', icon: BarChart3 },
    { id: 'governance', label: 'Governance', icon: ShieldCheck },
  ];

  const getMappedWorkspace = (view: string): string => {
    if (view === 'cleaning') return 'datasets';
    if (['models', 'dashboard', 'agents'].includes(view)) return 'investigation';
    if (['audit', 'benchmarks', 'settings', 'user_management', 'users'].includes(view)) return 'governance';
    return view;
  };

  const currentWorkspace = getMappedWorkspace(activeView);

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 bg-[#24213A]/35 backdrop-blur-xs z-40 lg:hidden"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}
      <aside
        className={`fixed inset-y-0 left-0 z-50 lg:static w-[248px] bg-white/95 backdrop-blur-md border-r border-[#E6DFF5] flex flex-col h-screen shrink-0 select-none text-[#24213A] transition-transform duration-200 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
      {/* Brand Header */}
      <div className="px-5 pt-6 pb-5 flex items-center justify-between gap-2">
        <div className="flex items-center gap-3 min-w-0">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-[#7650D8] to-[#5B35B5] flex items-center justify-center text-white shadow-[0_6px_16px_-4px_rgba(118,80,216,0.45)] shrink-0">
            <Sparkles className="w-5 h-5" />
          </div>
          <div className="min-w-0">
            <span className="font-black tracking-tight text-[#24213A] text-[17px] block leading-none">
              AURA
            </span>
            <p className="text-[10px] text-[#62577C] font-semibold leading-tight mt-1">
              Agentic Unified Reasoning Assistance
            </p>
          </div>
        </div>
        {onCloseMobile && (
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close navigation"
            className="lg:hidden p-1.5 rounded-lg text-[#62577C] hover:bg-[#F6F3FF]"
          >
            <X className="w-4 h-4" />
          </button>
        )}
      </div>

      {/* Primary 5-Destination Navigation */}
      <nav aria-label="Primary workspace navigation" className="flex-1 overflow-y-auto px-3.5 py-3 space-y-1.5">
        {items.map((item) => {
          const Icon = item.icon;
          const isCurrent = currentWorkspace === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                setActiveView(item.id);
                onCloseMobile?.();
              }}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-2xl text-[13px] font-bold transition-all cursor-pointer ${
                isCurrent
                  ? 'bg-gradient-to-r from-[#7650D8] via-[#835CE6] to-[#936BF4] text-white shadow-[0_10px_22px_-6px_rgba(118,80,216,0.55)]'
                  : 'text-[#24213A] hover:bg-[#F6F3FF] hover:text-[#5B35B5]'
              }`}
            >
              <span
                className={`w-8 h-8 rounded-xl flex items-center justify-center shrink-0 transition-all ${
                  isCurrent
                    ? 'bg-white/25 text-white shadow-inner'
                    : 'bg-gradient-to-br from-[#EDE5FF] to-[#DDD0FA] text-[#5B35B5] border border-[#E6DFF5] shadow-2xs'
                }`}
              >
                <Icon className="w-4 h-4" />
              </span>
              <span className="truncate">{item.label}</span>
            </button>
          );
        })}
      </nav>

      {/* Minimal Operational Status (No Storage/Upgrade Plan) */}
      <div className="px-4 py-3.5 border-t border-[#E6DFF5] bg-[#F6F3FF]/60">
        <div className="flex items-center gap-2.5 px-2">
          <div className="w-2 h-2 rounded-full bg-emerald-500 shrink-0" />
          <div>
            <p className="text-[11px] font-bold text-[#24213A]">5 Canonical Agents</p>
            <p className="text-[10px] text-[#62577C] font-medium leading-tight">
              6-Stage Evidence Workflow
            </p>
          </div>
        </div>
      </div>
    </aside>
    </>
  );
};
