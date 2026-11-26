import React from 'react';
import {
  ArrowRight,
  SlidersHorizontal,
  Home,
  Clock,
  Code2,
} from 'lucide-react';
import type { PageId, ScenarioPreset } from '../../types/navigation';

interface PlaceholderPageProps {
  pageId: PageId;
  title: string;
  subtitle: string;
  targetPhase: string;
  plannedFeatures: string[];
  activeScenario: ScenarioPreset | null;
  onNavigate: (page: PageId) => void;
}

export const PlaceholderPage: React.FC<PlaceholderPageProps> = ({
  title,
  subtitle,
  targetPhase,
  plannedFeatures,
  activeScenario,
  onNavigate,
}) => {
  return (
    <div className="space-y-8">
      {/* Banner */}
      <div className="rounded-xl bg-slate-950/70 border border-slate-800/80 p-6 space-y-2">
        <div className="flex items-center gap-2 text-xs font-mono text-blue-400">
          <Clock className="h-4 w-4" />
          <span>{targetPhase} &bull; Specifications Ready</span>
        </div>
        <h2 className="text-xl font-bold text-white tracking-tight">{title}</h2>
        <p className="text-xs text-slate-400 max-w-2xl leading-relaxed">{subtitle}</p>
      </div>

      {/* Main Status & Specification Card */}
      <div className="rounded-xl bg-slate-950/60 border border-slate-800/80 p-6 space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-800/80 pb-4">
          <div className="space-y-1">
            <span className="text-[11px] font-mono uppercase tracking-wider text-slate-400">
              Module Status
            </span>
            <div className="flex items-center gap-2">
              <span className="h-2 w-2 rounded-full bg-amber-400" />
              <h3 className="text-base font-semibold text-white">Engine Implementation Pending</h3>
            </div>
          </div>
          <span className="text-xs font-mono px-2.5 py-1 rounded bg-slate-900 text-slate-300 border border-slate-800 self-start sm:self-auto">
            {targetPhase}
          </span>
        </div>

        {/* Active Scenario Context */}
        <div className="p-4 rounded-lg bg-slate-900/60 border border-slate-800/80 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="space-y-0.5">
            <span className="text-[10px] uppercase font-mono tracking-wider text-slate-400">
              Assigned Scenario Scope
            </span>
            <div className="text-xs font-medium text-slate-200">
              {activeScenario ? (
                <span>
                  <strong className="text-white">{activeScenario.title}</strong> &mdash;{' '}
                  {activeScenario.endpoints_count} endpoints across {activeScenario.sites_count} sites
                </span>
              ) : (
                <span className="text-slate-400 italic">
                  No preset selected. Open Scenario Planner to assign an architectural scope.
                </span>
              )}
            </div>
          </div>
          {!activeScenario && (
            <button
              onClick={() => onNavigate('scenario-planner')}
              className="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-medium flex items-center gap-1.5 transition-colors cursor-pointer shrink-0"
            >
              <SlidersHorizontal className="h-3.5 w-3.5" />
              <span>Select Scenario</span>
            </button>
          )}
        </div>

        {/* Planned Technical Capabilities */}
        <div className="space-y-3">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            Planned Technical Deliverables (CIC-307)
          </h4>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {plannedFeatures.map((feature, idx) => (
              <div
                key={idx}
                className="p-3 rounded-lg bg-slate-900/40 border border-slate-800 text-xs text-slate-300 flex items-start gap-2.5"
              >
                <Code2 className="h-4 w-4 text-blue-400 shrink-0 mt-0.5" />
                <span>{feature}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Navigation Actions */}
        <div className="pt-4 border-t border-slate-800/80 flex flex-wrap items-center gap-3">
          <button
            onClick={() => onNavigate('overview')}
            className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium flex items-center gap-2 transition-colors cursor-pointer border border-slate-700"
          >
            <Home className="h-3.5 w-3.5" />
            <span>Return to Overview</span>
          </button>
          <button
            onClick={() => onNavigate('scenario-planner')}
            className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold flex items-center gap-2 transition-colors cursor-pointer"
          >
            <SlidersHorizontal className="h-3.5 w-3.5" />
            <span>Open Scenario Planner</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
};
