import React from 'react';
import { ArrowRight } from 'lucide-react';
import { RecoveryShell } from '../components/recovery/RecoveryShell';
import recoverySuccessImg from '../assets/recovery_success.jpg';

interface ResetSuccessViewProps {
  onNavigateLogin: () => void;
}

export const ResetSuccessView: React.FC<ResetSuccessViewProps> = ({
  onNavigateLogin,
}) => {
  return (
    <RecoveryShell currentStage={5}>
      <div className="w-full max-w-md mx-auto flex flex-col items-center text-center px-4">
        {/* Top 3D Success Seal Badge */}
        <div className="relative mb-4 group">
          <div className="absolute inset-0 bg-purple-400/20 rounded-full blur-xl group-hover:blur-2xl transition-all" />
          <img
            src={recoverySuccessImg}
            alt="Password Reset Successful"
            className="relative w-44 h-44 sm:w-48 sm:h-48 object-contain drop-shadow-md select-none"
          />
        </div>

        {/* Heading & Description */}
        <h2 className="text-2xl sm:text-3xl font-black text-slate-900 tracking-tight">
          Password Reset Successful
        </h2>
        <p className="text-xs sm:text-sm text-slate-500 mt-2 max-w-sm leading-relaxed mb-6">
          Your password has been reset successfully. You can now sign in with your new password.
        </p>

        {/* Action Button */}
        <button
          type="button"
          onClick={onNavigateLogin}
          className="w-full flex items-center justify-center gap-2 py-3 px-5 rounded-xl text-xs sm:text-sm font-bold text-white bg-gradient-to-r from-[#6d28d9] via-[#7c3aed] to-[#8b5cf6] hover:opacity-95 active:scale-[0.99] shadow-md shadow-purple-600/30 transition-all cursor-pointer"
        >
          <span>Go to Sign In</span>
          <ArrowRight className="w-4 h-4" />
        </button>
      </div>
    </RecoveryShell>
  );
};
