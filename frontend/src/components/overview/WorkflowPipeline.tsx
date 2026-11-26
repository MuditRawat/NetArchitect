import React from 'react';
import {
  SlidersHorizontal,
  Network,
  Binary,
  Terminal,
  FileCheck2,
  ChevronRight,
} from 'lucide-react';
import type { PageId } from '../../types/navigation';

interface WorkflowPipelineProps {
  onNavigate: (page: PageId) => void;
  hasScenarioSelected: boolean;
}

interface WorkflowStep {
  number: number;
  id: PageId;
  title: string;
  summary: string;
  icon: React.ElementType;
  enginePhase: string;
}

const steps: WorkflowStep[] = [
  {
    number: 1,
    id: 'scenario-planner',
    title: 'Requirements & Scoping',
    summary: 'Define physical boundaries, endpoint density, and fault tolerance criteria.',
    icon: SlidersHorizontal,
    enginePhase: 'Phase 2: Active',
  },
  {
    number: 2,
    id: 'topology',
    title: 'Topology Synthesis',
    summary: 'Generate 3-tier hierarchy (Core, Distribution, Access) and link budgets.',
    icon: Network,
    enginePhase: 'Phase 3: Engine Pending',
  },
  {
    number: 3,
    id: 'ip-subnetting',
    title: 'IP & Subnet Planning',
    summary: 'Calculate optimal VLSM boundaries, VLAN scopes, and gateway addressing.',
    icon: Binary,
    enginePhase: 'Phase 3: Engine Pending',
  },
  {
    number: 4,
    id: 'device-configs',
    title: 'Configuration Generator',
    summary: 'Produce syntax-checked Cisco IOS CLI stanzas for switches and routers.',
    icon: Terminal,
    enginePhase: 'Phase 4: Engine Pending',
  },
  {
    number: 5,
    id: 'decision-reports',
    title: 'Decision Audit & Export',
    summary: 'Synthesize formal academic justifications, trade-off matrices, and export JSON.',
    icon: FileCheck2,
    enginePhase: 'Phase 5: Engine Pending',
  },
];

export const WorkflowPipeline: React.FC<WorkflowPipelineProps> = ({
  onNavigate,
  hasScenarioSelected,
}) => {
  return (
    <div className="rounded-xl bg-slate-950/60 border border-slate-800/80 p-5 space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-800/80 pb-3">
        <div>
          <h3 className="text-sm font-semibold text-white tracking-tight">
            Network Engineering Pipeline
          </h3>
          <p className="text-xs text-slate-400">
            Sequential architectural workflow executed across NetArchitect modules
          </p>
        </div>
        <span className="text-[11px] font-mono text-blue-400 bg-blue-500/10 px-2 py-0.5 rounded border border-blue-500/20 self-start sm:self-auto">
          Academic Workflow: CIC-307
        </span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
        {steps.map((step, idx) => {
          const Icon = step.icon;
          const isCurrentActive = idx === 0 && hasScenarioSelected;

          return (
            <button
              key={step.id}
              onClick={() => onNavigate(step.id)}
              className={`p-3.5 rounded-lg border text-left flex flex-col justify-between transition-all group cursor-pointer ${
                isCurrentActive
                  ? 'bg-blue-950/20 border-blue-500/40 text-blue-300'
                  : 'bg-slate-900/40 border-slate-800 hover:border-slate-700 hover:bg-slate-900/80'
              }`}
            >
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-800 text-slate-400 border border-slate-700">
                    Step {step.number}
                  </span>
                  <Icon className="h-4 w-4 text-slate-400 group-hover:text-blue-400 transition-colors" />
                </div>
                <div>
                  <h4 className="text-xs font-semibold text-white group-hover:text-blue-300 transition-colors">
                    {step.title}
                  </h4>
                  <p className="text-[11px] text-slate-400 mt-1 line-clamp-3 leading-snug">
                    {step.summary}
                  </p>
                </div>
              </div>

              <div className="pt-3 mt-2 border-t border-slate-800/80 flex items-center justify-between text-[10px] text-slate-400">
                <span className="font-mono">{step.enginePhase}</span>
                <ChevronRight className="h-3 w-3 text-slate-400 group-hover:translate-x-0.5 transition-transform" />
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
};
