import React from 'react';
import { FlaskConical } from 'lucide-react';
import { ScenarioWorkflowView } from './ScenarioWorkflowView';
import type { UserProfile } from '../types';

interface SimulationLabViewProps {
  currentUser?: UserProfile | null;
  onNavigateView?: (view: string, incidentId?: string) => void;
}

export const SimulationLabView: React.FC<SimulationLabViewProps> = ({ currentUser, onNavigateView }) => {
  return (
    <div className="space-y-4">
      {/* Simulation Lab Banner */}
      <div className="mx-6 mt-6 px-5 py-3 bg-gradient-to-r from-purple-900 via-indigo-900 to-slate-900 text-white rounded-2xl shadow-md border border-purple-500/30 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-xl bg-purple-500/20 border border-purple-400/30 flex items-center justify-center text-purple-300">
            <FlaskConical className="w-4 h-4" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-black tracking-wider uppercase">SIMULATION LAB</span>
              <span className="text-[9px] font-extrabold px-2 py-0.5 rounded bg-purple-500/30 text-purple-200 border border-purple-400/40">
                CONTROLLED DEMONSTRATION ENVIRONMENT
              </span>
            </div>
            <p className="text-[11px] text-purple-200/80 font-medium">
              Launch synthetic cyber incident scenarios to generate persisted telemetry & audit evidence for end-to-end investigation.
            </p>
          </div>
        </div>
        <div className="text-right text-[11px] text-purple-300 font-mono">
          Isolated Sandbox Context &bull; Simulated Telemetry
        </div>
      </div>

      <ScenarioWorkflowView currentUser={currentUser || null} onNavigateView={onNavigateView} />
    </div>
  );
};
