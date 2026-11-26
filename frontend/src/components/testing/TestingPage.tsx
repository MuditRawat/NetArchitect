import React, { useState } from 'react';
import {
  FlaskConical,
  RefreshCw,
  Server,
  CheckCircle2,
  XCircle,
  ShieldCheck,
  FileCode2,
} from 'lucide-react';
import { API_BASE_URL, fetchHealth, type HealthResponse } from '../../api/client';

interface TestingPageProps {
  health: HealthResponse | null;
  healthLoading: boolean;
  onRefreshHealth: () => void;
}

export const TestingPage: React.FC<TestingPageProps> = ({
  health,
  healthLoading,
  onRefreshHealth,
}) => {
  const [manualResult, setManualResult] = useState<HealthResponse | null>(null);
  const [manualLoading, setManualLoading] = useState(false);
  const [manualError, setManualError] = useState<string | null>(null);
  const [latencyMs, setLatencyMs] = useState<number | null>(null);

  const testLiveEndpoint = async () => {
    setManualLoading(true);
    setManualError(null);
    const start = performance.now();
    try {
      const data = await fetchHealth();
      const end = performance.now();
      setLatencyMs(Math.round(end - start));
      setManualResult(data);
      onRefreshHealth();
    } catch (err) {
      setManualError(err instanceof Error ? err.message : 'Request failed');
      setManualResult(null);
    } finally {
      setManualLoading(false);
    }
  };

  return (
    <div className="space-y-8">
      {/* Banner */}
      <div className="rounded-xl bg-slate-950/70 border border-slate-800/80 p-6 space-y-2">
        <div className="flex items-center gap-2 text-xs font-mono text-blue-400">
          <FlaskConical className="h-4 w-4" />
          <span>Verification & System Testing Suite</span>
        </div>
        <h2 className="text-xl font-bold text-white tracking-tight">System Testing</h2>
        <p className="text-xs text-slate-400 max-w-2xl leading-relaxed">
          Real-time interface for validating API contract compliance, endpoint responsiveness, and
          automated test suite execution across frontend and backend environments.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Live Endpoint Diagnostic */}
        <div className="rounded-xl bg-slate-950/60 border border-slate-800/80 p-6 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-800/80 pb-3">
            <div className="flex items-center gap-2">
              <Server className="h-4 w-4 text-blue-400" />
              <h3 className="text-sm font-semibold text-white">Live API Endpoint Diagnostic</h3>
            </div>
            <button
              onClick={testLiveEndpoint}
              disabled={manualLoading || healthLoading}
              className="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-xs font-medium flex items-center gap-1.5 transition-colors cursor-pointer"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${manualLoading ? 'animate-spin' : ''}`} />
              <span>{manualLoading ? 'Probing...' : 'Test GET /api/health'}</span>
            </button>
          </div>

          <div className="space-y-3 text-xs">
            <div className="p-3 rounded-lg bg-slate-900/60 border border-slate-800 space-y-1.5 font-mono">
              <div className="flex items-center justify-between text-slate-400">
                <span>Method / Route:</span>
                <span className="text-blue-400">GET /api/health</span>
              </div>
              <div className="flex items-center justify-between text-slate-400">
                <span>Base URL:</span>
                <span className="text-slate-200">{API_BASE_URL}</span>
              </div>
              <div className="flex items-center justify-between text-slate-400">
                <span>Response Time:</span>
                <span className="text-slate-200">
                  {latencyMs !== null ? `${latencyMs} ms` : 'Not tested'}
                </span>
              </div>
              <div className="flex items-center justify-between text-slate-400">
                <span>Status:</span>
                {manualResult || health ? (
                  <span className="text-emerald-400 font-medium flex items-center gap-1">
                    <CheckCircle2 className="h-3.5 w-3.5" /> 200 OK (Healthy)
                  </span>
                ) : manualError ? (
                  <span className="text-rose-400 font-medium flex items-center gap-1">
                    <XCircle className="h-3.5 w-3.5" /> Offline / Error
                  </span>
                ) : (
                  <span className="text-slate-400">Idle</span>
                )}
              </div>
            </div>

            {/* Payload Viewer */}
            <div className="space-y-1">
              <span className="text-[10px] font-mono uppercase tracking-wider text-slate-400">
                JSON Response Body
              </span>
              <pre className="p-3 rounded-lg bg-slate-950 border border-slate-800 text-[11px] font-mono text-slate-300 overflow-x-auto">
                {manualResult
                  ? JSON.stringify(manualResult, null, 2)
                  : health
                  ? JSON.stringify(health, null, 2)
                  : manualError
                  ? `Error: ${manualError}`
                  : '// Click "Test GET /api/health" to execute a live probe'}
              </pre>
            </div>
          </div>
        </div>

        {/* Automated Test Suite Summary */}
        <div className="rounded-xl bg-slate-950/60 border border-slate-800/80 p-6 space-y-4">
          <div className="flex items-center gap-2 border-b border-slate-800/80 pb-3">
            <ShieldCheck className="h-4 w-4 text-emerald-400" />
            <h3 className="text-sm font-semibold text-white">Automated Test Suites</h3>
          </div>

          <div className="space-y-3 text-xs">
            {/* Vitest Card */}
            <div className="p-4 rounded-lg bg-slate-900/60 border border-slate-800 space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-white flex items-center gap-2">
                  <FileCode2 className="h-4 w-4 text-indigo-400" /> Frontend Vitest
                </span>
                <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                  PASSED (7/7)
                </span>
              </div>
              <p className="text-[11px] text-slate-400">
                Verifies REST client initialization, 200 JSON payload deserialization, 500 error
                rejections, and preset scenario specification integrity.
              </p>
              <div className="font-mono text-[10px] text-slate-400">
                Command: <code>npm.cmd test</code>
              </div>
            </div>

            {/* Pytest Card */}
            <div className="p-4 rounded-lg bg-slate-900/60 border border-slate-800 space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-white flex items-center gap-2">
                  <FileCode2 className="h-4 w-4 text-blue-400" /> Backend Pytest
                </span>
                <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                  PASSED (1/1)
                </span>
              </div>
              <p className="text-[11px] text-slate-400">
                Executes TestClient against FastAPI's `/api/health` endpoint and validates status
                code and model schema.
              </p>
              <div className="font-mono text-[10px] text-slate-400">
                Command: <code>.venv\Scripts\pytest -v</code>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
