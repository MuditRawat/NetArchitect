import React from 'react';
import {
  LayoutDashboard,
  SlidersHorizontal,
  Network,
  Route,
  Binary,
  Terminal,
  FileText,
  FlaskConical,
  Server,
  Layers,
} from 'lucide-react';
import type { PageId } from '../../types/navigation';
import type { HealthResponse } from '../../api/client';

interface SidebarProps {
  currentPage: PageId;
  onNavigate: (page: PageId) => void;
  isOpen: boolean;
  onClose: () => void;
  health: HealthResponse | null;
  healthLoading: boolean;
}

interface NavItem {
  id: PageId;
  label: string;
  icon: React.ElementType;
  badge?: string;
}

const navItems: NavItem[] = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'scenario-planner', label: 'Scenario Planner', icon: SlidersHorizontal },
  { id: 'topology', label: 'Network Topology', icon: Network },
  { id: 'routing', label: 'Routing Architecture', icon: Route },
  { id: 'ip-subnetting', label: 'IP & Subnetting', icon: Binary },
  { id: 'device-configs', label: 'Device Configurations', icon: Terminal },
  { id: 'decision-reports', label: 'Decision Reports', icon: FileText },
  { id: 'testing', label: 'Testing', icon: FlaskConical },
];

export const Sidebar: React.FC<SidebarProps> = ({
  currentPage,
  onNavigate,
  isOpen,
  onClose,
  health,
  healthLoading,
}) => {
  return (
    <>
      {/* Mobile overlay */}
      {isOpen && (
        <div
          className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-40 lg:hidden"
          onClick={onClose}
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed top-0 bottom-0 left-0 z-50 w-64 bg-slate-950 border-r border-slate-800/80 flex flex-col transition-transform duration-200 ease-in-out lg:translate-x-0 ${
          isOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        {/* Branding */}
        <div className="h-16 px-5 flex items-center gap-3 border-b border-slate-800/80">
          <div className="h-9 w-9 rounded-lg bg-blue-600 flex items-center justify-center text-white shadow-md shadow-blue-500/20">
            <Layers className="h-5 w-5" />
          </div>
          <div className="flex flex-col">
            <span className="font-bold tracking-tight text-white text-base">NetArchitect</span>
            <span className="text-[11px] font-mono text-slate-400 tracking-wider uppercase">
              Engine v0.1
            </span>
          </div>
        </div>

        {/* Section Label */}
        <div className="px-5 pt-5 pb-2 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
          Engineering Modules
        </div>

        {/* Nav Links */}
        <nav className="flex-1 px-3 space-y-1 overflow-y-auto">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = currentPage === item.id;
            return (
              <button
                key={item.id}
                onClick={() => {
                  onNavigate(item.id);
                  onClose();
                }}
                className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-xs font-medium transition-all text-left group ${
                  isActive
                    ? 'bg-blue-600/15 text-blue-400 border border-blue-500/30 shadow-xs'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-900/80'
                }`}
              >
                <Icon
                  className={`h-4 w-4 shrink-0 transition-colors ${
                    isActive ? 'text-blue-400' : 'text-slate-500 group-hover:text-slate-300'
                  }`}
                />
                <span className="flex-1 truncate">{item.label}</span>
                {item.badge && (
                  <span className="text-[9px] uppercase px-1.5 py-0.5 rounded bg-slate-800 text-slate-400 border border-slate-700">
                    {item.badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        {/* System telemetry footer */}
        <div className="p-3 border-t border-slate-800/80 bg-slate-950/80">
          <div className="p-3 rounded-lg bg-slate-900/70 border border-slate-800/80 space-y-2">
            <div className="flex items-center justify-between text-[11px]">
              <span className="text-slate-400 flex items-center gap-1.5 font-medium">
                <Server className="h-3 w-3 text-slate-400" /> API Gateway
              </span>
              <span
                className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-mono ${
                  healthLoading
                    ? 'bg-amber-500/10 text-amber-400'
                    : health
                    ? 'bg-emerald-500/10 text-emerald-400'
                    : 'bg-rose-500/10 text-rose-400'
                }`}
              >
                <span
                  className={`h-1.5 w-1.5 rounded-full ${
                    healthLoading
                      ? 'bg-amber-400 animate-pulse'
                      : health
                      ? 'bg-emerald-400'
                      : 'bg-rose-400'
                  }`}
                />
                {healthLoading ? 'Syncing' : health ? 'Online' : 'Offline'}
              </span>
            </div>
            <div className="text-[10px] text-slate-400 truncate flex items-center justify-between font-mono">
              <span>Port: 8000</span>
              <span>CIC-307</span>
            </div>
          </div>
        </div>
      </aside>
    </>
  );
};
