import React, { useState } from 'react';
import { Mail, ArrowRight, Loader2, AlertCircle, Info } from 'lucide-react';
import { AuraApi } from '../services/api';
import { RecoveryShell } from '../components/recovery/RecoveryShell';
import recoveryKeyImg from '../assets/recovery_key.jpg';

interface ForgotPasswordViewProps {
  onNavigateLogin: () => void;
  onSubmitSuccess: (email: string) => void;
  onNavigatePrivacy?: () => void;
  onNavigateTerms?: () => void;
  onNavigateContact?: () => void;
  initialNotice?: string | null;
}

export const ForgotPasswordView: React.FC<ForgotPasswordViewProps> = ({
  onNavigateLogin,
  onSubmitSuccess,
  onNavigatePrivacy,
  onNavigateTerms,
  onNavigateContact,
  initialNotice,
}) => {
  const [identifier, setIdentifier] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(initialNotice || null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleanId = identifier.trim();
    if (!cleanId) {
      setError('Please enter your registered email address or username.');
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      await AuraApi.forgotPassword(cleanId);
      onSubmitSuccess(cleanId);
    } catch (err: any) {
      if (err.statusCode === 429 || (err.message && err.message.includes('wait'))) {
        setError(err.message || 'Please wait before requesting another verification code.');
      } else {
        setError(err.message || 'Unable to process password reset request at this time. Please try again later.');
      }
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <RecoveryShell currentStage={1}>
      <div className="w-full max-w-4xl mx-auto grid grid-cols-1 md:grid-cols-2 gap-8 items-center px-4">
        {/* Left: 3D Key & Envelope Visual */}
        <div className="flex items-center justify-center p-4">
          <div className="relative group">
            <div className="absolute inset-0 bg-gradient-to-tr from-purple-400/20 to-indigo-300/20 rounded-3xl blur-2xl group-hover:blur-3xl transition-all" />
            <img
              src={recoveryKeyImg}
              alt="Password Recovery Key"
              className="relative w-64 h-64 sm:w-72 sm:h-72 object-contain drop-shadow-xl select-none"
            />
          </div>
        </div>

        {/* Right: Forgot Password Form */}
        <div className="flex flex-col justify-center max-w-md mx-auto w-full">
          <div className="mb-6">
            <h2 className="text-2xl sm:text-3xl font-black text-slate-900 tracking-tight">
              Forgot Password?
            </h2>
            <p className="text-xs sm:text-sm text-slate-500 mt-1.5 leading-relaxed">
              Enter your registered email address to receive reset instructions.
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {notice && !error && (
              <div className="p-3 rounded-xl bg-purple-50 border border-purple-200 text-purple-800 text-xs flex items-start gap-2.5">
                <Info className="w-4 h-4 text-purple-600 shrink-0 mt-0.5" />
                <span>{notice}</span>
              </div>
            )}

            {error && (
              <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-start gap-2.5">
                <AlertCircle className="w-4 h-4 text-rose-500 shrink-0 mt-0.5" />
                <span>{error}</span>
              </div>
            )}

            <div>
              <label htmlFor="recovery-email" className="block text-xs font-bold text-slate-700 mb-1.5">
                Email Address
              </label>
              <div className="relative rounded-xl shadow-sm">
                <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-slate-400">
                  <Mail className="w-4 h-4" />
                </div>
                <input
                  id="recovery-email"
                  type="text"
                  required
                  value={identifier}
                  onChange={(e) => {
                    setIdentifier(e.target.value);
                    if (notice) setNotice(null);
                    if (error) setError(null);
                  }}
                  placeholder="Enter your email"
                  autoFocus
                  className="block w-full pl-10 pr-3.5 py-2.5 sm:py-3 bg-purple-50/30 border border-purple-200/80 rounded-xl text-xs sm:text-sm text-slate-900 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-purple-500 focus:border-transparent transition-all"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={isLoading}
              className="w-full flex items-center justify-center gap-2 py-3 px-5 rounded-xl text-xs sm:text-sm font-bold text-white bg-gradient-to-r from-[#6d28d9] via-[#7c3aed] to-[#8b5cf6] hover:opacity-95 active:scale-[0.99] disabled:opacity-50 disabled:cursor-not-allowed shadow-md shadow-purple-600/30 transition-all cursor-pointer mt-2"
            >
              {isLoading ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Sending Instructions...</span>
                </>
              ) : (
                <>
                  <span>Send Reset Instructions</span>
                  <ArrowRight className="w-4 h-4" />
                </>
              )}
            </button>

            <div className="relative flex py-2 items-center">
              <div className="flex-grow border-t border-purple-100" />
              <span className="flex-shrink mx-3 text-[11px] font-medium text-slate-400">or</span>
              <div className="flex-grow border-t border-purple-100" />
            </div>

            <div className="text-center space-y-2">
              <button
                type="button"
                onClick={onNavigateLogin}
                className="inline-flex items-center gap-1.5 text-xs font-bold text-purple-600 hover:text-purple-700 transition-colors cursor-pointer"
              >
                <span>← Back to Sign In</span>
              </button>
              {(onNavigatePrivacy || onNavigateTerms || onNavigateContact) && (
                <div className="flex items-center justify-center gap-3 text-[11px] font-semibold text-slate-500 pt-1">
                  {onNavigatePrivacy && (
                    <button type="button" onClick={onNavigatePrivacy} className="hover:text-purple-700 cursor-pointer">
                      Privacy Policy
                    </button>
                  )}
                  {onNavigateTerms && (
                    <button type="button" onClick={onNavigateTerms} className="hover:text-purple-700 cursor-pointer">
                      Terms
                    </button>
                  )}
                  {onNavigateContact && (
                    <button type="button" onClick={onNavigateContact} className="hover:text-purple-700 cursor-pointer">
                      Support
                    </button>
                  )}
                </div>
              )}
            </div>
          </form>
        </div>
      </div>
    </RecoveryShell>
  );
};
