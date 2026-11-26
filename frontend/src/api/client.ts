export interface HealthResponse {
  status: string;
  service: string;
  version: string;
}

export interface BackendScenarioPreset {
  id: string;
  title: string;
  scenario_type: 'campus_lan' | 'metro_man' | 'global_wan' | 'custom';
  category: string;
  badge: string;
  summary: string;
  description: string;
  sites_count: number;
  endpoints_count: number;
  users_count: number | null;
  scale_description: string;
  max_link_distance_m: number | null;
  environment_type: string;
  networking_focus: string[];
  technical_requirements: Record<string, string>;
  specified_parameters: string[];
  unspecified_parameters: string[];
}

export interface NetworkInputPayload {
  scenario_type: 'campus_lan' | 'metro_man' | 'global_wan' | 'custom';
  network_name: string;
  sites_count: number;
  endpoints_count: number;
  users_count?: number | null;
  max_link_distance_m?: number | null;
  endpoint_density?: string | null;
  required_bandwidth_mbps?: number | null;
  resiliency_level?: 'standard' | 'high' | 'mission_critical';
  redundancy_requirements?: string | null;
  descriptive_requirements?: string[];
}

export interface ValidationResultPayload {
  is_valid: boolean;
  validation_status: 'valid' | 'valid_with_warnings' | 'invalid';
  scenario_type: string;
  scenario_name: string;
  normalized_parameters: Record<string, any>;
  specified_parameters: string[];
  unspecified_parameters: string[];
  errors: string[];
  warnings: string[];
  messages: string[];
  field_errors: Record<string, string[]>;
}

export interface SchemaFieldMetadata {
  field_name: string;
  data_type: string;
  required: boolean;
  description: string;
  constraints: string;
  accepted_values?: string[] | null;
  default_value?: any;
}

export interface ScenarioSchemaResponse {
  supported_scenario_types: string[];
  supported_resiliency_levels: string[];
  fields: SchemaFieldMetadata[];
}

export const API_BASE_URL: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, '') ||
  'http://localhost:8000';

export async function fetchHealth(baseUrl: string = API_BASE_URL): Promise<HealthResponse> {
  const response = await fetch(`${baseUrl}/api/health`, {
    headers: { Accept: 'application/json' },
  });
  if (!response.ok) {
    throw new Error(`API health check returned HTTP ${response.status}`);
  }
  return response.json();
}

export async function fetchScenarios(baseUrl: string = API_BASE_URL): Promise<BackendScenarioPreset[]> {
  const response = await fetch(`${baseUrl}/api/scenarios`, {
    headers: { Accept: 'application/json' },
  });
  if (!response.ok) {
    throw new Error(`Failed to fetch scenarios: HTTP ${response.status}`);
  }
  return response.json();
}

export async function fetchScenarioById(
  id: string,
  baseUrl: string = API_BASE_URL
): Promise<BackendScenarioPreset> {
  const response = await fetch(`${baseUrl}/api/scenarios/${encodeURIComponent(id)}`, {
    headers: { Accept: 'application/json' },
  });
  if (!response.ok) {
    throw new Error(`Scenario '${id}' not found: HTTP ${response.status}`);
  }
  return response.json();
}

export async function validateScenario(
  payload: NetworkInputPayload,
  baseUrl: string = API_BASE_URL
): Promise<ValidationResultPayload> {
  const response = await fetch(`${baseUrl}/api/scenarios/validate`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
  });

  if (response.status === 422) {
    // Pydantic schema validation error format
    const errData = await response.json();
    const errors: string[] = [];
    const fieldErrors: Record<string, string[]> = {};
    if (Array.isArray(errData.detail)) {
      errData.detail.forEach((e: any) => {
        const field = e.loc ? e.loc[e.loc.length - 1] : 'request';
        const msg = `${field}: ${e.msg}`;
        errors.push(msg);
        fieldErrors[field] = fieldErrors[field] ? [...fieldErrors[field], msg] : [msg];
      });
    } else {
      errors.push('Malformed request parameters.');
    }
    return {
      is_valid: false,
      validation_status: 'invalid',
      scenario_type: payload.scenario_type,
      scenario_name: payload.network_name || 'Untitled Network',
      normalized_parameters: payload as any,
      specified_parameters: Object.keys(payload),
      unspecified_parameters: [],
      errors,
      warnings: [],
      messages: ['Request validation rejected by FastAPI schema.'],
      field_errors: fieldErrors,
    };
  }

  if (!response.ok) {
    throw new Error(`Validation service failed with HTTP ${response.status}`);
  }

  return response.json();
}

export async function fetchScenarioSchema(baseUrl: string = API_BASE_URL): Promise<ScenarioSchemaResponse> {
  const response = await fetch(`${baseUrl}/api/scenarios/schema`, {
    headers: { Accept: 'application/json' },
  });
  if (!response.ok) {
    throw new Error(`Failed to fetch schema: HTTP ${response.status}`);
  }
  return response.json();
}

// =============================================================================
// VLSM Subnetting API Contracts & Functions
// =============================================================================

export type GatewayPreference = 'first_usable' | 'last_usable' | 'none';

export interface SubnetRequirementPayload {
  name: string;
  required_hosts: number;
  description?: string | null;
}

export interface VLSMAllocationPayload {
  root_network: string;
  subnets: SubnetRequirementPayload[];
  gateway_preference?: GatewayPreference;
}

export interface AllocatedSubnetResult {
  name: string;
  required_hosts: number;
  allocated_hosts: number;
  total_addresses: number;
  prefix_length: number;
  subnet_mask: string;
  wildcard_mask: string;
  network_address: string;
  broadcast_address: string;
  first_usable_ip: string;
  last_usable_ip: string;
  usable_range: string;
  gateway_ip: string | null;
  efficiency_percentage: number;
  rationale: string;
}

export interface VLSMAllocationResult {
  root_network: string;
  root_netmask: string;
  root_prefix_length: number;
  total_root_addresses: number;
  total_hosts_requested: number;
  total_usable_allocated: number;
  allocated_address_count: number;
  unallocated_address_count: number;
  address_utilization_percentage: number;
  subnets: AllocatedSubnetResult[];
  unallocated_blocks: string[];
  allocation_rationale: string;
}

export interface AddressExhaustionDetail {
  error_type: 'AddressExhaustionError';
  subnet_name: string;
  required_hosts: number;
  required_block_size: number;
  root_network: string;
  available_capacity: number;
  message: string;
}

export async function allocateSubnets(
  payload: VLSMAllocationPayload,
  baseUrl: string = API_BASE_URL
): Promise<VLSMAllocationResult> {
  const response = await fetch(`${baseUrl}/api/vlsm/allocate`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
  });

  if (response.status === 400) {
    const errorData = await response.json().catch(() => ({}));
    const detail = errorData.detail;
    if (detail && typeof detail === 'object' && detail.error_type === 'AddressExhaustionError') {
      const err = new Error(detail.message || 'Address exhaustion in root network');
      (err as any).exhaustionDetail = detail as AddressExhaustionDetail;
      (err as any).statusCode = 400;
      throw err;
    }
    const msg = typeof detail === 'string' ? detail : (detail?.message || 'Invalid allocation request');
    const err = new Error(msg);
    (err as any).statusCode = 400;
    throw err;
  }

  if (response.status === 422) {
    const errData = await response.json().catch(() => ({}));
    const errors: string[] = [];
    const fieldErrors: Record<string, string[]> = {};
    if (Array.isArray(errData.detail)) {
      errData.detail.forEach((e: any) => {
        const field = e.loc ? e.loc[e.loc.length - 1] : 'request';
        const msg = `${field}: ${e.msg}`;
        errors.push(msg);
        fieldErrors[field] = fieldErrors[field] ? [...fieldErrors[field], msg] : [msg];
      });
    } else {
      errors.push('Validation error occurred');
    }
    const err = new Error(errors.join(', ') || 'Schema validation rejected by FastAPI');
    (err as any).fieldErrors = fieldErrors;
    (err as any).statusCode = 422;
    throw err;
  }

  if (!response.ok) {
    throw new Error(`Allocation service failed with HTTP ${response.status}`);
  }

  return response.json();
}

// =============================================================================
// Routing Recommendation API Contracts & Functions (Phase 6)
// =============================================================================

export interface ExternalASPayload {
  asn: number;
  name: string;
  peering_type?: string;
  description?: string | null;
}

export interface SiteRoutingPayload {
  site_id: string;
  name: string;
  role?: string;
  subnets_count?: number | null;
  is_cloud?: boolean;
}

export interface RoutingRecommendationPayload {
  network_name: string;
  scenario_type: 'campus_lan' | 'metro_man' | 'global_wan' | 'custom' | 'branch_office';
  sites_count: number;
  subnets_count?: number | null;
  endpoints_count?: number | null;
  resiliency_level?: 'standard' | 'high' | 'mission_critical';
  has_cloud_connectivity?: boolean;
  cloud_provider?: string | null;
  local_asn?: number | null;
  external_autonomous_systems?: ExternalASPayload[];
  sites?: SiteRoutingPayload[] | null;
  explicit_routing_protocol?: string | null;
  explicit_multi_area?: boolean | null;
}

export interface OSPFAreaDesignResult {
  area_id: string;
  area_type: string;
  description: string;
  is_backbone: boolean;
  assigned_sites: string[];
  abr_routers: string[];
  summary_routes: string[];
  rationale: string;
}

export interface BGPNeighborResult {
  peer_name: string;
  remote_asn: number;
  peering_type: string;
  peer_ip: string | null;
  description: string;
  route_policy: string;
}

export interface BGPDesignResult {
  bgp_enabled: boolean;
  local_asn: number | null;
  bgp_type: string | null;
  neighbors: BGPNeighborResult[];
  redistribution_policy: string | null;
  rationale: string;
}

export interface RoutingDomainResult {
  domain_id: string;
  name: string;
  protocol: string;
  asn: number | null;
  scope: string;
  description: string;
}

export interface RoutingRecommendationResult {
  architecture_type: string;
  primary_protocol: string;
  interior_gateway_protocol: string | null;
  exterior_gateway_protocol: string | null;
  is_multi_area: boolean;
  ospf_areas: OSPFAreaDesignResult[];
  bgp_design: BGPDesignResult | null;
  routing_domains: RoutingDomainResult[];
  summarization_strategy: string | null;
  technical_justification: string;
  dijkstra_link_state_explanation: string;
  assumptions: string[];
  warnings: string[];
}

export interface RoutingRulesResponse {
  engine: string;
  version: string;
  criteria: Record<string, any>;
  asn_specifications: Record<string, string>;
}

export async function recommendRouting(
  payload: RoutingRecommendationPayload,
  baseUrl: string = API_BASE_URL
): Promise<RoutingRecommendationResult> {
  const response = await fetch(`${baseUrl}/api/routing/recommend`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
  });

  if (response.status === 400) {
    const errorData = await response.json().catch(() => ({}));
    const detail = errorData.detail;
    const msg = typeof detail === 'string' ? detail : (detail?.message || 'Invalid routing configuration');
    const err = new Error(msg);
    (err as any).statusCode = 400;
    (err as any).errorDetail = detail;
    throw err;
  }

  if (response.status === 422) {
    const errData = await response.json().catch(() => ({}));
    const errors: string[] = [];
    const fieldErrors: Record<string, string[]> = {};
    if (Array.isArray(errData.detail)) {
      errData.detail.forEach((e: any) => {
        const field = e.loc ? e.loc[e.loc.length - 1] : 'request';
        const msg = `${field}: ${e.msg}`;
        errors.push(msg);
        fieldErrors[field] = fieldErrors[field] ? [...fieldErrors[field], msg] : [msg];
      });
    } else {
      errors.push('Validation error occurred');
    }
    const err = new Error(errors.join(', ') || 'Schema validation rejected by FastAPI');
    (err as any).fieldErrors = fieldErrors;
    (err as any).statusCode = 422;
    throw err;
  }

  if (!response.ok) {
    throw new Error(`Routing recommendation service failed with HTTP ${response.status}`);
  }

  return response.json();
}

export async function fetchRoutingRules(baseUrl: string = API_BASE_URL): Promise<RoutingRulesResponse> {
  const response = await fetch(`${baseUrl}/api/routing/rules`, {
    headers: { Accept: 'application/json' },
  });
  if (!response.ok) {
    throw new Error(`Failed to fetch routing rules: HTTP ${response.status}`);
  }
  return response.json();
}

// =============================================================================
// Topology Recommendation API Contracts & Functions (Phase 6)
// =============================================================================

export interface SiteTopologyPayload {
  site_id: string;
  name: string;
  role?: string;
  is_cloud?: boolean;
  endpoints_count?: number | null;
}

export interface TopologyRecommendationPayload {
  network_name: string;
  scenario_type: 'campus_lan' | 'metro_man' | 'global_wan' | 'custom' | 'branch_office';
  sites_count: number;
  endpoints_count?: number | null;
  required_bandwidth_mbps?: number | null;
  resiliency_level?: 'standard' | 'high' | 'mission_critical';
  has_cloud_connectivity?: boolean;
  cloud_provider?: string | null;
  max_link_distance_m?: number | null;
  sites?: SiteTopologyPayload[] | null;
  explicit_topology_type?: string | null;
}

export interface LogicalNodeResult {
  node_id: string;
  name: string;
  role: string;
  site_id: string;
  tier: string;
  redundancy_group: string | null;
}

export interface LogicalConnectionResult {
  connection_id: string;
  source_node: string;
  target_node: string;
  connection_type: string;
  is_redundant: boolean;
  link_role: string;
  bandwidth_capacity: string | null;
  rationale: string | null;
}

export interface RedundancyCharacteristicsResult {
  resiliency_level: string;
  is_fault_tolerant: boolean;
  dual_homed_spokes: boolean;
  single_points_of_failure_count: number;
  spof_nodes: string[];
  redundancy_mechanism: string;
  failover_description: string;
}

export interface TopologyRecommendationResult {
  topology_type: string;
  total_nodes_count: number;
  total_connections_count: number;
  logical_nodes: LogicalNodeResult[];
  logical_connections: LogicalConnectionResult[];
  redundancy_characteristics: RedundancyCharacteristicsResult;
  rationale: string;
  trade_offs: string[];
  assumptions: string[];
  warnings: string[];
}

export interface TopologyRulesResponse {
  engine: string;
  version: string;
  criteria: Record<string, any>;
}

export async function recommendTopology(
  payload: TopologyRecommendationPayload,
  baseUrl: string = API_BASE_URL
): Promise<TopologyRecommendationResult> {
  const response = await fetch(`${baseUrl}/api/topology/recommend`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
  });

  if (response.status === 400) {
    const errorData = await response.json().catch(() => ({}));
    const detail = errorData.detail;
    const msg = typeof detail === 'string' ? detail : (detail?.message || 'Invalid topology configuration');
    const err = new Error(msg);
    (err as any).statusCode = 400;
    (err as any).errorDetail = detail;
    throw err;
  }

  if (response.status === 422) {
    const errData = await response.json().catch(() => ({}));
    const errors: string[] = [];
    const fieldErrors: Record<string, string[]> = {};
    if (Array.isArray(errData.detail)) {
      errData.detail.forEach((e: any) => {
        const field = e.loc ? e.loc[e.loc.length - 1] : 'request';
        const msg = `${field}: ${e.msg}`;
        errors.push(msg);
        fieldErrors[field] = fieldErrors[field] ? [...fieldErrors[field], msg] : [msg];
      });
    } else {
      errors.push('Validation error occurred');
    }
    const err = new Error(errors.join(', ') || 'Schema validation rejected by FastAPI');
    (err as any).fieldErrors = fieldErrors;
    (err as any).statusCode = 422;
    throw err;
  }

  if (!response.ok) {
    throw new Error(`Topology recommendation service failed with HTTP ${response.status}`);
  }

  return response.json();
}

export async function fetchTopologyRules(baseUrl: string = API_BASE_URL): Promise<TopologyRulesResponse> {
  const response = await fetch(`${baseUrl}/api/topology/rules`, {
    headers: { Accept: 'application/json' },
  });
  if (!response.ok) {
    throw new Error(`Failed to fetch topology rules: HTTP ${response.status}`);
  }
  return response.json();
}

// =============================================================================
// Cisco IOS Configuration Generator Client API
// =============================================================================

export interface VlanDefinitionPayload {
  vlan_id: number;
  name: string;
  subnet_cidr?: string | null;
  gateway_ip?: string | null;
  subnet_mask?: string | null;
  description?: string | null;
}

export interface ConfigGenerationPayload {
  network_name: string;
  scenario_type: 'campus_lan' | 'metro_man' | 'global_wan' | 'custom' | 'branch_office';
  topology?: TopologyRecommendationResult | null;
  routing?: RoutingRecommendationResult | null;
  vlsm_allocation?: VLSMAllocationResult | null;
  devices?: LogicalNodeResult[] | null;
  connections?: LogicalConnectionResult[] | null;
  subnets?: AllocatedSubnetResult[] | null;
  vlans?: VlanDefinitionPayload[] | null;
  target_device_ids?: string[] | null;
  ospf_process_id?: number;
  enable_rstp?: boolean;
  include_acl?: boolean;
  domain_name?: string;
}

export interface ConfigSectionResult {
  section_type: string;
  title: string;
  commands: string[];
}

export interface DeviceConfigurationResult {
  device_id: string;
  hostname: string;
  role: string;
  tier: string;
  sections: ConfigSectionResult[];
  raw_config: string;
}

export interface ConfigGenerationResult {
  network_name: string;
  scenario_type: string;
  total_devices_configured: number;
  device_configurations: DeviceConfigurationResult[];
  assumptions: string[];
  warnings: string[];
  generation_metadata: Record<string, any>;
}

export interface ConfigRulesResult {
  engine: string;
  version: string;
  supported_roles: string[];
  ios_standards: Record<string, any>;
}

export async function generateConfigs(
  payload: ConfigGenerationPayload,
  baseUrl: string = API_BASE_URL
): Promise<ConfigGenerationResult> {
  const response = await fetch(`${baseUrl}/api/config/generate`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
  });

  if (response.status === 400) {
    const errorData = await response.json().catch(() => ({}));
    const detail = errorData.detail;
    const msg = typeof detail === 'string' ? detail : (detail?.message || 'Configuration generation rejected');
    const err = new Error(msg);
    (err as any).statusCode = 400;
    (err as any).errorDetail = detail;
    throw err;
  }

  if (response.status === 422) {
    const errData = await response.json().catch(() => ({}));
    const errors: string[] = [];
    const fieldErrors: Record<string, string[]> = {};
    if (Array.isArray(errData.detail)) {
      errData.detail.forEach((e: any) => {
        const field = e.loc ? e.loc[e.loc.length - 1] : 'request';
        const msg = `${field}: ${e.msg}`;
        errors.push(msg);
        fieldErrors[field] = fieldErrors[field] ? [...fieldErrors[field], msg] : [msg];
      });
    } else {
      errors.push('Validation error occurred');
    }
    const err = new Error(errors.join(', ') || 'Schema validation rejected by FastAPI');
    (err as any).fieldErrors = fieldErrors;
    (err as any).statusCode = 422;
    throw err;
  }

  if (!response.ok) {
    throw new Error(`Configuration generation service failed with HTTP ${response.status}`);
  }

  return response.json();
}

export async function fetchConfigRules(baseUrl: string = API_BASE_URL): Promise<ConfigRulesResult> {
  const response = await fetch(`${baseUrl}/api/config/rules`, {
    headers: { Accept: 'application/json' },
  });
  if (!response.ok) {
    throw new Error(`Failed to fetch configuration rules: HTTP ${response.status}`);
  }
  return response.json();
}
