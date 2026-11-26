import React, { useState } from 'react';
import {
  Route,
  Play,
  RotateCcw,
  BookOpen,
  AlertTriangle,
  XCircle,
  RefreshCw,
  Globe,
  Share2,
  Layers,
  Shield,
  HelpCircle,
  Plus,
  Trash2,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import {
  recommendRouting,
  fetchRoutingRules,
  type RoutingRecommendationPayload,
  type RoutingRecommendationResult,
  type ExternalASPayload,
  type RoutingRulesResponse,
} from '../../api/client';

export interface ExternalASRow {
  id: string;
  asn: string;
  name: string;
  peering_type: string;
}

export interface RoutingFormState {
  network_name: string;
  scenario_type: 'campus_lan' | 'metro_man' | 'global_wan' | 'custom' | 'branch_office';
  sites_count: string;
  subnets_count: string;
  resiliency_level: 'standard' | 'high' | 'mission_critical';
  has_cloud_connectivity: boolean;
  cloud_provider: string;
  local_asn: string;
  external_as_list: ExternalASRow[];
  explicit_routing_protocol: string;
  explicit_multi_area: string; // 'auto', 'true', 'false'
}

const DEFAULT_FORM: RoutingFormState = {
  network_name: 'Metro Enterprise Core',
  scenario_type: 'metro_man',
  sites_count: '3',
  subnets_count: '24',
  resiliency_level: 'high',
  has_cloud_connectivity: false,
  cloud_provider: '',
  local_asn: '',
  external_as_list: [],
  explicit_routing_protocol: '',
  explicit_multi_area: 'auto',
};

export interface RoutingPageProps {
  initialForm?: Partial<RoutingFormState>;
  initialResult?: RoutingRecommendationResult | null;
}

export const RoutingPage: React.FC<RoutingPageProps> = ({ initialForm, initialResult }) => {
  const [form, setForm] = useState<RoutingFormState>({ ...DEFAULT_FORM, ...initialForm });
  const [result, setResult] = useState<RoutingRecommendationResult | null>(initialResult || null);
  const [loading, setLoading] = useState<boolean>(false);
  const [apiError, setApiError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string[]> | null>(null);

  // Rules inspection
  const [rules, setRules] = useState<RoutingRulesResponse | null>(null);
  const [showRules, setShowRules] = useState<boolean>(false);
  const [rulesLoading, setRulesLoading] = useState<boolean>(false);

  // Advanced inputs expander
  const [showAdvanced, setShowAdvanced] = useState<boolean>(false);

  // Load rules when requested
  const handleToggleRules = async () => {
    if (showRules) {
      setShowRules(false);
      return;
    }
    setShowRules(true);
    if (!rules) {
      setRulesLoading(true);
      try {
        const data = await fetchRoutingRules();
        setRules(data);
      } catch (err: any) {
        setApiError(err.message || 'Failed to fetch routing rules');
      } finally {
        setRulesLoading(false);
      }
    }
  };

  const handleInputChange = <K extends keyof RoutingFormState>(field: K, value: RoutingFormState[K]) => {
    setForm((prev) => ({ ...prev, [field]: value }));
    setResult(null); // Clear stale results when inputs change
    setApiError(null);
    setFieldErrors(null);
  };

  const handleAddExternalAS = () => {
    setForm((prev) => ({
      ...prev,
      external_as_list: [
        ...prev.external_as_list,
        { id: String(Date.now()), asn: '65100', name: 'Partner Transit', peering_type: 'isp_transit' },
      ],
    }));
    setResult(null);
  };

  const handleRemoveExternalAS = (id: string) => {
    setForm((prev) => ({
      ...prev,
      external_as_list: prev.external_as_list.filter((item) => item.id !== id),
    }));
    setResult(null);
  };

  const handleUpdateExternalAS = (id: string, field: 'asn' | 'name' | 'peering_type', value: string) => {
    setForm((prev) => ({
      ...prev,
      external_as_list: prev.external_as_list.map((item) =>
        item.id === id ? { ...item, [field]: value } : item
      ),
    }));
    setResult(null);
  };

  const handleReset = () => {
    setForm(DEFAULT_FORM);
    setResult(null);
    setApiError(null);
    setFieldErrors(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setApiError(null);
    setFieldErrors(null);
    setResult(null); // Clear previous results upon request start

    const sitesCountParsed = parseInt(form.sites_count.trim(), 10);
    const subnetsCountParsed = form.subnets_count.trim() ? parseInt(form.subnets_count.trim(), 10) : undefined;
    const localAsnParsed = form.local_asn.trim() ? parseInt(form.local_asn.trim(), 10) : undefined;

    const extAsPayloads: ExternalASPayload[] = [];
    for (const item of form.external_as_list) {
      if (item.name.trim() && item.asn.trim()) {
        extAsPayloads.push({
          asn: parseInt(item.asn.trim(), 10),
          name: item.name.trim(),
          peering_type: item.peering_type || 'isp_transit',
        });
      }
    }

    const payload: RoutingRecommendationPayload = {
      network_name: form.network_name.trim(),
      scenario_type: form.scenario_type,
      sites_count: isNaN(sitesCountParsed) ? (form.sites_count as any) : sitesCountParsed,
      subnets_count: subnetsCountParsed,
      resiliency_level: form.resiliency_level,
      has_cloud_connectivity: form.has_cloud_connectivity,
      cloud_provider: form.has_cloud_connectivity && form.cloud_provider.trim() ? form.cloud_provider.trim() : undefined,
      local_asn: localAsnParsed,
      external_autonomous_systems: extAsPayloads,
      explicit_routing_protocol: form.explicit_routing_protocol.trim() ? form.explicit_routing_protocol.trim() : undefined,
      explicit_multi_area: form.explicit_multi_area === 'true' ? true : form.explicit_multi_area === 'false' ? false : undefined,
    };

    try {
      const data = await recommendRouting(payload);
      setResult(data);
    } catch (err: any) {
      setApiError(err.message || 'Routing recommendation request failed');
      if (err.fieldErrors) {
        setFieldErrors(err.fieldErrors);
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 pb-5 border-b border-slate-800">
        <div>
          <div className="flex items-center gap-2">
            <div className="p-2 rounded-lg bg-blue-500/10 border border-blue-500/20 text-blue-400">
              <Route className="h-5 w-5" />
            </div>
            <h1 className="text-xl font-bold tracking-tight text-white">Routing Architecture Engine</h1>
            <span className="px-2 py-0.5 text-[11px] font-medium rounded-full bg-blue-500/15 text-blue-300 border border-blue-500/30 font-mono">
              Phase 6
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Deterministic, rule-based OSPF area segmentation, ABR identification, and hybrid eBGP border architecture.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={handleToggleRules}
            className={`inline-flex items-center gap-2 px-3 py-1.5 text-xs font-medium rounded-lg border transition-all ${
              showRules
                ? 'bg-blue-600/20 text-blue-300 border-blue-500/40'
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

      {/* Rules Drawer / Accordion */}
      {showRules && (
        <div className="p-4 rounded-xl border border-blue-500/30 bg-blue-950/20 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-blue-400 flex items-center gap-2">
              <BookOpen className="h-4 w-4" />
              Authoritative Routing Decision Rules (RFC 2328 / RFC 4271)
            </h3>
            {rulesLoading && <RefreshCw className="h-3.5 w-3.5 animate-spin text-blue-400" />}
          </div>

          {rules ? (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
              <div className="p-3 rounded-lg bg-slate-900/80 border border-slate-800">
                <span className="font-semibold text-emerald-400 block mb-1">Single-Area OSPF Area 0</span>
                <p className="text-slate-300 text-[11px] leading-relaxed mb-2">
                  Applied when site count is 1 or subnets &lt; 50. All routers maintain an identical LSDB within Area 0 without ABR boundaries.
                </p>
                <span className="text-[10px] text-slate-400 font-mono block">
                  Threshold: {rules.criteria?.single_area_ospf?.subnet_threshold || '< 50 subnets'}
                </span>
              </div>

              <div className="p-3 rounded-lg bg-slate-900/80 border border-slate-800">
                <span className="font-semibold text-cyan-400 block mb-1">Multi-Area OSPF Hierarchy</span>
                <p className="text-slate-300 text-[11px] leading-relaxed mb-2">
                  Applied for &ge; 3 distributed sites or &ge; 50 subnets. Area 0 serves as backbone transit; regional standard areas contain SPF recalculations.
                </p>
                <span className="text-[10px] text-slate-400 font-mono block">
                  Threshold: {rules.criteria?.multi_area_ospf?.subnet_threshold || '>= 3 sites or >= 50 subnets'}
                </span>
              </div>

              <div className="p-3 rounded-lg bg-slate-900/80 border border-slate-800">
                <span className="font-semibold text-purple-400 block mb-1">Hybrid OSPF + eBGP</span>
                <p className="text-slate-300 text-[11px] leading-relaxed mb-2">
                  Triggered when external Autonomous Systems or Cloud VPC connections are defined. Internal OSPF routes are aggregated at ASBRs.
                </p>
                <span className="text-[10px] text-slate-400 font-mono block">
                  ASN Range: {rules.asn_specifications?.valid_range || '1 to 4,294,967,294'}
                </span>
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
              Scenario & Architectural Inputs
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
                className="w-full px-3 py-2 text-xs bg-slate-950 border border-slate-800 rounded-lg text-slate-200 focus:outline-none focus:border-blue-500 font-mono"
                placeholder="e.g. Enterprise-Core-Routing"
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
                className="w-full px-3 py-2 text-xs bg-slate-950 border border-slate-800 rounded-lg text-slate-200 focus:outline-none focus:border-blue-500"
              >
                <option value="campus_lan">Campus LAN (Multi-Building)</option>
                <option value="metro_man">Metro MAN (Inter-Site High Resiliency)</option>
                <option value="global_wan">Global WAN (Distributed Hierarchical)</option>
                <option value="branch_office">Branch Office (Hub-and-Spoke)</option>
                <option value="custom">Custom Topology</option>
              </select>
            </div>

            {/* Sites Count & Subnets Count Grid */}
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
                  className="w-full px-3 py-2 text-xs bg-slate-950 border border-slate-800 rounded-lg text-slate-200 focus:outline-none focus:border-blue-500 font-mono"
                />
                {fieldErrors?.['sites_count'] && (
                  <p className="mt-1 text-[11px] text-red-400">{fieldErrors['sites_count'][0]}</p>
                )}
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">
                  Total Subnets <span className="text-slate-500">(Optional)</span>
                </label>
                <input
                  type="number"
                  min="1"
                  step="1"
                  value={form.subnets_count}
                  onChange={(e) => handleInputChange('subnets_count', e.target.value)}
                  placeholder="e.g. 24"
                  className="w-full px-3 py-2 text-xs bg-slate-950 border border-slate-800 rounded-lg text-slate-200 focus:outline-none focus:border-blue-500 font-mono"
                />
              </div>
            </div>

            {/* Resiliency Level */}
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">
                Resiliency Tier
              </label>
              <select
                value={form.resiliency_level}
                onChange={(e) => handleInputChange('resiliency_level', e.target.value as any)}
                className="w-full px-3 py-2 text-xs bg-slate-950 border border-slate-800 rounded-lg text-slate-200 focus:outline-none focus:border-blue-500"
              >
                <option value="standard">Standard (Economical)</option>
                <option value="high">High (Redundant Links)</option>
                <option value="mission_critical">Mission-Critical (Zero SPOF)</option>
              </select>
            </div>

            {/* Cloud Connectivity Toggle */}
            <div className="pt-2 border-t border-slate-800/80 space-y-2">
              <label className="flex items-center gap-2 cursor-pointer text-xs font-medium text-slate-300 select-none">
                <input
                  type="checkbox"
                  checked={form.has_cloud_connectivity}
                  onChange={(e) => handleInputChange('has_cloud_connectivity', e.target.checked)}
                  className="rounded border-slate-700 text-blue-600 focus:ring-blue-500 h-4 w-4 bg-slate-950"
                />
                <Globe className="h-4 w-4 text-cyan-400" />
                <span>Interconnect with Public Cloud VPC (Triggers eBGP)</span>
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

            {/* Advanced Options Accordion */}
            <div className="pt-2 border-t border-slate-800/80">
              <button
                type="button"
                onClick={() => setShowAdvanced(!showAdvanced)}
                className="w-full flex items-center justify-between text-xs text-slate-400 hover:text-slate-200 py-1"
              >
                <span className="font-medium">External BGP & Explicit Constraints</span>
                {showAdvanced ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
              </button>

              {showAdvanced && (
                <div className="pt-3 space-y-3">
                  {/* Local ASN */}
                  <div>
                    <label className="block text-[11px] font-medium text-slate-400 mb-1">
                      Enterprise Local ASN (RFC 6793)
                    </label>
                    <input
                      type="number"
                      min="1"
                      max="4294967294"
                      value={form.local_asn}
                      onChange={(e) => handleInputChange('local_asn', e.target.value)}
                      placeholder="e.g. 64512 (Leave blank for illustrative placeholder)"
                      className="w-full px-3 py-1.5 text-xs bg-slate-950 border border-slate-800 rounded-lg text-slate-200 font-mono"
                    />
                  </div>

                  {/* Multi-Area Override */}
                  <div>
                    <label className="block text-[11px] font-medium text-slate-400 mb-1">
                      OSPF Area Segmentation Override
                    </label>
                    <select
                      value={form.explicit_multi_area}
                      onChange={(e) => handleInputChange('explicit_multi_area', e.target.value)}
                      className="w-full px-3 py-1.5 text-xs bg-slate-950 border border-slate-800 rounded-lg text-slate-200"
                    >
                      <option value="auto">Automatic (Engine 50-Subnet / 3-Site Heuristic)</option>
                      <option value="true">Force Multi-Area OSPF</option>
                      <option value="false">Force Single-Area Area 0</option>
                    </select>
                  </div>

                  {/* External AS Neighbors List */}
                  <div className="space-y-2 pt-1">
                    <div className="flex items-center justify-between">
                      <span className="text-[11px] font-medium text-slate-400">External BGP Peers</span>
                      <button
                        type="button"
                        onClick={handleAddExternalAS}
                        className="inline-flex items-center gap-1 text-[11px] text-blue-400 hover:text-blue-300"
                      >
                        <Plus className="h-3 w-3" /> Add Peer
                      </button>
                    </div>

                    {form.external_as_list.length === 0 ? (
                      <p className="text-[11px] text-slate-600 italic">No external BGP peers configured.</p>
                    ) : (
                      <div className="space-y-2">
                        {form.external_as_list.map((peer) => (
                          <div key={peer.id} className="flex items-center gap-2 bg-slate-950 p-2 rounded-lg border border-slate-800 text-xs">
                            <input
                              type="number"
                              placeholder="ASN"
                              value={peer.asn}
                              onChange={(e) => handleUpdateExternalAS(peer.id, 'asn', e.target.value)}
                              className="w-20 px-2 py-1 bg-slate-900 border border-slate-800 rounded text-slate-200 font-mono text-xs"
                            />
                            <input
                              type="text"
                              placeholder="Peer Name / ISP"
                              value={peer.name}
                              onChange={(e) => handleUpdateExternalAS(peer.id, 'name', e.target.value)}
                              className="flex-1 px-2 py-1 bg-slate-900 border border-slate-800 rounded text-slate-200 text-xs"
                            />
                            <button
                              type="button"
                              onClick={() => handleRemoveExternalAS(peer.id)}
                              className="text-slate-500 hover:text-red-400 p-1"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* Submit Button */}
            <button
              type="submit"
              disabled={loading}
              className="w-full mt-2 inline-flex items-center justify-center gap-2 px-4 py-2.5 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-xs font-semibold shadow-md shadow-blue-500/20 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {loading ? (
                <>
                  <RefreshCw className="h-4 w-4 animate-spin" />
                  <span>Synthesizing Routing Design...</span>
                </>
              ) : (
                <>
                  <Play className="h-4 w-4 fill-current" />
                  <span>Recommend Architecture</span>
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
                <span className="font-semibold block">Routing Recommendation Failed</span>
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
              <RefreshCw className="h-8 w-8 text-blue-400 animate-spin mx-auto" />
              <h3 className="text-sm font-semibold text-white">Evaluating Link-State Database & Border Policies</h3>
              <p className="text-xs text-slate-400 max-w-md mx-auto">
                Synthesizing Area 0 backbone transit, ABR router placement, and autonomous system border interfaces...
              </p>
            </div>
          )}

          {/* Empty State */}
          {!loading && !result && !apiError && (
            <div className="p-12 rounded-xl border border-dashed border-slate-800 bg-slate-900/20 text-center space-y-3">
              <Route className="h-10 w-10 text-slate-600 mx-auto" />
              <h3 className="text-sm font-semibold text-slate-300">No Routing Recommendation Generated Yet</h3>
              <p className="text-xs text-slate-500 max-w-sm mx-auto">
                Configure your scenario parameters on the left and click "Recommend Architecture" to run the deterministic engine.
              </p>
            </div>
          )}

          {/* Result Content */}
          {result && (
            <div className="space-y-4">
              {/* Architecture Hero Card */}
              <div className="p-5 rounded-xl border border-slate-800 bg-slate-900/70 shadow-sm space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-mono text-slate-400">Architecture Recommendation</span>
                  <span className={`px-2.5 py-1 text-xs font-bold rounded-full border ${
                    result.architecture_type === 'hybrid_ospf_ebgp'
                      ? 'bg-purple-500/15 text-purple-300 border-purple-500/30'
                      : result.is_multi_area
                      ? 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30'
                      : 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                  }`}>
                    {result.architecture_type.toUpperCase().replace(/_/g, ' ')}
                  </span>
                </div>

                <div className="text-lg font-bold text-white tracking-tight flex items-center gap-2">
                  <Share2 className="h-5 w-5 text-blue-400" />
                  <span>{result.primary_protocol}</span>
                </div>

                {/* Key Metric Chips */}
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-2 border-t border-slate-800 text-xs">
                  <div className="p-2 rounded bg-slate-950 border border-slate-800">
                    <span className="text-[10px] text-slate-500 block">Interior Protocol</span>
                    <span className="font-semibold text-slate-200">{result.interior_gateway_protocol || 'None'}</span>
                  </div>
                  <div className="p-2 rounded bg-slate-950 border border-slate-800">
                    <span className="text-[10px] text-slate-500 block">Exterior Protocol</span>
                    <span className="font-semibold text-slate-200">{result.exterior_gateway_protocol || 'None (IGP Only)'}</span>
                  </div>
                  <div className="p-2 rounded bg-slate-950 border border-slate-800">
                    <span className="text-[10px] text-slate-500 block">OSPF Hierarchy</span>
                    <span className="font-semibold text-slate-200">{result.is_multi_area ? 'Multi-Area' : 'Single Area 0'}</span>
                  </div>
                  <div className="p-2 rounded bg-slate-950 border border-slate-800">
                    <span className="text-[10px] text-slate-500 block">Total Areas</span>
                    <span className="font-semibold text-slate-200">{result.ospf_areas.length} Area(s)</span>
                  </div>
                </div>
              </div>

              {/* Warnings & Assumptions Alerts */}
              {result.warnings.length > 0 && (
                <div className="p-3.5 rounded-xl border border-amber-500/30 bg-amber-950/20 text-xs text-amber-200 space-y-1">
                  <div className="font-semibold flex items-center gap-2 text-amber-400">
                    <AlertTriangle className="h-4 w-4" />
                    <span>Engineering Advisories & Unconfirmed Parameters</span>
                  </div>
                  <ul className="list-disc pl-5 text-[11px] text-amber-300 space-y-1">
                    {result.warnings.map((w, i) => (
                      <li key={i}>{w}</li>
                    ))}
                  </ul>
                </div>
              )}

              {result.assumptions.length > 0 && (
                <div className="p-3.5 rounded-xl border border-blue-500/20 bg-blue-950/15 text-xs text-blue-200 space-y-1">
                  <div className="font-semibold flex items-center gap-2 text-blue-400">
                    <HelpCircle className="h-4 w-4" />
                    <span>Engine Design Assumptions</span>
                  </div>
                  <ul className="list-disc pl-5 text-[11px] text-blue-300 space-y-1">
                    {result.assumptions.map((a, i) => (
                      <li key={i}>{a}</li>
                    ))}
                  </ul>
                </div>
              )}

              {/* OSPF Area Segmentation Table */}
              <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-2">
                    <Layers className="h-4 w-4 text-cyan-400" />
                    OSPF Area Layout & Area Border Routers (ABRs)
                  </h3>
                  <span className="text-[11px] font-mono text-slate-400">{result.ospf_areas.length} Configured Areas</span>
                </div>

                <div className="space-y-3">
                  {result.ospf_areas.map((area) => (
                    <div
                      key={area.area_id}
                      className="p-3 rounded-lg border border-slate-800 bg-slate-950/70 space-y-2 text-xs"
                    >
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <span className={`px-2 py-0.5 font-mono font-bold rounded text-[11px] ${
                            area.is_backbone
                              ? 'bg-blue-600 text-white'
                              : 'bg-slate-800 text-slate-300'
                          }`}>
                            Area {area.area_id}
                          </span>
                          <span className="font-medium text-slate-200">{area.description}</span>
                        </div>
                        <span className="text-[10px] uppercase font-mono px-2 py-0.5 rounded bg-slate-900 text-slate-400 border border-slate-800">
                          {area.area_type}
                        </span>
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[11px] text-slate-400 pt-1">
                        <div>
                          <span className="text-slate-500 block">Assigned Sites:</span>
                          <span className="text-slate-300 font-medium">{area.assigned_sites.join(', ') || 'Enterprise Sites'}</span>
                        </div>
                        <div>
                          <span className="text-slate-500 block">Area Border Routers (ABRs):</span>
                          {area.abr_routers.length > 0 ? (
                            <div className="flex flex-wrap gap-1 mt-0.5">
                              {area.abr_routers.map((abr) => (
                                <span key={abr} className="px-1.5 py-0.5 bg-blue-950 text-blue-300 border border-blue-800/50 rounded font-mono text-[10px]">
                                  {abr}
                                </span>
                              ))}
                            </div>
                          ) : (
                            <span className="text-slate-500 italic">None (Backbone Area 0 Internal)</span>
                          )}
                        </div>
                      </div>

                      <p className="text-[11px] text-slate-400 italic pt-1 border-t border-slate-800/60 leading-relaxed">
                        {area.rationale}
                      </p>
                    </div>
                  ))}
                </div>
              </div>

              {/* Route Summarization Strategy Card */}
              {result.summarization_strategy && (
                <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 space-y-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-2">
                    <Shield className="h-4 w-4 text-emerald-400" />
                    Route Summarization & CIDR Aggregation
                  </h3>
                  <p className="text-xs text-slate-300 leading-relaxed">
                    {result.summarization_strategy}
                  </p>
                </div>
              )}

              {/* BGP Peering & Autonomous Domains (If Enabled) */}
              {result.bgp_design && result.bgp_design.bgp_enabled && (
                <div className="p-4 rounded-xl border border-purple-500/20 bg-purple-950/10 space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-purple-400 flex items-center gap-2">
                      <Globe className="h-4 w-4" />
                      Exterior BGP Peering (Local AS: {result.bgp_design.local_asn || 'Private Placeholder'})
                    </h3>
                    <span className="text-[11px] text-purple-300 font-mono">
                      {result.bgp_design.neighbors.length} Active Peer(s)
                    </span>
                  </div>

                  {/* Neighbors */}
                  <div className="space-y-2">
                    {result.bgp_design.neighbors.map((n, i) => (
                      <div key={i} className="p-2.5 rounded bg-slate-950 border border-slate-800 text-xs space-y-1">
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-slate-200">{n.peer_name}</span>
                          <span className="font-mono text-purple-300">ASN {n.remote_asn} ({n.peering_type.toUpperCase()})</span>
                        </div>
                        <p className="text-[11px] text-slate-400">{n.description}</p>
                        <div className="text-[10px] text-slate-500 font-mono pt-1">
                          Policy: {n.route_policy}
                        </div>
                      </div>
                    ))}
                  </div>

                  {/* Redistribution Policy */}
                  {result.bgp_design.redistribution_policy && (
                    <div className="p-2.5 rounded bg-slate-950/80 border border-slate-800/80 text-[11px] text-slate-300 space-y-1">
                      <span className="font-semibold text-slate-400 block">Redistribution & Loop Prevention:</span>
                      <p className="leading-relaxed">{result.bgp_design.redistribution_policy}</p>
                    </div>
                  )}
                </div>
              )}

              {/* Technical Justification & Dijkstra Explanation */}
              <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 space-y-3">
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-1">
                    Technical Justification
                  </h3>
                  <p className="text-xs text-slate-300 leading-relaxed">
                    {result.technical_justification}
                  </p>
                </div>

                <div className="pt-3 border-t border-slate-800">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-1">
                    Dijkstra SPF Link-State Operations (RFC 2328)
                  </h3>
                  <p className="text-xs text-slate-400 leading-relaxed">
                    {result.dijkstra_link_state_explanation}
                  </p>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
