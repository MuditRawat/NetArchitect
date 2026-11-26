import { useState, useEffect } from 'react';
import { AppLayout } from './components/layout/AppLayout';
import { OverviewPage } from './components/overview/OverviewPage';
import { ScenarioPlannerPage } from './components/planner/ScenarioPlannerPage';
import { TopologyPage } from './components/topology/TopologyPage';
import { RoutingPage } from './components/routing/RoutingPage';
import { SubnettingPage } from './components/subnetting/SubnettingPage';
import { ConfigPage } from './components/config/ConfigPage';
import { PlaceholderPage } from './components/common/PlaceholderPage';
import { TestingPage } from './components/testing/TestingPage';
import type { PageId, ScenarioPreset } from './types/navigation';
import { fetchHealth, fetchScenarios, type HealthResponse } from './api/client';

export default function App() {
  const [currentPage, setCurrentPage] = useState<PageId>('overview');
  const [activeScenario, setActiveScenario] = useState<ScenarioPreset | null>(null);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthLoading, setHealthLoading] = useState<boolean>(true);

  // Authoritative scenarios fetched from FastAPI backend
  const [presets, setPresets] = useState<ScenarioPreset[]>([]);
  const [presetsLoading, setPresetsLoading] = useState<boolean>(true);
  const [presetsError, setPresetsError] = useState<string | null>(null);

  const checkHealth = async () => {
    setHealthLoading(true);
    try {
      const data = await fetchHealth();
      setHealth(data);
    } catch {
      setHealth(null);
    } finally {
      setHealthLoading(false);
    }
  };

  const loadScenarios = async () => {
    setPresetsLoading(true);
    setPresetsError(null);
    try {
      const data = await fetchScenarios();
      setPresets(data);
    } catch (err) {
      setPresetsError(err instanceof Error ? err.message : 'Failed to connect to backend scenario engine');
    } finally {
      setPresetsLoading(false);
    }
  };

  useEffect(() => {
    checkHealth();
    loadScenarios();
  }, []);

  return (
    <AppLayout
      currentPage={currentPage}
      onNavigate={setCurrentPage}
      activeScenario={activeScenario}
      health={health}
      healthLoading={healthLoading}
    >
      {currentPage === 'overview' && (
        <OverviewPage
          activeScenario={activeScenario}
          presets={presets}
          presetsLoading={presetsLoading}
          presetsError={presetsError}
          onRetryPresets={loadScenarios}
          onSelectScenario={setActiveScenario}
          onNavigate={setCurrentPage}
        />
      )}

      {currentPage === 'scenario-planner' && (
        <ScenarioPlannerPage
          activeScenario={activeScenario}
          presets={presets}
          presetsLoading={presetsLoading}
          onSelectScenario={setActiveScenario}
          onNavigate={setCurrentPage}
        />
      )}

      {currentPage === 'topology' && <TopologyPage />}

      {currentPage === 'routing' && <RoutingPage />}

      {currentPage === 'ip-subnetting' && <SubnettingPage />}

      {currentPage === 'device-configs' && <ConfigPage />}

      {currentPage === 'decision-reports' && (
        <PlaceholderPage
          pageId="decision-reports"
          title="Architecture Decision Reports"
          subtitle="Academic trade-off analysis, media selection justifications, and performance evaluations for CIC-307."
          targetPhase="Phase 5: Decision & Export Engine"
          plannedFeatures={[
            'Formal Architecture Decision Records (ADRs)',
            'Media trade-off evaluation (UTP Cat6 vs Single-mode OS2 vs Multimode OM4)',
            'Routing protocol comparison matrix (OSPF vs BGP vs EIGRP)',
            'Budget and port density trade-off summaries',
            'Downloadable academic PDF and JSON decision exports',
          ]}
          activeScenario={activeScenario}
          onNavigate={setCurrentPage}
        />
      )}

      {currentPage === 'testing' && (
        <TestingPage
          health={health}
          healthLoading={healthLoading}
          onRefreshHealth={checkHealth}
        />
      )}
    </AppLayout>
  );
}
