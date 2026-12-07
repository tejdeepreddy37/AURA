import React, { useState } from 'react';
import {
  ChevronDown,
  Settings as SettingsIcon,
  LogOut,
  Shield,
  Search,
  Bell,
} from 'lucide-react';
import type { SessionResponse, UserProfile } from '../types';

interface HeaderProps {
  session?: SessionResponse | null;
  currentUser?: UserProfile | null;
  onNavigateSettings?: () => void;
  onLogout?: () => void;
}

export const Header: React.FC<HeaderProps> = ({
  currentUser,
  onNavigateSettings,
  onLogout,
}) => {
  const [showUserDropdown, setShowUserDropdown] = useState(false);

  const userInitials = currentUser?.full_name
    ? currentUser.full_name.charAt(0).toUpperCase()
    : 'U';
  const roles = currentUser?.roles || [];
  const isSuperAdmin =
    roles.includes('SUPER_ADMIN') ||
    currentUser?.primary_role === 'ADMIN' ||
    currentUser?.primary_role === 'SUPER_ADMIN';

  let userRole = 'Operator';
  if (isSuperAdmin) {
    userRole = 'Admin';
  } else if (roles.includes('OPERATOR')) {
    userRole = 'Operator';
  } else if (roles.includes('ANALYST')) {
    userRole = 'Analyst';
  } else if (roles.includes('DECISION_MAKER')) {
    userRole = 'Decision Maker';
  } else if (roles.includes('VIEWER')) {
    userRole = 'Viewer';
  }
  const userName = currentUser?.full_name || 'User';

  return (
    <header className="h-[70px] bg-white border-b border-slate-200/80 px-6 flex items-center justify-between shrink-0 select-none">
      {/* Left: Branding */}
      <div className="flex flex-col justify-center min-w-0 shrink-0">
        <div className="flex items-center gap-2">
          <span className="text-[14px] font-black tracking-tight text-slate-900">
            AURA
          </span>
          <span className="text-[12px] font-semibold text-indigo-500 hidden xl:inline">
            Agentic Unified Reasoning Assistance
          </span>
        </div>
        <p className="text-[10px] text-slate-400 font-medium hidden xl:block mt-0.5">
          Autonomous Investigations &bull; Intelligent Recovery &bull; Governed
          Operations
        </p>
      </div>

      {/* Right: Search + Notification + User */}
      <div className="flex items-center gap-3.5 shrink-0">
        {/* Search */}
        <div className="hidden md:flex items-center gap-2.5 bg-slate-100/80 rounded-full px-4 py-2 w-[220px] lg:w-[280px]">
          <Search className="w-4 h-4 text-slate-400 shrink-0" />
          <span className="text-[11px] text-slate-400 truncate flex-1">
            Search investigations, tasks...
          </span>
          <span className="text-[9px] font-medium text-slate-400 bg-white rounded px-1.5 py-[1px] border border-slate-200 shrink-0">
            ⌘ K
          </span>
        </div>

        {/* Notification */}
        <button className="relative p-2 rounded-xl hover:bg-slate-50 transition cursor-pointer">
          <Bell className="w-5 h-5 text-slate-500" />
          <span className="absolute top-1.5 right-1.5 w-2 h-2 bg-indigo-500 rounded-full border-2 border-white" />
        </button>

        {/* User */}
        <div className="relative">
          <button
            onClick={() => setShowUserDropdown(!showUserDropdown)}
            className="flex items-center gap-2.5 px-2 py-1 rounded-xl hover:bg-slate-50 transition cursor-pointer text-left"
          >
            <div className="w-8 h-8 rounded-full bg-gradient-to-br from-indigo-600 to-purple-600 text-white flex items-center justify-center text-xs font-black shadow-sm">
              {userInitials}
            </div>
            <div className="hidden sm:flex flex-col items-start leading-none">
              <span className="text-[12px] font-bold text-slate-800 truncate max-w-[130px]">
                {userName}
              </span>
              <span className="text-[10px] text-slate-400 font-medium mt-0.5">
                {userRole}
              </span>
            </div>
            <ChevronDown className="w-3.5 h-3.5 text-slate-400 hidden sm:block" />
          </button>

          {showUserDropdown && (
            <div className="absolute right-0 mt-2 w-56 bg-white border border-slate-200 rounded-xl shadow-xl z-50 p-1.5 space-y-1">
              <div className="px-3 py-2 border-b border-slate-100">
                <span className="text-xs font-bold text-slate-900 block truncate">
                  {userName}
                </span>
                <span className="text-[11px] text-slate-400 font-mono block truncate">
                  {currentUser?.email || ''}
                </span>
                <span
                  className={`inline-flex items-center gap-1 mt-1 text-[9px] font-bold px-1.5 py-0.5 rounded ${
                    isSuperAdmin
                      ? 'bg-purple-100 text-purple-800'
                      : 'bg-slate-100 text-slate-700'
                  }`}
                >
                  <Shield className="w-2.5 h-2.5" />
                  {isSuperAdmin ? 'Admin' : 'Operator'}
                </span>
              </div>

              <button
                onClick={() => {
                  setShowUserDropdown(false);
                  onNavigateSettings?.();
                }}
                className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs text-slate-700 hover:bg-slate-100 font-medium transition cursor-pointer"
              >
                <SettingsIcon className="w-4 h-4 text-slate-400" />
                <span>Profile & Settings</span>
              </button>

              <button
                onClick={() => {
                  setShowUserDropdown(false);
                  onLogout?.();
                }}
                className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs text-rose-600 hover:bg-rose-50 font-medium transition cursor-pointer"
              >
                <LogOut className="w-4 h-4 text-rose-500" />
                <span>Sign Out</span>
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
};
