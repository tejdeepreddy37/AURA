import {
  Sparkles,
  LayoutDashboard,
  Database,
  FileText,
  ShieldCheck,
  Compass,
  BarChart3,
} from 'lucide-react';
import type { SessionResponse, UserProfile } from '../types';

interface SidebarProps {
  session?: SessionResponse | null;
  currentUser?: UserProfile | null;
  activeView: string;
  setActiveView: (view: string) => void;
}

interface NavItem {
  id: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  badge?: string;
}

interface NavSection {
  title: string;
  items: NavItem[];
}

export const Sidebar: React.FC<SidebarProps> = ({
  activeView,
  setActiveView,
}) => {

  const sections: NavSection[] = [
    {
      title: 'PLATFORM WORKSPACES',
      items: [
        { id: 'overview', label: 'Overview', icon: LayoutDashboard },
        { id: 'investigation', label: 'Investigation Workspace', icon: Compass, badge: 'PRIMARY' },
        { id: 'datasets', label: 'Data Workspace', icon: Database },
        { id: 'dashboard', label: 'Analytics & Modelling', icon: BarChart3 },
        { id: 'reports', label: 'Findings & Reports', icon: FileText },
        { id: 'governance', label: 'Governance', icon: ShieldCheck },
      ],
    },
  ];

  // Helper to determine active workspace mapping for backwards-compatibility
  const getMappedWorkspace = (view: string): string => {
    if (view === 'cleaning') return 'datasets';
    if (view === 'models') return 'dashboard';
    if (view === 'agents') return 'investigation';
    if (['audit', 'benchmarks', 'settings', 'user_management', 'users'].includes(view)) return 'governance';
    return view;
  };

  const currentWorkspace = getMappedWorkspace(activeView);

  return (
    <aside className="w-[260px] bg-slate-50 border-r border-slate-200/80 flex flex-col h-screen shrink-0 select-none">
      {/* Brand */}
      <div className="px-5 pt-5 pb-4 flex items-center gap-3 border-b border-slate-200/60 bg-white">
        <div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center text-white shadow-sm shrink-0">
          <Sparkles className="w-4 h-4" />
        </div>
        <div>
          <div className="flex items-center gap-1.5">
            <span className="font-bold tracking-tight text-slate-900 text-sm">
              AURA
            </span>
            <span className="text-[9px] font-bold px-1.5 py-0.5 rounded bg-slate-100 text-slate-700 border border-slate-200">
              v2.1
            </span>
          </div>
          <p className="text-[10px] text-slate-500 font-medium">
            Autonomous Decision Intelligence
          </p>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-4">
        {sections.map((section, sIdx) => (
          <div key={sIdx}>
            <div className="text-[10px] font-bold text-slate-400 uppercase tracking-wider px-2 mb-2">
              {section.title}
            </div>
            <div className="space-y-1">
              {section.items.map((item) => {
                const Icon = item.icon;
                const isCurrent = currentWorkspace === item.id;
                return (
                  <button
                    key={item.id}
                    onClick={() => setActiveView(item.id)}
                    className={`w-full flex items-center justify-between px-3 py-2 rounded-xl text-xs font-semibold transition-all cursor-pointer ${
                      isCurrent
                        ? 'bg-indigo-600 text-white shadow-sm shadow-indigo-600/20'
                        : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                    }`}
                  >
                    <div className="flex items-center gap-2.5">
                      <Icon
                        className={`w-4 h-4 ${isCurrent ? 'text-white' : 'text-slate-400'}`}
                      />
                      <span>{item.label}</span>
                    </div>
                    {item.badge && (
                      <span
                        className={`text-[9px] font-bold px-1.5 py-0.5 rounded ${
                          isCurrent
                            ? 'bg-white/20 text-white'
                            : 'bg-indigo-100 text-indigo-700'
                        }`}
                      >
                        {item.badge}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      {/* Bottom Status */}
      <div className="px-4 py-3 border-t border-slate-200/60 bg-white">
        <div className="flex items-center gap-2">
          <div className="w-2 h-2 rounded-full bg-emerald-500 shrink-0" />
          <div>
            <p className="text-[11px] font-bold text-slate-800">5-Agent Architecture</p>
            <p className="text-[10px] text-slate-500 font-medium leading-tight">
              Deterministic &bull; Read-Only
            </p>
          </div>
        </div>
      </div>
    </aside>
  );
};
