import React, { useState, useEffect, useRef } from 'react';
import { Loader2, ArrowRight, AlertCircle, CheckCircle2 } from 'lucide-react';
import { AuraApi } from '../services/api';
import { RecoveryShell } from '../components/recovery/RecoveryShell';
import recoveryShieldImg from '../assets/recovery_shield.jpg';

interface VerifyOtpViewProps {
  email: string;
  maskedEmail?: string;
  onVerificationSuccess: (maskedEmail?: string) => void;
  onNavigateLogin: () => void;
}

export const VerifyOtpView: React.FC<VerifyOtpViewProps> = ({
  email,
  maskedEmail,
  onVerificationSuccess,
  onNavigateLogin,
}) => {
  const [digits, setDigits] = useState<string[]>(['', '', '', '', '', '']);
  const [isLoading, setIsLoading] = useState(false);
  const [isResending, setIsResending] = useState(false);
  const [resendCooldown, setResendCooldown] = useState(45);
  const [error, setError] = useState<string | null>(null);
  const [successNotice, setSuccessNotice] = useState<string | null>(null);

  const inputRefs = useRef<(HTMLInputElement | null)[]>([]);

  // 45-second Resend countdown timer
  useEffect(() => {
    if (resendCooldown <= 0) return;
    const interval = setInterval(() => {
      setResendCooldown((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(interval);
  }, [resendCooldown]);

  // Auto-focus the first empty digit box on mount
  useEffect(() => {
    inputRefs.current[0]?.focus();
  }, []);

  const handleDigitChange = (index: number, value: string) => {
    // Only accept numeric characters
    const numericChar = value.replace(/\D/g, '').slice(-1);

    const newDigits = [...digits];
    newDigits[index] = numericChar;
    setDigits(newDigits);
    setError(null);

    // Auto-advance focus to next field if a digit was entered
    if (numericChar && index < 5) {
      inputRefs.current[index + 1]?.focus();
    }
  };

  const handleKeyDown = (index: number, e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Backspace') {
      if (!digits[index] && index > 0) {
        // Move back to previous input if current is empty
        inputRefs.current[index - 1]?.focus();
      }
    } else if (e.key === 'ArrowLeft' && index > 0) {
      inputRefs.current[index - 1]?.focus();
    } else if (e.key === 'ArrowRight' && index < 5) {
      inputRefs.current[index + 1]?.focus();
    }
  };

  const handlePaste = (e: React.ClipboardEvent<HTMLInputElement>) => {
    e.preventDefault();
    const pastedData = e.clipboardData.getData('text').replace(/\D/g, '').slice(0, 6);
    if (!pastedData) return;

    const newDigits = [...digits];
    for (let i = 0; i < 6; i++) {
      newDigits[i] = pastedData[i] || '';
    }
    setDigits(newDigits);
    setError(null);

    // Focus last populated box or first empty box
    const nextEmptyIndex = newDigits.findIndex((d) => !d);
    if (nextEmptyIndex !== -1) {
      inputRefs.current[nextEmptyIndex]?.focus();
    } else {
      inputRefs.current[5]?.focus();
    }
  };

  const isOtpComplete = digits.every((d) => d.length === 1);
  const otpCode = digits.join('');

  const handleVerify = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!isOtpComplete) {
      setError('Please enter all 6 digits of the verification code.');
      return;
    }

    if (!email || !email.trim()) {
      setError('Recovery session expired or missing email. Please request a new verification code.');
      return;
    }

    setIsLoading(true);
    setError(null);
    setSuccessNotice(null);

    try {
      const res = await AuraApi.verifyOtp({
        email: email.trim(),
        otp: otpCode,
      });

      // Browser automatically received the HttpOnly aura_reset_token cookie.
      // We do not store or expose the token in URL or frontend storage.
      onVerificationSuccess(res.masked_email || maskedEmail);
    } catch (err: any) {
      setError(err.message || 'Invalid or expired verification code.');
      // If code was invalid or attempts exhausted, clear digits and focus first
      if (err.message && (err.message.includes('Maximum') || err.message.includes('expired'))) {
        setDigits(['', '', '', '', '', '']);
        inputRefs.current[0]?.focus();
      }
    } finally {
      setIsLoading(false);
    }
  };

  const handleResend = async () => {
    if (resendCooldown > 0 || isResending) return;
    if (!email || !email.trim()) {
      setError('Recovery session expired or missing email. Please request a new verification code.');
      return;
    }

    setIsResending(true);
    setError(null);
    setSuccessNotice(null);

    try {
      const res = await AuraApi.forgotPassword(email.trim());
      setSuccessNotice(res.message || 'A new verification code has been dispatched to your email.');
      setResendCooldown(45);
      setDigits(['', '', '', '', '', '']);
      inputRefs.current[0]?.focus();
    } catch (err: any) {
      if (err.statusCode === 429 || (err.message && err.message.includes('wait'))) {
        setError(err.message);
        // Extract remaining seconds if available
        const match = err.message.match(/(\d+)\s*seconds/);
        if (match && match[1]) {
          setResendCooldown(parseInt(match[1], 10));
        }
      } else {
        setError(err.message || 'Failed to resend code. Please try again.');
      }
    } finally {
      setIsResending(false);
    }
  };

  const displayTarget = maskedEmail || email || 'your registered email';

  return (
    <RecoveryShell currentStage={3}>
      <div className="w-full max-w-md mx-auto flex flex-col items-center text-center px-4">
        {/* Top 3D Shield Graphic */}
        <div className="relative mb-3 group">
          <div className="absolute inset-0 bg-purple-400/20 rounded-full blur-xl group-hover:blur-2xl transition-all" />
          <img
            src={recoveryShieldImg}
            alt="Cybersecurity Shield"
            className="relative w-40 h-40 sm:w-44 sm:h-44 object-contain drop-shadow-md select-none"
          />
        </div>

        {/* Heading & Subtitle */}
        <h2 className="text-2xl sm:text-3xl font-black text-slate-900 tracking-tight">
          Verify OTP
        </h2>
        <p className="text-xs sm:text-sm text-slate-500 mt-1.5">
          Enter the 6-digit code sent to
        </p>

        {/* Recipient Email Pill */}
        <div className="my-2.5 px-3.5 py-1 bg-purple-100/80 border border-purple-200/60 rounded-full inline-flex items-center justify-center">
          <span className="text-xs sm:text-sm font-bold text-purple-800 tracking-wide break-all">
            {displayTarget}
          </span>
        </div>

        <form onSubmit={handleVerify} className="w-full mt-3">
          {/* Status / Error Alerts */}
          {error && (
            <div className="mb-4 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-start gap-2.5 text-left">
              <AlertCircle className="w-4 h-4 text-rose-500 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {successNotice && (
            <div className="mb-4 p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-start gap-2.5 text-left">
              <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
              <span>{successNotice}</span>
            </div>
          )}

          {/* 6-Digit Pin Input Grid */}
          <div className="flex justify-center gap-2 sm:gap-3 my-4">
            {digits.map((digit, idx) => (
              <input
                key={idx}
                ref={(el) => {
                  inputRefs.current[idx] = el;
                }}
                type="text"
                inputMode="numeric"
                pattern="[0-9]*"
                maxLength={1}
                aria-label={`Digit ${idx + 1}`}
                value={digit}
                onChange={(e) => handleDigitChange(idx, e.target.value)}
                onKeyDown={(e) => handleKeyDown(idx, e)}
                onPaste={handlePaste}
                className="w-11 h-13 sm:w-12 sm:h-14 text-center text-xl sm:text-2xl font-black text-slate-900 bg-purple-50/40 border border-purple-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-purple-500 focus:border-transparent focus:bg-white transition-all shadow-sm"
              />
            ))}
          </div>

          {/* Resend OTP Timer & Button */}
          <div className="my-4 text-xs">
            <span className="text-slate-500">Didn't receive the code? </span>
            {resendCooldown > 0 ? (
              <span className="font-semibold text-purple-700">
                Resend OTP ({`00:${resendCooldown.toString().padStart(2, '0')}`})
              </span>
            ) : (
              <button
                type="button"
                onClick={handleResend}
                disabled={isResending}
                className="font-bold text-purple-600 hover:text-purple-700 underline underline-offset-2 transition-colors cursor-pointer inline-flex items-center gap-1"
              >
                {isResending ? (
                  <>
                    <Loader2 className="w-3 h-3 animate-spin" />
                    <span>Resending...</span>
                  </>
                ) : (
                  <span>Resend OTP</span>
                )}
              </button>
            )}
          </div>

          {/* Verify Button */}
          <button
            type="submit"
            disabled={!isOtpComplete || isLoading}
            className="w-full flex items-center justify-center gap-2 py-3 px-5 rounded-xl text-xs sm:text-sm font-bold text-white bg-gradient-to-r from-[#6d28d9] via-[#7c3aed] to-[#8b5cf6] hover:opacity-95 active:scale-[0.99] disabled:opacity-40 disabled:cursor-not-allowed shadow-md shadow-purple-600/30 transition-all cursor-pointer"
          >
            {isLoading ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Verifying Code...</span>
              </>
            ) : (
              <>
                <span>Verify OTP</span>
                <ArrowRight className="w-4 h-4" />
              </>
            )}
          </button>
        </form>

        {/* Return to Sign In */}
        <div className="mt-5">
          <button
            type="button"
            onClick={onNavigateLogin}
            className="inline-flex items-center gap-1.5 text-xs font-bold text-purple-600 hover:text-purple-700 transition-colors cursor-pointer"
          >
            <span>← Back to Sign In</span>
          </button>
        </div>
      </div>
    </RecoveryShell>
  );
};
