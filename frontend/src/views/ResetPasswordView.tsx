import React, { useState } from 'react';
import { 
  Lock, 
  Eye, 
  EyeOff, 
  Check, 
  ArrowRight, 
  Loader2, 
  AlertCircle,
  RotateCcw
} from 'lucide-react';
import { AuraApi } from '../services/api';
import { RecoveryShell } from '../components/recovery/RecoveryShell';
import recoveryLockImg from '../assets/recovery_lock.jpg';

interface ResetPasswordViewProps {
  onResetSuccess: () => void;
  onNavigateLogin: () => void;
  onRestartRecovery?: () => void;
}

export const ResetPasswordView: React.FC<ResetPasswordViewProps> = ({
  onResetSuccess,
  onNavigateLogin,
  onRestartRecovery,
}) => {
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isTerminalFailure, setIsTerminalFailure] = useState(false);

  // Enterprise Password Validation Rules
  const hasMinLength = newPassword.length >= 8;
  const hasLetter = /[a-zA-Z]/.test(newPassword);
  const hasNumber = /\d/.test(newPassword);
  const hasSpecial = /[^a-zA-Z0-9]/.test(newPassword);
  const passwordsMatch = newPassword.length > 0 && newPassword === confirmPassword;

  const isFormValid = hasMinLength && hasLetter && hasNumber && hasSpecial && passwordsMatch;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isFormValid) {
      if (!passwordsMatch) {
        setError('Passwords do not match.');
      } else {
        setError('Please fulfill all password security requirements.');
      }
      return;
    }

    setIsLoading(true);
    setError(null);
    setIsTerminalFailure(false);

    try {
      // Authorization is granted exclusively via the HttpOnly aura_reset_token cookie.
      // No token parameter is passed in the JSON body.
      await AuraApi.resetPassword({
        new_password: newPassword,
        confirm_password: confirmPassword,
      });

      onResetSuccess();
    } catch (err: any) {
      const msg = err.message || 'Failed to reset password. Your reset session may have expired.';
      setError(msg);
      if (
        msg.includes('Invalid, expired') ||
        msg.includes('already been consumed') ||
        msg.includes('missing or invalid')
      ) {
        setIsTerminalFailure(true);
      }
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <RecoveryShell currentStage={4}>
      <div className="w-full max-w-4xl mx-auto grid grid-cols-1 md:grid-cols-2 gap-8 items-center px-4">
        {/* Left: 3D Lock Illustration */}
        <div className="flex items-center justify-center p-4">
          <div className="relative group">
            <div className="absolute inset-0 bg-gradient-to-tr from-purple-400/20 to-indigo-300/20 rounded-3xl blur-2xl group-hover:blur-3xl transition-all" />
            <img
              src={recoveryLockImg}
              alt="Set New Password"
              className="relative w-64 h-64 sm:w-72 sm:h-72 object-contain drop-shadow-xl select-none"
            />
          </div>
        </div>

        {/* Right: New Password Form */}
        <div className="flex flex-col justify-center max-w-md mx-auto w-full">
          <div className="mb-5">
            <h2 className="text-2xl sm:text-3xl font-black text-slate-900 tracking-tight">
              Set New Password
            </h2>
            <p className="text-xs sm:text-sm text-slate-500 mt-1">
              Enter your new password below.
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {error && (
              <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex flex-col gap-2">
                <div className="flex items-start gap-2.5">
                  <AlertCircle className="w-4 h-4 text-rose-500 shrink-0 mt-0.5" />
                  <span>{error}</span>
                </div>
                {isTerminalFailure && onRestartRecovery && (
                  <button
                    type="button"
                    onClick={onRestartRecovery}
                    className="self-start inline-flex items-center gap-1.5 text-xs font-bold text-rose-700 hover:text-rose-900 underline mt-1 cursor-pointer"
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                    <span>Request a new verification code</span>
                  </button>
                )}
              </div>
            )}

            {/* New Password Input */}
            <div>
              <label htmlFor="new-password" className="block text-xs font-bold text-slate-700 mb-1.5">
                New Password
              </label>
              <div className="relative rounded-xl shadow-sm">
                <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-slate-400">
                  <Lock className="w-4 h-4" />
                </div>
                <input
                  id="new-password"
                  type={showPassword ? 'text' : 'password'}
                  required
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="Enter new password"
                  autoFocus
                  className="block w-full pl-10 pr-10 py-2.5 sm:py-3 bg-purple-50/30 border border-purple-200/80 rounded-xl text-xs sm:text-sm text-slate-900 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-purple-500 focus:border-transparent transition-all"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  className="absolute inset-y-0 right-0 pr-3 flex items-center text-slate-400 hover:text-slate-600 transition-colors cursor-pointer"
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            {/* Confirm New Password Input */}
            <div>
              <label htmlFor="confirm-password" className="block text-xs font-bold text-slate-700 mb-1.5">
                Confirm New Password
              </label>
              <div className="relative rounded-xl shadow-sm">
                <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-slate-400">
                  <Lock className="w-4 h-4" />
                </div>
                <input
                  id="confirm-password"
                  type={showConfirmPassword ? 'text' : 'password'}
                  required
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="Confirm new password"
                  className="block w-full pl-10 pr-10 py-2.5 sm:py-3 bg-purple-50/30 border border-purple-200/80 rounded-xl text-xs sm:text-sm text-slate-900 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-purple-500 focus:border-transparent transition-all"
                />
                <button
                  type="button"
                  onClick={() => setShowConfirmPassword(!showConfirmPassword)}
                  aria-label={showConfirmPassword ? 'Hide password' : 'Show password'}
                  className="absolute inset-y-0 right-0 pr-3 flex items-center text-slate-400 hover:text-slate-600 transition-colors cursor-pointer"
                >
                  {showConfirmPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            {/* Live Password Requirements Checklist */}
            <div className="p-3 bg-purple-50/50 rounded-xl border border-purple-100 text-xs space-y-1.5 mt-2">
              <div className={`flex items-center gap-2 ${hasMinLength ? 'text-emerald-700 font-medium' : 'text-slate-500'}`}>
                <div className={`w-4 h-4 rounded-full flex items-center justify-center shrink-0 ${hasMinLength ? 'bg-emerald-600 text-white' : 'bg-slate-200 text-slate-400'}`}>
                  <Check className="w-2.5 h-2.5 stroke-[3]" />
                </div>
                <span>At least 8 characters</span>
              </div>
              <div className={`flex items-center gap-2 ${hasLetter && hasNumber ? 'text-emerald-700 font-medium' : 'text-slate-500'}`}>
                <div className={`w-4 h-4 rounded-full flex items-center justify-center shrink-0 ${hasLetter && hasNumber ? 'bg-emerald-600 text-white' : 'bg-slate-200 text-slate-400'}`}>
                  <Check className="w-2.5 h-2.5 stroke-[3]" />
                </div>
                <span>Include a letter and a number</span>
              </div>
              <div className={`flex items-center gap-2 ${hasSpecial ? 'text-emerald-700 font-medium' : 'text-slate-500'}`}>
                <div className={`w-4 h-4 rounded-full flex items-center justify-center shrink-0 ${hasSpecial ? 'bg-emerald-600 text-white' : 'bg-slate-200 text-slate-400'}`}>
                  <Check className="w-2.5 h-2.5 stroke-[3]" />
                </div>
                <span>Include a special character (e.g. ! @ # $)</span>
              </div>
              {confirmPassword.length > 0 && (
                <div className={`flex items-center gap-2 ${passwordsMatch ? 'text-emerald-700 font-medium' : 'text-rose-600'}`}>
                  <div className={`w-4 h-4 rounded-full flex items-center justify-center shrink-0 ${passwordsMatch ? 'bg-emerald-600 text-white' : 'bg-rose-100 text-rose-500'}`}>
                    <Check className="w-2.5 h-2.5 stroke-[3]" />
                  </div>
                  <span>{passwordsMatch ? 'Passwords match' : 'Passwords do not match'}</span>
                </div>
              )}
            </div>

            {/* Submit Button */}
            <button
              type="submit"
              disabled={!isFormValid || isLoading}
              className="w-full flex items-center justify-center gap-2 py-3 px-5 rounded-xl text-xs sm:text-sm font-bold text-white bg-gradient-to-r from-[#6d28d9] via-[#7c3aed] to-[#8b5cf6] hover:opacity-95 active:scale-[0.99] disabled:opacity-40 disabled:cursor-not-allowed shadow-md shadow-purple-600/30 transition-all cursor-pointer mt-3"
            >
              {isLoading ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Resetting Password...</span>
                </>
              ) : (
                <>
                  <span>Reset Password</span>
                  <ArrowRight className="w-4 h-4" />
                </>
              )}
            </button>

            {/* Return to Sign In */}
            <div className="text-center pt-2">
              <button
                type="button"
                onClick={onNavigateLogin}
                className="inline-flex items-center gap-1.5 text-xs font-bold text-purple-600 hover:text-purple-700 transition-colors cursor-pointer"
              >
                <span>← Back to Sign In</span>
              </button>
            </div>
          </form>
        </div>
      </div>
    </RecoveryShell>
  );
};
