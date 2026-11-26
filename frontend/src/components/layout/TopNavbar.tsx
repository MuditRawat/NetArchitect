import React from 'react';
import { Menu, ShieldCheck } from 'lucide-react';
import type { PageId, ScenarioPreset } from '../../types/navigation';

interface TopNavbarProps {
  currentPage: PageId;
  activeScenario: ScenarioPreset | null;
  onToggleSidebar: () => void;
}

const pageTitles: Record<PageId, { title: string; subtitle: string }> = {
  overview: {
    title: 'Architecture Overview',
    subtitle: 'System dashboard and high-level infrastructure telemetry',
  },
  'scenario-planner': {
    title: 'Scenario Planner',
    subtitle: 'Requirement scoping, parameter selection, and scale specifications',
  },
  topology: {
    title: 'Network Topology Design',
    subtitle: 'Hierarchical structural synthesis (Core, Distribution, Access tiers)',
  },
  routing: {
    title: 'Routing Architecture',
    subtitle: 'Deterministic OSPF area segmentation, ABR placement, and BGP transit design',
  },
  'ip-subnetting': {
    title: 'IP & Subnet Allocation',
    subtitle: 'Variable Length Subnet Masking (VLSM) and address planning',
  },
  'device-configs': {
    title: 'Device Configurations',
    subtitle: 'Cisco IOS & Junos router and switch configuration generator',
  },
  'decision-reports': {
    title: 'Architecture Decision Reports',
    subtitle: 'Formal justification logs, media trade-offs, and design rationale',
  },
  testing: {
    title: 'Verification & Testing Suite',
    subtitle: 'Automated test suite, contract validation, and health monitoring',
  },
};

export const TopNavbar: React.FC<TopNavbarProps> = ({
  currentPage,
  activeScenario,
  onToggleSidebar,
}) => {
  const currentMeta = pageTitles[currentPage] || {
    title: 'NetArchitect',
    subtitle: 'Network Recommendation Engine',
  };

  return (
    <header className="sticky top-0 z-30 h-16 bg-slate-950/80 backdrop-blur-md border-b border-slate-800/80 px-4 lg:px-8 flex items-center justify-between gap-4">
      <div className="flex items-center gap-3">
        <button
          onClick={onToggleSidebar}
          className="p-2 -ml-2 text-slate-400 hover:text-slate-100 rounded-lg hover:bg-slate-800/60 lg:hidden focus:outline-none cursor-pointer"
          aria-label="Toggle navigation menu"
        >
          <Menu className="h-5 w-5" />
        </button>

        <div>
          <h1 className="text-sm lg:text-base font-semibold text-white tracking-tight leading-none">
            {currentMeta.title}
          </h1>
          <p className="text-xs text-slate-400 hidden sm:block mt-1 leading-none">
            {currentMeta.subtitle}
          </p>
        </div>
      </div>

      <div className="flex items-center gap-3 shrink-0">
        {/* Scenario Status Pill */}
        {activeScenario ? (
          <div className="hidden sm:flex items-center gap-2 px-2.5 py-1 rounded-md bg-blue-950/40 border border-blue-500/30 text-blue-300 text-xs font-mono">
            <span className="h-1.5 w-1.5 rounded-full bg-blue-400" />
            <span className="text-slate-400 font-sans text-[11px]">Scenario:</span>
            <span className="font-medium text-white">{activeScenario.title}</span>
          </div>
        ) : (
          <div className="hidden sm:flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-slate-900 border border-slate-800 text-slate-400 text-xs">
            <span className="h-1.5 w-1.5 rounded-full bg-slate-500" />
            <span className="text-[11px]">No Preset Loaded</span>
          </div>
        )}

        {/* Project Badge */}
        <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-slate-900/90 border border-slate-800 text-slate-300 text-xs font-medium">
          <ShieldCheck className="h-3.5 w-3.5 text-blue-400" />
          <span className="hidden md:inline text-slate-400">Project:</span>
          <span>CIC-307</span>
        </div>
      </div>
    </header>
  );
};
