import React, { useState } from 'react';
import {
  Terminal,
  Play,
  RotateCcw,
  BookOpen,
  Copy,
  Check,
  Download,
  AlertTriangle,
  XCircle,
  RefreshCw,
  Layers,
  Server,
  FileCode,
  Info,
} from 'lucide-react';
import {
  generateConfigs,
  fetchConfigRules,
  type ConfigGenerationPayload,
  type ConfigGenerationResult,
  type ConfigRulesResult,
  type LogicalNodeResult,
  type LogicalConnectionResult,
  type AllocatedSubnetResult,
  type RoutingRecommendationResult,
} from '../../api/client';

export interface ConfigFormState {
  network_name: string;
  scenario_type: 'campus_lan' | 'metro_man' | 'global_wan' | 'custom' | 'branch_office';
  ospf_process_id: number;
  enable_rstp: boolean;
  include_acl: boolean;
  domain_name: string;
  preset_choice: 'campus' | 'metro' | 'wan' | 'minimal';
}

const DEFAULT_FORM: ConfigFormState = {
  network_name: 'Campus Enterprise Core',
  scenario_type: 'campus_lan',
  ospf_process_id: 1,
  enable_rstp: true,
  include_acl: true,
  domain_name: 'netarchitect.internal',
  preset_choice: 'campus',
};

// Preset sample models reflecting actual engine outputs
const SAMPLE_CAMPUS_NODES: LogicalNodeResult[] = [
  { node_id: 'core-sw-01', name: 'Campus Core 01', role: 'core_router', site_id: 'site-campus', tier: 'core', redundancy_group: null },
  { node_id: 'dist-sw-1a', name: 'Dist Switch 1A', role: 'distribution_router', site_id: 'bldg-1', tier: 'distribution', redundancy_group: null },
  { node_id: 'acc-sw-1a', name: 'Access Switch 1A', role: 'access_switch', site_id: 'bldg-1', tier: 'access', redundancy_group: null },
];

const SAMPLE_CAMPUS_CONNS: LogicalConnectionResult[] = [
  { connection_id: 'link-dist1a-core1', source_node: 'dist-sw-1a', target_node: 'core-sw-01', connection_type: 'trunk_uplink', is_redundant: false, link_role: 'primary', bandwidth_capacity: '10 Gbps', rationale: 'Core uplink' },
  { connection_id: 'link-acc1a-dist1a', source_node: 'acc-sw-1a', target_node: 'dist-sw-1a', connection_type: 'trunk_uplink', is_redundant: false, link_role: 'primary', bandwidth_capacity: '1 Gbps', rationale: 'Access uplink' },
];

const SAMPLE_CAMPUS_SUBNETS: AllocatedSubnetResult[] = [
  { name: 'Engineering', required_hosts: 50, allocated_hosts: 62, total_addresses: 64, prefix_length: 26, subnet_mask: '255.255.255.192', wildcard_mask: '0.0.0.63', network_address: '10.10.1.0', broadcast_address: '10.10.1.63', first_usable_ip: '10.10.1.1', last_usable_ip: '10.10.1.62', usable_range: '10.10.1.1 - 10.10.1.62', gateway_ip: '10.10.1.1', efficiency_percentage: 80.65, rationale: 'Host pool' },
  { name: 'Corporate_Mgmt', required_hosts: 25, allocated_hosts: 30, total_addresses: 32, prefix_length: 27, subnet_mask: '255.255.255.224', wildcard_mask: '0.0.0.31', network_address: '10.10.1.64', broadcast_address: '10.10.1.95', first_usable_ip: '10.10.1.65', last_usable_ip: '10.10.1.94', usable_range: '10.10.1.65 - 10.10.1.94', gateway_ip: '10.10.1.65', efficiency_percentage: 83.33, rationale: 'Management subnet' },
];

const SAMPLE_WAN_NODES: LogicalNodeResult[] = [
  { node_id: 'rtr-hq-core', name: 'HQ WAN Core Router', role: 'core_router', site_id: 'hq', tier: 'core', redundancy_group: null },
  { node_id: 'rtr-branch-abr', name: 'Branch 1 ABR Edge', role: 'abr_router', site_id: 'branch1', tier: 'wan_edge', redundancy_group: null },
  { node_id: 'rtr-inet-border', name: 'Internet Border ASBR', role: 'border_router', site_id: 'hq', tier: 'core', redundancy_group: null },
];

const SAMPLE_WAN_CONNS: LogicalConnectionResult[] = [
  { connection_id: 'wan-mpls-1', source_node: 'rtr-hq-core', target_node: 'rtr-branch-abr', connection_type: 'wan_circuit', is_redundant: false, link_role: 'primary', bandwidth_capacity: '1 Gbps', rationale: 'Carrier MPLS' },
  { connection_id: 'wan-inet-1', source_node: 'rtr-hq-core', target_node: 'rtr-inet-border', connection_type: 'inter_core_crosslink', is_redundant: false, link_role: 'primary', bandwidth_capacity: '10 Gbps', rationale: 'DMZ Core Interconnect' },
];

const SAMPLE_WAN_ROUTING: RoutingRecommendationResult = {
  architecture_type: 'multi_area_ospf',
  primary_protocol: 'OSPFv2 + eBGP Transit',
  interior_gateway_protocol: 'OSPFv2',
  exterior_gateway_protocol: 'eBGP',
  is_multi_area: true,
  ospf_areas: [
    { area_id: '0', area_type: 'backbone', description: 'Backbone Area 0', is_backbone: true, assigned_sites: ['hq'], abr_routers: ['rtr-branch-abr'], summary_routes: ['10.0.0.0/16'], rationale: 'Core backbone' },
    { area_id: '1', area_type: 'standard', description: 'Branch Area 1', is_backbone: false, assigned_sites: ['branch1'], abr_routers: ['rtr-branch-abr'], summary_routes: ['10.1.0.0/16'], rationale: 'Regional branch area' },
  ],
  bgp_design: {
    bgp_enabled: true,
    local_asn: 65001,
    bgp_type: 'ebgp',
    neighbors: [
      { peer_name: 'Tier-1-Transit', remote_asn: 7018, peering_type: 'ebgp', peer_ip: null, description: 'Primary ISP', route_policy: 'Default route inbound' },
    ],
    redistribution_policy: 'Mutual redistribution',
    rationale: 'External autonomous peering',
  },
  routing_domains: [],
  summarization_strategy: 'ABR area summary routes',
  technical_justification: 'Hierarchical multi-area WAN with eBGP exterior connectivity',
  dijkstra_link_state_explanation: 'SPF calculates shortest path trees within area boundaries.',
  assumptions: [],
  warnings: [],
};

export const ConfigPage: React.FC = () => {
  const [form, setForm] = useState<ConfigFormState>(DEFAULT_FORM);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ConfigGenerationResult | null>(null);
  const [activeDeviceId, setActiveDeviceId] = useState<string>('');
  const [copied, setCopied] = useState<boolean>(false);

  // Rules Drawer State
  const [showRules, setShowRules] = useState<boolean>(false);
  const [rulesLoading, setRulesLoading] = useState<boolean>(false);
  const [rulesData, setRulesData] = useState<ConfigRulesResult | null>(null);

  const handlePresetChange = (preset: 'campus' | 'metro' | 'wan' | 'minimal') => {
    setResult(null);
    setError(null);
    if (preset === 'campus') {
      setForm({
        network_name: 'Campus LAN Enterprise',
        scenario_type: 'campus_lan',
        ospf_process_id: 1,
        enable_rstp: true,
        include_acl: true,
        domain_name: 'netarchitect.internal',
        preset_choice: 'campus',
      });
    } else if (preset === 'wan') {
      setForm({
        network_name: 'Global WAN Multi-Area',
        scenario_type: 'global_wan',
        ospf_process_id: 10,
        enable_rstp: false,
        include_acl: true,
        domain_name: 'corp.wan.internal',
        preset_choice: 'wan',
      });
    } else if (preset === 'metro') {
      setForm({
        network_name: 'Metro MAN Ring',
        scenario_type: 'metro_man',
        ospf_process_id: 5,
        enable_rstp: true,
        include_acl: true,
        domain_name: 'metro.internal',
        preset_choice: 'metro',
      });
    } else {
      setForm({
        network_name: 'Minimal Test Network',
        scenario_type: 'custom',
        ospf_process_id: 1,
        enable_rstp: false,
        include_acl: false,
        domain_name: 'test.local',
        preset_choice: 'minimal',
      });
    }
  };

  const handleInputChange = (field: keyof ConfigFormState, value: any) => {
    setForm((prev) => ({ ...prev, [field]: value }));
    setResult(null); // Clear stale results when form changes
    setError(null);
  };

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setResult(null);

    try {
      let devices = SAMPLE_CAMPUS_NODES;
      let connections = SAMPLE_CAMPUS_CONNS;
      let subnets = SAMPLE_CAMPUS_SUBNETS;
      let routing: RoutingRecommendationResult | undefined = undefined;

      if (form.preset_choice === 'wan') {
        devices = SAMPLE_WAN_NODES;
        connections = SAMPLE_WAN_CONNS;
        subnets = SAMPLE_CAMPUS_SUBNETS;
        routing = SAMPLE_WAN_ROUTING;
      } else if (form.preset_choice === 'minimal') {
        devices = [SAMPLE_CAMPUS_NODES[0]];
        connections = [];
        subnets = [];
      }

      const payload: ConfigGenerationPayload = {
        network_name: form.network_name,
        scenario_type: form.scenario_type,
        devices,
        connections,
        subnets,
        routing,
        ospf_process_id: Number(form.ospf_process_id),
        enable_rstp: form.enable_rstp,
        include_acl: form.include_acl,
        domain_name: form.domain_name,
      };

      const res = await generateConfigs(payload);
      setResult(res);
      if (res.device_configurations.length > 0) {
        setActiveDeviceId(res.device_configurations[0].device_id);
      }
    } catch (err: any) {
      setError(err?.message || 'Configuration synthesis failed. Ensure backend service is running.');
    } finally {
      setLoading(false);
    }
  };

  const handleReset = () => {
    setForm(DEFAULT_FORM);
    setResult(null);
    setError(null);
    setActiveDeviceId('');
  };

  const handleCopyConfig = (text: string) => {
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleDownloadFile = (filename: string, content: string) => {
    const element = document.createElement('a');
    const file = new Blob([content], { type: 'text/plain;charset=utf-8' });
    element.href = URL.createObjectURL(file);
    element.download = filename;
    document.body.appendChild(element);
    element.click();
    document.body.removeChild(element);
  };

  const handleDownloadAll = () => {
    if (!result) return;
    const combined = result.device_configurations
      .map((d) => `! =============================================================================\n! Device: ${d.hostname} (${d.role})\n! =============================================================================\n${d.raw_config}\n`)
      .join('\n\n');
    handleDownloadFile(`${result.network_name.replace(/[^a-zA-Z0-9_-]/g, '_')}_all_devices.cfg`, combined);
  };

  const loadRules = async () => {
    setShowRules(true);
    setRulesLoading(true);
    try {
      const data = await fetchConfigRules();
      setRulesData(data);
    } catch (err: any) {
      setError(err?.message || 'Failed to retrieve configuration synthesis rules');
    } finally {
      setRulesLoading(false);
    }
  };

  const activeDeviceConfig = result?.device_configurations.find((d) => d.device_id === activeDeviceId);

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6 text-slate-100">
      {/* Top Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800 pb-5">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2.5">
            <Terminal className="h-6 w-6 text-blue-500" />
            Cisco IOS Configuration Generator
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Deterministic Cisco IOS &amp; IOS-XE command synthesis derived directly from topology, VLSM subnets, and routing recommendations.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={loadRules}
            type="button"
            className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-medium text-slate-300 border border-slate-700 flex items-center gap-2 transition-colors"
          >
            <BookOpen className="h-3.5 w-3.5 text-blue-400" />
            Synthesis Rules &amp; Standards
          </button>
        </div>
      </div>

      {/* Rules Modal Drawer */}
      {showRules && (
        <div className="fixed inset-0 z-50 bg-slate-950/80 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-slate-900 border border-slate-800 rounded-xl max-w-3xl w-full p-6 space-y-4 shadow-2xl max-h-[85vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <div className="flex items-center gap-2">
                <BookOpen className="h-5 w-5 text-blue-400" />
                <h3 className="font-semibold text-white text-base">Cisco IOS Synthesis Criteria</h3>
              </div>
              <button
                onClick={() => setShowRules(false)}
                className="text-slate-400 hover:text-white text-sm"
              >
                ✕ Close
              </button>
            </div>

            {rulesLoading ? (
              <div className="flex items-center justify-center p-8 text-slate-400 gap-2">
                <RefreshCw className="h-4 w-4 animate-spin text-blue-400" />
                Loading authoritative Cisco IOS rules...
              </div>
            ) : rulesData ? (
              <div className="space-y-4 text-xs">
                <div className="p-3 bg-slate-950/60 rounded-lg border border-slate-800 space-y-1">
                  <div className="font-semibold text-slate-200">Engine Version: {rulesData.version}</div>
                  <div className="text-slate-400">Supported Roles: {rulesData.supported_roles.join(', ')}</div>
                </div>
                <div className="space-y-3">
                  {Object.entries(rulesData.ios_standards || {}).map(([key, value]: [string, any]) => (
                    <div key={key} className="p-3 bg-slate-950/40 rounded-lg border border-slate-800 space-y-1">
                      <div className="font-semibold text-blue-400 capitalize">{key.replace(/_/g, ' ')}</div>
                      <pre className="text-[11px] text-slate-300 font-mono overflow-x-auto whitespace-pre-wrap">
                        {typeof value === 'object' ? JSON.stringify(value, null, 2) : String(value)}
                      </pre>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <div className="text-xs text-rose-400">Unable to load rules from backend.</div>
            )}
          </div>
        </div>
      )}

      {/* Preset Selector Banner */}
      <div className="bg-slate-900/60 border border-slate-800/80 rounded-xl p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Layers className="h-4 w-4 text-blue-400" />
          <span className="text-xs font-semibold text-slate-200">Preset Scenario Pipelines:</span>
        </div>
        <div className="flex flex-wrap gap-2">
          {(['campus', 'metro', 'wan', 'minimal'] as const).map((preset) => (
            <button
              key={preset}
              onClick={() => handlePresetChange(preset)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${
                form.preset_choice === preset
                  ? 'bg-blue-600 text-white shadow-xs'
                  : 'bg-slate-800/70 hover:bg-slate-700 text-slate-300 border border-slate-700/60'
              }`}
            >
              {preset === 'campus' && 'Campus LAN (Multilayer Core)'}
              {preset === 'metro' && 'Metro MAN (Dual-Homed Ring)'}
              {preset === 'wan' && 'Global WAN (OSPF ABR + eBGP)'}
              {preset === 'minimal' && 'Minimal Core'}
            </button>
          ))}
        </div>
      </div>

      {/* Form Card */}
      <form onSubmit={handleGenerate} className="bg-slate-900/80 border border-slate-800 rounded-xl p-5 shadow-lg space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Network Title</label>
            <input
              type="text"
              value={form.network_name}
              onChange={(e) => handleInputChange('network_name', e.target.value)}
              required
              className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-white focus:outline-hidden focus:border-blue-500"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Architecture Archetype</label>
            <select
              value={form.scenario_type}
              onChange={(e) => handleInputChange('scenario_type', e.target.value as any)}
              className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-white focus:outline-hidden focus:border-blue-500"
            >
              <option value="campus_lan">Campus LAN</option>
              <option value="metro_man">Metro MAN</option>
              <option value="global_wan">Global WAN</option>
              <option value="custom">Custom Lab</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">OSPF Process ID</label>
            <input
              type="number"
              min={1}
              max={65535}
              value={form.ospf_process_id}
              onChange={(e) => handleInputChange('ospf_process_id', parseInt(e.target.value) || 1)}
              required
              className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-white focus:outline-hidden focus:border-blue-500"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-2 border-t border-slate-800/60">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Domain Name (SSH)</label>
            <input
              type="text"
              value={form.domain_name}
              onChange={(e) => handleInputChange('domain_name', e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-white focus:outline-hidden focus:border-blue-500"
            />
          </div>

          <div className="flex items-center gap-6 md:col-span-2 pt-4">
            <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={form.enable_rstp}
                onChange={(e) => handleInputChange('enable_rstp', e.target.checked)}
                className="rounded-sm bg-slate-950 border-slate-700 text-blue-600 focus:ring-0"
              />
              Enable IEEE 802.1w Rapid-PVST+ (Switches Only)
            </label>

            <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={form.include_acl}
                onChange={(e) => handleInputChange('include_acl', e.target.checked)}
                className="rounded-sm bg-slate-950 border-slate-700 text-blue-600 focus:ring-0"
              />
              Generate Management VTY ACL
            </label>
          </div>
        </div>

        <div className="flex items-center justify-between pt-3 border-t border-slate-800/80">
          <div className="text-[11px] text-slate-400 flex items-center gap-1.5">
            <Info className="h-3.5 w-3.5 text-blue-400" />
            Synthesizes device stanzas using verified topology, VLSM subnets, and routing parameters.
          </div>
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={handleReset}
              className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-300 flex items-center gap-1.5 transition-colors"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Reset Form
            </button>
            <button
              type="submit"
              disabled={loading}
              className="px-4 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-xs font-semibold text-white flex items-center gap-2 shadow-xs transition-colors disabled:opacity-50"
            >
              {loading ? (
                <>
                  <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                  Generating CLI Stanzas...
                </>
              ) : (
                <>
                  <Play className="h-3.5 w-3.5 fill-current" />
                  Generate Device Configurations
                </>
              )}
            </button>
          </div>
        </div>
      </form>

      {/* Error Banner */}
      {error && (
        <div className="bg-rose-950/40 border border-rose-800/60 rounded-xl p-4 flex items-start gap-3 text-xs text-rose-200">
          <XCircle className="h-5 w-5 text-rose-400 shrink-0 mt-0.5" />
          <div className="space-y-1">
            <div className="font-semibold text-rose-300">Configuration Generation Failed</div>
            <div>{error}</div>
          </div>
        </div>
      )}

      {/* Results View */}
      {result && (
        <div className="space-y-5">
          {/* Summary Metric Cards */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-3.5">
              <span className="text-[10px] font-mono uppercase text-slate-400">Devices Configured</span>
              <div className="text-xl font-bold text-white mt-1">{result.total_devices_configured}</div>
            </div>
            <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-3.5">
              <span className="text-[10px] font-mono uppercase text-slate-400">Target Scenario</span>
              <div className="text-xl font-bold text-blue-400 mt-1 capitalize">{result.scenario_type.replace(/_/g, ' ')}</div>
            </div>
            <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-3.5">
              <span className="text-[10px] font-mono uppercase text-slate-400">IOS Specification</span>
              <div className="text-xl font-bold text-emerald-400 mt-1">15.x / IOS-XE</div>
            </div>
            <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-3.5">
              <span className="text-[10px] font-mono uppercase text-slate-400">VLANs Mapped</span>
              <div className="text-xl font-bold text-amber-400 mt-1">{result.generation_metadata?.vlan_count ?? 0}</div>
            </div>
          </div>

          {/* Assumptions & Warnings Callout */}
          {(result.warnings.length > 0 || result.assumptions.length > 0) && (
            <div className="bg-amber-950/20 border border-amber-900/50 rounded-xl p-4 space-y-2 text-xs">
              <div className="flex items-center gap-2 text-amber-400 font-semibold">
                <AlertTriangle className="h-4 w-4" />
                Engineering Assumptions &amp; Deployment Warnings
              </div>
              {result.assumptions.map((asm, idx) => (
                <div key={idx} className="text-slate-300 pl-6 relative">
                  <span className="absolute left-2 top-1.5 h-1.5 w-1.5 rounded-full bg-blue-400" />
                  <span className="text-blue-300 font-medium">Assumption: </span>
                  {asm}
                </div>
              ))}
              {result.warnings.map((wrn, idx) => (
                <div key={idx} className="text-amber-200/90 pl-6 relative">
                  <span className="absolute left-2 top-1.5 h-1.5 w-1.5 rounded-full bg-amber-400" />
                  <span className="text-amber-300 font-medium">Notice: </span>
                  {wrn}
                </div>
              ))}
            </div>
          )}

          {/* Device Tabs & Actions */}
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 border-b border-slate-800 pb-2">
            <div className="flex items-center gap-1.5 overflow-x-auto pb-1">
              {result.device_configurations.map((dev) => {
                const isActive = dev.device_id === activeDeviceId;
                return (
                  <button
                    key={dev.device_id}
                    onClick={() => setActiveDeviceId(dev.device_id)}
                    className={`px-3 py-1.5 rounded-lg text-xs font-mono font-medium flex items-center gap-2 transition-all ${
                      isActive
                        ? 'bg-blue-600 text-white shadow-xs'
                        : 'bg-slate-800/80 hover:bg-slate-700 text-slate-300 border border-slate-700/60'
                    }`}
                  >
                    <Server className="h-3.5 w-3.5" />
                    {dev.hostname}
                    <span className="text-[10px] opacity-75 font-sans capitalize">({dev.role.replace(/_/g, ' ')})</span>
                  </button>
                );
              })}
            </div>

            <div className="flex items-center gap-2">
              <button
                onClick={handleDownloadAll}
                className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-medium text-slate-300 border border-slate-700 flex items-center gap-1.5 transition-colors"
                title="Download combined Cisco IOS configurations for all devices"
              >
                <Download className="h-3.5 w-3.5 text-blue-400" />
                Export All Stanzas (.cfg)
              </button>
            </div>
          </div>

          {/* Active Device Detailed View */}
          {activeDeviceConfig ? (
            <div className="bg-slate-900/90 border border-slate-800 rounded-xl overflow-hidden shadow-xl">
              {/* Device Header Bar */}
              <div className="px-5 py-3.5 bg-slate-950/70 border-b border-slate-800 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <span className="font-mono text-sm font-bold text-white tracking-wide">
                    {activeDeviceConfig.hostname}
                  </span>
                  <span className="px-2 py-0.5 rounded text-[11px] font-mono bg-blue-900/40 text-blue-300 border border-blue-800/60">
                    Role: {activeDeviceConfig.role}
                  </span>
                  <span className="px-2 py-0.5 rounded text-[11px] font-mono bg-slate-800 text-slate-300 border border-slate-700">
                    Tier: {activeDeviceConfig.tier}
                  </span>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    onClick={() => handleCopyConfig(activeDeviceConfig.raw_config)}
                    className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs flex items-center gap-1.5 border border-slate-700 transition-colors"
                  >
                    {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
                    {copied ? 'Copied!' : 'Copy'}
                  </button>
                  <button
                    onClick={() => handleDownloadFile(`${activeDeviceConfig.hostname}.cfg`, activeDeviceConfig.raw_config)}
                    className="px-2.5 py-1 rounded bg-blue-600 hover:bg-blue-500 text-white text-xs flex items-center gap-1.5 transition-colors"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download .cfg
                  </button>
                </div>
              </div>

              {/* Modular Sections Pills */}
              <div className="px-5 py-3 border-b border-slate-800/60 bg-slate-950/40 flex flex-wrap gap-2">
                {activeDeviceConfig.sections.map((sec, idx) => (
                  <span
                    key={idx}
                    className="text-[11px] font-mono px-2.5 py-1 rounded-md bg-slate-800/70 text-slate-300 border border-slate-700/60 flex items-center gap-1.5"
                  >
                    <FileCode className="h-3 w-3 text-blue-400" />
                    {sec.title}
                  </span>
                ))}
              </div>

              {/* Raw CLI Output View */}
              <div className="p-4 bg-slate-950 overflow-x-auto">
                <pre className="font-mono text-xs text-slate-300 leading-relaxed whitespace-pre font-normal">
                  {activeDeviceConfig.raw_config.split('\n').map((line, idx) => {
                    const isComment = line.trim().startsWith('!');
                    const isTodo = line.includes('TODO:') || line.includes('Placeholder:');
                    const isWarning = line.includes('Notice:') || line.includes('Illustrative');
                    return (
                      <div
                        key={idx}
                        className={`hover:bg-slate-900/60 px-2 py-0.5 rounded-sm ${
                          isTodo
                            ? 'text-amber-400 font-semibold bg-amber-950/30'
                            : isWarning
                            ? 'text-blue-300 bg-blue-950/20'
                            : isComment
                            ? 'text-slate-500 italic'
                            : 'text-emerald-300/90'
                        }`}
                      >
                        <span className="inline-block w-8 text-right text-slate-600 select-none mr-3 text-[10px]">
                          {idx + 1}
                        </span>
                        {line}
                      </div>
                    );
                  })}
                </pre>
              </div>
            </div>
          ) : (
            <div className="p-8 text-center text-xs text-slate-400 bg-slate-900/40 rounded-xl border border-slate-800">
              Select a device from the tabs above to inspect its synthesized configuration.
            </div>
          )}
        </div>
      )}
    </div>
  );
};
