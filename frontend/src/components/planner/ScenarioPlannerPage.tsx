import React, { useState, useEffect } from 'react';
import {
  SlidersHorizontal,
  Building,
  Radio,
  Globe2,
  ArrowRight,
  RotateCcw,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  RefreshCw,
  Server,
  Plus,
  Trash2,
  Layers,
} from 'lucide-react';
import type { PageId, ScenarioPreset } from '../../types/navigation';
import {
  validateScenario,
  type NetworkInputPayload,
  type ValidationResultPayload,
} from '../../api/client';

interface ScenarioPlannerPageProps {
  activeScenario: ScenarioPreset | null;
  presets: ScenarioPreset[];
  presetsLoading: boolean;
  onSelectScenario: (preset: ScenarioPreset | null) => void;
  onNavigate: (page: PageId) => void;
}

function getScenarioIcon(id: string): React.ElementType {
  const norm = id.toLowerCase().replace(/-/g, '_');
  if (norm.includes('campus')) return Building;
  if (norm.includes('metro')) return Radio;
  if (norm.includes('global')) return Globe2;
  return Layers;
}

export const ScenarioPlannerPage: React.FC<ScenarioPlannerPageProps> = ({
  activeScenario,
  presets,
  presetsLoading,
  onSelectScenario,
  onNavigate,
}) => {
  // Mode: preset or custom
  const [isCustomMode, setIsCustomMode] = useState<boolean>(false);

  // Form Fields
  const [scenarioType, setScenarioType] = useState<'campus_lan' | 'metro_man' | 'global_wan' | 'custom'>('campus_lan');
  const [networkName, setNetworkName] = useState<string>('Campus LAN Facility');
  const [sitesCount, setSitesCount] = useState<number>(3);
  const [endpointsCount, setEndpointsCount] = useState<number>(1600);
  const [usersCount, setUsersCount] = useState<string>('');
  const [maxLinkDistance, setMaxLinkDistance] = useState<string>('400');
  const [endpointDensity, setEndpointDensity] = useState<string>('high');
  const [requiredBandwidth, setRequiredBandwidth] = useState<string>('1000');
  const [resiliencyLevel, setResiliencyLevel] = useState<'standard' | 'high' | 'mission_critical'>('high');
  const [redundancyRequirements, setRedundancyRequirements] = useState<string>('Dual-homed distribution uplinks (RSTP)');
  const [descriptiveReqs, setDescriptiveReqs] = useState<string[]>(['PoE access points', 'Cat6a horizontal runs']);
  const [newReqInput, setNewReqInput] = useState<string>('');

  // Validation State
  const [validating, setValidating] = useState<boolean>(false);
  const [validationResult, setValidationResult] = useState<ValidationResultPayload | null>(null);
  const [validationError, setValidationError] = useState<string | null>(null);

  // Sync form when activeScenario changes
  useEffect(() => {
    if (activeScenario) {
      setIsCustomMode(false);
      const st = activeScenario.scenario_type || 'campus_lan';
      setScenarioType(st);
      setNetworkName(activeScenario.title);
      setSitesCount(activeScenario.sites_count);
      setEndpointsCount(activeScenario.endpoints_count);
      setUsersCount(activeScenario.users_count !== null ? String(activeScenario.users_count) : '');
      setMaxLinkDistance(activeScenario.max_link_distance_m !== null ? String(activeScenario.max_link_distance_m) : '');
      setEndpointDensity('medium');
      setRequiredBandwidth(st === 'metro_man' ? '10000' : '1000');
      setResiliencyLevel(st === 'metro_man' ? 'mission_critical' : st === 'global_wan' ? 'high' : 'standard');
      setRedundancyRequirements(st === 'metro_man' ? 'Dual-homed EVPL carrier failover' : '');
      setDescriptiveReqs(activeScenario.networking_focus || []);
      setValidationResult(null);
      setValidationError(null);
    }
  }, [activeScenario]);

  const handleSelectPreset = (preset: ScenarioPreset) => {
    onSelectScenario(preset);
  };

  const handleEnableCustomMode = () => {
    setIsCustomMode(true);
    onSelectScenario(null);
    setScenarioType('custom');
    setNetworkName('Custom Enterprise Network');
    setSitesCount(2);
    setEndpointsCount(500);
    setUsersCount('350');
    setMaxLinkDistance('120');
    setRequiredBandwidth('1000');
    setResiliencyLevel('high');
    setRedundancyRequirements('Redundant Core Switches');
    setDescriptiveReqs(['VLAN Segmentation', 'DHCP Snooping']);
    setValidationResult(null);
    setValidationError(null);
  };

  const handleAddDescriptiveReq = () => {
    if (newReqInput.trim()) {
      setDescriptiveReqs([...descriptiveReqs, newReqInput.trim()]);
      setNewReqInput('');
    }
  };

  const handleRemoveDescriptiveReq = (index: number) => {
    setDescriptiveReqs(descriptiveReqs.filter((_, i) => i !== index));
  };

  const handleValidate = async () => {
    setValidating(true);
    setValidationError(null);

    const payload: NetworkInputPayload = {
      scenario_type: scenarioType,
      network_name: networkName.trim() || 'Untitled Network',
      sites_count: Number(sitesCount),
      endpoints_count: Number(endpointsCount),
      users_count: usersCount.trim() ? Number(usersCount) : null,
      max_link_distance_m: maxLinkDistance.trim() ? Number(maxLinkDistance) : null,
      endpoint_density: endpointDensity.trim() || null,
      required_bandwidth_mbps: requiredBandwidth.trim() ? Number(requiredBandwidth) : null,
      resiliency_level: resiliencyLevel,
      redundancy_requirements: redundancyRequirements.trim() || null,
      descriptive_requirements: descriptiveReqs,
    };

    try {
      const result = await validateScenario(payload);
      setValidationResult(result);
    } catch (err) {
      setValidationError(err instanceof Error ? err.message : 'Validation request failed');
      setValidationResult(null);
    } finally {
      setValidating(false);
    }
  };

  return (
    <div className="space-y-8">
      {/* Banner */}
      <div className="rounded-xl bg-slate-950/70 border border-slate-800/80 p-6 space-y-2">
        <div className="flex items-center gap-2 text-xs font-mono text-blue-400">
          <SlidersHorizontal className="h-4 w-4" />
          <span>Stage 1 of 5 &bull; Architectural Scope & Parameter Engine</span>
        </div>
        <h2 className="text-xl font-bold text-white tracking-tight">Scenario Planner</h2>
        <p className="text-xs text-slate-400 max-w-3xl leading-relaxed">
          Configure architectural parameters for preset or custom network topologies. The FastAPI backend
          acts as the authoritative validation engine, enforcing official constraints and auditing parameters.
        </p>
      </div>

      {/* Preset Reference Profile Selector */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-white tracking-tight">
            1. Select Profile or Custom Design
          </h3>
          <div className="flex items-center gap-2">
            <button
              onClick={handleEnableCustomMode}
              className={`text-xs px-2.5 py-1 rounded-md transition-colors cursor-pointer border ${
                isCustomMode
                  ? 'bg-blue-600 text-white border-blue-500'
                  : 'bg-slate-900 hover:bg-slate-800 text-slate-300 border-slate-800'
              }`}
            >
              + Custom Specification
            </button>
            {(activeScenario || isCustomMode) && (
              <button
                onClick={() => {
                  onSelectScenario(null);
                  setIsCustomMode(false);
                  setValidationResult(null);
                }}
                className="text-xs text-slate-400 hover:text-rose-400 flex items-center gap-1 transition-colors cursor-pointer"
              >
                <RotateCcw className="h-3 w-3" />
                <span>Reset</span>
              </button>
            )}
          </div>
        </div>

        {presetsLoading ? (
          <div className="py-8 text-center rounded-xl border border-slate-800 bg-slate-950/40 text-xs text-slate-400 flex items-center justify-center gap-2">
            <RefreshCw className="h-4 w-4 animate-spin text-blue-400" />
            <span>Loading authoritative scenarios from backend...</span>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {presets.map((preset) => {
              const Icon = getScenarioIcon(preset.id);
              const isSelected = !isCustomMode && activeScenario?.id === preset.id;
              return (
                <div
                  key={preset.id}
                  onClick={() => handleSelectPreset(preset)}
                  className={`p-4 rounded-xl border cursor-pointer transition-all ${
                    isSelected
                      ? 'bg-blue-950/30 border-blue-500 shadow-md shadow-blue-500/10'
                      : 'bg-slate-950/50 border-slate-800 hover:border-slate-700 hover:bg-slate-900/40'
                  }`}
                >
                  <div className="flex items-start justify-between">
                    <div className="flex items-center gap-2.5">
                      <div
                        className={`p-2 rounded-lg ${
                          isSelected
                            ? 'bg-blue-500/20 text-blue-400'
                            : 'bg-slate-800 text-slate-400'
                        }`}
                      >
                        <Icon className="h-4 w-4" />
                      </div>
                      <div>
                        <h4 className="text-sm font-semibold text-white">{preset.title}</h4>
                        <p className="text-[11px] text-slate-400">{preset.category}</p>
                      </div>
                    </div>
                    {isSelected && <span className="h-2 w-2 rounded-full bg-blue-400" />}
                  </div>

                  <div className="mt-4 pt-3 border-t border-slate-800/80 flex items-center justify-between text-xs font-mono">
                    <span className="text-slate-400 text-[11px]">
                      {preset.users_count !== null ? `${preset.users_count} users` : `${preset.endpoints_count} endpoints`}
                    </span>
                    <span className="text-slate-400 text-[11px]">{preset.sites_count} sites</span>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Parameter Editing Form */}
      <section className="rounded-xl bg-slate-950/70 border border-slate-800/80 p-6 space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-800/80 pb-4">
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-mono uppercase px-2 py-0.5 rounded bg-blue-500/10 text-blue-400 border border-blue-500/20">
                {isCustomMode ? 'Custom Parameter Engine' : `Preset: ${activeScenario?.title || 'None Selected'}`}
              </span>
              <span className="text-xs text-slate-400">&bull;</span>
              <span className="text-xs text-slate-400">Parameter Configuration</span>
            </div>
            <h3 className="text-base font-bold text-white tracking-tight mt-1">
              Network Requirements & Constraints Form
            </h3>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={handleValidate}
              disabled={validating}
              className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-xs font-semibold flex items-center gap-2 transition-colors cursor-pointer shadow-xs"
            >
              {validating ? <RefreshCw className="h-3.5 w-3.5 animate-spin" /> : <Server className="h-3.5 w-3.5" />}
              <span>{validating ? 'Validating...' : 'Validate with Backend'}</span>
            </button>
          </div>
        </div>

        {/* Inputs Grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5 text-xs">
          {/* Network Name */}
          <div className="space-y-1.5">
            <label className="text-slate-300 font-medium">Network / Project Designation *</label>
            <input
              type="text"
              value={networkName}
              onChange={(e) => setNetworkName(e.target.value)}
              className="w-full px-3 py-2 rounded-lg bg-slate-900 border border-slate-800 text-slate-200 focus:outline-none focus:border-blue-500"
              placeholder="e.g. Main Campus Network"
            />
          </div>

          {/* Scenario Type */}
          <div className="space-y-1.5">
            <label className="text-slate-300 font-medium">Scenario Archetype *</label>
            <select
              value={scenarioType}
              onChange={(e) => setScenarioType(e.target.value as any)}
              className="w-full px-3 py-2 rounded-lg bg-slate-900 border border-slate-800 text-slate-200 focus:outline-none focus:border-blue-500 cursor-pointer"
            >
              <option value="campus_lan">Campus LAN (Preset)</option>
              <option value="metro_man">Metro MAN (Preset)</option>
              <option value="global_wan">Global WAN (Preset)</option>
              <option value="custom">Custom Architecture</option>
            </select>
          </div>

          {/* Sites Count */}
          <div className="space-y-1.5">
            <label className="text-slate-300 font-medium">Number of Sites / Buildings *</label>
            <input
              type="number"
              min="1"
              value={sitesCount}
              onChange={(e) => setSitesCount(parseInt(e.target.value) || 0)}
              className="w-full px-3 py-2 rounded-lg bg-slate-900 border border-slate-800 text-slate-200 font-mono focus:outline-none focus:border-blue-500"
            />
            <p className="text-[10px] text-slate-400">Strictly positive integer (sites &gt; 0)</p>
          </div>

          {/* Endpoints Count */}
          <div className="space-y-1.5">
            <label className="text-slate-300 font-medium">Total Hardware Endpoints *</label>
            <input
              type="number"
              min="0"
              value={endpointsCount}
              onChange={(e) => setEndpointsCount(parseInt(e.target.value) || 0)}
              className="w-full px-3 py-2 rounded-lg bg-slate-900 border border-slate-800 text-slate-200 font-mono focus:outline-none focus:border-blue-500"
            />
            <p className="text-[10px] text-slate-400">Workstations, IP phones, cameras, APs</p>
          </div>

          {/* Users Count (Optional) */}
          <div className="space-y-1.5">
            <label className="text-slate-300 font-medium">Concurrent Users (Optional)</label>
            <input
              type="number"
              min="0"
              value={usersCount}
              onChange={(e) => setUsersCount(e.target.value)}
              placeholder="e.g. 450"
              className="w-full px-3 py-2 rounded-lg bg-slate-900 border border-slate-800 text-slate-200 font-mono focus:outline-none focus:border-blue-500"
            />
            <p className="text-[10px] text-slate-400">Distinguished from hardware endpoints</p>
          </div>

          {/* Max Link Distance (Optional) */}
          <div className="space-y-1.5">
            <label className="text-slate-300 font-medium">Max Link Distance (Metres)</label>
            <input
              type="number"
              min="0"
              step="any"
              value={maxLinkDistance}
              onChange={(e) => setMaxLinkDistance(e.target.value)}
              placeholder="e.g. 400"
              className="w-full px-3 py-2 rounded-lg bg-slate-900 border border-slate-800 text-slate-200 font-mono focus:outline-none focus:border-blue-500"
            />
            <p className="text-[10px] text-slate-400">Individual physical link or transit boundary</p>
          </div>

          {/* Bandwidth (Optional) */}
          <div className="space-y-1.5">
            <label className="text-slate-300 font-medium">Required Bandwidth (Mbps)</label>
            <input
              type="number"
              min="1"
              value={requiredBandwidth}
              onChange={(e) => setRequiredBandwidth(e.target.value)}
              placeholder="e.g. 1000"
              className="w-full px-3 py-2 rounded-lg bg-slate-900 border border-slate-800 text-slate-200 font-mono focus:outline-none focus:border-blue-500"
            />
            <p className="text-[10px] text-slate-400">Interconnect throughput requirement</p>
          </div>

          {/* Resiliency Level */}
          <div className="space-y-1.5">
            <label className="text-slate-300 font-medium">Resiliency Tier</label>
            <select
              value={resiliencyLevel}
              onChange={(e) => setResiliencyLevel(e.target.value as any)}
              className="w-full px-3 py-2 rounded-lg bg-slate-900 border border-slate-800 text-slate-200 focus:outline-none focus:border-blue-500 cursor-pointer"
            >
              <option value="standard">Standard (Single homed / standard convergence)</option>
              <option value="high">High (Dual uplinks / RSTP / OSPF multipath)</option>
              <option value="mission_critical">Mission Critical (Carrier EVPL / sub-5ms / full redundancy)</option>
            </select>
          </div>

          {/* Redundancy Notes */}
          <div className="space-y-1.5">
            <label className="text-slate-300 font-medium">Redundancy Requirements (Optional)</label>
            <input
              type="text"
              value={redundancyRequirements}
              onChange={(e) => setRedundancyRequirements(e.target.value)}
              placeholder="e.g. Dual-homed fiber links"
              className="w-full px-3 py-2 rounded-lg bg-slate-900 border border-slate-800 text-slate-200 focus:outline-none focus:border-blue-500"
            />
          </div>
        </div>

        {/* Descriptive Requirements Tags */}
        <div className="space-y-2 pt-2 border-t border-slate-800/80">
          <label className="text-xs font-medium text-slate-300">Descriptive Engineering Constraints</label>
          <div className="flex flex-wrap gap-2 mb-2">
            {descriptiveReqs.map((req, i) => (
              <span
                key={i}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-slate-900 border border-slate-800 text-slate-300 text-xs font-mono"
              >
                <span>{req}</span>
                <button
                  type="button"
                  onClick={() => handleRemoveDescriptiveReq(i)}
                  className="text-slate-400 hover:text-rose-400 cursor-pointer"
                >
                  <Trash2 className="h-3 w-3" />
                </button>
              </span>
            ))}
          </div>

          <div className="flex gap-2 max-w-md">
            <input
              type="text"
              value={newReqInput}
              onChange={(e) => setNewReqInput(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), handleAddDescriptiveReq())}
              placeholder="e.g. Sub-5ms QoS guarantee"
              className="flex-1 px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-800 text-xs text-slate-200 focus:outline-none focus:border-blue-500"
            />
            <button
              type="button"
              onClick={handleAddDescriptiveReq}
              className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-200 flex items-center gap-1 cursor-pointer"
            >
              <Plus className="h-3 w-3" />
              <span>Add</span>
            </button>
          </div>
        </div>
      </section>

      {/* Validation Result Inspection Card */}
      {validationError && (
        <div className="p-5 rounded-xl border border-rose-500/40 bg-rose-950/20 space-y-2">
          <div className="flex items-center gap-2 text-rose-400 text-sm font-semibold">
            <XCircle className="h-5 w-5" />
            <span>Backend Validation Service Failed</span>
          </div>
          <p className="text-xs text-slate-300">{validationError}</p>
        </div>
      )}

      {validationResult && (
        <section className="rounded-xl bg-slate-950/70 border border-slate-800/80 p-6 space-y-6">
          {/* Header Status */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-800/80 pb-4">
            <div className="space-y-1">
              <span className="text-[11px] font-mono uppercase tracking-wider text-slate-400">
                FastAPI Validation Result
              </span>
              <div className="flex items-center gap-2">
                {validationResult.is_valid ? (
                  validationResult.validation_status === 'valid_with_warnings' ? (
                    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-500/10 text-amber-400 border border-amber-500/30">
                      <AlertTriangle className="h-4 w-4" />
                      Valid with Advisory Warnings
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
                      <CheckCircle2 className="h-4 w-4" />
                      Specification Validated
                    </span>
                  )
                ) : (
                  <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-rose-500/10 text-rose-400 border border-rose-500/30">
                    <XCircle className="h-4 w-4" />
                    Validation Rejected
                  </span>
                )}
                <span className="text-xs text-slate-300 font-medium">
                  {validationResult.scenario_name} ({validationResult.scenario_type})
                </span>
              </div>
            </div>

            {validationResult.is_valid && (
              <button
                onClick={() => onNavigate('topology')}
                className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold flex items-center gap-2 transition-colors cursor-pointer"
              >
                <span>Proceed to Topology</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          {/* Errors section */}
          {validationResult.errors.length > 0 && (
            <div className="p-4 rounded-lg bg-rose-950/20 border border-rose-500/30 space-y-2">
              <span className="text-xs font-semibold text-rose-300 uppercase tracking-wider flex items-center gap-1.5">
                <XCircle className="h-4 w-4 text-rose-400" />
                Validation Errors ({validationResult.errors.length})
              </span>
              <ul className="list-disc list-inside space-y-1 text-xs text-rose-200">
                {validationResult.errors.map((err, i) => (
                  <li key={i}>{err}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Warnings section */}
          {validationResult.warnings.length > 0 && (
            <div className="p-4 rounded-lg bg-amber-950/20 border border-amber-500/30 space-y-2">
              <span className="text-xs font-semibold text-amber-300 uppercase tracking-wider flex items-center gap-1.5">
                <AlertTriangle className="h-4 w-4 text-amber-400" />
                Advisory Engineering Warnings ({validationResult.warnings.length})
              </span>
              <ul className="list-disc list-inside space-y-1 text-xs text-amber-200">
                {validationResult.warnings.map((warn, i) => (
                  <li key={i}>{warn}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Contextual Messages */}
          {validationResult.messages.length > 0 && (
            <div className="p-3 rounded-lg bg-slate-900/60 border border-slate-800 space-y-1 text-xs text-slate-300">
              <span className="text-[10px] uppercase font-mono text-slate-400">Backend Audit Messages</span>
              {validationResult.messages.map((msg, i) => (
                <p key={i} className="text-slate-300">&bull; {msg}</p>
              ))}
            </div>
          )}

          {/* Parameter Census */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
            <div className="p-3.5 rounded-lg bg-slate-900/40 border border-slate-800 space-y-2">
              <span className="text-[11px] uppercase tracking-wider text-slate-400 font-medium">
                Specified Parameters ({validationResult.specified_parameters.length})
              </span>
              <div className="flex flex-wrap gap-1.5">
                {validationResult.specified_parameters.map((p) => (
                  <span key={p} className="px-2 py-0.5 rounded bg-blue-950/40 text-blue-300 border border-blue-500/30 text-[11px] font-mono">
                    {p}
                  </span>
                ))}
              </div>
            </div>

            <div className="p-3.5 rounded-lg bg-slate-900/40 border border-slate-800 space-y-2">
              <span className="text-[11px] uppercase tracking-wider text-slate-400 font-medium">
                Unspecified Optional Parameters ({validationResult.unspecified_parameters.length})
              </span>
              <div className="flex flex-wrap gap-1.5">
                {validationResult.unspecified_parameters.length > 0 ? (
                  validationResult.unspecified_parameters.map((p) => (
                    <span key={p} className="px-2 py-0.5 rounded bg-slate-900 text-slate-400 border border-slate-800 text-[11px] font-mono">
                      {p}
                    </span>
                  ))
                ) : (
                  <span className="text-slate-500 italic">All optional parameters specified</span>
                )}
              </div>
            </div>
          </div>
        </section>
      )}
    </div>
  );
};
