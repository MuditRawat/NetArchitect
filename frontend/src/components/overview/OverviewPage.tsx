import React from 'react';
import { Sparkles, ArrowRight, SlidersHorizontal, ShieldCheck, RefreshCw, AlertCircle } from 'lucide-react';
import { SummaryCards } from './SummaryCards';
import { ScenarioCard } from './ScenarioCard';
import { WorkflowPipeline } from './WorkflowPipeline';
import { RecentActivity } from './RecentActivity';
import type { PageId, ScenarioPreset } from '../../types/navigation';

interface OverviewPageProps {
  activeScenario: ScenarioPreset | null;
  presets: ScenarioPreset[];
  presetsLoading: boolean;
  presetsError: string | null;
  onRetryPresets: () => void;
  onSelectScenario: (preset: ScenarioPreset) => void;
  onNavigate: (page: PageId) => void;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({
  activeScenario,
  presets,
  presetsLoading,
  presetsError,
  onRetryPresets,
  onSelectScenario,
  onNavigate,
}) => {
  const handleScenarioSelectAndNavigate = (preset: ScenarioPreset) => {
    onSelectScenario(preset);
    onNavigate('scenario-planner');
  };

  return (
    <div className="space-y-8">
      {/* Welcome / Hero Banner */}
      <div className="rounded-xl bg-gradient-to-r from-slate-950 via-slate-900 to-slate-950 border border-slate-800/80 p-6 md:p-8 flex flex-col md:flex-row md:items-center justify-between gap-6 shadow-sm">
        <div className="space-y-3 max-w-3xl">
          <div className="inline-flex items-center gap-2 px-2.5 py-1 rounded-full text-[11px] font-medium bg-blue-500/10 text-blue-400 border border-blue-500/20">
            <Sparkles className="h-3 w-3" />
            <span>CIC-307 Academic Platform &bull; Phase 3: Scenario & Parameter Engine</span>
          </div>

          <h2 className="text-xl sm:text-2xl font-bold text-white tracking-tight">
            Network Recommendation and Configuration Engine
          </h2>

          <p className="text-xs sm:text-sm text-slate-400 leading-relaxed">
            NetArchitect provides structured, algorithmic network architecture synthesis. It guides
            engineers from organizational requirements through hierarchical topology design,
            collision-free VLSM subnet allocations, and verified Cisco IOS configurations.
          </p>

          <div className="flex flex-wrap items-center gap-4 pt-1 text-xs text-slate-400">
            <span className="flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 rounded-full bg-blue-400" />
              Hierarchical 3-Tier Design
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 rounded-full bg-indigo-400" />
              VLSM CIDR Allocation
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
              IOS Configuration Stanzas
            </span>
          </div>
        </div>

        <div className="flex flex-col sm:flex-row md:flex-col gap-3 shrink-0">
          <button
            onClick={() => onNavigate('scenario-planner')}
            className="px-5 py-2.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold flex items-center justify-center gap-2 transition-colors shadow-md shadow-blue-600/20 cursor-pointer"
          >
            <SlidersHorizontal className="h-4 w-4" />
            <span>Start Network Planning</span>
            <ArrowRight className="h-4 w-4" />
          </button>
          <button
            onClick={() => onNavigate('testing')}
            className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-medium flex items-center justify-center gap-2 border border-slate-700 transition-colors cursor-pointer"
          >
            <ShieldCheck className="h-4 w-4 text-slate-400" />
            <span>Verify API & Contracts</span>
          </button>
        </div>
      </div>

      {/* 4 Summary Cards */}
      <SummaryCards activeScenario={activeScenario} />

      {/* Preset Scenario Cards */}
      <section className="space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h3 className="text-base font-semibold text-white tracking-tight">
              Preset Network Scenarios
            </h3>
            <p className="text-xs text-slate-400">
              Validated architectural reference profiles sourced from the FastAPI Scenario Engine
            </p>
          </div>
          <span className="text-[11px] font-mono text-slate-400 self-start sm:self-auto">
            {presetsLoading ? 'Syncing...' : `${presets.length} Scenarios Available`}
          </span>
        </div>

        {presetsLoading ? (
          <div className="py-12 text-center rounded-xl border border-slate-800 bg-slate-950/40 space-y-2">
            <RefreshCw className="h-6 w-6 mx-auto text-blue-400 animate-spin" />
            <p className="text-xs text-slate-400">Loading authoritative scenario definitions from backend...</p>
          </div>
        ) : presetsError ? (
          <div className="p-5 rounded-xl border border-rose-500/30 bg-rose-950/20 space-y-3">
            <div className="flex items-center gap-2 text-rose-400 text-sm font-medium">
              <AlertCircle className="h-4 w-4" />
              <span>Failed to load scenarios from backend API</span>
            </div>
            <p className="text-xs text-slate-400">{presetsError}</p>
            <button
              onClick={onRetryPresets}
              className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium transition-colors cursor-pointer"
            >
              Retry Connection
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            {presets.map((preset) => (
              <ScenarioCard
                key={preset.id}
                preset={preset}
                isSelected={activeScenario?.id === preset.id}
                onSelect={handleScenarioSelectAndNavigate}
              />
            ))}
          </div>
        )}
      </section>

      {/* Engineering Workflow Pipeline */}
      <WorkflowPipeline
        onNavigate={onNavigate}
        hasScenarioSelected={Boolean(activeScenario)}
      />

      {/* Recent Activity */}
      <RecentActivity onStartPlanning={() => onNavigate('scenario-planner')} />
    </div>
  );
};
