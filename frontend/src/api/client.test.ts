import { describe, it, expect, vi, beforeEach } from 'vitest';
import {
  API_BASE_URL,
  fetchHealth,
  fetchScenarios,
  fetchScenarioById,
  validateScenario,
  fetchScenarioSchema,
  allocateSubnets,
  recommendRouting,
  fetchRoutingRules,
  recommendTopology,
  fetchTopologyRules,
  generateConfigs,
  fetchConfigRules,
  type NetworkInputPayload,
} from './client';

describe('API Client Suite', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('has a valid default API base URL', () => {
    expect(API_BASE_URL).toBeDefined();
    expect(API_BASE_URL).toContain('http');
  });

  describe('fetchHealth', () => {
    it('successfully parses health JSON when status is 200', async () => {
      const mockPayload = {
        status: 'healthy',
        service: 'NetArchitect Backend',
        version: '0.1.0',
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => mockPayload,
      });

      const result = await fetchHealth('http://localhost:8000');
      expect(result).toEqual(mockPayload);
    });

    it('throws error when status is not ok', async () => {
      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: false,
        status: 503,
      });

      await expect(fetchHealth('http://localhost:8000')).rejects.toThrow('HTTP 503');
    });
  });

  describe('fetchScenarios', () => {
    it('fetches and parses all scenarios from GET /api/scenarios', async () => {
      const mockPresets = [
        {
          id: 'campus_lan',
          title: 'Campus LAN',
          scenario_type: 'campus_lan',
          sites_count: 3,
          endpoints_count: 1600,
        },
        {
          id: 'metro_man',
          title: 'Metro MAN',
          scenario_type: 'metro_man',
          sites_count: 3,
          endpoints_count: 450,
        },
      ];

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => mockPresets,
      });

      const result = await fetchScenarios('http://localhost:8000');
      expect(result).toHaveLength(2);
      expect(result[0].id).toBe('campus_lan');
    });
  });

  describe('fetchScenarioById', () => {
    it('fetches specific scenario by ID', async () => {
      const mockPreset = {
        id: 'campus_lan',
        title: 'Campus LAN',
        sites_count: 3,
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => mockPreset,
      });

      const result = await fetchScenarioById('campus_lan', 'http://localhost:8000');
      expect(result.id).toBe('campus_lan');
    });

    it('throws when scenario is not found (404)', async () => {
      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: false,
        status: 404,
      });

      await expect(fetchScenarioById('unknown_preset', 'http://localhost:8000')).rejects.toThrow('HTTP 404');
    });
  });

  describe('validateScenario', () => {
    it('submits payload and returns valid response', async () => {
      const mockValidationResult = {
        is_valid: true,
        validation_status: 'valid',
        scenario_type: 'campus_lan',
        scenario_name: 'Engineering Campus',
        normalized_parameters: { sites_count: 3, endpoints_count: 1600 },
        specified_parameters: ['sites_count', 'endpoints_count'],
        unspecified_parameters: ['users_count'],
        errors: [],
        warnings: [],
        messages: ['Validated successfully'],
        field_errors: {},
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => mockValidationResult,
      });

      const payload: NetworkInputPayload = {
        scenario_type: 'campus_lan',
        network_name: 'Engineering Campus',
        sites_count: 3,
        endpoints_count: 1600,
      };

      const result = await validateScenario(payload, 'http://localhost:8000');
      expect(result.is_valid).toBe(true);
      expect(result.validation_status).toBe('valid');
      expect(result.errors).toHaveLength(0);
    });

    it('handles 422 schema validation errors from FastAPI', async () => {
      const mock422 = {
        detail: [
          {
            loc: ['body', 'endpoints_count'],
            msg: 'Input should be greater than or equal to 0',
            type: 'greater_than_equal',
          },
        ],
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: false,
        status: 422,
        json: async () => mock422,
      });

      const payload: NetworkInputPayload = {
        scenario_type: 'custom',
        network_name: 'Invalid Test',
        sites_count: 1,
        endpoints_count: -5,
      };

      const result = await validateScenario(payload, 'http://localhost:8000');
      expect(result.is_valid).toBe(false);
      expect(result.validation_status).toBe('invalid');
      expect(result.field_errors['endpoints_count']).toBeDefined();
    });
  });

  describe('fetchScenarioSchema', () => {
    it('retrieves schema definition', async () => {
      const mockSchema = {
        supported_scenario_types: ['campus_lan', 'metro_man', 'global_wan', 'custom'],
        supported_resiliency_levels: ['standard', 'high', 'mission_critical'],
        fields: [{ field_name: 'sites_count', data_type: 'integer', required: true }],
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => mockSchema,
      });

      const result = await fetchScenarioSchema('http://localhost:8000');
      expect(result.supported_scenario_types).toContain('campus_lan');
      expect(result.fields[0].field_name).toBe('sites_count');
    });
  });

  describe('allocateSubnets', () => {
    it('submits valid VLSM request and parses 200 response', async () => {
      const mockAllocationResult = {
        root_network: '192.168.10.0/24',
        root_netmask: '255.255.255.0',
        root_prefix_length: 24,
        total_root_addresses: 256,
        total_hosts_requested: 75,
        total_usable_allocated: 92,
        allocated_address_count: 96,
        unallocated_address_count: 160,
        address_utilization_percentage: 37.5,
        subnets: [
          {
            name: 'Eng',
            required_hosts: 50,
            allocated_hosts: 62,
            total_addresses: 64,
            prefix_length: 26,
            subnet_mask: '255.255.255.192',
            wildcard_mask: '0.0.0.63',
            network_address: '192.168.10.0',
            broadcast_address: '192.168.10.63',
            first_usable_ip: '192.168.10.1',
            last_usable_ip: '192.168.10.62',
            usable_range: '192.168.10.1 - 192.168.10.62',
            gateway_ip: '192.168.10.1',
            efficiency_percentage: 80.65,
            rationale: 'Requested 50 usable hosts.',
          },
        ],
        unallocated_blocks: ['192.168.10.64/26', '192.168.10.128/25'],
        allocation_rationale: 'Successfully allocated 1 subnet.',
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => mockAllocationResult,
      });

      const payload = {
        root_network: '192.168.10.0/24',
        subnets: [{ name: 'Eng', required_hosts: 50 }],
        gateway_preference: 'first_usable' as const,
      };

      const result = await allocateSubnets(payload, 'http://localhost:8000');
      expect(result.root_network).toBe('192.168.10.0/24');
      expect(result.subnets).toHaveLength(1);
      expect(result.subnets[0].prefix_length).toBe(26);
      expect(result.subnets[0].gateway_ip).toBe('192.168.10.1');
      expect(result.unallocated_blocks).toHaveLength(2);
    });

    it('handles 400 AddressExhaustionError with structured details', async () => {
      const mock400 = {
        detail: {
          error_type: 'AddressExhaustionError',
          subnet_name: 'OverflowLAN',
          required_hosts: 200,
          required_block_size: 256,
          root_network: '192.168.1.0/25',
          available_capacity: 0,
          message: 'Address exhaustion in root network 192.168.1.0/25',
        },
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: false,
        status: 400,
        json: async () => mock400,
      });

      try {
        await allocateSubnets(
          {
            root_network: '192.168.1.0/25',
            subnets: [{ name: 'OverflowLAN', required_hosts: 200 }],
          },
          'http://localhost:8000'
        );
        expect.fail('Should have thrown an AddressExhaustionError');
      } catch (err: any) {
        expect(err.statusCode).toBe(400);
        expect(err.exhaustionDetail).toBeDefined();
        expect(err.exhaustionDetail.subnet_name).toBe('OverflowLAN');
        expect(err.message).toContain('Address exhaustion');
      }
    });

    it('handles 422 schema validation errors from FastAPI', async () => {
      const mock422 = {
        detail: [
          {
            loc: ['body', 'root_network'],
            msg: 'Invalid IPv4 root network: 192.168.1.25/24 has host bits set',
            type: 'value_error',
          },
        ],
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: false,
        status: 422,
        json: async () => mock422,
      });

      try {
        await allocateSubnets(
          {
            root_network: '192.168.1.25/24',
            subnets: [{ name: 'LAN1', required_hosts: 10 }],
          },
          'http://localhost:8000'
        );
        expect.fail('Should have thrown a 422 error');
      } catch (err: any) {
        expect(err.statusCode).toBe(422);
        expect(err.fieldErrors['root_network']).toBeDefined();
        expect(err.message).toContain('root_network');
      }
    });

    it('handles unexpected 500 server errors', async () => {
      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: false,
        status: 500,
        json: async () => ({}),
      });

      await expect(
        allocateSubnets(
          {
            root_network: '10.0.0.0/24',
            subnets: [{ name: 'LAN1', required_hosts: 10 }],
          },
          'http://localhost:8000'
        )
      ).rejects.toThrow('HTTP 500');
    });
  });

  describe('recommendRouting', () => {
    it('successfully calls POST /api/routing/recommend and parses response', async () => {
      const mockResult = {
        architecture_type: 'single_area_ospf',
        primary_protocol: 'OSPFv2 (Single Backbone Area 0)',
        interior_gateway_protocol: 'OSPFv2',
        exterior_gateway_protocol: null,
        is_multi_area: false,
        ospf_areas: [
          {
            area_id: '0',
            area_type: 'backbone',
            description: 'Backbone',
            is_backbone: true,
            assigned_sites: ['HQ'],
            abr_routers: [],
            summary_routes: [],
            rationale: 'Backbone area',
          },
        ],
        bgp_design: null,
        routing_domains: [],
        summarization_strategy: 'No summarization needed',
        technical_justification: 'Single site',
        dijkstra_link_state_explanation: 'SPF algorithm',
        assumptions: [],
        warnings: [],
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => mockResult,
      });

      const res = await recommendRouting(
        {
          network_name: 'Test Network',
          scenario_type: 'campus_lan',
          sites_count: 1,
        },
        'http://localhost:8000'
      );

      expect(res.architecture_type).toBe('single_area_ospf');
      expect(res.ospf_areas).toHaveLength(1);
    });

    it('handles 422 validation errors with fieldErrors', async () => {
      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: false,
        status: 422,
        json: async () => ({
          detail: [{ loc: ['body', 'sites_count'], msg: 'must be an integer, not a boolean' }],
        }),
      });

      try {
        await recommendRouting(
          { network_name: 'Test', scenario_type: 'campus_lan', sites_count: true as any },
          'http://localhost:8000'
        );
        expect.fail('Should have failed with 422');
      } catch (err: any) {
        expect(err.statusCode).toBe(422);
        expect(err.fieldErrors['sites_count']).toBeDefined();
      }
    });

    it('fetches routing rules from GET /api/routing/rules', async () => {
      const mockRules = {
        engine: 'NetArchitect Routing Decision Engine',
        version: '1.0.0',
        criteria: { single_area_ospf: { subnet_threshold: '< 50 subnets' } },
        asn_specifications: { valid_range: '1 to 4294967294' },
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => mockRules,
      });

      const rules = await fetchRoutingRules('http://localhost:8000');
      expect(rules.engine).toContain('Routing');
      expect(rules.criteria.single_area_ospf).toBeDefined();
    });
  });

  describe('recommendTopology', () => {
    it('successfully calls POST /api/topology/recommend and parses response', async () => {
      const mockResult = {
        topology_type: 'hierarchical',
        total_nodes_count: 5,
        total_connections_count: 6,
        logical_nodes: [
          {
            node_id: 'core-sw-01',
            name: 'Core 01',
            role: 'core_router',
            site_id: 'site-campus',
            tier: 'core',
            redundancy_group: 'core-pair',
          },
        ],
        logical_connections: [],
        redundancy_characteristics: {
          resiliency_level: 'standard',
          is_fault_tolerant: false,
          dual_homed_spokes: false,
          single_points_of_failure_count: 1,
          spof_nodes: ['core-sw-01'],
          redundancy_mechanism: 'Standard',
          failover_description: 'Failover desc',
        },
        rationale: 'Hierarchical campus tree',
        trade_offs: [],
        assumptions: [],
        warnings: [],
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => mockResult,
      });

      const res = await recommendTopology(
        {
          network_name: 'Campus Tree',
          scenario_type: 'campus_lan',
          sites_count: 1,
        },
        'http://localhost:8000'
      );

      expect(res.topology_type).toBe('hierarchical');
      expect(res.total_nodes_count).toBe(5);
    });

    it('fetches topology rules from GET /api/topology/rules', async () => {
      const mockRules = {
        engine: 'NetArchitect Topology Decision Engine',
        version: '1.0.0',
        criteria: { hierarchical: { applicability: 'Campus' } },
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => mockRules,
      });

      const rules = await fetchTopologyRules('http://localhost:8000');
      expect(rules.engine).toContain('Topology');
      expect(rules.criteria.hierarchical).toBeDefined();
    });
  });

  describe('generateConfigs and fetchConfigRules', () => {
    it('successfully posts to /api/config/generate and returns device configs', async () => {
      const mockResult = {
        network_name: 'Test Net',
        scenario_type: 'campus_lan',
        total_devices_configured: 1,
        device_configurations: [
          {
            device_id: 'sw-01',
            hostname: 'SW-01',
            role: 'access_switch',
            tier: 'access',
            sections: [],
            raw_config: 'hostname SW-01\nend',
          },
        ],
        assumptions: ['Illustrative Router IDs'],
        warnings: [],
        generation_metadata: {},
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => mockResult,
      });

      const res = await generateConfigs(
        {
          network_name: 'Test Net',
          scenario_type: 'campus_lan',
        },
        'http://localhost:8000'
      );

      expect(res.total_devices_configured).toBe(1);
      expect(res.device_configurations[0].hostname).toBe('SW-01');
    });

    it('handles 400 error from /api/config/generate', async () => {
      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: false,
        status: 400,
        json: async () => ({
          detail: {
            error_type: 'ConfigurationGenerationError',
            message: 'No devices available',
          },
        }),
      });

      await expect(
        generateConfigs(
          {
            network_name: 'Empty Net',
            scenario_type: 'campus_lan',
          },
          'http://localhost:8000'
        )
      ).rejects.toThrow('No devices available');
    });

    it('fetches config rules from GET /api/config/rules', async () => {
      const mockRules = {
        engine: 'NetArchitect Cisco IOS Configuration Synthesis Engine',
        version: '1.0.0',
        supported_roles: ['core_router', 'access_switch'],
        ios_standards: {},
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => mockRules,
      });

      const rules = await fetchConfigRules('http://localhost:8000');
      expect(rules.engine).toContain('Cisco IOS');
      expect(rules.supported_roles).toContain('core_router');
    });
  });
});
