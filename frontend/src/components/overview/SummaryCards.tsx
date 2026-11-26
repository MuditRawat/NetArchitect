import React from 'react';
import { Users, Building2, Sliders, Activity } from 'lucide-react';
import type { ScenarioPreset } from '../../types/navigation';

interface SummaryCardsProps {
  activeScenario: ScenarioPreset | null;
}

export const SummaryCards: React.FC<SummaryCardsProps> = ({ activeScenario }) => {
  const formattedEndpoints = activeScenario
    ? activeScenario.users_count !== null && activeScenario.users_count !== undefined
      ? `${activeScenario.users_count.toLocaleString()} Users`
      : `${activeScenario.endpoints_count.toLocaleString()} Endpoints`
    : '0 Defined';

  const formattedSites = activeScenario
    ? `${activeScenario.sites_count} ${activeScenario.sites_count === 1 ? 'Site' : 'Sites'}`
    : '0 Sites';

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      {/* Endpoints Card */}
      <div className="p-4 rounded-xl bg-slate-950/70 border border-slate-800/80 space-y-2">
        <div className="flex items-center justify-between text-slate-400">
          <span className="text-xs font-medium uppercase tracking-wider">Endpoints</span>
          <Users className="h-4 w-4 text-blue-400" />
        </div>
        <div>
          <div className="text-xl font-bold tracking-tight text-white font-mono">
            {formattedEndpoints}
          </div>
          <p className="text-[11px] text-slate-400 mt-0.5">
            {activeScenario ? 'Based on active scope' : 'Empty placeholder (No preset loaded)'}
          </p>
        </div>
      </div>

      {/* Network Sites Card */}
      <div className="p-4 rounded-xl bg-slate-950/70 border border-slate-800/80 space-y-2">
        <div className="flex items-center justify-between text-slate-400">
          <span className="text-xs font-medium uppercase tracking-wider">Network Sites</span>
          <Building2 className="h-4 w-4 text-indigo-400" />
        </div>
        <div>
          <div className="text-xl font-bold tracking-tight text-white font-mono">
            {formattedSites}
          </div>
          <p className="text-[11px] text-slate-400 mt-0.5 truncate" title={activeScenario?.scale_description}>
            {activeScenario ? activeScenario.scale_description : 'Awaiting scenario selection'}
          </p>
        </div>
      </div>

      {/* Selected Scenario Card */}
      <div className="p-4 rounded-xl bg-slate-950/70 border border-slate-800/80 space-y-2">
        <div className="flex items-center justify-between text-slate-400">
          <span className="text-xs font-medium uppercase tracking-wider">Selected Scenario</span>
          <Sliders className="h-4 w-4 text-sky-400" />
        </div>
        <div>
          <div className="text-xl font-bold tracking-tight text-white truncate">
            {activeScenario ? activeScenario.title : 'None Selected'}
          </div>
          <p className="text-[11px] text-slate-400 mt-0.5">
            {activeScenario ? activeScenario.badge : 'Select preset below to begin'}
          </p>
        </div>
      </div>

      {/* Planning Status Card */}
      <div className="p-4 rounded-xl bg-slate-950/70 border border-slate-800/80 space-y-2">
        <div className="flex items-center justify-between text-slate-400">
          <span className="text-xs font-medium uppercase tracking-wider">Planning Status</span>
          <Activity className="h-4 w-4 text-emerald-400" />
        </div>
        <div>
          <div className="text-xl font-bold tracking-tight text-white flex items-center gap-2">
            <span
              className={`h-2.5 w-2.5 rounded-full ${
                activeScenario ? 'bg-blue-400' : 'bg-slate-500'
              }`}
            />
            <span>{activeScenario ? 'Scoped' : 'Idle'}</span>
          </div>
          <p className="text-[11px] text-slate-400 mt-0.5">
            {activeScenario ? 'Ready for parameter validation' : 'Awaiting input parameters'}
          </p>
        </div>
      </div>
    </div>
  );
};
