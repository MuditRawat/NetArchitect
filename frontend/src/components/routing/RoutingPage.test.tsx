import { describe, it, expect } from 'vitest';
import { renderToString } from 'react-dom/server';
import { RoutingPage } from './RoutingPage';
import type { RoutingRecommendationResult } from '../../api/client';

const mockRoutingResult: RoutingRecommendationResult = {
  architecture_type: 'multi_area_ospf',
  primary_protocol: 'OSPFv2 (Multi-Area Hierarchical)',
  interior_gateway_protocol: 'OSPFv2',
  exterior_gateway_protocol: null,
  is_multi_area: true,
  ospf_areas: [
    {
      area_id: '0',
      area_type: 'backbone',
      description: 'Backbone transit',
      is_backbone: true,
      assigned_sites: ['HQ'],
      abr_routers: ['rtr-branch1-edge', 'rtr-branch2-edge'],
      summary_routes: [],
      rationale: 'Area 0 forms central backbone.',
    },
    {
      area_id: '1',
      area_type: 'standard',
      description: 'Branch 1 Area',
      is_backbone: false,
      assigned_sites: ['Branch-1'],
      abr_routers: ['rtr-branch1-edge'],
      summary_routes: [],
      rationale: 'Isolates link flaps to Branch 1.',
    },
  ],
  bgp_design: null,
  routing_domains: [
    {
      domain_id: 'domain-internal',
      name: 'Enterprise-Interior-OSPF',
      protocol: 'OSPFv2',
      asn: 64512,
      scope: 'internal_igp',
      description: 'Internal routing domain',
    },
  ],
  summarization_strategy: 'Inter-area route summarization should be configured at ABRs.',
  technical_justification: 'Hierarchical OSPF partitions the network into Area 0 and standard areas.',
  dijkstra_link_state_explanation: 'OSPF is an open standard link-state routing protocol based on Dijkstra SPF.',
  assumptions: ['Subnet allocation IP prefixes not provided in routing request; summary routes returned empty.'],
  warnings: ['High subnet density advisory.'],
};

const mockHybridBgpResult: RoutingRecommendationResult = {
  ...mockRoutingResult,
  architecture_type: 'hybrid_ospf_ebgp',
  primary_protocol: 'OSPFv2 + eBGP',
  exterior_gateway_protocol: 'eBGP',
  bgp_design: {
    bgp_enabled: true,
    local_asn: 64512,
    bgp_type: 'ebgp',
    neighbors: [
      {
        peer_name: 'Tier-1-ISP',
        remote_asn: 7018,
        peering_type: 'ebgp',
        peer_ip: '198.51.100.1',
        description: 'Primary Internet transit',
        route_policy: 'Accept default route; export internal summaries only.',
      },
    ],
    redistribution_policy: 'Mutual redistribution with route-tagging to prevent loops.',
    rationale: 'eBGP enables policy-based multi-homing at the autonomous boundary.',
  },
};

describe('RoutingPage Component Suite', () => {
  it('renders initial form and empty state when no result is present', () => {
    const html = renderToString(<RoutingPage />);
    expect(html).toContain('Routing Architecture Engine');
    expect(html).toContain('Scenario &amp; Architectural Inputs');
    expect(html).toContain('No Routing Recommendation Generated Yet');
    expect(html).toContain('Recommend Architecture');
  });

  it('renders multi-area OSPF recommendation results correctly', () => {
    const html = renderToString(<RoutingPage initialResult={mockRoutingResult} />);
    expect(html.toLowerCase()).toContain('multi area ospf');
    expect(html).toContain('OSPFv2 (Multi-Area Hierarchical)');
    expect(html).toContain('rtr-branch1-edge');
    expect(html).toContain('rtr-branch2-edge');
    expect(html).toContain('Inter-area route summarization should be configured at ABRs.');
    expect(html).toContain('High subnet density advisory.');
  });

  it('renders hybrid OSPF + eBGP and neighbor sessions when BGP is enabled', () => {
    const html = renderToString(<RoutingPage initialResult={mockHybridBgpResult} />);
    expect(html.toLowerCase()).toContain('hybrid ospf ebgp');
    expect(html).toContain('OSPFv2 + eBGP');
    expect(html).toContain('Tier-1-ISP');
    expect(html).toContain('7018');
    expect(html).toContain('Mutual redistribution with route-tagging to prevent loops.');
  });

  it('renders single-area Area 0 recommendation with appropriate badges', () => {
    const singleAreaResult: RoutingRecommendationResult = {
      ...mockRoutingResult,
      architecture_type: 'single_area_ospf',
      primary_protocol: 'OSPFv2 (Single Backbone Area 0)',
      is_multi_area: false,
      ospf_areas: [
        {
          area_id: '0',
          area_type: 'backbone',
          description: 'Single Backbone',
          is_backbone: true,
          assigned_sites: ['Campus-HQ'],
          abr_routers: [],
          summary_routes: [],
          rationale: 'All routers in single Area 0.',
        },
      ],
    };
    const html = renderToString(<RoutingPage initialResult={singleAreaResult} />);
    expect(html.toLowerCase()).toContain('single area ospf');
    expect(html).toContain('Single Area 0');
    expect(html).toContain('None (Backbone Area 0 Internal)');
  });

  it('renders custom form initial values if provided', () => {
    const html = renderToString(
      <RoutingPage
        initialForm={{
          network_name: 'Custom-DataCenter',
          sites_count: '5',
          subnets_count: '64',
          has_cloud_connectivity: true,
          cloud_provider: 'AWS DirectConnect',
        }}
      />
    );
    expect(html).toContain('Custom-DataCenter');
    expect(html).toContain('AWS DirectConnect');
  });
});
