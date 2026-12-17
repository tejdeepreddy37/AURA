import React, { useState } from 'react';
import { 
  Lock, 
  Mail, 
  Eye, 
  EyeOff, 
  AlertCircle, 
  ArrowRight, 
  Loader2, 
  Database,
  FileText,
  Lightbulb,
  BarChart3,
  Sparkles
} from 'lucide-react';
import { AuraApi } from '../services/api';
import type { AuthTokenResponse } from '../types';

interface LoginViewProps {
  onSuccess: (authData: AuthTokenResponse) => void;
  onNavigateRegister: () => void;
  onNavigateForgotPassword: () => void;
  onNavigateHome?: () => void;
  onNavigatePrivacy?: () => void;
  onNavigateTerms?: () => void;
  onNavigateContact?: () => void;
  initialNotice?: string | null;
}

export const LoginView: React.FC<LoginViewProps> = ({
  onSuccess,
  onNavigateRegister,
  onNavigateForgotPassword,
  onNavigateHome,
  onNavigatePrivacy,
  onNavigateTerms,
  onNavigateContact,
  initialNotice,
}) => {
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(true);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(initialNotice || null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!identifier.trim() || !password) {
      setError('Please enter your email or username and password.');
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      const res = await AuraApi.login({
        username_or_email: identifier.trim(),
        password,
        remember_me: rememberMe
      });
      onSuccess(res);
    } catch (err: any) {
      setError(err.message || 'Authentication failed. Please verify your credentials.');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen w-full bg-gradient-to-br from-[#F2EBFE] via-[#E5DBFE] to-[#DFD7FE] relative flex items-center justify-center p-4 sm:p-6 lg:p-8 font-sans overflow-x-hidden selection:bg-purple-200 selection:text-purple-900">
      {/* Soft atmospheric ambient glow orbs behind card */}
      <div className="absolute inset-0 overflow-hidden pointer-events-none">
        <div className="absolute -top-28 -left-28 w-[600px] h-[600px] bg-purple-300/35 rounded-full blur-[95px]"></div>
        <div className="absolute top-1/4 -right-36 w-[650px] h-[650px] bg-pink-200/25 rounded-full blur-[100px]"></div>
        <div className="absolute -bottom-36 left-1/4 w-[650px] h-[650px] bg-indigo-300/25 rounded-full blur-[95px]"></div>
      </div>

      {/* Main Centered Split-Panel Card matching measured 1.71:1 ratio and 46.1% / 53.9% split */}
      <div className="w-full max-w-[1220px] lg:h-[712px] min-h-[640px] bg-[#FEFEFE] rounded-[28px] sm:rounded-[32px] shadow-[0_28px_80px_-18px_rgba(109,40,217,0.20),0_10px_30px_-8px_rgba(79,70,229,0.07)] border border-white/90 overflow-hidden grid grid-cols-1 lg:grid-cols-[46.1%_53.9%] relative z-10">
        
        {/* ==================================================================== */}
        {/* LEFT PANEL: Lavender Branding & Vertical Intelligence Progression    */}
        {/* ==================================================================== */}
        <div className="bg-gradient-to-br from-[#F6EDFE] via-[#EBDDFE] to-[#D6BCFA] px-9 py-9 lg:pl-16 lg:pr-12 lg:pt-13 lg:pb-7 flex flex-col justify-between relative overflow-hidden border-b lg:border-b-0 lg:border-r border-purple-200/45">
          {/* Translucent ambient wave curves matching reference left panel */}
          <div className="absolute inset-0 pointer-events-none overflow-hidden">
            <div className="absolute -bottom-24 -right-24 w-80 h-80 rounded-full bg-white/30 blur-2xl" />
            <div className="absolute top-1/3 -left-16 w-72 h-72 rounded-full bg-[#C4B5FD]/35 blur-2xl" />
            <svg className="absolute inset-0 w-full h-full opacity-45" viewBox="0 0 420 560" fill="none" preserveAspectRatio="none">
              <path d="M-40 310 C 90 250, 220 380, 460 270" stroke="white" strokeWidth="2" strokeOpacity="0.6" />
              <path d="M-40 350 C 110 290, 240 420, 460 310" stroke="white" strokeWidth="1.5" strokeOpacity="0.4" />
              <circle cx="340" cy="190" r="95" fill="white" fillOpacity="0.14" />
              <circle cx="290" cy="370" r="120" fill="white" fillOpacity="0.16" />
            </svg>
          </div>

          {/* Top Branding Header */}
          <div className="relative z-10 shrink-0">
            <div className="flex items-center gap-4">
              {/* Vibrant Violet Rounded AURA Mark */}
              <div className="w-[58px] h-[58px] rounded-[18px] bg-gradient-to-tr from-[#6d28d9] via-[#7c3aed] to-[#8b5cf6] flex items-center justify-center text-white shadow-[0_6px_18px_rgba(124,58,237,0.35)] shrink-0 ring-2 ring-white/70">
                <svg className="w-7 h-7 text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71" />
                  <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71" />
                </svg>
              </div>
              <div className="flex flex-col">
                <span className="text-[26px] font-black text-[#1E1B4B] tracking-tight leading-none">AURA AI</span>
                <span className="text-[11px] font-extrabold text-[#5B21B6] tracking-[0.06em] uppercase mt-1 leading-none">
                  AGENTIC UNIFIED REASONING ASSISTANCE
                </span>
                <span className="text-[13px] text-[#4C456E] font-medium leading-none mt-1">
                  AI Decision Intelligence Platform
                </span>
              </div>
            </div>

            {/* Main Headline */}
            <h1 className="text-[42px] lg:text-[45px] font-black text-[#111827] tracking-tight leading-[1.08] mt-8">
              Transforming <br />
              Data into{' '}
              <span className="bg-gradient-to-r from-[#7C3AED] to-[#6D28D9] bg-clip-text text-transparent">
                Decisions
              </span>
            </h1>
            <p className="text-[16px] font-semibold text-[#4C456E] tracking-wide mt-3 flex items-center gap-2.5">
              <span>Analyze</span>
              <span>·</span>
              <span>Reason</span>
              <span>·</span>
              <span>Build</span>
              <span>·</span>
              <span>Decide</span>
            </p>
          </div>

          {/* Center Vertical Progression (DATA -> EVIDENCE -> INSIGHT -> DECISION) */}
          <div className="relative my-auto py-2 pl-10 sm:pl-14 z-10">
            <div className="space-y-3">
              {/* Step 1: DATA */}
              <div className="flex items-center gap-4">
                <div className="w-11 h-11 rounded-2xl bg-white/95 border border-white shadow-[0_4px_14px_rgba(124,58,237,0.14)] flex items-center justify-center text-[#6D28D9] shrink-0">
                  <Database className="w-5 h-5" />
                </div>
                <div>
                  <span className="text-[15px] font-extrabold text-[#1E1B4B] block leading-tight tracking-wide">DATA</span>
                  <span className="text-[14px] text-[#4C456E] font-medium">Connect your data</span>
                </div>
              </div>

              <div className="text-[#7C3AED] text-xs font-bold pl-[18px] leading-none">↓</div>

              {/* Step 2: EVIDENCE */}
              <div className="flex items-center gap-4">
                <div className="w-11 h-11 rounded-2xl bg-white/95 border border-white shadow-[0_4px_14px_rgba(124,58,237,0.14)] flex items-center justify-center text-[#6D28D9] shrink-0">
                  <FileText className="w-5 h-5" />
                </div>
                <div>
                  <span className="text-[15px] font-extrabold text-[#1E1B4B] block leading-tight tracking-wide">EVIDENCE</span>
                  <span className="text-[14px] text-[#4C456E] font-medium">Discover what matters</span>
                </div>
              </div>

              <div className="text-[#7C3AED] text-xs font-bold pl-[18px] leading-none">↓</div>

              {/* Step 3: INSIGHT */}
              <div className="flex items-center gap-4">
                <div className="w-11 h-11 rounded-2xl bg-white/95 border border-white shadow-[0_4px_14px_rgba(124,58,237,0.14)] flex items-center justify-center text-[#6D28D9] shrink-0">
                  <Lightbulb className="w-5 h-5" />
                </div>
                <div>
                  <span className="text-[15px] font-extrabold text-[#1E1B4B] block leading-tight tracking-wide">INSIGHT</span>
                  <span className="text-[14px] text-[#4C456E] font-medium">Uncover deeper meaning</span>
                </div>
              </div>

              <div className="text-[#7C3AED] text-xs font-bold pl-[18px] leading-none">↓</div>

              {/* Step 4: DECISION */}
              <div className="flex items-center gap-4">
                <div className="w-11 h-11 rounded-2xl bg-white/95 border border-white shadow-[0_4px_14px_rgba(124,58,237,0.14)] flex items-center justify-center text-[#6D28D9] shrink-0">
                  <BarChart3 className="w-5 h-5" />
                </div>
                <div>
                  <span className="text-[15px] font-extrabold text-[#1E1B4B] block leading-tight tracking-wide">DECISION</span>
                  <span className="text-[14px] text-[#4C456E] font-medium">Take confident action</span>
                </div>
              </div>
            </div>
          </div>

          {/* Bottom Left: Frosted White Message Card */}
          <div className="relative z-10 shrink-0">
            <div className="bg-white/90 backdrop-blur-md border border-white rounded-[22px] px-5 py-3.5 shadow-[0_6px_22px_rgba(109,40,217,0.08)] flex items-center gap-4 w-full">
              <div className="w-10 h-10 rounded-xl bg-[#EDE5FF] text-[#6D28D9] flex items-center justify-center shrink-0">
                <Sparkles className="w-5 h-5" />
              </div>
              <p className="text-[15.5px] font-semibold text-[#3B3355] leading-snug">
                Better data. Clearer reasoning. <br />
                <span className="text-[#111827] font-extrabold">Stronger decisions.</span>
              </p>
            </div>
          </div>
        </div>

        {/* ==================================================================== */}
        {/* RIGHT PANEL: Authentication Workspace                                */}
        {/* ==================================================================== */}
        <div className="bg-[#FEFEFE] px-9 py-9 lg:px-16 lg:pt-12 lg:pb-6 flex flex-col justify-between h-full relative overflow-hidden">
          
          {/* Top Right Header Accent */}
          <div className="flex flex-col items-end relative z-10 shrink-0">
            <span className="text-[13px] font-bold tracking-[0.15em] text-slate-400 uppercase leading-none">
              MULTI-DOMAIN INTELLIGENCE
            </span>
            <span className="text-[15.5px] font-black tracking-[0.12em] text-[#111827] uppercase mt-1 leading-none">
              ONE PLATFORM
            </span>
            <div className="w-11 h-[2.5px] bg-[#6D28D9] rounded-full mt-1.5"></div>
          </div>

          {/* Center Form Content aligned to reference coordinates */}
          <div className="max-w-[535px] w-full mx-auto relative z-10 mt-12 lg:mt-[68px] mb-auto">
            
            {/* Headlines */}
            <div className="mb-7 text-left">
              <h2 className="text-[40px] lg:text-[44px] font-black text-[#120E2E] tracking-tight leading-tight">
                Welcome Back
              </h2>
              <p className="text-[15.5px] text-[#5B5675] mt-1.5 font-medium">
                Sign in to authenticate your AURA workspace account
              </p>
            </div>

            {/* Error Banner */}
            {error && (
              <div className="mb-3 p-2.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-start gap-2 animate-in fade-in duration-200">
                <AlertCircle className="w-4 h-4 text-rose-500 shrink-0 mt-0.5" />
                <span className="font-medium text-xs">{error}</span>
              </div>
            )}

            {/* Login Form */}
            <form onSubmit={handleSubmit} className="space-y-5">
              {/* Email Address Field */}
              <div>
                <label 
                  htmlFor="identifier" 
                  className="block text-[14.5px] font-bold text-[#1E1B4B] mb-1.5"
                >
                  Email Address
                </label>
                <div className="relative rounded-2xl">
                  <div className="absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none text-slate-400">
                    <Mail className="h-[18px] w-[18px]" />
                  </div>
                  <input
                    id="identifier"
                    name="identifier"
                    type="text"
                    autoComplete="username email"
                    required
                    value={identifier}
                    onChange={(e) => setIdentifier(e.target.value)}
                    placeholder="Enter your email"
                    className="block w-full h-[56px] pl-11 pr-4 bg-white border border-slate-200 hover:border-slate-300 rounded-2xl text-[15.5px] text-slate-900 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-purple-500/20 focus:border-purple-600 transition-all font-medium"
                  />
                </div>
              </div>

              {/* Password Field */}
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label 
                    htmlFor="password" 
                    className="block text-[14.5px] font-bold text-[#1E1B4B]"
                  >
                    Password
                  </label>
                  <button
                    type="button"
                    onClick={onNavigateForgotPassword}
                    className="text-[14.5px] font-bold text-[#6D28D9] hover:text-purple-700 transition-colors cursor-pointer"
                  >
                    Forgot Password?
                  </button>
                </div>
                <div className="relative rounded-2xl">
                  <div className="absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none text-slate-400">
                    <Lock className="h-[18px] w-[18px]" />
                  </div>
                  <input
                    id="password"
                    name="password"
                    type={showPassword ? 'text' : 'password'}
                    autoComplete="current-password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter your password"
                    className="block w-full h-[56px] pl-11 pr-11 bg-white border border-slate-200 hover:border-slate-300 rounded-2xl text-[15.5px] text-slate-900 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-purple-500/20 focus:border-purple-600 transition-all font-medium"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute inset-y-0 right-0 pr-4 flex items-center text-slate-400 hover:text-slate-600 transition-colors cursor-pointer"
                    title={showPassword ? 'Hide password' : 'Show password'}
                  >
                    {showPassword ? <EyeOff className="h-[18px] w-[18px]" /> : <Eye className="h-[18px] w-[18px]" />}
                  </button>
                </div>
              </div>

              {/* Remember Me Checkbox */}
              <div className="flex items-center justify-between pt-0.5">
                <label className="flex items-center gap-2.5 cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={rememberMe}
                    onChange={(e) => setRememberMe(e.target.checked)}
                    className="w-5 h-5 rounded bg-slate-50 border-slate-300 text-purple-600 focus:ring-purple-500 focus:ring-offset-0 accent-[#6d28d9] cursor-pointer"
                  />
                  <span className="text-[14.5px] text-[#3B3355] font-medium">Remember this device</span>
                </label>
              </div>

              {/* Primary Submit Button */}
              <div className="pt-3">
                <button
                  type="submit"
                  disabled={isLoading}
                  className="w-full h-[58px] flex items-center justify-center gap-2.5 px-6 rounded-full text-[17.5px] font-bold text-white bg-gradient-to-r from-[#7127F8] via-[#6D28D9] to-[#6225DC] hover:from-[#6225DC] hover:to-[#5B21B6] active:scale-[0.99] disabled:opacity-50 disabled:cursor-not-allowed shadow-[0_10px_26px_-6px_rgba(113,39,248,0.5)] transition-all cursor-pointer"
                >
                  {isLoading ? (
                    <>
                      <Loader2 className="w-5 h-5 animate-spin" />
                      <span>Authenticating...</span>
                    </>
                  ) : (
                    <>
                      <span>Sign In</span>
                      <ArrowRight className="w-5 h-5" />
                    </>
                  )}
                </button>
              </div>
            </form>

            {/* Direct Link to Registration */}
            <div className="text-center mt-6">
              <p className="text-[14.5px] text-[#5B5675] font-medium">
                New to AURA AI?{' '}
                <button
                  type="button"
                  onClick={onNavigateRegister}
                  className="font-bold text-[#6D28D9] hover:text-purple-700 transition-colors cursor-pointer"
                >
                  Create an account
                </button>
              </p>
            </div>
          </div>

          {/* Minimal Legal & Product Footer */}
          <div className="flex flex-wrap items-center justify-between gap-2 text-[10px] font-medium text-slate-400 relative z-10 shrink-0 pt-2">
            <div className="flex items-center gap-3">
              {onNavigateHome && (
                <button type="button" onClick={onNavigateHome} className="hover:text-purple-700 transition-colors cursor-pointer">
                  About AURA
                </button>
              )}
              {onNavigatePrivacy && (
                <button type="button" onClick={onNavigatePrivacy} className="hover:text-purple-700 transition-colors cursor-pointer">
                  Privacy Policy
                </button>
              )}
              {onNavigateTerms && (
                <button type="button" onClick={onNavigateTerms} className="hover:text-purple-700 transition-colors cursor-pointer">
                  Terms
                </button>
              )}
              {onNavigateContact && (
                <button type="button" onClick={onNavigateContact} className="hover:text-purple-700 transition-colors cursor-pointer">
                  Support
                </button>
              )}
            </div>
            <span className="text-[9.5px] font-semibold tracking-wider text-slate-400 uppercase">
              Dataset Intelligence · Analytical Planning
            </span>
          </div>
        </div>

      </div>
    </div>
  );
};

