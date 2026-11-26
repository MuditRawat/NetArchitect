import { describe, it, expect } from 'vitest';
import { renderToString } from 'react-dom/server';
import { TopologyPage } from './TopologyPage';
import type { TopologyRecommendationResult } from '../../api/client';

const mockFaultTolerantTopology: TopologyRecommendationResult = {
  topology_type: 'full_mesh',
  total_nodes_count: 3,
  total_connections_count: 3,
  logical_nodes: [
    {
      node_id: 'rtr-site1-edge',
      name: 'Core/Edge Router (Site 1)',
      role: 'core_router',
      site_id: 'site-1',
      tier: 'core',
      redundancy_group: null,
    },
    {
      node_id: 'rtr-site2-edge',
      name: 'Core/Edge Router (Site 2)',
      role: 'core_router',
      site_id: 'site-2',
      tier: 'core',
      redundancy_group: null,
    },
    {
      node_id: 'rtr-site3-edge',
      name: 'Core/Edge Router (Site 3)',
      role: 'core_router',
      site_id: 'site-3',
      tier: 'core',
      redundancy_group: null,
    },
  ],
  logical_connections: [
    {
      connection_id: 'mesh-link-01',
      source_node: 'rtr-site1-edge',
      target_node: 'rtr-site2-edge',
      connection_type: 'routed_point_to_point',
      is_redundant: true,
      link_role: 'peer',
      bandwidth_capacity: '10 Gbps',
      rationale: 'Direct dark fiber circuit',
    },
    {
      connection_id: 'mesh-link-02',
      source_node: 'rtr-site1-edge',
      target_node: 'rtr-site3-edge',
      connection_type: 'routed_point_to_point',
      is_redundant: true,
      link_role: 'peer',
      bandwidth_capacity: '10 Gbps',
      rationale: 'Direct dark fiber circuit',
    },
    {
      connection_id: 'mesh-link-03',
      source_node: 'rtr-site2-edge',
      target_node: 'rtr-site3-edge',
      connection_type: 'routed_point_to_point',
      is_redundant: true,
      link_role: 'peer',
      bandwidth_capacity: '10 Gbps',
      rationale: 'Direct dark fiber circuit',
    },
  ],
  redundancy_characteristics: {
    resiliency_level: 'mission_critical',
    is_fault_tolerant: true,
    dual_homed_spokes: true,
    single_points_of_failure_count: 0,
    spof_nodes: [],
    redundancy_mechanism: 'Dual-homed uplinks with hardware BFD fast-detection',
    failover_description: 'Topology survives any single link or node failure without partitioning.',
  },
  rationale: 'A Full Mesh topology is strictly recommended for low-latency point-to-point transit.',
  trade_offs: [
    'Scalability limitation: Link count scales as O(N^2).',
    'Router port density: Every router must dedicate interfaces to all other sites.',
  ],
  assumptions: ['Logical fault tolerance assumes physical path diversity (separate conduits).'],
  warnings: [],
};

const mockSpofTopology: TopologyRecommendationResult = {
  ...mockFaultTolerantTopology,
  topology_type: 'hub_and_spoke',
  redundancy_characteristics: {
    resiliency_level: 'standard',
    is_fault_tolerant: false,
    dual_homed_spokes: false,
    single_points_of_failure_count: 1,
    spof_nodes: ['rtr-hq-hub-01'],
    redundancy_mechanism: 'Single-homed paths present (1 bridge, 1 articulation point).',
    failover_description: 'Failure at the central hub isolates the branch spokes.',
  },
  warnings: ['Central hub router is a single point of failure.'],
};

describe('TopologyPage Component Suite', () => {
  it('renders initial form and empty state when no result is present', () => {
    const html = renderToString(<TopologyPage />);
    expect(html).toContain('Network Topology Design');
    expect(html).toContain('Topology Synthesis Parameters');
    expect(html).toContain('No Topology Generated Yet');
    expect(html).toContain('Recommend Topology');
  });

  it('renders fault-tolerant full mesh topology with SVG elements', () => {
    const html = renderToString(<TopologyPage initialResult={mockFaultTolerantTopology} />);
    expect(html.toLowerCase()).toContain('full mesh');
    expect(html).toContain('Fully Fault-Tolerant (Survives Single Link/Node Cut)');
    expect(html).toContain('rtr-site1-edge');
    expect(html).toContain('rtr-site2-edge');
    expect(html).toContain('mesh-link-01');
    expect(html).toContain('10 Gbps');
    expect(html).toContain('Scalability limitation: Link count scales as O(N^2).');
    expect(html).toContain('<svg');
  });

  it('renders SPOF warning badge and lists affected devices for standard resiliency', () => {
    const html = renderToString(<TopologyPage initialResult={mockSpofTopology} />);
    expect(html.toLowerCase()).toContain('hub and spoke');
    expect(html).toContain('Single Points of Failure Present');
    expect(html).toContain('SPOF Nodes');
    expect(html).toContain('rtr-hq-hub-01');
    expect(html).toContain('Central hub router is a single point of failure.');
  });

  it('renders custom form initial values if provided', () => {
    const html = renderToString(
      <TopologyPage
        initialForm={{
          network_name: 'Custom-Campus-Core',
          sites_count: '4',
          required_bandwidth_mbps: '10000',
          has_cloud_connectivity: true,
          cloud_provider: 'Azure ExpressRoute',
        }}
      />
    );
    expect(html).toContain('Custom-Campus-Core');
    expect(html).toContain('Azure ExpressRoute');
    expect(html).toContain('10000');
  });
});
