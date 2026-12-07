import React from 'react';
import { Check } from 'lucide-react';

export interface RecoveryShellProps {
  currentStage: 1 | 2 | 3 | 4 | 5;
  children: React.ReactNode;
}

const STAGES = [
  { step: 1, label: 'Email' },
  { step: 2, label: 'Verify' },
  { step: 3, label: 'OTP' },
  { step: 4, label: 'New Password' },
  { step: 5, label: 'Success' },
];

export const RecoveryShell: React.FC<RecoveryShellProps> = ({
  currentStage,
  children,
}) => {
  return (
    <div className="min-h-screen w-full bg-[#ede2f8] relative flex items-center justify-center p-3 sm:p-5 lg:p-6 xl:p-8 font-sans overflow-hidden selection:bg-purple-200 selection:text-purple-900">
      {/* Soft atmospheric ambient glow orbs behind card */}
      <div className="absolute inset-0 overflow-hidden pointer-events-none">
        <div className="absolute -top-28 -left-28 w-[600px] h-[600px] bg-purple-300/35 rounded-full blur-[90px]" />
        <div className="absolute top-1/4 -right-36 w-[650px] h-[650px] bg-pink-200/30 rounded-full blur-[100px]" />
        <div className="absolute -bottom-36 left-1/4 w-[650px] h-[650px] bg-indigo-300/25 rounded-full blur-[95px]" />
        <div className="absolute bottom-6 right-8 w-[500px] h-[500px] bg-purple-200/40 rounded-full blur-[80px]" />
      </div>

      {/* Main Centered Rounded Container Shell */}
      <div className="w-[94vw] max-w-[1080px] min-h-[640px] bg-white rounded-[28px] sm:rounded-[36px] shadow-[0_25px_80px_-15px_rgba(109,40,217,0.22),0_10px_30px_-5px_rgba(79,70,229,0.06)] border border-purple-200/60 p-6 sm:p-9 flex flex-col justify-between relative z-10">
        
        {/* Header Section */}
        <div className="w-full shrink-0">
          <div className="flex items-start justify-between">
            {/* Left: AURA AI branding */}
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-[#6d28d9] via-[#7c3aed] to-[#8b5cf6] flex items-center justify-center text-white shadow-[0_4px_16px_rgba(124,58,237,0.35)] shrink-0 ring-2 ring-white/60">
                <svg className="w-5 h-5 text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71" />
                  <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71" />
                </svg>
              </div>
              <div className="flex flex-col">
                <span className="text-xl font-black text-slate-900 tracking-tight leading-none">AURA AI</span>
                <span className="text-[9px] font-bold text-indigo-700 tracking-wider uppercase mt-1 leading-none">
                  Agentic Unified Reasoning Assistance
                </span>
                <span className="text-[11px] text-slate-500 font-medium leading-none mt-1">
                  AI Decision Intelligence Platform
                </span>
              </div>
            </div>

            {/* Right: Multi-Domain Intelligence */}
            <div className="flex flex-col items-end">
              <span className="text-[10px] font-bold text-slate-400 tracking-wider uppercase">
                Multi-Domain Intelligence
              </span>
              <span className="text-xs font-black text-slate-800 tracking-tight mt-0.5">
                ONE PLATFORM
              </span>
              <div className="h-1 w-16 bg-gradient-to-r from-purple-600 to-indigo-600 rounded-full mt-1" />
            </div>
          </div>

          {/* 5-Step Progress Tracker */}
          <div className="mt-8 max-w-xl mx-auto px-4">
            <div className="flex items-center justify-between relative">
              {/* Connecting background track */}
              <div className="absolute top-3.5 left-4 right-4 h-0.5 bg-purple-100 z-0" />

              {STAGES.map((s) => {
                const isCompleted = s.step < currentStage;
                const isActive = s.step === currentStage;

                return (
                  <div key={s.step} className="flex flex-col items-center relative z-10 group">
                    <div
                      className={`w-7 h-7 rounded-full flex items-center justify-center transition-all ${
                        isCompleted
                          ? 'bg-purple-600 text-white shadow-sm'
                          : isActive
                          ? 'bg-gradient-to-tr from-[#6d28d9] to-[#7c3aed] text-white font-bold text-xs shadow-md shadow-purple-600/40 ring-4 ring-purple-100'
                          : 'bg-white border border-purple-200 text-slate-400 text-xs font-semibold'
                      }`}
                    >
                      {isCompleted ? (
                        <Check className="w-3.5 h-3.5 text-white stroke-[2.5]" />
                      ) : (
                        <span>{s.step}</span>
                      )}
                    </div>
                    <span
                      className={`text-[11px] mt-1.5 whitespace-nowrap transition-colors ${
                        isActive
                          ? 'font-bold text-purple-700'
                          : isCompleted
                          ? 'font-medium text-slate-600'
                          : 'font-normal text-slate-400'
                      }`}
                    >
                      {s.label}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* Dynamic Body Content */}
        <div className="flex-1 flex items-center justify-center py-6 sm:py-8 w-full">
          {children}
        </div>

        {/* Footer Section */}
        <div className="shrink-0 border-t border-purple-100/80 pt-4 flex flex-col sm:flex-row items-center justify-between text-[10px] text-slate-400 font-semibold tracking-wider uppercase gap-2">
          <span>AURA AI | Intelligence for a Brighter Tomorrow</span>
          <span>Banking • Education • Hospital • Smarter Decisions</span>
        </div>
      </div>
    </div>
  );
};
