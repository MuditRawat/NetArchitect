import { useEffect, useState } from 'react';
import { API_BASE_URL, fetchHealth, type HealthResponse } from './api/client';

export default function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const checkBackendHealth = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchHealth();
      setHealth(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to connect to backend');
      setHealth(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    checkBackendHealth();
  }, []);

  return (
    <div className="min-h-screen bg-slate-900 text-slate-100 flex flex-col">
      <header className="border-b border-slate-800 bg-slate-950/60 backdrop-blur px-6 py-4">
        <div className="max-w-6xl mx-auto flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-lg bg-indigo-600 flex items-center justify-center font-bold text-lg text-white shadow-lg shadow-indigo-500/20">
              NA
            </div>
            <div>
              <h1 className="text-xl font-bold tracking-tight text-white">NetArchitect</h1>
              <p className="text-xs text-slate-400">CIC-307 Computer Networks Mini-Project</p>
            </div>
          </div>
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-indigo-500/10 text-indigo-400 border border-indigo-500/20">
            Phase 1: Foundation
          </span>
        </div>
      </header>

      <main className="flex-1 max-w-6xl w-full mx-auto p-6 md:p-8 space-y-8">
        <section className="bg-slate-800/40 border border-slate-700/60 rounded-xl p-6 shadow-sm">
          <h2 className="text-2xl font-semibold text-white tracking-tight">
            Network Recommendation and Configuration Engine
          </h2>
          <p className="text-slate-400 mt-2 max-w-3xl leading-relaxed text-sm">
            NetArchitect is an academic software system designed to analyze organizational networking
            requirements and generate comprehensive network topologies, subnetting schemes, and
            device configurations.
          </p>
        </section>

        <section className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {/* Backend Status Card */}
          <div className="bg-slate-800/30 border border-slate-700/60 rounded-xl p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-medium text-white">Backend Connectivity</h3>
              <button
                onClick={checkBackendHealth}
                disabled={loading}
                className="text-xs px-3 py-1.5 rounded-lg bg-slate-700 hover:bg-slate-600 transition-colors text-slate-200 disabled:opacity-50 cursor-pointer"
              >
                {loading ? 'Checking...' : 'Refresh Status'}
              </button>
            </div>

            <div className="p-4 rounded-lg bg-slate-900/60 border border-slate-800 space-y-2 font-mono text-xs">
              <div className="flex items-center justify-between">
                <span className="text-slate-400">Target Endpoint:</span>
                <span className="text-slate-200 truncate max-w-xs">{API_BASE_URL}/api/health</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-slate-400">Status:</span>
                {loading ? (
                  <span className="text-yellow-400 flex items-center gap-1.5">
                    <span className="h-2 w-2 rounded-full bg-yellow-400 animate-pulse" />
                    Connecting...
                  </span>
                ) : health ? (
                  <span className="text-emerald-400 flex items-center gap-1.5">
                    <span className="h-2 w-2 rounded-full bg-emerald-400" />
                    Online ({health.status})
                  </span>
                ) : (
                  <span className="text-rose-400 flex items-center gap-1.5">
                    <span className="h-2 w-2 rounded-full bg-rose-400" />
                    Offline
                  </span>
                )}
              </div>
              {health && (
                <div className="flex items-center justify-between">
                  <span className="text-slate-400">Service:</span>
                  <span className="text-slate-200">{health.service} (v{health.version})</span>
                </div>
              )}
              {error && (
                <div className="text-rose-400 pt-2 border-t border-slate-800 font-sans">
                  {error}
                </div>
              )}
            </div>
          </div>

          {/* Technology Foundation */}
          <div className="bg-slate-800/30 border border-slate-700/60 rounded-xl p-6 space-y-4">
            <h3 className="text-base font-medium text-white">System Architecture</h3>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="p-3 rounded-lg bg-slate-900/60 border border-slate-800">
                <p className="text-slate-400">Frontend</p>
                <p className="font-semibold text-slate-200 mt-0.5">React + TypeScript</p>
                <p className="text-slate-500 mt-1">Vite + Tailwind CSS</p>
              </div>
              <div className="p-3 rounded-lg bg-slate-900/60 border border-slate-800">
                <p className="text-slate-400">Backend</p>
                <p className="font-semibold text-slate-200 mt-0.5">Python + FastAPI</p>
                <p className="text-slate-500 mt-1">Pydantic schemas</p>
              </div>
              <div className="p-3 rounded-lg bg-slate-900/60 border border-slate-800">
                <p className="text-slate-400">Testing</p>
                <p className="font-semibold text-slate-200 mt-0.5">Vitest + Pytest</p>
                <p className="text-slate-500 mt-1">Independent suites</p>
              </div>
              <div className="p-3 rounded-lg bg-slate-900/60 border border-slate-800">
                <p className="text-slate-400">Exchange</p>
                <p className="font-semibold text-slate-200 mt-0.5">REST / JSON</p>
                <p className="text-slate-500 mt-1">Decoupled contracts</p>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-slate-800 py-4 px-6 text-center text-xs text-slate-500">
        NetArchitect &bull; CIC-307 Computer Networks
      </footer>
    </div>
  );
}
