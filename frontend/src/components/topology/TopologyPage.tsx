import React, { useState } from 'react';
import {
  Network,
  Play,
  RotateCcw,
  BookOpen,
  AlertTriangle,
  XCircle,
  RefreshCw,
  Globe,
  Server,
  Layers,
  ShieldCheck,
  ShieldAlert,
  HelpCircle,
  Wifi,
} from 'lucide-react';
import {
  recommendTopology,
  fetchTopologyRules,
  type TopologyRecommendationPayload,
  type TopologyRecommendationResult,
  type TopologyRulesResponse,
  type LogicalNodeResult,
} from '../../api/client';

export interface TopologyFormState {
  network_name: string;
  scenario_type: 'campus_lan' | 'metro_man' | 'global_wan' | 'custom' | 'branch_office';
  sites_count: string;
  endpoints_count: string;
  required_bandwidth_mbps: string;
  resiliency_level: 'standard' | 'high' | 'mission_critical';
  has_cloud_connectivity: boolean;
  cloud_provider: string;
  max_link_distance_m: string;
}

const DEFAULT_TOPOLOGY_FORM: TopologyFormState = {
  network_name: 'Metro Financial Dark-Fiber',
  scenario_type: 'metro_man',
  sites_count: '3',
  endpoints_count: '450',
  required_bandwidth_mbps: '1000',
  resiliency_level: 'mission_critical',
  has_cloud_connectivity: false,
  cloud_provider: '',
  max_link_distance_m: '25000',
};

export interface TopologyPageProps {
  initialForm?: Partial<TopologyFormState>;
  initialResult?: TopologyRecommendationResult | null;
}

export const TopologyPage: React.FC<TopologyPageProps> = ({ initialForm, initialResult }) => {
  const [form, setForm] = useState<TopologyFormState>({ ...DEFAULT_TOPOLOGY_FORM, ...initialForm });
  const [result, setResult] = useState<TopologyRecommendationResult | null>(initialResult || null);
  const [loading, setLoading] = useState<boolean>(false);
  const [apiError, setApiError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string[]> | null>(null);

  // Selected node for visual highlighting
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);

  // Rules inspection
  const [rules, setRules] = useState<TopologyRulesResponse | null>(null);
  const [showRules, setShowRules] = useState<boolean>(false);
  const [rulesLoading, setRulesLoading] = useState<boolean>(false);

  const handleToggleRules = async () => {
    if (showRules) {
      setShowRules(false);
      return;
    }
    setShowRules(true);
    if (!rules) {
      setRulesLoading(true);
      try {
        const data = await fetchTopologyRules();
        setRules(data);
      } catch (err: any) {
        setApiError(err.message || 'Failed to fetch topology rules');
      } finally {
        setRulesLoading(false);
      }
    }
  };

  const handleInputChange = <K extends keyof TopologyFormState>(field: K, value: TopologyFormState[K]) => {
    setForm((prev) => ({ ...prev, [field]: value }));
    setResult(null); // Clear stale results when inputs change
    setApiError(null);
    setFieldErrors(null);
  };

  const handleReset = () => {
    setForm(DEFAULT_TOPOLOGY_FORM);
    setResult(null);
    setSelectedNodeId(null);
    setApiError(null);
    setFieldErrors(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setApiError(null);
    setFieldErrors(null);
    setResult(null); // Clear old results when request begins
    setSelectedNodeId(null);

    const sitesCountParsed = parseInt(form.sites_count.trim(), 10);
    const endpointsCountParsed = form.endpoints_count.trim() ? parseInt(form.endpoints_count.trim(), 10) : undefined;
    const bwParsed = form.required_bandwidth_mbps.trim() ? parseFloat(form.required_bandwidth_mbps.trim()) : undefined;
    const maxDistParsed = form.max_link_distance_m.trim() ? parseFloat(form.max_link_distance_m.trim()) : undefined;

    const payload: TopologyRecommendationPayload = {
      network_name: form.network_name.trim(),
      scenario_type: form.scenario_type,
      sites_count: isNaN(sitesCountParsed) ? (form.sites_count as any) : sitesCountParsed,
      endpoints_count: endpointsCountParsed,
      required_bandwidth_mbps: bwParsed,
      resiliency_level: form.resiliency_level,
      has_cloud_connectivity: form.has_cloud_connectivity,
      cloud_provider: form.has_cloud_connectivity && form.cloud_provider.trim() ? form.cloud_provider.trim() : undefined,
      max_link_distance_m: maxDistParsed,
    };

    try {
      const data = await recommendTopology(payload);
      setResult(data);
    } catch (err: any) {
      setApiError(err.message || 'Topology recommendation request failed');
      if (err.fieldErrors) {
        setFieldErrors(err.fieldErrors);
      }
    } finally {
      setLoading(false);
    }
  };

  // Helper for computing layout positions of nodes in SVG
  const calculateNodePositions = (nodes: LogicalNodeResult[]) => {
    const width = 640;
    const height = 360;

    // Group nodes by tier
    const tiers: Record<string, LogicalNodeResult[]> = {
      cloud: [],
      core: [],
      distribution: [],
      access: [],
    };

    nodes.forEach((n) => {
      const tierKey = n.tier.toLowerCase();
      if (tiers[tierKey]) {
        tiers[tierKey].push(n);
      } else {
        tiers.access.push(n);
      }
    });

    const activeTiers = Object.keys(tiers).filter((t) => tiers[t].length > 0);
    const tierYMap: Record<string, number> = {};

    if (activeTiers.length === 1) {
      tierYMap[activeTiers[0]] = height / 2;
    } else {
      const yStep = (height - 80) / (activeTiers.length - 1);
      activeTiers.forEach((tier, idx) => {
        tierYMap[tier] = 40 + idx * yStep;
      });
    }

    const positions: Record<string, { x: number; y: number; node: LogicalNodeResult }> = {};

    activeTiers.forEach((tier) => {
      const tierNodes = tiers[tier];
      const y = tierYMap[tier];
      const xStep = width / (tierNodes.length + 1);
      tierNodes.forEach((node, i) => {
        positions[node.node_id] = {
          x: xStep * (i + 1),
          y,
          node,
        };
      });
    });

    return positions;
  };

  const nodePositions = result ? calculateNodePositions(result.logical_nodes) : {};

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 pb-5 border-b border-slate-800">
        <div>
          <div className="flex items-center gap-2">
            <div className="p-2 rounded-lg bg-cyan-500/10 border border-cyan-500/20 text-cyan-400">
              <Network className="h-5 w-5" />
            </div>
            <h1 className="text-xl font-bold tracking-tight text-white">Network Topology Design</h1>
            <span className="px-2 py-0.5 text-[11px] font-medium rounded-full bg-cyan-500/15 text-cyan-300 border border-cyan-500/30 font-mono">
              Phase 6
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Algorithmic graph synthesis, automated link dimensioning, and rigorous bridge/articulation failure analysis.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={handleToggleRules}
            className={`inline-flex items-center gap-2 px-3 py-1.5 text-xs font-medium rounded-lg border transition-all ${
              showRules
                ? 'bg-cyan-600/20 text-cyan-300 border-cyan-500/40'
                : 'bg-slate-900 hover:bg-slate-800 text-slate-300 border-slate-700'
            }`}
          >
            <BookOpen className="h-3.5 w-3.5" />
            <span>{showRules ? 'Hide Rules' : 'Engineering Rules'}</span>
          </button>

          <button
            type="button"
            onClick={handleReset}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border border-slate-700 bg-slate-900 hover:bg-slate-800 text-slate-300 transition-all"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            <span>Reset</span>
          </button>
        </div>
      </div>

      {/* Rules Drawer */}
      {showRules && (
        <div className="p-4 rounded-xl border border-cyan-500/30 bg-cyan-950/20 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-cyan-400 flex items-center gap-2">
              <BookOpen className="h-4 w-4" />
              Deterministic Topology Selection Rules
            </h3>
            {rulesLoading && <RefreshCw className="h-3.5 w-3.5 animate-spin text-cyan-400" />}
          </div>

          {rules ? (
            <div className="grid grid-cols-1 md:grid-cols-4 gap-3 text-xs">
              <div className="p-3 rounded-lg bg-slate-900/80 border border-slate-800">
                <span className="font-semibold text-blue-400 block mb-1">Hierarchical 3-Tier</span>
                <p className="text-slate-300 text-[11px] leading-relaxed mb-2">
                  Applied for single-site and campus scenarios. Core for switching, Distribution for policy, Access for endpoint security.
                </p>
              </div>

              <div className="p-3 rounded-lg bg-slate-900/80 border border-slate-800">
                <span className="font-semibold text-emerald-400 block mb-1">Full Mesh WAN</span>
                <p className="text-slate-300 text-[11px] leading-relaxed mb-2">
                  Applied for &le; 4 sites with Mission-Critical resiliency and &le; 40km reach. Formula: Links = N*(N-1)/2. Direct zero-hop latency.
                </p>
              </div>

              <div className="p-3 rounded-lg bg-slate-900/80 border border-slate-800">
                <span className="font-semibold text-cyan-400 block mb-1">Dual-Homed Star / Mesh</span>
                <p className="text-slate-300 text-[11px] leading-relaxed mb-2">
                  Applied for distributed multi-site with High/Mission-Critical resiliency. Primary & Secondary Hub HA pair with dual-homed circuits.
                </p>
              </div>

              <div className="p-3 rounded-lg bg-slate-900/80 border border-slate-800">
                <span className="font-semibold text-slate-400 block mb-1">Hub-and-Spoke</span>
                <p className="text-slate-300 text-[11px] leading-relaxed mb-2">
                  Applied for Standard resiliency. Cost-effective single-homed circuits centralized through headquarters hub.
                </p>
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-400">Loading rules criteria from backend...</p>
          )}
        </div>
      )}

      {/* Main Grid: Form (Left) & Results (Right) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Form Column */}
        <form onSubmit={handleSubmit} className="lg:col-span-5 space-y-4">
          <div className="p-5 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur-sm space-y-4">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Topology Synthesis Parameters
            </h2>

            {/* Network Name */}
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">
                Network Identifier <span className="text-red-400">*</span>
              </label>
              <input
                type="text"
                value={form.network_name}
                onChange={(e) => handleInputChange('network_name', e.target.value)}
                required
                className="w-full px-3 py-2 text-xs bg-slate-950 border border-slate-800 rounded-lg text-slate-200 focus:outline-none focus:border-cyan-500 font-mono"
              />
              {fieldErrors?.['network_name'] && (
                <p className="mt-1 text-[11px] text-red-400">{fieldErrors['network_name'][0]}</p>
              )}
            </div>

            {/* Scenario Archetype */}
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">
                Scenario Type <span className="text-red-400">*</span>
              </label>
              <select
                value={form.scenario_type}
                onChange={(e) => handleInputChange('scenario_type', e.target.value as any)}
                className="w-full px-3 py-2 text-xs bg-slate-950 border border-slate-800 rounded-lg text-slate-200 focus:outline-none focus:border-cyan-500"
              >
                <option value="campus_lan">Campus LAN (Hierarchical 3-Tier)</option>
                <option value="metro_man">Metro MAN (Low Latency Mesh / Ring)</option>
                <option value="global_wan">Global WAN (Dual-Homed Star / Partial Mesh)</option>
                <option value="branch_office">Branch Office (Hub-and-Spoke)</option>
                <option value="custom">Custom Parameters</option>
              </select>
            </div>

            {/* Sites Count & Endpoints Count Grid */}
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">
                  Sites Count <span className="text-red-400">*</span>
                </label>
                <input
                  type="number"
                  min="1"
                  step="1"
                  value={form.sites_count}
                  onChange={(e) => handleInputChange('sites_count', e.target.value)}
                  required
                  className="w-full px-3 py-2 text-xs bg-slate-950 border border-slate-800 rounded-lg text-slate-200 focus:outline-none focus:border-cyan-500 font-mono"
                />
                {fieldErrors?.['sites_count'] && (
                  <p className="mt-1 text-[11px] text-red-400">{fieldErrors['sites_count'][0]}</p>
                )}
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">
                  Endpoints Count <span className="text-slate-500">(Optional)</span>
                </label>
                <input
                  type="number"
                  min="0"
                  step="1"
                  value={form.endpoints_count}
                  onChange={(e) => handleInputChange('endpoints_count', e.target.value)}
                  placeholder="e.g. 500"
                  className="w-full px-3 py-2 text-xs bg-slate-950 border border-slate-800 rounded-lg text-slate-200 focus:outline-none focus:border-cyan-500 font-mono"
                />
              </div>
            </div>

            {/* Resiliency & Required Bandwidth Grid */}
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">
                  Resiliency Level <span className="text-red-400">*</span>
                </label>
                <select
                  value={form.resiliency_level}
                  onChange={(e) => handleInputChange('resiliency_level', e.target.value as any)}
                  className="w-full px-3 py-2 text-xs bg-slate-950 border border-slate-800 rounded-lg text-slate-200 focus:outline-none focus:border-cyan-500"
                >
                  <option value="standard">Standard (SPOF permitted)</option>
                  <option value="high">High (Core HA / Dual Hub)</option>
                  <option value="mission_critical">Mission-Critical (Zero SPOF)</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">
                  Bandwidth (Mbps)
                </label>
                <input
                  type="number"
                  min="1"
                  step="any"
                  value={form.required_bandwidth_mbps}
                  onChange={(e) => handleInputChange('required_bandwidth_mbps', e.target.value)}
                  placeholder="e.g. 1000 (1 Gbps)"
                  className="w-full px-3 py-2 text-xs bg-slate-950 border border-slate-800 rounded-lg text-slate-200 focus:outline-none focus:border-cyan-500 font-mono"
                />
                {fieldErrors?.['required_bandwidth_mbps'] && (
                  <p className="mt-1 text-[11px] text-red-400">{fieldErrors['required_bandwidth_mbps'][0]}</p>
                )}
              </div>
            </div>

            {/* Max Link Distance (Meters) */}
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">
                Max Link Distance (Meters)
              </label>
              <input
                type="number"
                min="0"
                step="any"
                value={form.max_link_distance_m}
                onChange={(e) => handleInputChange('max_link_distance_m', e.target.value)}
                placeholder="e.g. 35000 (35 km)"
                className="w-full px-3 py-2 text-xs bg-slate-950 border border-slate-800 rounded-lg text-slate-200 focus:outline-none focus:border-cyan-500 font-mono"
              />
            </div>

            {/* Cloud Connectivity Toggle */}
            <div className="pt-2 border-t border-slate-800/80 space-y-2">
              <label className="flex items-center gap-2 cursor-pointer text-xs font-medium text-slate-300 select-none">
                <input
                  type="checkbox"
                  checked={form.has_cloud_connectivity}
                  onChange={(e) => handleInputChange('has_cloud_connectivity', e.target.checked)}
                  className="rounded border-slate-700 text-cyan-600 focus:ring-cyan-500 h-4 w-4 bg-slate-950"
                />
                <Globe className="h-4 w-4 text-cyan-400" />
                <span>Attach Cloud Direct Peering Gateway (VGW)</span>
              </label>

              {form.has_cloud_connectivity && (
                <div className="pl-6 pt-1">
                  <input
                    type="text"
                    value={form.cloud_provider}
                    onChange={(e) => handleInputChange('cloud_provider', e.target.value)}
                    placeholder="Cloud Provider (e.g. AWS DirectConnect, Azure ExpressRoute)"
                    className="w-full px-3 py-1.5 text-xs bg-slate-950 border border-slate-800 rounded-lg text-slate-200 focus:outline-none focus:border-cyan-500"
                  />
                </div>
              )}
            </div>

            {/* Submit Button */}
            <button
              type="submit"
              disabled={loading}
              className="w-full mt-2 inline-flex items-center justify-center gap-2 px-4 py-2.5 bg-cyan-600 hover:bg-cyan-500 text-white rounded-lg text-xs font-semibold shadow-md shadow-cyan-500/20 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {loading ? (
                <>
                  <RefreshCw className="h-4 w-4 animate-spin" />
                  <span>Synthesizing Topology Graph...</span>
                </>
              ) : (
                <>
                  <Play className="h-4 w-4 fill-current" />
                  <span>Recommend Topology</span>
                </>
              )}
            </button>
          </div>
        </form>

        {/* Results Column */}
        <div className="lg:col-span-7 space-y-4">
          {/* Error Banner */}
          {apiError && (
            <div className="p-4 rounded-xl border border-red-500/30 bg-red-950/20 text-red-300 text-xs flex items-start gap-3">
              <XCircle className="h-4 w-4 text-red-400 shrink-0 mt-0.5" />
              <div className="space-y-1">
                <span className="font-semibold block">Topology Generation Error</span>
                <p>{apiError}</p>
                {fieldErrors && Object.keys(fieldErrors).length > 0 && (
                  <ul className="list-disc pl-4 text-[11px] text-red-400 space-y-0.5 mt-2">
                    {Object.entries(fieldErrors).map(([f, msgs]) => (
                      <li key={f}>{msgs.join(', ')}</li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          )}

          {/* Loading Placeholder */}
          {loading && (
            <div className="p-12 rounded-xl border border-slate-800 bg-slate-900/40 text-center space-y-3">
              <RefreshCw className="h-8 w-8 text-cyan-400 animate-spin mx-auto" />
              <h3 className="text-sm font-semibold text-white">Synthesizing Topology Graph & Link Matrix</h3>
              <p className="text-xs text-slate-400 max-w-md mx-auto">
                Running bridge cut simulation and articulation-point analysis to verify failure survival...
              </p>
            </div>
          )}

          {/* Empty State */}
          {!loading && !result && !apiError && (
            <div className="p-12 rounded-xl border border-dashed border-slate-800 bg-slate-900/20 text-center space-y-3">
              <Network className="h-10 w-10 text-slate-600 mx-auto" />
              <h3 className="text-sm font-semibold text-slate-300">No Topology Generated Yet</h3>
              <p className="text-xs text-slate-500 max-w-sm mx-auto">
                Specify your site scale and resiliency constraints on the left and click "Recommend Topology" to generate the network layout.
              </p>
            </div>
          )}

          {/* Result Content */}
          {result && (
            <div className="space-y-4">
              {/* Architecture Hero Card */}
              <div className="p-5 rounded-xl border border-slate-800 bg-slate-900/70 shadow-sm space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-mono text-slate-400">Topology Classification</span>
                  <span className="px-2.5 py-1 text-xs font-bold rounded-full border bg-cyan-500/15 text-cyan-300 border-cyan-500/30 uppercase">
                    {result.topology_type.replace(/_/g, ' ')}
                  </span>
                </div>

                <div className="flex items-center gap-4 text-xs pt-1">
                  <div className="flex items-center gap-1.5 text-slate-300">
                    <Server className="h-4 w-4 text-cyan-400" />
                    <span><strong>{result.total_nodes_count}</strong> Logical Devices</span>
                  </div>
                  <div className="flex items-center gap-1.5 text-slate-300">
                    <Wifi className="h-4 w-4 text-blue-400" />
                    <span><strong>{result.total_connections_count}</strong> Point-to-Point Links</span>
                  </div>
                </div>

                {/* Fault Tolerance & Redundancy Banner */}
                <div className={`p-3 rounded-lg border flex items-start gap-3 text-xs ${
                  result.redundancy_characteristics.is_fault_tolerant
                    ? 'bg-emerald-950/20 border-emerald-500/30 text-emerald-300'
                    : 'bg-amber-950/20 border-amber-500/30 text-amber-300'
                }`}>
                  {result.redundancy_characteristics.is_fault_tolerant ? (
                    <ShieldCheck className="h-5 w-5 text-emerald-400 shrink-0 mt-0.5" />
                  ) : (
                    <ShieldAlert className="h-5 w-5 text-amber-400 shrink-0 mt-0.5" />
                  )}
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-sm">
                        {result.redundancy_characteristics.is_fault_tolerant
                          ? 'Fully Fault-Tolerant (Survives Single Link/Node Cut)'
                          : 'Single Points of Failure Present'}
                      </span>
                      <span className="px-1.5 py-0.2 text-[10px] rounded font-mono uppercase bg-slate-950/60 border border-slate-700">
                        {result.redundancy_characteristics.resiliency_level}
                      </span>
                    </div>

                    <p className="text-[11px] leading-relaxed opacity-90">
                      {result.redundancy_characteristics.failover_description}
                    </p>

                    {result.redundancy_characteristics.spof_nodes.length > 0 && (
                      <div className="pt-1 flex items-center gap-1.5 flex-wrap">
                        <span className="text-[11px] font-semibold text-amber-400">
                          SPOF Nodes ({result.redundancy_characteristics.single_points_of_failure_count}):
                        </span>
                        {result.redundancy_characteristics.spof_nodes.map((n) => (
                          <span key={n} className="px-1.5 py-0.5 bg-amber-950/80 border border-amber-800 text-amber-200 rounded font-mono text-[10px]">
                            {n}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              </div>

              {/* Visual Topology Diagram (SVG) */}
              <div className="p-4 rounded-xl border border-slate-800 bg-slate-950 space-y-2">
                <div className="flex items-center justify-between pb-2 border-b border-slate-800">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-2">
                    <Layers className="h-4 w-4 text-cyan-400" />
                    Synthesized Topology Graph Layout
                  </h3>
                  <span className="text-[10px] text-slate-500 font-mono">Click a device node to inspect</span>
                </div>

                <div className="relative w-full overflow-x-auto bg-slate-950 rounded-lg">
                  <svg
                    viewBox="0 0 640 360"
                    className="w-full h-auto min-w-[500px]"
                    style={{ maxHeight: '380px' }}
                  >
                    {/* Render Links */}
                    {result.logical_connections.map((conn) => {
                      const src = nodePositions[conn.source_node];
                      const tgt = nodePositions[conn.target_node];
                      if (!src || !tgt) return null;

                      const isSelected = selectedNodeId === conn.source_node || selectedNodeId === conn.target_node;
                      const strokeColor = conn.is_redundant ? '#38bdf8' : '#0284c7';
                      const strokeDash = conn.link_role === 'secondary' ? '4 4' : 'none';

                      return (
                        <g key={conn.connection_id}>
                          <line
                            x1={src.x}
                            y1={src.y}
                            x2={tgt.x}
                            y2={tgt.y}
                            stroke={strokeColor}
                            strokeWidth={isSelected ? 3 : 1.5}
                            strokeDasharray={strokeDash}
                            opacity={selectedNodeId ? (isSelected ? 1 : 0.25) : 0.75}
                            className="transition-all"
                          />
                          {/* Midpoint Bandwidth Label */}
                          <rect
                            x={(src.x + tgt.x) / 2 - 24}
                            y={(src.y + tgt.y) / 2 - 8}
                            width="48"
                            height="16"
                            rx="4"
                            fill="#0f172a"
                            stroke="#334155"
                            strokeWidth="0.5"
                            opacity={selectedNodeId ? (isSelected ? 1 : 0.2) : 0.9}
                          />
                          <text
                            x={(src.x + tgt.x) / 2}
                            y={(src.y + tgt.y) / 2 + 3}
                            textAnchor="middle"
                            fill="#94a3b8"
                            fontSize="8"
                            fontFamily="monospace"
                            opacity={selectedNodeId ? (isSelected ? 1 : 0.2) : 0.9}
                          >
                            {conn.bandwidth_capacity?.split(' ')[0] || '1G'}
                          </text>
                        </g>
                      );
                    })}

                    {/* Render Nodes */}
                    {Object.values(nodePositions).map(({ x, y, node }) => {
                      const isSelected = selectedNodeId === node.node_id;
                      const isSpof = result.redundancy_characteristics.spof_nodes.includes(node.node_id);

                      let fillColor = '#1e293b';
                      let strokeColor = '#3b82f6';
                      if (node.tier === 'core') {
                        fillColor = '#1e3a8a';
                        strokeColor = '#60a5fa';
                      } else if (node.tier === 'distribution') {
                        fillColor = '#064e3b';
                        strokeColor = '#34d399';
                      } else if (node.tier === 'cloud') {
                        fillColor = '#581c87';
                        strokeColor = '#c084fc';
                      }

                      if (isSpof) {
                        strokeColor = '#f59e0b';
                      }

                      return (
                        <g
                          key={node.node_id}
                          onClick={() => setSelectedNodeId(isSelected ? null : node.node_id)}
                          className="cursor-pointer group"
                        >
                          <circle
                            cx={x}
                            y={y}
                            r={isSelected ? 18 : 14}
                            fill={fillColor}
                            stroke={strokeColor}
                            strokeWidth={isSelected ? 3 : 2}
                            className="transition-all"
                          />
                          <text
                            x={x}
                            y={y + 26}
                            textAnchor="middle"
                            fill="#f8fafc"
                            fontSize="9"
                            fontWeight="bold"
                            fontFamily="monospace"
                          >
                            {node.node_id}
                          </text>
                          <text
                            x={x}
                            y={y + 36}
                            textAnchor="middle"
                            fill="#94a3b8"
                            fontSize="8"
                          >
                            {node.tier}
                          </text>
                        </g>
                      );
                    })}
                  </svg>
                </div>
              </div>

              {/* Warnings and Assumptions */}
              {result.warnings.length > 0 && (
                <div className="p-3.5 rounded-xl border border-amber-500/30 bg-amber-950/20 text-xs text-amber-200 space-y-1">
                  <div className="font-semibold flex items-center gap-2 text-amber-400">
                    <AlertTriangle className="h-4 w-4" />
                    <span>Topology Warnings</span>
                  </div>
                  <ul className="list-disc pl-5 text-[11px] text-amber-300 space-y-1">
                    {result.warnings.map((w, i) => (
                      <li key={i}>{w}</li>
                    ))}
                  </ul>
                </div>
              )}

              {result.assumptions.length > 0 && (
                <div className="p-3.5 rounded-xl border border-cyan-500/20 bg-cyan-950/15 text-xs text-cyan-200 space-y-1">
                  <div className="font-semibold flex items-center gap-2 text-cyan-400">
                    <HelpCircle className="h-4 w-4" />
                    <span>Capacity & Sizing Assumptions</span>
                  </div>
                  <ul className="list-disc pl-5 text-[11px] text-cyan-300 space-y-1">
                    {result.assumptions.map((a, i) => (
                      <li key={i}>{a}</li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Devices Table */}
              <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-2">
                    <Server className="h-4 w-4 text-cyan-400" />
                    Synthesized Devices & Roles ({result.logical_nodes.length})
                  </h3>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead>
                      <tr className="border-b border-slate-800 text-slate-400 text-[11px]">
                        <th className="py-2 px-3">Device ID</th>
                        <th className="py-2 px-3">Title / Device Name</th>
                        <th className="py-2 px-3">Role</th>
                        <th className="py-2 px-3">Tier</th>
                        <th className="py-2 px-3">Redundancy Group</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60 text-slate-300">
                      {result.logical_nodes.map((node) => {
                        const isSpof = result.redundancy_characteristics.spof_nodes.includes(node.node_id);
                        return (
                          <tr
                            key={node.node_id}
                            className={`hover:bg-slate-800/40 transition-colors ${
                              selectedNodeId === node.node_id ? 'bg-cyan-950/30' : ''
                            }`}
                          >
                            <td className="py-2 px-3 font-mono font-medium text-white flex items-center gap-2">
                              <span>{node.node_id}</span>
                              {isSpof && (
                                <span className="px-1.5 py-0.2 text-[9px] bg-amber-500/20 text-amber-300 border border-amber-500/30 rounded font-sans">
                                  SPOF
                                </span>
                              )}
                            </td>
                            <td className="py-2 px-3">{node.name}</td>
                            <td className="py-2 px-3 font-mono text-[11px] text-cyan-400">{node.role}</td>
                            <td className="py-2 px-3 uppercase text-[10px] font-mono text-slate-400">{node.tier}</td>
                            <td className="py-2 px-3 text-slate-400 font-mono text-[11px]">
                              {node.redundancy_group || 'None'}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Connections Table */}
              <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-2">
                    <Wifi className="h-4 w-4 text-blue-400" />
                    Logical Point-to-Point Links ({result.logical_connections.length})
                  </h3>
                </div>

                <div className="overflow-x-auto max-h-72">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead className="sticky top-0 bg-slate-900">
                      <tr className="border-b border-slate-800 text-slate-400 text-[11px]">
                        <th className="py-2 px-3">Link ID</th>
                        <th className="py-2 px-3">Endpoints</th>
                        <th className="py-2 px-3">Type</th>
                        <th className="py-2 px-3">Role</th>
                        <th className="py-2 px-3">Bandwidth</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60 text-slate-300">
                      {result.logical_connections.map((conn) => (
                        <tr key={conn.connection_id} className="hover:bg-slate-800/40">
                          <td className="py-2 px-3 font-mono text-slate-400 text-[11px]">{conn.connection_id}</td>
                          <td className="py-2 px-3 font-mono font-medium text-slate-200">
                            {conn.source_node} <span className="text-slate-500">&harr;</span> {conn.target_node}
                          </td>
                          <td className="py-2 px-3 text-[11px] text-slate-400">{conn.connection_type.replace(/_/g, ' ')}</td>
                          <td className="py-2 px-3">
                            <span className={`px-1.5 py-0.5 rounded text-[10px] uppercase font-mono ${
                              conn.link_role === 'primary' ? 'bg-blue-950 text-blue-300 border border-blue-800/50' : 'bg-slate-800 text-slate-400'
                            }`}>
                              {conn.link_role}
                            </span>
                          </td>
                          <td className="py-2 px-3 font-mono font-semibold text-cyan-300">
                            {conn.bandwidth_capacity || '1 Gbps'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Rationale and Trade-offs */}
              <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 space-y-3">
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-1">
                    Design Rationale
                  </h3>
                  <p className="text-xs text-slate-300 leading-relaxed">
                    {result.rationale}
                  </p>
                </div>

                {result.trade_offs.length > 0 && (
                  <div className="pt-3 border-t border-slate-800">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                      Architectural Trade-offs & Limitations
                    </h3>
                    <ul className="space-y-1.5 text-xs text-slate-400">
                      {result.trade_offs.map((t, idx) => (
                        <li key={idx} className="flex items-start gap-2">
                          <span className="text-slate-500 font-bold">•</span>
                          <span>{t}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
