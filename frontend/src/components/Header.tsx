import React, { useState } from 'react';
import {
  ChevronDown,
  Settings as SettingsIcon,
  LogOut,
  Shield,
  Menu,
} from 'lucide-react';
import type { SessionResponse, UserProfile } from '../types';

interface HeaderProps {
  session?: SessionResponse | null;
  currentUser?: UserProfile | null;
  activeView?: string;
  onNavigateSettings?: () => void;
  onLogout?: () => void;
  onOpenMobileMenu?: () => void;
}

const VIEW_TITLES: Record<string, string> = {
  overview: 'Overview',
  datasets: 'Data',
  investigation: 'Investigations',
  dashboard: 'Investigations · Analytical Canvas',
  reports: 'Reports & Insights',
  governance: 'Governance',
};

function computeInitials(fullName?: string, username?: string): string {
  const source = (fullName || username || 'U').trim();
  const parts = source.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    return `${parts[0].charAt(0)}${parts[1].charAt(0)}`.toUpperCase();
  }
  return source.slice(0, 2).toUpperCase();
}

export const Header: React.FC<HeaderProps> = ({
  currentUser,
  activeView = 'overview',
  onNavigateSettings,
  onLogout,
  onOpenMobileMenu,
}) => {
  const [showUserDropdown, setShowUserDropdown] = useState(false);

  const userInitials = computeInitials(currentUser?.full_name, currentUser?.username);
  const roles = currentUser?.roles || [];
  const isSuperAdmin =
    roles.includes('SUPER_ADMIN') ||
    currentUser?.primary_role === 'ADMIN' ||
    currentUser?.primary_role === 'SUPER_ADMIN';

  let userRole = 'Workspace User';
  if (isSuperAdmin) {
    userRole = 'Super Admin';
  } else if (roles.includes('ANALYST')) {
    userRole = 'Analyst';
  } else if (roles.includes('OPERATOR')) {
    userRole = 'Operator';
  } else if (roles.includes('DECISION_MAKER')) {
    userRole = 'Decision Maker';
  } else if (roles.includes('VIEWER')) {
    userRole = 'Viewer';
  }
  const userName = currentUser?.full_name || currentUser?.username || 'Authenticated User';
  const viewTitle = VIEW_TITLES[activeView] || 'Workspace';

  return (
    <header className="h-[64px] bg-[#F6F3FF]/90 backdrop-blur-md border-b border-[#E6DFF5] px-6 flex items-center justify-between shrink-0 select-none">
      {/* Left: Mobile Menu Toggle + Active Workspace Context */}
      <div className="flex items-center gap-2.5 min-w-0">
        {onOpenMobileMenu && (
          <button
            type="button"
            onClick={onOpenMobileMenu}
            aria-label="Open navigation menu"
            className="lg:hidden p-2 rounded-xl bg-white border border-[#E6DFF5] text-[#24213A] hover:bg-[#EDE5FF]/60"
          >
            <Menu className="w-4 h-4" />
          </button>
        )}
        <span className="text-xs font-bold text-[#5B35B5] bg-[#EDE5FF] border border-[#E6DFF5] px-2.5 py-1 rounded-full">
          {viewTitle}
        </span>
      </div>

      {/* Right: Dynamic Authenticated User Controls */}
      <div className="relative">
        <button
          type="button"
          onClick={() => setShowUserDropdown(!showUserDropdown)}
          className="flex items-center gap-2.5 px-2.5 py-1.5 rounded-2xl hover:bg-white/80 border border-transparent hover:border-[#E6DFF5] transition cursor-pointer text-left"
        >
          <div className="w-9 h-9 rounded-full bg-gradient-to-br from-[#7650D8] to-[#5B35B5] text-white flex items-center justify-center text-xs font-black shadow-sm">
            {userInitials}
          </div>
          <div className="hidden sm:flex flex-col items-start leading-none">
            <span className="text-[13px] font-bold text-[#24213A] truncate max-w-[160px]">
              {userName}
            </span>
            <span className="text-[11px] text-[#62577C] font-medium mt-0.5">
              {userRole}
            </span>
          </div>
          <ChevronDown className="w-3.5 h-3.5 text-[#62577C] hidden sm:block" />
        </button>

        {showUserDropdown && (
          <div className="absolute right-0 mt-2 w-60 bg-white border border-[#E6DFF5] rounded-2xl shadow-xl z-50 p-1.5 space-y-1">
            <div className="px-3 py-2 border-b border-[#E6DFF5]">
              <span className="text-xs font-bold text-[#24213A] block truncate">
                {userName}
              </span>
              <span className="text-[11px] text-[#62577C] font-mono block truncate">
                {currentUser?.email || ''}
              </span>
              <span
                className={`inline-flex items-center gap-1 mt-1 text-[10px] font-bold px-2 py-0.5 rounded-full ${
                  isSuperAdmin
                    ? 'bg-[#EDE5FF] text-[#5B35B5]'
                    : 'bg-[#F6F3FF] text-[#62577C]'
                }`}
              >
                <Shield className="w-2.5 h-2.5" />
                {userRole}
              </span>
            </div>
            {onNavigateSettings && (
              <button
                type="button"
                onClick={() => {
                  setShowUserDropdown(false);
                  onNavigateSettings();
                }}
                className="w-full flex items-center gap-2 px-3 py-2 text-xs font-semibold text-[#24213A] hover:bg-[#F6F3FF] hover:text-[#5B35B5] rounded-xl cursor-pointer"
              >
                <SettingsIcon className="w-3.5 h-3.5" />
                <span>Settings</span>
              </button>
            )}
            {onLogout && (
              <button
                type="button"
                onClick={() => {
                  setShowUserDropdown(false);
                  onLogout();
                }}
                className="w-full flex items-center gap-2 px-3 py-2 text-xs font-semibold text-rose-600 hover:bg-rose-50 rounded-xl cursor-pointer"
              >
                <LogOut className="w-3.5 h-3.5" />
                <span>Sign Out</span>
              </button>
            )}
          </div>
        )}
      </div>
    </header>
  );
};
