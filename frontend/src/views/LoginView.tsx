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
import isoStackImg from '../assets/iso_stack_feathered.png';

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
    <div className="min-h-screen w-full bg-[#ede2f8] relative flex items-center justify-center p-3 sm:p-5 lg:p-6 xl:p-8 font-sans overflow-hidden selection:bg-purple-200 selection:text-purple-900">
      {/* Soft atmospheric ambient glow orbs behind card */}
      <div className="absolute inset-0 overflow-hidden pointer-events-none">
        <div className="absolute -top-28 -left-28 w-[600px] h-[600px] bg-purple-300/35 rounded-full blur-[90px]"></div>
        <div className="absolute top-1/4 -right-36 w-[650px] h-[650px] bg-pink-200/30 rounded-full blur-[100px]"></div>
        <div className="absolute -bottom-36 left-1/4 w-[650px] h-[650px] bg-indigo-300/25 rounded-full blur-[95px]"></div>
        <div className="absolute bottom-6 right-8 w-[500px] h-[500px] bg-purple-200/40 rounded-full blur-[80px]"></div>
      </div>

      {/* Main Centered Rounded Container Shell (50/50 split, effectively filling desktop viewport matching Image 2) */}
      <div className="w-[94vw] max-w-[1380px] h-[90vh] max-h-[860px] min-h-[640px] bg-white rounded-[28px] sm:rounded-[36px] shadow-[0_25px_80px_-15px_rgba(109,40,217,0.22),0_10px_30px_-5px_rgba(79,70,229,0.06)] border border-purple-200/60 overflow-hidden grid grid-cols-1 lg:grid-cols-2 relative z-10">
        
        {/* ==================================================================== */}
        {/* LEFT PANEL: Lavender Branding & Intelligence Architecture            */}
        {/* ==================================================================== */}
        <div className="bg-gradient-to-br from-[#ebe1fc] via-[#dfcdfa] to-[#caa7f3] p-7 sm:p-9 lg:p-10 xl:p-12 flex flex-col justify-between relative overflow-hidden border-b lg:border-b-0 lg:border-r border-purple-200/60">
          
          {/* Top Branding Header */}
          <div className="relative z-10 shrink-0">
            <div className="flex items-center gap-3.5">
              {/* Vibrant Violet Rounded AURA Mark */}
              <div className="w-12 h-12 rounded-2xl bg-gradient-to-tr from-[#6d28d9] via-[#7c3aed] to-[#8b5cf6] flex items-center justify-center text-white shadow-[0_4px_16px_rgba(124,58,237,0.35)] shrink-0 ring-2 ring-white/60">
                <svg className="w-6 h-6 text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71" />
                  <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71" />
                </svg>
              </div>
              <div className="flex flex-col">
                <span className="text-[22px] font-black text-slate-900 tracking-tight leading-none">AURA AI</span>
                <span className="text-[9px] font-bold text-indigo-800 tracking-wider uppercase mt-1 leading-none">
                  Agentic Unified Reasoning Assistance
                </span>
                <span className="text-[11px] text-slate-600 font-medium leading-none mt-1">
                  AI Decision Intelligence Platform
                </span>
              </div>
            </div>

            {/* Small horizontal divider line */}
            <div className="w-8 h-[2px] bg-indigo-400/70 rounded-full my-4"></div>

            {/* Main Headline */}
            <h1 className="text-[26px] sm:text-[30px] lg:text-[32px] font-black text-[#1e1b4b] tracking-tight leading-tight">
              Transforming <br />
              Data into <span className="bg-gradient-to-r from-[#6d28d9] via-[#7c3aed] to-[#9333ea] bg-clip-text text-transparent">Decisions</span>
            </h1>
            <p className="text-xs sm:text-[13px] font-semibold text-slate-600 tracking-wider mt-1.5 flex items-center gap-2">
              <span>Analyze</span>
              <span>·</span>
              <span>Reason</span>
              <span>·</span>
              <span>Build</span>
              <span>·</span>
              <span>Decide</span>
            </p>
          </div>

          {/* Center Graphic Section: Pipeline (Left) + Isometric Stack (Right) */}
          <div className="relative my-auto py-3 z-10 flex items-center justify-between gap-2">
            
            {/* Left Pipeline Steps */}
            <div className="space-y-1.5 shrink-0 z-20">
              {/* Step 1: DATA */}
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-xl bg-white/95 border border-white shadow-[0_2px_8px_rgba(124,58,237,0.12)] flex items-center justify-center text-indigo-700 shrink-0">
                  <Database className="w-4 h-4" />
                </div>
                <div>
                  <span className="text-xs font-bold text-slate-900 block leading-tight">DATA</span>
                  <span className="text-[10px] text-slate-600 font-medium">Connect your data</span>
                </div>
              </div>

              {/* Arrow */}
              <div className="text-indigo-500 text-[11px] font-bold pl-3.5 leading-none">↓</div>

              {/* Step 2: EVIDENCE */}
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-xl bg-white/95 border border-white shadow-[0_2px_8px_rgba(124,58,237,0.12)] flex items-center justify-center text-indigo-700 shrink-0">
                  <FileText className="w-4 h-4" />
                </div>
                <div>
                  <span className="text-xs font-bold text-slate-900 block leading-tight">EVIDENCE</span>
                  <span className="text-[10px] text-slate-600 font-medium">Discover what matters</span>
                </div>
              </div>

              {/* Arrow */}
              <div className="text-indigo-500 text-[11px] font-bold pl-3.5 leading-none">↓</div>

              {/* Step 3: INSIGHT */}
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-xl bg-white/95 border border-white shadow-[0_2px_8px_rgba(124,58,237,0.12)] flex items-center justify-center text-indigo-700 shrink-0">
                  <Lightbulb className="w-4 h-4" />
                </div>
                <div>
                  <span className="text-xs font-bold text-slate-900 block leading-tight">INSIGHT</span>
                  <span className="text-[10px] text-slate-600 font-medium">Uncover deeper meaning</span>
                </div>
              </div>

              {/* Arrow */}
              <div className="text-indigo-500 text-[11px] font-bold pl-3.5 leading-none">↓</div>

              {/* Step 4: DECISION */}
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-xl bg-white/95 border border-white shadow-[0_2px_8px_rgba(124,58,237,0.12)] flex items-center justify-center text-indigo-700 shrink-0">
                  <BarChart3 className="w-4 h-4" />
                </div>
                <div>
                  <span className="text-xs font-bold text-slate-900 block leading-tight">DECISION</span>
                  <span className="text-[10px] text-slate-600 font-medium">Take confident action</span>
                </div>
              </div>
            </div>

            {/* Right Abstract Isometric Intelligence Stack (Exact Target Image Illustration) */}
            <div className="relative w-[260px] sm:w-[300px] lg:w-[340px] h-[250px] sm:h-[280px] shrink-0 pointer-events-none hidden sm:flex items-center justify-center">
              <img 
                src={isoStackImg} 
                alt="AURA reasoning intelligence layers" 
                className="w-full h-full object-contain select-none drop-shadow-xs" 
              />
            </div>
          </div>

          {/* Bottom Left: Translucent Statement Card */}
          <div className="relative z-10 pt-1 shrink-0">
            <div className="bg-white/85 backdrop-blur-md border border-white/90 rounded-[20px] p-3 sm:p-3.5 shadow-[0_4px_16px_rgba(124,58,237,0.06)] flex items-center gap-3 max-w-[370px]">
              <div className="w-7 h-7 rounded-xl bg-purple-100 text-purple-700 flex items-center justify-center shrink-0">
                <Sparkles className="w-4 h-4" />
              </div>
              <p className="text-xs sm:text-[13px] font-semibold text-slate-700 leading-snug">
                Better data. Clearer reasoning. <br />
                <span className="text-indigo-950 font-bold">Stronger decisions.</span>
              </p>
            </div>

            {/* Sub-footer line */}
            <div className="text-[9px] font-bold tracking-widest text-slate-500/80 uppercase mt-4 flex items-center gap-2">
              <span>AURA AI</span>
              <span>|</span>
              <span>INTELLIGENCE FOR A BRIGHTER TOMORROW</span>
            </div>
          </div>
        </div>

        {/* ==================================================================== */}
        {/* RIGHT PANEL: Multi-Domain Intelligence & Authentication Workspace   */}
        {/* ==================================================================== */}
        <div className="bg-[#ffffff] p-7 sm:p-9 lg:p-10 xl:p-12 flex flex-col justify-between h-full relative overflow-hidden">
          
          {/* Top Right Header Accent */}
          <div className="flex flex-col items-end relative z-10 shrink-0">
            <span className="text-[9px] sm:text-[10px] font-bold tracking-[0.18em] text-slate-400 uppercase leading-none">
              MULTI-DOMAIN INTELLIGENCE
            </span>
            <span className="text-[10px] sm:text-[11px] font-extrabold tracking-[0.18em] text-[#1e1b4b] uppercase mt-1 leading-none">
              ONE PLATFORM
            </span>
            <div className="w-8 h-[2px] bg-[#6d28d9] rounded-full mt-1.5"></div>
          </div>

          {/* Top 3 Visual Domain Cards connected with glowing wavy line */}
          <div className="relative z-10 my-2 sm:my-3">
            {/* Luminous Connecting Wavy Glow Ribbon */}
            <div className="absolute inset-0 pointer-events-none flex items-center justify-center -z-0">
              <svg className="w-full h-28 overflow-visible" viewBox="0 0 450 90" fill="none" preserveAspectRatio="none">
                <defs>
                  <linearGradient id="waveGlowGrad" x1="0%" y1="0%" x2="100%" y2="0%">
                    <stop offset="0%" stopColor="#818cf8" stopOpacity="0.4" />
                    <stop offset="25%" stopColor="#c084fc" stopOpacity="0.9" />
                    <stop offset="50%" stopColor="#a855f7" stopOpacity="0.95" />
                    <stop offset="75%" stopColor="#818cf8" stopOpacity="0.9" />
                    <stop offset="100%" stopColor="#c084fc" stopOpacity="0.4" />
                  </linearGradient>
                  <filter id="waveSoftGlow" x="-20%" y="-40%" width="140%" height="180%">
                    <feGaussianBlur stdDeviation="3.5" result="blur" />
                    <feMerge>
                      <feMergeNode in="blur" />
                      <feMergeNode in="SourceGraphic" />
                    </feMerge>
                  </filter>
                </defs>

                {/* Glowing Ribbon */}
                <path 
                  d="M 15 48 C 55 20, 105 76, 150 48 C 195 20, 245 76, 300 48 C 355 20, 395 76, 435 48" 
                  stroke="url(#waveGlowGrad)" 
                  strokeWidth="3.5" 
                  strokeLinecap="round" 
                  filter="url(#waveSoftGlow)" 
                  fill="none" 
                />
                <path 
                  d="M 15 48 C 55 20, 105 76, 150 48 C 195 20, 245 76, 300 48 C 355 20, 395 76, 435 48" 
                  stroke="#ffffff" 
                  strokeWidth="1.2" 
                  strokeDasharray="4 4" 
                  strokeLinecap="round" 
                  fill="none" 
                  opacity="0.9" 
                />
              </svg>
            </div>

            {/* 3 Core AURA Capability Cards Side by Side */}
            <div className="grid grid-cols-3 gap-2.5 sm:gap-3.5 relative z-10">
              {/* Card 1: Dataset Intelligence */}
              <div className="bg-white/85 hover:bg-white backdrop-blur-xs rounded-2xl border border-purple-100/90 shadow-[0_4px_16px_rgba(124,58,237,0.06)] p-3 sm:p-3.5 flex flex-col items-center text-center transition-all">
                <div className="w-10 h-10 rounded-xl bg-purple-100 text-purple-700 flex items-center justify-center mb-2">
                  <Database className="w-5 h-5" />
                </div>
                <span className="text-[12px] sm:text-[13px] font-bold text-slate-800">Dataset Intelligence</span>
                <span className="text-[9px] sm:text-[10px] text-slate-500 font-medium leading-tight mt-1">Profiling · Quality</span>
                <span className="text-[9px] sm:text-[10px] text-slate-500 font-medium leading-tight">Schema · Readiness</span>
              </div>

              {/* Card 2: Analytical Planning */}
              <div className="bg-white/85 hover:bg-white backdrop-blur-xs rounded-2xl border border-purple-100/90 shadow-[0_4px_16px_rgba(124,58,237,0.06)] p-3 sm:p-3.5 flex flex-col items-center text-center transition-all">
                <div className="w-10 h-10 rounded-xl bg-indigo-100 text-indigo-700 flex items-center justify-center mb-2">
                  <Lightbulb className="w-5 h-5" />
                </div>
                <span className="text-[12px] sm:text-[13px] font-bold text-slate-800">Analytical Planning</span>
                <span className="text-[9px] sm:text-[10px] text-slate-500 font-medium leading-tight mt-1">Questions · Methods</span>
                <span className="text-[9px] sm:text-[10px] text-slate-500 font-medium leading-tight">DAG · Validation</span>
              </div>

              {/* Card 3: Evidence Synthesis */}
              <div className="bg-white/85 hover:bg-white backdrop-blur-xs rounded-2xl border border-purple-100/90 shadow-[0_4px_16px_rgba(124,58,237,0.06)] p-3 sm:p-3.5 flex flex-col items-center text-center transition-all">
                <div className="w-10 h-10 rounded-xl bg-violet-100 text-violet-700 flex items-center justify-center mb-2">
                  <BarChart3 className="w-5 h-5" />
                </div>
                <span className="text-[12px] sm:text-[13px] font-bold text-slate-800">Evidence Synthesis</span>
                <span className="text-[9px] sm:text-[10px] text-slate-500 font-medium leading-tight mt-1">Adaptive · Audit Trail</span>
                <span className="text-[9px] sm:text-[10px] text-slate-500 font-medium leading-tight">Reports · Insights</span>
              </div>
            </div>
          </div>

          {/* Center Form Content (Real, Functional React Controls) */}
          <div className="max-w-sm sm:max-w-md w-full mx-auto relative z-10 my-auto py-2">
            
            {/* Headlines */}
            <div className="mb-3.5">
              <h2 className="text-[26px] sm:text-[28px] font-black text-slate-900 tracking-tight leading-tight">
                Welcome Back
              </h2>
              <p className="text-xs sm:text-sm text-slate-500 mt-0.5 font-medium">
                Sign in to authenticate your AURA AI workspace account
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
            <form onSubmit={handleSubmit} className="space-y-3 sm:space-y-3.5">
              {/* Email Address Field */}
              <div>
                <label 
                  htmlFor="identifier" 
                  className="block text-xs font-bold text-slate-700 mb-1"
                >
                  Email Address
                </label>
                <div className="relative rounded-xl">
                  <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-slate-400">
                    <Mail className="h-4 w-4" />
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
                    className="block w-full pl-10 pr-3.5 py-2.5 bg-white border border-slate-200 hover:border-slate-300 rounded-xl text-xs sm:text-sm text-slate-900 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-purple-500/20 focus:border-purple-600 transition-all font-medium"
                  />
                </div>
              </div>

              {/* Password Field */}
              <div>
                <div className="flex items-center justify-between mb-1">
                  <label 
                    htmlFor="password" 
                    className="block text-xs font-bold text-slate-700"
                  >
                    Password
                  </label>
                  <button
                    type="button"
                    onClick={onNavigateForgotPassword}
                    className="text-xs font-bold text-purple-600 hover:text-purple-700 transition-colors cursor-pointer"
                  >
                    Forgot Password?
                  </button>
                </div>
                <div className="relative rounded-xl">
                  <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-slate-400">
                    <Lock className="h-4 w-4" />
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
                    className="block w-full pl-10 pr-10 py-2.5 bg-white border border-slate-200 hover:border-slate-300 rounded-xl text-xs sm:text-sm text-slate-900 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-purple-500/20 focus:border-purple-600 transition-all font-medium"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute inset-y-0 right-0 pr-3 flex items-center text-slate-400 hover:text-slate-600 transition-colors cursor-pointer"
                    title={showPassword ? 'Hide password' : 'Show password'}
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>

              {/* Remember Me Checkbox */}
              <div className="flex items-center justify-between pt-0.5">
                <label className="flex items-center gap-2 cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={rememberMe}
                    onChange={(e) => setRememberMe(e.target.checked)}
                    className="w-4 h-4 rounded bg-slate-50 border-slate-300 text-purple-600 focus:ring-purple-500 focus:ring-offset-0 accent-[#6d28d9] cursor-pointer"
                  />
                  <span className="text-xs text-slate-600 font-medium">Remember this device</span>
                </label>
              </div>

              {/* Primary Submit Button */}
              <div className="pt-1.5 sm:pt-2">
                <button
                  type="submit"
                  disabled={isLoading}
                  className="w-full flex items-center justify-center gap-2 py-3 px-4 rounded-xl sm:rounded-2xl text-xs sm:text-sm font-bold text-white bg-gradient-to-r from-[#6d28d9] via-[#7c3aed] to-[#6d28d9] hover:from-[#5b21b6] hover:to-[#6d28d9] active:scale-[0.99] disabled:opacity-50 disabled:cursor-not-allowed shadow-[0_4px_16px_rgba(109,40,217,0.3)] hover:shadow-[0_6px_22px_rgba(109,40,217,0.4)] transition-all cursor-pointer"
                >
                  {isLoading ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      <span>Authenticating...</span>
                    </>
                  ) : (
                    <>
                      <span>Sign In</span>
                      <ArrowRight className="w-4 h-4" />
                    </>
                  )}
                </button>
              </div>
            </form>

            {/* Direct Link to Registration */}
            <div className="text-center mt-3.5">
              <p className="text-xs text-slate-500 font-medium">
                New to AURA AI?{' '}
                <button
                  type="button"
                  onClick={onNavigateRegister}
                  className="font-bold text-purple-600 hover:text-purple-700 transition-colors cursor-pointer"
                >
                  Create an account
                </button>
              </p>
            </div>
          </div>

          {/* Bottom Right Legal & Product Line */}
          <div className="flex flex-wrap items-center justify-between gap-2 text-[10px] font-semibold text-slate-500 relative z-10 shrink-0 mt-2 pt-2 border-t border-slate-100">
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
            <span className="text-[9px] sm:text-[10px] font-bold tracking-[0.16em] text-slate-400 uppercase">
              DATA · REASONING · EVIDENCE · DECISIONS
            </span>
          </div>
        </div>

      </div>
    </div>
  );
};

