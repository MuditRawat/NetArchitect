import React, { useState } from 'react';
import { Sidebar } from './Sidebar';
import { TopNavbar } from './TopNavbar';
import type { PageId, ScenarioPreset } from '../../types/navigation';
import type { HealthResponse } from '../../api/client';

interface AppLayoutProps {
  currentPage: PageId;
  onNavigate: (page: PageId) => void;
  activeScenario: ScenarioPreset | null;
  health: HealthResponse | null;
  healthLoading: boolean;
  children: React.ReactNode;
}

export const AppLayout: React.FC<AppLayoutProps> = ({
  currentPage,
  onNavigate,
  activeScenario,
  health,
  healthLoading,
  children,
}) => {
  const [sidebarOpen, setSidebarOpen] = useState(false);

  return (
    <div className="min-h-screen bg-slate-900 text-slate-100 flex flex-col font-sans selection:bg-blue-600/30 selection:text-blue-200">
      <Sidebar
        currentPage={currentPage}
        onNavigate={onNavigate}
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        health={health}
        healthLoading={healthLoading}
      />

      <div className="lg:pl-64 flex flex-col flex-1 min-w-0">
        <TopNavbar
          currentPage={currentPage}
          activeScenario={activeScenario}
          onToggleSidebar={() => setSidebarOpen((prev) => !prev)}
        />

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-8">
          {children}
        </main>

        <footer className="border-t border-slate-800/80 py-4 px-6 text-xs text-slate-400 flex flex-col sm:flex-row items-center justify-between gap-2 max-w-7xl w-full mx-auto">
          <span>NetArchitect &bull; Computer Networks Mini-Project (CIC-307)</span>
          <span className="font-mono text-[11px] text-slate-400">
            REST: JSON &bull; Engines: Pure Python &bull; Frontend: React + Tailwind v4
          </span>
        </footer>
      </div>
    </div>
  );
};
