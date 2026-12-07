import React from 'react';
import { ExternalLink, ArrowRight } from 'lucide-react';
import { RecoveryShell } from '../components/recovery/RecoveryShell';
import recoveryEmailImg from '../assets/recovery_email.jpg';

interface CheckEmailViewProps {
  email: string;
  onNavigateVerifyOtp: () => void;
  onNavigateLogin: () => void;
}

export const CheckEmailView: React.FC<CheckEmailViewProps> = ({
  email,
  onNavigateVerifyOtp,
  onNavigateLogin,
}) => {
  const displayEmail = email || 'your registered email';

  return (
    <RecoveryShell currentStage={2}>
      <div className="w-full max-w-md mx-auto flex flex-col items-center text-center px-4">
        {/* Top 3D Envelope Badge Visual */}
        <div className="relative mb-4 group">
          <div className="absolute inset-0 bg-purple-300/20 rounded-full blur-xl group-hover:blur-2xl transition-all" />
          <img
            src={recoveryEmailImg}
            alt="Check Your Email"
            className="relative w-44 h-44 sm:w-48 sm:h-48 object-contain drop-shadow-md select-none"
          />
        </div>

        {/* Heading & Subtitle */}
        <h2 className="text-2xl sm:text-3xl font-black text-slate-900 tracking-tight">
          Check Your Email
        </h2>
        <p className="text-xs sm:text-sm text-slate-500 mt-2">
          We have sent a verification code to
        </p>

        {/* Email Highlight Pill */}
        <div className="my-3 px-4 py-1.5 bg-purple-100/80 border border-purple-200/60 rounded-full inline-flex items-center justify-center">
          <span className="text-xs sm:text-sm font-bold text-purple-800 tracking-wide break-all">
            {displayEmail}
          </span>
        </div>

        <p className="text-xs text-slate-500 max-w-sm leading-relaxed mb-6">
          Please check your inbox (and spam folder) and follow the instructions. The code will expire in 10 minutes.
        </p>

        {/* Action Buttons */}
        <div className="w-full space-y-3">
          <button
            type="button"
            onClick={onNavigateVerifyOtp}
            className="w-full flex items-center justify-center gap-2 py-3 px-5 rounded-xl text-xs sm:text-sm font-bold text-white bg-gradient-to-r from-[#6d28d9] via-[#7c3aed] to-[#8b5cf6] hover:opacity-95 active:scale-[0.99] shadow-md shadow-purple-600/30 transition-all cursor-pointer"
          >
            <span>Enter Verification Code</span>
            <ArrowRight className="w-4 h-4" />
          </button>

          <a
            href="https://mail.google.com"
            target="_blank"
            rel="noopener noreferrer"
            className="w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl text-xs font-semibold text-purple-700 bg-purple-50 hover:bg-purple-100 border border-purple-200/80 transition-all"
          >
            <span>Open Gmail</span>
            <ExternalLink className="w-3.5 h-3.5 text-purple-600" />
          </a>
        </div>

        {/* Return to login */}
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
