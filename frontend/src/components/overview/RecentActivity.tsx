import React from 'react';
import { History, ArrowRight } from 'lucide-react';

interface RecentActivityProps {
  onStartPlanning: () => void;
}

export const RecentActivity: React.FC<RecentActivityProps> = ({ onStartPlanning }) => {
  return (
    <div className="rounded-xl bg-slate-950/60 border border-slate-800/80 p-5 space-y-4">
      <div className="flex items-center justify-between border-b border-slate-800/80 pb-3">
        <div>
          <h3 className="text-sm font-semibold text-white tracking-tight">Recent Activity</h3>
          <p className="text-xs text-slate-400">
            Log of synthesized architectures, configuration runs, and validation logs
          </p>
        </div>
        <span className="text-[11px] font-mono text-slate-400">0 records</span>
      </div>

      {/* Honest, neutral empty state */}
      <div className="py-10 px-4 text-center rounded-lg border border-dashed border-slate-800 bg-slate-900/20 space-y-3">
        <div className="h-10 w-10 mx-auto rounded-full bg-slate-900 flex items-center justify-center text-slate-400 border border-slate-800">
          <History className="h-5 w-5" />
        </div>
        <div className="max-w-md mx-auto space-y-1">
          <h4 className="text-sm font-medium text-slate-200">
            No Network Architectures Synthesized Yet
          </h4>
          <p className="text-xs text-slate-400 leading-relaxed">
            Architecture generation begins by selecting a preset scenario or specifying custom site
            parameters in the Scenario Planner.
          </p>
        </div>
        <div className="pt-2">
          <button
            onClick={onStartPlanning}
            className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition-colors cursor-pointer"
          >
            <span>Start First Plan</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
};
