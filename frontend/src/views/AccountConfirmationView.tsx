import React from 'react';
import { 
  Check, 
  ArrowRight, 
  Mail, 
  Shield, 
  AlertTriangle,
  User as UserIcon,
  AtSign,
  KeyRound
} from 'lucide-react';
import type { RegistrationConfirmation } from '../types';

/**
 * Authoritative role resolver strictly evaluating the roles array.
 * Maps:
 *   ANALYST -> Analyst
 *   SUPER_ADMIN -> Super Admin
 *   DECISION_MAKER -> Decision Maker
 *   VIEWER -> Viewer
 * Any missing, empty, or unsupported roles return "Not Assigned".
 * Never falls back to account_type, "User", or "Analyst".
 */
const resolveAccountType = (roles?: string[] | null): string => {
  if (!roles || !Array.isArray(roles) || roles.length === 0) {
    if (typeof console !== 'undefined' && console.warn) {
      console.warn('[AURA Security] Registration confirmation missing or empty roles array.');
    }
    return 'Not Assigned';
  }

  if (roles.includes('SUPER_ADMIN')) return 'Super Admin';
  if (roles.includes('OPERATOR')) return 'Operator';
  if (roles.includes('ANALYST')) return 'Analyst';
  if (roles.includes('DECISION_MAKER')) return 'Decision Maker';
  if (roles.includes('VIEWER')) return 'Viewer';

  if (typeof console !== 'undefined' && console.warn) {
    console.warn('[AURA Security] Registration confirmation contains unsupported role.');
  }
  return 'Not Assigned';
}

interface AccountConfirmationViewProps {
  confirmation: RegistrationConfirmation;
  onNavigateLogin: () => void;
}

export const AccountConfirmationView: React.FC<AccountConfirmationViewProps> = ({
  confirmation,
  onNavigateLogin,
}) => {
  const accountTypeLabel = resolveAccountType(confirmation.roles);

  // Email status determination based strictly on confirmation.email_status
  const emailStatus = confirmation.email_status;
  const emailMessage = confirmation.email_message;

  return (
    <div className="min-h-screen bg-gradient-to-br from-[#EDE9FE] via-[#F3E8FF] to-[#E0E7FF] flex items-center justify-center p-3 sm:p-5 font-sans relative overflow-hidden select-none">
      {/* Background ambient lighting and 3D floating lavender spheres matching reference */}
      <div className="absolute inset-0 pointer-events-none overflow-hidden">
        {/* Large soft ambient glows */}
        <div className="absolute -top-32 -left-32 w-96 h-96 rounded-full bg-purple-400/20 blur-3xl" />
        <div className="absolute top-1/4 -right-20 w-[480px] h-[480px] rounded-full bg-indigo-300/25 blur-3xl" />
        <div className="absolute -bottom-32 left-1/3 w-[520px] h-[520px] rounded-full bg-violet-300/20 blur-3xl" />

        {/* 3D floating lavender spheres */}
        {/* Upper-left large sphere */}
        <div className="absolute top-20 left-[7%] w-16 h-16 sm:w-20 sm:h-20 rounded-full bg-gradient-to-br from-white/90 via-[#DDD6FE] to-[#8B5CF6] shadow-2xl shadow-purple-600/30 backdrop-blur-xs transform -rotate-12 border border-white/50" />
        
        {/* Far-left smaller sphere */}
        <div className="absolute top-1/2 left-[3%] w-8 h-8 sm:w-10 sm:h-10 rounded-full bg-gradient-to-br from-white/90 via-[#DDD6FE] to-[#7C3AED] shadow-lg shadow-purple-600/20 border border-white/40" />

        {/* Upper-right sphere */}
        <div className="absolute top-24 right-[10%] w-14 h-14 sm:w-16 sm:h-16 rounded-full bg-gradient-to-br from-white/90 via-[#E9D5FF] to-[#A855F7] shadow-2xl shadow-purple-600/25 backdrop-blur-xs border border-white/40" />
        
        {/* Far-right small sphere */}
        <div className="absolute top-1/3 right-[4%] w-6 h-6 sm:w-8 sm:h-8 rounded-full bg-gradient-to-br from-white/90 via-[#E9D5FF] to-[#9333EA] shadow-md shadow-purple-600/20 border border-white/40" />

        {/* Lower-right sphere */}
        <div className="absolute bottom-20 right-[15%] w-10 h-10 sm:w-12 sm:h-12 rounded-full bg-gradient-to-br from-white/90 via-[#DDD6FE] to-[#7C3AED] shadow-xl shadow-purple-600/20 border border-white/40" />

        {/* Subtle curved translucent ambient flow rings */}
        <div className="absolute -top-10 left-1/4 w-[700px] h-[700px] rounded-full border border-purple-300/30 opacity-40 transform rotate-12" />
        <div className="absolute top-1/3 -left-40 w-[600px] h-[600px] rounded-full border border-indigo-200/40 opacity-30 transform -rotate-45" />
      </div>

      {/* Main Centered White Success Card */}
      <div className="w-full max-w-[800px] bg-white/95 backdrop-blur-md rounded-[28px] sm:rounded-[32px] shadow-2xl shadow-purple-900/10 border border-white/80 p-5 sm:px-8 sm:py-6 relative z-10 my-auto">
        
        {/* Header section inside panel */}
        <div className="flex items-center justify-between pb-3.5 border-b border-purple-50">
          {/* Left: Brand & Title */}
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-2xl bg-gradient-to-tr from-[#6366F1] via-[#7C3AED] to-[#8B5CF6] flex items-center justify-center text-white shadow-lg shadow-purple-600/30 shrink-0">
              <KeyRound className="w-5 h-5 text-white" />
            </div>
            <div>
              <div className="flex items-center gap-1.5">
                <span className="text-base sm:text-lg font-black tracking-tight text-slate-900">AURA AI</span>
              </div>
              <p className="text-[9.5px] font-bold text-[#6366F1] tracking-wider uppercase leading-none mt-0.5">
                AGENTIC UNIFIED REASONING ASSISTANCE
              </p>
              <p className="text-[10.5px] text-slate-500 font-medium leading-none mt-1">
                AI Decision Intelligence Platform
              </p>
            </div>
          </div>

          {/* Right: Category Badge & Underline */}
          <div className="text-right">
            <span className="text-[9.5px] font-bold text-slate-400 uppercase tracking-wider block">
              MULTI-DOMAIN INTELLIGENCE
            </span>
            <span className="text-xs font-black text-slate-900 tracking-tight uppercase block mt-0.5">
              ONE PLATFORM
            </span>
            <div className="h-[2.5px] w-12 bg-gradient-to-r from-[#6366F1] to-[#8B5CF6] rounded-full mt-1 ml-auto" />
          </div>
        </div>

        {/* Success Illustration with Concentric Glow Rings & Floating Particle Dots */}
        <div className="relative flex items-center justify-center my-4 py-2">
          {/* Concentric subtle decorative rings */}
          <div className="absolute w-28 h-28 rounded-full border border-purple-200/50 -z-0" />
          <div className="absolute w-36 h-36 rounded-full border border-purple-100/40 -z-0" />

          {/* Floating particle dots */}
          <div className="absolute -top-1 left-[44%] w-2.5 h-2.5 rounded-full bg-gradient-to-br from-indigo-400 to-purple-600 shadow-sm" />
          <div className="absolute top-1 right-[42%] w-2 h-2 rounded-full bg-gradient-to-br from-purple-400 to-indigo-600 shadow-sm" />
          <div className="absolute top-5 right-[38%] w-1.5 h-1.5 rounded-full bg-purple-500 shadow-xs" />
          <div className="absolute bottom-1 right-[44%] w-2 h-2 rounded-full bg-gradient-to-br from-indigo-500 to-purple-600 shadow-xs" />
          <div className="absolute bottom-4 left-[41%] w-1.5 h-1.5 rounded-full bg-purple-400 shadow-xs" />

          {/* Core Check Badge */}
          <div className="relative z-10 w-14 h-14 rounded-full bg-gradient-to-br from-[#6366F1] via-[#7C3AED] to-[#8B5CF6] flex items-center justify-center text-white shadow-xl shadow-purple-600/35 ring-4 ring-purple-100/80">
            <Check className="w-7 h-7 text-white stroke-[3]" />
          </div>
        </div>

        {/* Headings */}
        <div className="text-center mb-4">
          <h1 className="text-xl sm:text-2xl font-black tracking-tight text-slate-900">
            Welcome to AURA AI
          </h1>
          <p className="text-[11px] text-slate-500 max-w-md mx-auto mt-0.5 leading-relaxed">
            Your account has been created successfully.
          </p>
        </div>

        {/* Information Rows Card */}
        <div className="max-w-md mx-auto bg-slate-50/60 border border-purple-100/80 rounded-2xl p-1 divide-y divide-purple-100/60 shadow-2xs">
          {/* Row 1: Full Name */}
          <div className="flex items-center justify-between py-2.5 px-3">
            <div className="flex items-center gap-2.5">
              <div className="w-7 h-7 rounded-lg bg-indigo-50 flex items-center justify-center text-[#6366F1] shrink-0">
                <UserIcon className="w-3.5 h-3.5" />
              </div>
              <span className="text-xs font-bold text-slate-700">Full Name</span>
            </div>
            <span className="text-xs font-semibold text-slate-900 truncate max-w-[200px]">
              {confirmation.full_name || '—'}
            </span>
          </div>

          {/* Row 2: Username */}
          <div className="flex items-center justify-between py-2.5 px-3">
            <div className="flex items-center gap-2.5">
              <div className="w-7 h-7 rounded-lg bg-indigo-50 flex items-center justify-center text-[#6366F1] shrink-0">
                <AtSign className="w-3.5 h-3.5" />
              </div>
              <span className="text-xs font-bold text-slate-700">Username</span>
            </div>
            <span className="text-xs font-mono font-medium text-slate-800">
              {confirmation.username ? `@${confirmation.username}` : '—'}
            </span>
          </div>

          {/* Row 3: Email Address */}
          <div className="flex items-center justify-between py-2.5 px-3">
            <div className="flex items-center gap-2.5">
              <div className="w-7 h-7 rounded-lg bg-indigo-50 flex items-center justify-center text-[#6366F1] shrink-0">
                <Mail className="w-3.5 h-3.5" />
              </div>
              <span className="text-xs font-bold text-slate-700">Email Address</span>
            </div>
            <span className="text-xs font-medium text-slate-800">
              {confirmation.email || '—'}
            </span>
          </div>

          {/* Row 4: Account Type */}
          <div className="flex items-center justify-between py-2.5 px-3">
            <div className="flex items-center gap-2.5">
              <div className="w-7 h-7 rounded-lg bg-indigo-50 flex items-center justify-center text-[#6366F1] shrink-0">
                <Shield className="w-3.5 h-3.5" />
              </div>
              <span className="text-xs font-bold text-slate-700">Account Type</span>
            </div>
            <span className={`text-xs font-bold ${accountTypeLabel === 'Not Assigned' ? 'text-amber-600' : 'text-[#6366F1]'}`}>
              {accountTypeLabel}
            </span>
          </div>
        </div>

        {/* Truthful Email Delivery Notice based strictly on confirmation.email_status */}
        <div className="max-w-md mx-auto mt-3.5">
          {emailStatus === 'EMAIL_SENT' ? (
            <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200/80 text-emerald-900 text-xs flex items-start gap-2.5">
              <Mail className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
              <div>
                <span className="font-bold block text-emerald-900">Welcome Email Sent</span>
                <span className="text-[11px] text-emerald-700 leading-relaxed block mt-0.5">
                  {emailMessage || `Email successfully delivered to ${confirmation.email}.`}
                </span>
              </div>
            </div>
          ) : emailStatus === 'EMAIL_FAILED' ? (
            <div className="p-3 rounded-xl bg-rose-50 border border-rose-200/80 text-rose-900 text-xs flex items-start gap-2.5">
              <AlertTriangle className="w-4 h-4 text-rose-500 shrink-0 mt-0.5" />
              <div>
                <span className="font-bold block text-rose-900">Email Delivery Notice</span>
                <span className="text-[11px] text-rose-700 leading-relaxed block mt-0.5">
                  {emailMessage || 'Automated welcome email dispatch could not be completed. You can proceed directly to sign in with your credentials.'}
                </span>
              </div>
            </div>
          ) : (
            // EMAIL_DISABLED or development mode
            <div className="p-3 rounded-xl bg-amber-50/90 border border-amber-200/80 text-amber-900 text-xs flex items-start gap-2.5">
              <AlertTriangle className="w-4 h-4 text-amber-500 shrink-0 mt-0.5" />
              <div>
                <span className="font-bold block text-amber-900">Email Delivery Notice</span>
                <span className="text-[11px] text-amber-800 leading-relaxed block mt-0.5">
                  {emailMessage || 'Email service is not configured in this environment (development mode). You can proceed directly to sign in with your credentials.'}
                </span>
              </div>
            </div>
          )}
        </div>

        {/* Action Button: Proceed to Sign In */}
        <div className="max-w-md mx-auto mt-4 pt-1">
          <button
            type="button"
            onClick={onNavigateLogin}
            className="w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl text-xs font-bold text-white bg-gradient-to-r from-[#6366F1] via-[#7C3AED] to-[#8B5CF6] hover:opacity-95 active:scale-[0.99] shadow-md shadow-purple-600/25 transition-all cursor-pointer"
          >
            <span>Proceed to Sign In</span>
            <ArrowRight className="w-4 h-4" />
          </button>
        </div>

        {/* Panel Footer */}
        <div className="mt-4 pt-3 border-t border-purple-50/80 flex flex-col sm:flex-row items-center justify-between gap-2 text-[9.5px] font-semibold text-slate-400 tracking-wider uppercase">
          <span>AURA AI | INTELLIGENCE FOR A BRIGHTER TOMORROW</span>
          <span>BANKING + EDUCATION + HOSPITAL + SMARTER DECISIONS</span>
        </div>
      </div>
    </div>
  );
};
