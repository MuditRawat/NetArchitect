import React, { useReducer } from 'react';
import {
  Binary,
  Plus,
  Trash2,
  Play,
  RotateCcw,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  RefreshCw,
  HardDrive,
  Network,
  HelpCircle,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import {
  allocateSubnets,
  type GatewayPreference,
  type SubnetRequirementPayload,
  type VLSMAllocationPayload,
  type VLSMAllocationResult,
  type AddressExhaustionDetail,
} from '../../api/client';

export interface SubnetRowInput {
  id: string;
  name: string;
  required_hosts: string;
  description: string;
}

export const DEFAULT_ROOT_NETWORK = '192.168.10.0/24';

export const DEFAULT_ROWS: SubnetRowInput[] = [
  { id: '1', name: 'Engineering', required_hosts: '50', description: 'Development and build workstations' },
  { id: '2', name: 'Sales-Dept', required_hosts: '25', description: 'Sales laptops and VoIP endpoints' },
  { id: '3', name: 'IoT-Devices', required_hosts: '12', description: 'Smart building security and badge readers' },
  { id: '4', name: 'PointToPoint', required_hosts: '2', description: 'Core-to-distribution router uplink' },
];

export interface SubnettingPageProps {
  initialRootNetwork?: string;
  initialGatewayPreference?: GatewayPreference;
  initialRows?: SubnetRowInput[];
  initialAllocationResult?: VLSMAllocationResult | null;
  initialExhaustionError?: AddressExhaustionDetail | null;
  initialApiError?: string | null;
  onAllocate?: (payload: VLSMAllocationPayload) => Promise<VLSMAllocationResult>;
}

export interface SubnettingState {
  rootNetwork: string;
  gatewayPreference: GatewayPreference;
  rows: SubnetRowInput[];
  loading: boolean;
  clientError: string | null;
  exhaustionError: AddressExhaustionDetail | null;
  apiError: string | null;
  fieldErrors: Record<string, string[]> | null;
  allocationResult: VLSMAllocationResult | null;
  expandedRationale: boolean;
}

export type SubnettingAction =
  | { type: 'SET_ROOT_NETWORK'; payload: string }
  | { type: 'SET_GATEWAY_PREFERENCE'; payload: GatewayPreference }
  | { type: 'ADD_ROW' }
  | { type: 'REMOVE_ROW'; payload: { id: string } }
  | { type: 'UPDATE_ROW'; payload: { id: string; field: 'name' | 'required_hosts' | 'description'; value: string } }
  | { type: 'ALLOCATION_START' }
  | { type: 'ALLOCATION_SUCCESS'; payload: VLSMAllocationResult }
  | { type: 'ALLOCATION_EXHAUSTION'; payload: AddressExhaustionDetail }
  | { type: 'ALLOCATION_FAILURE'; payload: { message: string; fieldErrors?: Record<string, string[]> | null } }
  | { type: 'SET_CLIENT_ERROR'; payload: string | null }
  | { type: 'TOGGLE_RATIONALE' }
  | { type: 'RESET' };

export function createInitialSubnettingState(props?: SubnettingPageProps): SubnettingState {
  return {
    rootNetwork: props?.initialRootNetwork ?? DEFAULT_ROOT_NETWORK,
    gatewayPreference: props?.initialGatewayPreference ?? 'first_usable',
    rows: props?.initialRows ?? DEFAULT_ROWS,
    loading: false,
    clientError: null,
    exhaustionError: props?.initialExhaustionError ?? null,
    apiError: props?.initialApiError ?? null,
    fieldErrors: null,
    allocationResult: props?.initialAllocationResult ?? null,
    expandedRationale: false,
  };
}

export function subnettingReducer(state: SubnettingState, action: SubnettingAction): SubnettingState {
  switch (action.type) {
    case 'SET_ROOT_NETWORK':
      return {
        ...state,
        rootNetwork: action.payload,
        allocationResult: null, // Clear stale results when root network changes
        clientError: null,
      };

    case 'SET_GATEWAY_PREFERENCE':
      return {
        ...state,
        gatewayPreference: action.payload,
        allocationResult: null, // Clear stale results when gateway preference changes
      };

    case 'ADD_ROW': {
      const newId = String(Date.now());
      return {
        ...state,
        rows: [
          ...state.rows,
          { id: newId, name: `Subnet-${state.rows.length + 1}`, required_hosts: '10', description: '' },
        ],
        allocationResult: null, // Clear stale results when a subnet row is added
      };
    }

    case 'REMOVE_ROW': {
      if (state.rows.length <= 1) {
        return {
          ...state,
          clientError: 'At least one subnet requirement is required.',
        };
      }
      return {
        ...state,
        rows: state.rows.filter((r) => r.id !== action.payload.id),
        allocationResult: null, // Clear stale results when a subnet row is removed
        clientError: null,
      };
    }

    case 'UPDATE_ROW':
      return {
        ...state,
        rows: state.rows.map((r) =>
          r.id === action.payload.id ? { ...r, [action.payload.field]: action.payload.value } : r
        ),
        allocationResult: null, // Clear stale results when any subnet name or host count changes
        clientError: null,
      };

    case 'ALLOCATION_START':
      return {
        ...state,
        loading: true,
        allocationResult: null, // Clear previous results when a new allocation begins
        clientError: null,
        exhaustionError: null,
        apiError: null,
        fieldErrors: null,
      };

    case 'ALLOCATION_SUCCESS':
      return {
        ...state,
        loading: false,
        allocationResult: action.payload,
      };

    case 'ALLOCATION_EXHAUSTION':
      return {
        ...state,
        loading: false,
        allocationResult: null, // Ensure failed submissions display error without retaining older results
        exhaustionError: action.payload,
      };

    case 'ALLOCATION_FAILURE':
      return {
        ...state,
        loading: false,
        allocationResult: null, // Ensure failed submissions display error without retaining older results
        apiError: action.payload.message,
        fieldErrors: action.payload.fieldErrors ?? null,
      };

    case 'SET_CLIENT_ERROR':
      return {
        ...state,
        loading: false,
        clientError: action.payload,
      };

    case 'TOGGLE_RATIONALE':
      return {
        ...state,
        expandedRationale: !state.expandedRationale,
      };

    case 'RESET':
      return createInitialSubnettingState();

    default:
      return state;
  }
}

export function validateSubnetInputs(
  rootNetwork: string,
  rows: SubnetRowInput[]
): { isValid: boolean; error: string | null } {
  if (!rootNetwork.trim()) {
    return { isValid: false, error: 'Root IPv4 network CIDR cannot be empty (e.g. 192.168.10.0/24).' };
  }

  if (rows.length === 0) {
    return { isValid: false, error: 'Please specify at least one subnet requirement.' };
  }

  const seenNames = new Set<string>();
  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    const trimmedName = row.name.trim();

    if (!trimmedName) {
      return { isValid: false, error: `Row ${i + 1}: Subnet name cannot be blank.` };
    }

    const lowerName = trimmedName.toLowerCase();
    if (seenNames.has(lowerName)) {
      return { isValid: false, error: `Duplicate subnet name detected: "${trimmedName}". Subnet names must be unique.` };
    }
    seenNames.add(lowerName);

    const rawHosts = row.required_hosts.trim();
    if (!rawHosts) {
      return { isValid: false, error: `Subnet "${trimmedName}": Required hosts cannot be empty.` };
    }

    // Strict positive integer validation: digits only
    if (!/^\d+$/.test(rawHosts)) {
      return {
        isValid: false,
        error: `Subnet "${trimmedName}": Required hosts must be a strictly positive whole integer (no decimals or text).`,
      };
    }

    const numHosts = Number(rawHosts);
    if (numHosts < 1) {
      return { isValid: false, error: `Subnet "${trimmedName}": Required hosts must be at least 1.` };
    }
    if (numHosts > 4294967294) {
      return { isValid: false, error: `Subnet "${trimmedName}": Required hosts exceeds IPv4 capacity limits.` };
    }
  }

  return { isValid: true, error: null };
}

export const SubnettingPage: React.FC<SubnettingPageProps> = (props) => {
  const [state, dispatch] = useReducer(
    subnettingReducer,
    props,
    createInitialSubnettingState
  );

  const {
    rootNetwork,
    gatewayPreference,
    rows,
    loading,
    clientError,
    exhaustionError,
    apiError,
    fieldErrors,
    allocationResult,
    expandedRationale,
  } = state;

  // Row Manipulation Handlers
  const handleAddRow = () => {
    dispatch({ type: 'ADD_ROW' });
  };

  const handleRemoveRow = (id: string) => {
    dispatch({ type: 'REMOVE_ROW', payload: { id } });
  };

  const handleRowChange = (id: string, field: 'name' | 'required_hosts' | 'description', value: string) => {
    dispatch({ type: 'UPDATE_ROW', payload: { id, field, value } });
  };

  const handleReset = () => {
    dispatch({ type: 'RESET' });
  };

  // Submission Handler
  const handleAllocate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;

    // Immediately clear previous result and errors upon submit
    dispatch({ type: 'ALLOCATION_START' });

    const validation = validateSubnetInputs(rootNetwork, rows);
    if (!validation.isValid) {
      dispatch({ type: 'SET_CLIENT_ERROR', payload: validation.error });
      return;
    }

    const payloadSubnets: SubnetRequirementPayload[] = rows.map((r) => ({
      name: r.name.trim(),
      required_hosts: parseInt(r.required_hosts.trim(), 10),
      description: r.description.trim() ? r.description.trim() : null,
    }));

    try {
      const allocateFn = props.onAllocate || allocateSubnets;
      const result = await allocateFn({
        root_network: rootNetwork.trim(),
        subnets: payloadSubnets,
        gateway_preference: gatewayPreference,
      });
      dispatch({ type: 'ALLOCATION_SUCCESS', payload: result });
    } catch (err: any) {
      if (err.exhaustionDetail) {
        dispatch({ type: 'ALLOCATION_EXHAUSTION', payload: err.exhaustionDetail });
      } else if (err.fieldErrors) {
        dispatch({
          type: 'ALLOCATION_FAILURE',
          payload: {
            message: err.message || 'Validation error from FastAPI backend.',
            fieldErrors: err.fieldErrors,
          },
        });
      } else {
        dispatch({
          type: 'ALLOCATION_FAILURE',
          payload: {
            message: err.message || 'Failed to communicate with VLSM allocation engine.',
          },
        });
      }
    }
  };

  return (
    <div className="space-y-8 max-w-7xl mx-auto pb-12">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-slate-800 pb-5">
        <div>
          <div className="flex items-center gap-2.5">
            <div className="p-2 bg-blue-600/10 border border-blue-500/20 rounded-lg text-blue-400">
              <Binary className="w-5 h-5" />
            </div>
            <h1 className="text-xl font-bold text-slate-100 tracking-tight">
              IP & Subnet Allocation Engine
            </h1>
            <span className="text-xs px-2.5 py-0.5 rounded-full bg-blue-500/10 text-blue-400 border border-blue-500/20 font-mono font-medium">
              VLSM Engine
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-400 max-w-2xl">
            Algorithmic Variable Length Subnet Masking (VLSM) with deterministic largest-first power-of-two CIDR alignment,
            conventional LAN network/broadcast reservations, and canonical unallocated space tracking.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={handleReset}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-800/80 text-slate-300 hover:text-white hover:bg-slate-700 transition-colors border border-slate-700/60"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Reset Defaults
          </button>
        </div>
      </div>

      {/* Main Grid: Form Left, Output Right */}
      <form onSubmit={handleAllocate} className="space-y-6">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-12 space-y-6">
            {/* Top Config Card */}
            <div className="bg-slate-900/60 border border-slate-800 rounded-xl p-5 shadow-xs space-y-4">
              <h2 className="text-sm font-semibold text-slate-200 flex items-center gap-2">
                <Network className="w-4 h-4 text-blue-400" />
                Root Network & Gateway Parameters
              </h2>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label htmlFor="root-network-input" className="block text-xs font-medium text-slate-300 mb-1.5">
                    Root IPv4 Network (CIDR)
                  </label>
                  <input
                    id="root-network-input"
                    type="text"
                    value={rootNetwork}
                    onChange={(e) => dispatch({ type: 'SET_ROOT_NETWORK', payload: e.target.value })}
                    placeholder="e.g. 192.168.10.0/24"
                    disabled={loading}
                    className="w-full bg-slate-950 border border-slate-800 focus:border-blue-500 focus:ring-1 focus:ring-blue-500 rounded-lg px-3 py-2 text-xs font-mono text-slate-100 placeholder:text-slate-600 transition-colors"
                  />
                  <span className="text-[11px] text-slate-400 mt-1 block">
                    Must be a strict IPv4 network address with zero host bits (e.g. /16, /20, /24, /26).
                  </span>
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1.5">
                    Default Gateway Assignment
                  </label>
                  <div className="grid grid-cols-3 gap-2">
                    {[
                      { id: 'first_usable', label: 'First Usable (.1)' },
                      { id: 'last_usable', label: 'Last Usable' },
                      { id: 'none', label: 'No Gateway' },
                    ].map((opt) => (
                      <button
                        key={opt.id}
                        type="button"
                        onClick={() => dispatch({ type: 'SET_GATEWAY_PREFERENCE', payload: opt.id as GatewayPreference })}
                        disabled={loading}
                        className={`px-2.5 py-2 rounded-lg text-xs font-medium transition-all text-center border ${
                          gatewayPreference === opt.id
                            ? 'bg-blue-600/20 text-blue-300 border-blue-500/50 shadow-xs'
                            : 'bg-slate-950 text-slate-400 border-slate-800 hover:text-slate-200 hover:bg-slate-900'
                        }`}
                      >
                        {opt.label}
                      </button>
                    ))}
                  </div>
                  <span className="text-[11px] text-slate-400 mt-1 block">
                    Automatically assigned host IP reserved for gateway routing interface.
                  </span>
                </div>
              </div>
            </div>

            {/* Subnet Requirements Input Table */}
            <div className="bg-slate-900/60 border border-slate-800 rounded-xl p-5 shadow-xs space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-semibold text-slate-200">
                    Subnet Capacity Requirements
                  </h2>
                  <p className="text-xs text-slate-400">
                    Define the required usable host count for each subnet. The engine automatically sorts requirements largest-first.
                  </p>
                </div>

                <button
                  type="button"
                  onClick={handleAddRow}
                  disabled={loading}
                  className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-blue-600/20 text-blue-300 hover:bg-blue-600/30 transition-colors border border-blue-500/30"
                >
                  <Plus className="w-3.5 h-3.5" />
                  Add Subnet
                </button>
              </div>

              {/* Rows Table */}
              <div className="overflow-x-auto border border-slate-800/80 rounded-lg">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-950/80 text-slate-400 border-b border-slate-800 font-semibold uppercase tracking-wider text-[10px]">
                    <tr>
                      <th className="px-4 py-2.5 w-12 text-center">#</th>
                      <th className="px-4 py-2.5 w-1/3">Subnet / VLAN Name</th>
                      <th className="px-4 py-2.5 w-36">Required Hosts</th>
                      <th className="px-4 py-2.5">Description (Optional)</th>
                      <th className="px-4 py-2.5 w-16 text-center">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60 bg-slate-950/30">
                    {rows.map((row, index) => (
                      <tr key={row.id} className="hover:bg-slate-900/40 transition-colors">
                        <td className="px-4 py-2.5 text-center font-mono text-slate-400">
                          {index + 1}
                        </td>
                        <td className="px-4 py-2.5">
                          <input
                            type="text"
                            value={row.name}
                            onChange={(e) => handleRowChange(row.id, 'name', e.target.value)}
                            placeholder="e.g. Sales-LAN"
                            disabled={loading}
                            className="w-full bg-slate-950 border border-slate-800/80 focus:border-blue-500 focus:ring-1 focus:ring-blue-500 rounded px-2.5 py-1 text-xs text-slate-100 placeholder:text-slate-600"
                          />
                        </td>
                        <td className="px-4 py-2.5">
                          <input
                            type="text"
                            inputMode="numeric"
                            value={row.required_hosts}
                            onChange={(e) => handleRowChange(row.id, 'required_hosts', e.target.value)}
                            placeholder="e.g. 50"
                            disabled={loading}
                            className="w-full bg-slate-950 border border-slate-800/80 focus:border-blue-500 focus:ring-1 focus:ring-blue-500 rounded px-2.5 py-1 text-xs font-mono text-slate-100 placeholder:text-slate-600"
                          />
                        </td>
                        <td className="px-4 py-2.5">
                          <input
                            type="text"
                            value={row.description}
                            onChange={(e) => handleRowChange(row.id, 'description', e.target.value)}
                            placeholder="e.g. VoIP and workstation pool"
                            disabled={loading}
                            className="w-full bg-slate-950 border border-slate-800/80 focus:border-blue-500 focus:ring-1 focus:ring-blue-500 rounded px-2.5 py-1 text-xs text-slate-300 placeholder:text-slate-600"
                          />
                        </td>
                        <td className="px-4 py-2.5 text-center">
                          <button
                            type="button"
                            onClick={() => handleRemoveRow(row.id)}
                            disabled={loading || rows.length <= 1}
                            aria-label={`Remove subnet ${row.name}`}
                            className="text-slate-400 hover:text-red-400 disabled:opacity-30 disabled:hover:text-slate-400 transition-colors p-1 rounded"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Action Toolbar */}
              <div className="flex flex-col sm:flex-row items-center justify-between gap-3 pt-2">
                <span className="text-[11px] text-slate-400">
                  Total subnets configured: <strong className="text-slate-200">{rows.length}</strong>
                </span>

                <button
                  type="submit"
                  disabled={loading}
                  className="w-full sm:w-auto flex items-center justify-center gap-2 px-6 py-2.5 rounded-lg text-xs font-semibold bg-blue-600 text-white hover:bg-blue-500 disabled:bg-blue-600/50 transition-all shadow-md shadow-blue-500/20"
                >
                  {loading ? (
                    <>
                      <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                      Computing Allocations...
                    </>
                  ) : (
                    <>
                      <Play className="w-3.5 h-3.5 fill-current" />
                      Allocate Subnets
                    </>
                  )}
                </button>
              </div>
            </div>
          </div>
        </div>
      </form>

      {/* Error Displays */}
      {clientError && (
        <div className="bg-amber-950/40 border border-amber-600/40 rounded-xl p-4 flex items-start gap-3 text-amber-200 text-xs">
          <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
          <div>
            <span className="font-semibold text-amber-300">Input Validation Warning: </span>
            {clientError}
          </div>
        </div>
      )}

      {exhaustionError && (
        <div className="bg-red-950/40 border border-red-600/50 rounded-xl p-4 text-xs space-y-2">
          <div className="flex items-center gap-2 text-red-300 font-semibold">
            <XCircle className="w-4 h-4 text-red-400 shrink-0" />
            Address Exhaustion Error (HTTP 400)
          </div>
          <p className="text-red-200/90 leading-relaxed">
            {exhaustionError.message}
          </p>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-1 font-mono text-[11px]">
            <div className="bg-slate-950/60 p-2 rounded border border-red-900/40">
              <span className="text-slate-400 block text-[10px] uppercase font-sans">Failed Subnet</span>
              <span className="text-red-200 font-bold">{exhaustionError.subnet_name}</span>
            </div>
            <div className="bg-slate-950/60 p-2 rounded border border-red-900/40">
              <span className="text-slate-400 block text-[10px] uppercase font-sans">Required Usable</span>
              <span className="text-red-200 font-bold">{`${exhaustionError.required_hosts} hosts`}</span>
            </div>
            <div className="bg-slate-950/60 p-2 rounded border border-red-900/40">
              <span className="text-slate-400 block text-[10px] uppercase font-sans">Required Block Size</span>
              <span className="text-red-200 font-bold">{`${exhaustionError.required_block_size} addresses`}</span>
            </div>
            <div className="bg-slate-950/60 p-2 rounded border border-red-900/40">
              <span className="text-slate-400 block text-[10px] uppercase font-sans">Available Remaining</span>
              <span className="text-amber-300 font-bold">{`${exhaustionError.available_capacity} addresses`}</span>
            </div>
          </div>
        </div>
      )}

      {apiError && !exhaustionError && (
        <div className="bg-red-950/40 border border-red-600/50 rounded-xl p-4 text-xs text-red-200 space-y-1">
          <div className="flex items-center gap-2 text-red-300 font-semibold">
            <XCircle className="w-4 h-4 text-red-400 shrink-0" />
            Backend Allocation Error
          </div>
          <p>{apiError}</p>
          {fieldErrors && (
            <ul className="list-disc pl-5 pt-1 space-y-0.5 text-red-300/80 font-mono text-[11px]">
              {Object.entries(fieldErrors).map(([field, msgs]) => (
                <li key={field}>
                  <strong className="text-red-200">{field}:</strong> {msgs.join(', ')}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {/* Results Section */}
      {allocationResult ? (
        <div className="space-y-6 pt-2">
          <div className="flex items-center justify-between border-b border-slate-800 pb-3">
            <h2 className="text-base font-bold text-slate-100 flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-400" />
              Allocation Results & Address Partitioning
            </h2>
            <span className="text-xs text-slate-400 font-mono">
              {`Root: ${allocationResult.root_network} (${allocationResult.root_netmask})`}
            </span>
          </div>

          {/* Metrics Summary Cards */}
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
            <div className="bg-slate-900/60 border border-slate-800 rounded-xl p-3.5">
              <span className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider block">Root Addresses</span>
              <span className="text-lg font-bold font-mono text-slate-100 mt-1 block">
                {allocationResult.total_root_addresses.toLocaleString()}
              </span>
              <span className="text-[10px] text-slate-400 font-mono">{`/${allocationResult.root_prefix_length} boundary`}</span>
            </div>

            <div className="bg-slate-900/60 border border-slate-800 rounded-xl p-3.5">
              <span className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider block">Allocated Addresses</span>
              <span className="text-lg font-bold font-mono text-blue-400 mt-1 block">
                {allocationResult.allocated_address_count.toLocaleString()}
              </span>
              <span className="text-[10px] text-slate-400 font-mono">All CIDR blocks</span>
            </div>

            <div className="bg-slate-900/60 border border-slate-800 rounded-xl p-3.5">
              <span className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider block">Unallocated Free</span>
              <span className="text-lg font-bold font-mono text-emerald-400 mt-1 block">
                {allocationResult.unallocated_address_count.toLocaleString()}
              </span>
              <span className="text-[10px] text-slate-400 font-mono">Free capacity</span>
            </div>

            <div className="bg-slate-900/60 border border-slate-800 rounded-xl p-3.5">
              <span className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider block">Space Utilization</span>
              <span className="text-lg font-bold font-mono text-amber-400 mt-1 block">
                {allocationResult.address_utilization_percentage}%
              </span>
              <div className="w-full bg-slate-800 rounded-full h-1 mt-1 overflow-hidden">
                <div
                  className="bg-amber-400 h-1 rounded-full"
                  style={{ width: `${Math.min(100, allocationResult.address_utilization_percentage)}%` }}
                />
              </div>
            </div>

            <div className="bg-slate-900/60 border border-slate-800 rounded-xl p-3.5">
              <span className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider block">Usable Capacity</span>
              <span className="text-lg font-bold font-mono text-cyan-400 mt-1 block">
                {allocationResult.total_usable_allocated.toLocaleString()}
              </span>
              <span className="text-[10px] text-slate-400 font-mono">Net/bcast excluded</span>
            </div>

            <div className="bg-slate-900/60 border border-slate-800 rounded-xl p-3.5">
              <span className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider block">Hosts Requested</span>
              <span className="text-lg font-bold font-mono text-purple-400 mt-1 block">
                {allocationResult.total_hosts_requested.toLocaleString()}
              </span>
              <span className="text-[10px] text-slate-400 font-mono">{allocationResult.subnets.length} subnets total</span>
            </div>
          </div>

          {/* Allocated Subnets Table */}
          <div className="bg-slate-900/60 border border-slate-800 rounded-xl overflow-hidden shadow-xs">
            <div className="px-5 py-3 border-b border-slate-800 bg-slate-950/40 flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-200">
                Allocated Subnet Assignments (Sorted Largest-First)
              </span>
              <span className="text-[11px] text-slate-400">
                {allocationResult.subnets.length} subnets successfully allocated
              </span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-950/80 text-slate-400 border-b border-slate-800 font-semibold uppercase tracking-wider text-[10px]">
                  <tr>
                    <th className="px-4 py-3">Subnet Name</th>
                    <th className="px-3 py-3 text-center">Req.</th>
                    <th className="px-3 py-3 text-center">Usable</th>
                    <th className="px-3 py-3">Prefix / Mask</th>
                    <th className="px-3 py-3">Network Address</th>
                    <th className="px-3 py-3">Broadcast Address</th>
                    <th className="px-3 py-3">Usable Host Range</th>
                    <th className="px-3 py-3">Gateway IP</th>
                    <th className="px-3 py-3 text-right">Efficiency</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 font-mono text-[11px]">
                  {allocationResult.subnets.map((sub) => (
                    <tr key={sub.name} className="hover:bg-slate-900/50 transition-colors">
                      <td className="px-4 py-3 font-sans font-medium text-slate-200 flex items-center gap-2">
                        <span className="w-2 h-2 rounded-full bg-blue-500 shrink-0" />
                        {sub.name}
                      </td>
                      <td className="px-3 py-3 text-center text-slate-400">{sub.required_hosts}</td>
                      <td className="px-3 py-3 text-center font-bold text-blue-400">{sub.allocated_hosts}</td>
                      <td className="px-3 py-3 text-slate-300">
                        <span className="font-bold text-amber-400">{`/${sub.prefix_length}`}</span>
                        <span className="text-slate-400 block text-[10px]">{sub.subnet_mask}</span>
                        <span className="text-slate-400 block text-[9px] font-mono">{`WC: ${sub.wildcard_mask}`}</span>
                      </td>
                      <td className="px-3 py-3 text-slate-200">{sub.network_address}</td>
                      <td className="px-3 py-3 text-slate-200">{sub.broadcast_address}</td>
                      <td className="px-3 py-3 text-emerald-400">{sub.usable_range}</td>
                      <td className="px-3 py-3 text-cyan-300">
                        {sub.gateway_ip ? sub.gateway_ip : <span className="text-slate-400 italic font-sans text-xs">None</span>}
                      </td>
                      <td className="px-3 py-3 text-right">
                        <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                          sub.efficiency_percentage >= 75
                            ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                            : 'bg-amber-500/10 text-amber-400 border border-amber-500/20'
                        }`}>
                          {sub.efficiency_percentage}%
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Unallocated Blocks Display */}
          <div className="bg-slate-900/60 border border-slate-800 rounded-xl p-4">
            <h3 className="text-xs font-semibold text-slate-300 uppercase tracking-wider mb-2 flex items-center gap-1.5">
              <HardDrive className="w-3.5 h-3.5 text-emerald-400" />
              Remaining Free CIDR Blocks (Hierarchical Address Exclusion)
            </h3>
            {allocationResult.unallocated_blocks.length > 0 ? (
              <div className="flex flex-wrap gap-2 pt-1">
                {allocationResult.unallocated_blocks.map((block) => (
                  <span
                    key={block}
                    className="px-2.5 py-1 rounded bg-slate-950 border border-emerald-500/30 text-emerald-400 font-mono text-xs font-medium"
                  >
                    {block}
                  </span>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-400 font-mono">
                0 free blocks remaining. Root network address capacity is 100% utilized.
              </p>
            )}
          </div>

          {/* Explainability & Allocation Rationale Card */}
          <div className="bg-slate-900/60 border border-slate-800 rounded-xl p-4 space-y-3">
            <button
              type="button"
              onClick={() => dispatch({ type: 'TOGGLE_RATIONALE' })}
              className="w-full flex items-center justify-between text-left text-xs font-semibold text-slate-200 hover:text-white transition-colors"
            >
              <div className="flex items-center gap-2">
                <HelpCircle className="w-4 h-4 text-blue-400" />
                Technical Allocation Rationale & Explainability
              </div>
              {expandedRationale ? <ChevronUp className="w-4 h-4 text-slate-400" /> : <ChevronDown className="w-4 h-4 text-slate-400" />}
            </button>

            <p className="text-xs text-slate-400 leading-relaxed">
              {allocationResult.allocation_rationale}
            </p>

            {expandedRationale && (
              <div className="space-y-2 pt-2 border-t border-slate-800/80">
                <span className="text-[11px] font-semibold text-slate-300 uppercase tracking-wider block">
                  Per-Subnet Calculation Breakdown
                </span>
                <div className="space-y-1.5 font-mono text-[11px]">
                  {allocationResult.subnets.map((sub) => (
                    <div key={sub.name} className="p-2.5 rounded bg-slate-950/60 border border-slate-800/60 text-slate-300">
                      <strong className="text-blue-400 font-sans">{sub.name} ({sub.network_address}/{sub.prefix_length}):</strong>{' '}
                      <span className="text-slate-400">{sub.rationale}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      ) : (
        /* Empty State */
        <div className="bg-slate-900/40 border border-slate-800/80 rounded-xl p-10 text-center space-y-3">
          <div className="w-12 h-12 rounded-full bg-slate-800/60 text-blue-400 flex items-center justify-center mx-auto">
            <Binary className="w-6 h-6" />
          </div>
          <h3 className="text-sm font-semibold text-slate-200">
            Awaiting Allocation Parameters
          </h3>
          <p className="text-xs text-slate-400 max-w-md mx-auto leading-relaxed">
            Configure your root IPv4 network and add subnet host requirements above, then click{' '}
            <strong className="text-slate-300">Allocate Subnets</strong> to compute collision-free VLSM subnets.
          </p>
        </div>
      )}
    </div>
  );
};
