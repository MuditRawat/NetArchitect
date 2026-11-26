import React from 'react';
import { ArrowRight, Building, Radio, Globe2, Tag } from 'lucide-react';
import type { ScenarioPreset } from '../../types/navigation';

interface ScenarioCardProps {
  preset: ScenarioPreset;
  isSelected: boolean;
  onSelect: (preset: ScenarioPreset) => void;
}

function getScenarioIcon(id: string): React.ElementType {
  const norm = id.toLowerCase().replace(/-/g, '_');
  if (norm.includes('campus')) return Building;
  if (norm.includes('metro')) return Radio;
  if (norm.includes('global')) return Globe2;
  return Building;
}

export const ScenarioCard: React.FC<ScenarioCardProps> = ({
  preset,
  isSelected,
  onSelect,
}) => {
  const Icon = getScenarioIcon(preset.id);

  const formattedEndpoints =
    preset.users_count !== null && preset.users_count !== undefined
      ? `${preset.users_count.toLocaleString()} users`
      : `${preset.endpoints_count.toLocaleString()} endpoints`;

  const formattedSites =
    preset.id.includes('campus')
      ? '3 buildings'
      : preset.id.includes('metro')
      ? 'HQ + 2 remote sites'
      : preset.id.includes('global')
      ? '4 cities + cloud VPC'
      : `${preset.sites_count} sites`;

  return (
    <div
      className={`rounded-xl border p-5 flex flex-col justify-between transition-all duration-150 ${
        isSelected
          ? 'bg-blue-950/20 border-blue-500/50 shadow-md shadow-blue-900/10'
          : 'bg-slate-950/60 border-slate-800/90 hover:border-slate-700 hover:bg-slate-900/40'
      }`}
    >
      <div className="space-y-4">
        {/* Header */}
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-3">
            <div
              className={`p-2 rounded-lg ${
                isSelected
                  ? 'bg-blue-500/20 text-blue-400 border border-blue-500/30'
                  : 'bg-slate-800 text-slate-400 border border-slate-700'
              }`}
            >
              <Icon className="h-5 w-5" />
            </div>
            <div>
              <span className="text-[11px] font-mono uppercase tracking-wider text-slate-400">
                {preset.category}
              </span>
              <h3 className="text-base font-semibold text-white tracking-tight leading-snug">
                {preset.title}
              </h3>
            </div>
          </div>
          <span
            className={`text-[10px] font-medium px-2 py-0.5 rounded-full border ${
              isSelected
                ? 'bg-blue-500/10 text-blue-300 border-blue-500/30'
                : 'bg-slate-800 text-slate-400 border-slate-700'
            }`}
          >
            {preset.badge}
          </span>
        </div>

        {/* Specs Grid */}
        <div className="grid grid-cols-3 gap-2 py-3 px-3 rounded-lg bg-slate-900/60 border border-slate-800/80 text-center">
          <div>
            <div className="text-[10px] uppercase text-slate-400 font-medium">Scale</div>
            <div className="text-xs font-semibold text-slate-200 mt-0.5 font-mono truncate" title={preset.scale_description}>
              {preset.scale_description}
            </div>
          </div>
          <div className="border-x border-slate-800">
            <div className="text-[10px] uppercase text-slate-400 font-medium">Capacity</div>
            <div className="text-xs font-semibold text-slate-200 mt-0.5 font-mono">
              {formattedEndpoints}
            </div>
          </div>
          <div>
            <div className="text-[10px] uppercase text-slate-400 font-medium">Sites</div>
            <div className="text-xs font-semibold text-slate-200 mt-0.5 font-mono truncate" title={formattedSites}>
              {formattedSites}
            </div>
          </div>
        </div>

        {/* Description */}
        <p className="text-xs text-slate-400 leading-relaxed">
          {preset.description}
        </p>

        {/* Protocol Focus Tags */}
        <div className="space-y-1.5 pt-1">
          <div className="text-[10px] uppercase tracking-wider text-slate-400 font-medium flex items-center gap-1">
            <Tag className="h-3 w-3" /> Architecture Focus
          </div>
          <div className="flex flex-wrap gap-1.5">
            {preset.networking_focus.map((tech) => (
              <span
                key={tech}
                className="text-[11px] font-mono px-2 py-0.5 rounded bg-slate-900 text-slate-300 border border-slate-800"
              >
                {tech}
              </span>
            ))}
          </div>
        </div>
      </div>

      {/* Action */}
      <div className="pt-5 mt-4 border-t border-slate-800/80">
        <button
          onClick={() => onSelect(preset)}
          className={`w-full py-2 px-3 rounded-lg text-xs font-medium flex items-center justify-center gap-2 transition-colors cursor-pointer ${
            isSelected
              ? 'bg-blue-600 hover:bg-blue-500 text-white shadow-xs'
              : 'bg-slate-800 hover:bg-slate-700 text-slate-200'
          }`}
        >
          <span>{isSelected ? 'Active in Planner' : 'Select Scenario Preset'}</span>
          <ArrowRight className="h-3.5 w-3.5" />
        </button>
      </div>
    </div>
  );
};
