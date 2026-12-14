import React, { useEffect, useState } from 'react';
import { 
  Lock, 
  User as UserIcon, 
  Mail, 
  Eye, 
  EyeOff, 
  AlertCircle, 
  Loader2, 
  ArrowLeft,
  ArrowRight,
  ShieldAlert,
  ShieldCheck,
  KeyRound
} from 'lucide-react';
import { AuraApi } from '../services/api';
import type { RegistrationConfirmation } from '../types';

interface RegisterViewProps {
  onSuccess: (confirmation: RegistrationConfirmation) => void;
  onNavigateLogin: () => void;
  onNavigateHome?: () => void;
  onNavigatePrivacy?: () => void;
  onNavigateTerms?: () => void;
  onNavigateContact?: () => void;
}

export const RegisterView: React.FC<RegisterViewProps> = ({
  onSuccess,
  onNavigateLogin,
  onNavigateHome,
  onNavigatePrivacy,
  onNavigateTerms,
  onNavigateContact,
}) => {
  const [fullName, setFullName] = useState('');
  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [acceptedPolicies, setAcceptedPolicies] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [roleNotice, setRoleNotice] = useState<string | null>(null);
  const [allowRegistration, setAllowRegistration] = useState<boolean | null>(null);

  useEffect(() => {
    let isMounted = true;
    AuraApi.getRegistrationStatus()
      .then((res) => {
        if (isMounted) setAllowRegistration(Boolean(res.allow_public_registration));
      })
      .catch(() => {
        if (isMounted) setAllowRegistration(false);
      });
    return () => {
      isMounted = false;
    };
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setRoleNotice(null);

    // Client-side validations
    if (!fullName.trim() || !username.trim() || !email.trim() || !password || !confirmPassword) {
      setError('All fields are required.');
      return;
    }

    if (username.trim().length < 3) {
      setError('Username must be at least 3 characters long.');
      return;
    }

    const emailRegex = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
    if (!emailRegex.test(email.trim())) {
      setError('Please enter a valid email address.');
      return;
    }

    if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password) || !/[^A-Za-z0-9]/.test(password)) {
      setError('Password must be at least 8 characters and include a letter, number, and special character.');
      return;
    }

    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    if (!acceptedPolicies) {
      setError('Please acknowledge the Privacy Policy and Terms of Service before creating an account.');
      return;
    }

    setIsLoading(true);

    try {
      const res = await AuraApi.register({
        full_name: fullName.trim(),
        username: username.trim(),
        email: email.trim(),
        password,
        confirm_password: confirmPassword,
      });
      onSuccess(res);
    } catch (err: any) {
      if (err?.statusCode === 403) {
        setAllowRegistration(false);
        setError(null);
      } else {
        setError(err.message || 'Registration failed. Please try again.');
      }
    } finally {
      setIsLoading(false);
    }
  };

  const steps = [
    { number: '1', label: 'Account', active: true },
    { number: '2', label: 'Details', active: false },
    { number: '3', label: 'Role', active: false },
    { number: '4', label: 'Review', active: false },
    { number: '5', label: 'Done', active: false },
  ];

  return (
    <div className="min-h-screen bg-gradient-to-br from-[#EDE9FE] via-[#F3E8FF] to-[#E0E7FF] flex items-center justify-center p-3 sm:p-5 font-sans relative overflow-hidden select-none">
      {/* Abstract background decorative elements matching reference screenshot */}
      <div className="absolute inset-0 pointer-events-none overflow-hidden">
        {/* Large soft ambient glows */}
        <div className="absolute -top-32 -left-32 w-96 h-96 rounded-full bg-purple-400/20 blur-3xl" />
        <div className="absolute top-1/4 -right-20 w-[480px] h-[480px] rounded-full bg-indigo-300/25 blur-3xl" />
        <div className="absolute -bottom-32 left-1/3 w-[520px] h-[520px] rounded-full bg-violet-300/20 blur-3xl" />

        {/* 3D floating lavender spheres */}
        {/* Upper-left sphere */}
        <div className="absolute top-20 left-[7%] w-16 h-16 sm:w-20 sm:h-20 rounded-full bg-gradient-to-br from-white/90 via-[#DDD6FE] to-[#8B5CF6] shadow-2xl shadow-purple-600/30 backdrop-blur-xs transform -rotate-12 border border-white/50" />
        
        {/* Upper-right sphere */}
        <div className="absolute top-24 right-[10%] w-14 h-14 sm:w-16 sm:h-16 rounded-full bg-gradient-to-br from-white/90 via-[#E9D5FF] to-[#A855F7] shadow-2xl shadow-purple-600/25 backdrop-blur-xs border border-white/40" />
        
        {/* Lower-right sphere */}
        <div className="absolute bottom-20 right-[15%] w-10 h-10 sm:w-12 sm:h-12 rounded-full bg-gradient-to-br from-white/90 via-[#DDD6FE] to-[#7C3AED] shadow-xl shadow-purple-600/20 border border-white/40" />

        {/* Subtle curved translucent ambient flow rings */}
        <div className="absolute -top-10 left-1/4 w-[700px] h-[700px] rounded-full border border-purple-300/30 opacity-40 transform rotate-12" />
        <div className="absolute top-1/3 -left-40 w-[600px] h-[600px] rounded-full border border-indigo-200/40 opacity-30 transform -rotate-45" />
      </div>

      {/* Main Centered White Registration Panel */}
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

        {allowRegistration === null ? (
          <div className="py-12 flex flex-col items-center justify-center text-center">
            <Loader2 className="w-7 h-7 animate-spin text-[#6366F1] mb-3" />
            <p className="text-xs font-semibold text-slate-500">Checking workspace registration policy...</p>
          </div>
        ) : !allowRegistration ? (
          <div className="max-w-md mx-auto my-6 text-center space-y-4">
            <div className="w-14 h-14 rounded-2xl bg-purple-50 border border-purple-200 text-[#6d28d9] flex items-center justify-center mx-auto shadow-xs">
              <ShieldCheck className="w-7 h-7" />
            </div>
            <div>
              <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-purple-100 text-purple-800 mb-2">
                Invitation-Only Access
              </span>
              <h1 className="text-xl sm:text-2xl font-black tracking-tight text-slate-900">
                Account Provisioning Required
              </h1>
              <p className="text-xs sm:text-sm text-slate-600 mt-2 leading-relaxed">
                Public registration is disabled in this environment. Accounts must be provisioned by a{' '}
                <span className="font-bold text-slate-800">SUPER_ADMIN</span> before signing in.
              </p>
            </div>
            <div className="bg-slate-50 border border-slate-200/80 rounded-2xl p-3.5 text-left text-xs text-slate-600 space-y-1">
              <p className="font-bold text-slate-800">How to get access:</p>
              <p>Contact your AURA workspace administrator to provision your account through Platform Governance, then sign in with your registered email and verification code.</p>
            </div>
            <button
              type="button"
              onClick={onNavigateLogin}
              className="w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl text-xs sm:text-sm font-bold text-white bg-gradient-to-r from-[#6366F1] via-[#7C3AED] to-[#8B5CF6] hover:opacity-95 active:scale-[0.99] shadow-md shadow-purple-600/25 transition-all cursor-pointer"
            >
              <ArrowLeft className="w-4 h-4" />
              <span>Back to Sign In</span>
            </button>
          </div>
        ) : (
        <>
        {/* 5-Step Horizontal Progress Indicator */}
        <div className="max-w-xl mx-auto my-4">
          <div className="flex items-center justify-between relative">
            {steps.map((step, idx) => (
              <React.Fragment key={step.number}>
                {/* Step node */}
                <div className="flex flex-col items-center">
                  <div
                    className={`w-6 h-6 sm:w-7 sm:h-7 rounded-full flex items-center justify-center text-xs font-bold transition-all ${
                      step.active
                        ? 'bg-[#6366F1] text-white shadow-md shadow-indigo-500/25 ring-2 ring-indigo-200'
                        : 'border border-purple-300 bg-white text-purple-400 font-semibold'
                    }`}
                  >
                    {step.number}
                  </div>
                  <span
                    className={`text-[10.5px] mt-1 transition-colors ${
                      step.active ? 'font-bold text-slate-900' : 'font-medium text-slate-400'
                    }`}
                  >
                    {step.label}
                  </span>
                </div>

                {/* Connecting line */}
                {idx < steps.length - 1 && (
                  <div className="flex-1 h-[1.5px] bg-purple-100 mx-2 -mt-4.5" />
                )}
              </React.Fragment>
            ))}
          </div>
        </div>

        {/* Heading & Subtitle */}
        <div className="text-center mb-4">
          <h1 className="text-xl sm:text-2xl font-black tracking-tight text-slate-900">
            Create Your Account
          </h1>
          <p className="text-[11px] text-slate-500 max-w-md mx-auto mt-1 leading-relaxed">
            Join AURA AI to get started with autonomous reasoning and decision support.
          </p>
        </div>

        {/* Validation or API Error Banner */}
        {error && (
          <div className="max-w-md mx-auto mb-3 p-2.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-start gap-2.5 animate-in fade-in duration-200">
            <AlertCircle className="w-4 h-4 text-rose-500 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {/* Role Notice Banner (if Admin clicked) */}
        {roleNotice && (
          <div className="max-w-md mx-auto mb-3 p-2.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-xs flex items-start gap-2.5 animate-in fade-in duration-200">
            <ShieldAlert className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
            <div className="flex-1">
              <span>{roleNotice}</span>
              <button 
                type="button" 
                onClick={() => setRoleNotice(null)} 
                className="text-[11px] font-bold text-amber-900 underline block mt-1 hover:text-amber-700 cursor-pointer"
              >
                Dismiss
              </button>
            </div>
          </div>
        )}

        {/* Registration Form */}
        <form className="max-w-md mx-auto space-y-2.5" onSubmit={handleSubmit} noValidate>
          {/* Full Name */}
          <div>
            <label 
              htmlFor="full_name" 
              className="block text-[11px] font-bold text-slate-700 mb-0.5"
            >
              Full Name
            </label>
            <div className="relative rounded-xl">
              <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-slate-400">
                <UserIcon className="h-4 h-4" />
              </div>
              <input
                id="full_name"
                name="full_name"
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="e.g. Jane Doe"
                className="block w-full pl-9 pr-3 py-2 bg-white border border-slate-200 rounded-xl text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500 transition-all shadow-2xs"
              />
            </div>
            <p className="text-[10px] text-slate-500 mt-0.5">
              Used to identify your profile inside your AURA workspace.
            </p>
          </div>

          {/* Username */}
          <div>
            <label 
              htmlFor="username" 
              className="block text-[11px] font-bold text-slate-700 mb-0.5"
            >
              Username
            </label>
            <div className="relative rounded-xl">
              <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-slate-400">
                <span className="text-xs font-semibold">@</span>
              </div>
              <input
                id="username"
                name="username"
                type="text"
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="e.g. jdoe"
                className="block w-full pl-9 pr-3 py-2 bg-white border border-slate-200 rounded-xl text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500 transition-all shadow-2xs font-mono"
              />
            </div>
            <p className="text-[10px] text-slate-500 mt-0.5">
              Unique workspace handle for account sign-in and investigation attribution.
            </p>
          </div>

          {/* Email Address */}
          <div>
            <label 
              htmlFor="email" 
              className="block text-[11px] font-bold text-slate-700 mb-0.5"
            >
              Email Address
            </label>
            <div className="relative rounded-xl">
              <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-slate-400">
                <Mail className="h-4 h-4" />
              </div>
              <input
                id="email"
                name="email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@company.com"
                className="block w-full pl-9 pr-3 py-2 bg-white border border-slate-200 rounded-xl text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500 transition-all shadow-2xs"
              />
            </div>
            <p className="text-[10px] text-slate-500 mt-0.5">
              Used for workspace sign-in and password-recovery verification codes.
            </p>
          </div>

          {/* Password */}
          <div>
            <label 
              htmlFor="reg_password" 
              className="block text-[11px] font-bold text-slate-700 mb-0.5"
            >
              Password
            </label>
            <div className="relative rounded-xl">
              <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-slate-400">
                <Lock className="h-4 w-4" />
              </div>
              <input
                id="reg_password"
                name="password"
                type={showPassword ? 'text' : 'password'}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="At least 8 characters (letter, number, symbol)"
                className="block w-full pl-9 pr-10 py-2 bg-white border border-slate-200 rounded-xl text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500 transition-all shadow-2xs"
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                className="absolute inset-y-0 right-0 pr-3 flex items-center text-slate-400 hover:text-slate-600 transition-colors cursor-pointer"
                aria-label={showPassword ? 'Hide password' : 'Show password'}
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
            <p className="text-[10px] text-slate-500 mt-0.5">
              Hashed securely (PBKDF2-HMAC-SHA256) to protect your AURA workspace account.
            </p>
          </div>

          {/* Confirm Password */}
          <div>
            <label 
              htmlFor="confirm_password" 
              className="block text-[11px] font-bold text-slate-700 mb-0.5"
            >
              Confirm Password
            </label>
            <div className="relative rounded-xl">
              <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-slate-400">
                <Lock className="h-4 w-4" />
              </div>
              <input
                id="confirm_password"
                name="confirm_password"
                type={showConfirmPassword ? 'text' : 'password'}
                required
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Re-enter password"
                className="block w-full pl-9 pr-10 py-2 bg-white border border-slate-200 rounded-xl text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500 transition-all shadow-2xs"
              />
              <button
                type="button"
                onClick={() => setShowConfirmPassword(!showConfirmPassword)}
                className="absolute inset-y-0 right-0 pr-3 flex items-center text-slate-400 hover:text-slate-600 transition-colors cursor-pointer"
                aria-label={showConfirmPassword ? 'Hide confirm password' : 'Show confirm password'}
              >
                {showConfirmPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>

          {/* Assigned Default Role Indicator (Backend-Enforced ANALYST) */}
          <div className="pt-0.5">
            <label className="block text-[11px] font-bold text-slate-700 mb-1.5">
              Workspace Access Role
            </label>
            <div className="p-2.5 rounded-xl border-2 border-[#6366F1]/40 bg-[#F5F3FF] flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-lg bg-indigo-100 flex items-center justify-center text-[#6366F1] shrink-0">
                  <UserIcon className="w-4 h-4" />
                </div>
                <div>
                  <span className="text-xs font-bold text-slate-900 block leading-tight">
                    Analyst (Default)
                  </span>
                  <span className="text-[10px] text-slate-500 leading-tight block mt-0.5">
                    Datasets, analytics, investigations, and canonical agent workflows
                  </span>
                </div>
              </div>
              <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-indigo-100 text-[#4f46e5]">
                Auto-assigned
              </span>
            </div>
            <p className="text-[10px] text-slate-500 mt-1">
              Public self-registration automatically assigns the ANALYST role. Privileged roles require administrator provisioning.
            </p>
          </div>

          {/* Privacy & Terms Consent */}
          <div className="pt-1">
            <label className="flex items-start gap-2 cursor-pointer select-none">
              <input
                id="accept_policies"
                type="checkbox"
                checked={acceptedPolicies}
                onChange={(e) => setAcceptedPolicies(e.target.checked)}
                className="mt-0.5 w-3.5 h-3.5 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500 cursor-pointer"
              />
              <span className="text-[11px] text-slate-600 leading-snug">
                I acknowledge that AURA collects these details to create and secure my workspace account, and I agree to the{' '}
                {onNavigatePrivacy ? (
                  <button
                    type="button"
                    onClick={onNavigatePrivacy}
                    className="font-bold text-[#6366F1] hover:underline cursor-pointer"
                  >
                    Privacy Policy
                  </button>
                ) : (
                  <span className="font-semibold">Privacy Policy</span>
                )}{' '}
                and{' '}
                {onNavigateTerms ? (
                  <button
                    type="button"
                    onClick={onNavigateTerms}
                    className="font-bold text-[#6366F1] hover:underline cursor-pointer"
                  >
                    Terms of Service
                  </button>
                ) : (
                  <span className="font-semibold">Terms of Service</span>
                )}
                .
              </span>
            </label>
          </div>

          {/* Submit Button */}
          <div className="pt-1.5">
            <button
              type="submit"
              disabled={isLoading}
              className="w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl text-xs font-bold text-white bg-gradient-to-r from-[#6366F1] via-[#7C3AED] to-[#8B5CF6] hover:opacity-95 active:scale-[0.99] disabled:opacity-50 disabled:cursor-not-allowed shadow-md shadow-purple-600/25 transition-all cursor-pointer"
            >
              {isLoading ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Creating Account...</span>
                </>
              ) : (
                <>
                  <span>Create Account</span>
                  <ArrowRight className="w-4 h-4" />
                </>
              )}
            </button>
          </div>
        </form>

        {/* Already have an account? Sign In -> */}
        <div className="mt-3.5 flex items-center justify-center gap-2.5">
          <div className="h-[1px] bg-slate-200 flex-1 max-w-[64px]" />
          <span className="text-xs text-slate-500">Already have an account?</span>
          <button
            type="button"
            onClick={onNavigateLogin}
            className="text-xs font-bold text-[#6366F1] hover:text-indigo-700 transition-colors cursor-pointer inline-flex items-center gap-1"
          >
            <span>Sign In</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
          <div className="h-[1px] bg-slate-200 flex-1 max-w-[64px]" />
        </div>
        </>
        )}

        {/* Panel Footer */}
        <div className="mt-4 pt-3 border-t border-purple-50/80 flex flex-col sm:flex-row items-center justify-between gap-2 text-[10px] font-semibold text-slate-400">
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
          <span className="text-[9.5px] tracking-wider uppercase">
            DATA · REASONING · EVIDENCE · DECISIONS
          </span>
        </div>
      </div>
    </div>
  );
};
