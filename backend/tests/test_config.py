import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.engines.config_engine import CiscoConfigEngine
from app.models.config import (
    ConfigGenerationRequest,
    ConfigGenerationResponse,
    ConfigSectionType,
    VlanDefinition,
)
from app.models.routing import (
    BGPDesign,
    BGPNeighbor,
    BGPPeerType,
    OSPFAreaDesign,
    OSPFAreaType,
    RoutingArchitectureType,
    RoutingRecommendationResponse,
)
from app.models.scenario import ResiliencyLevel, ScenarioType
from app.models.topology import (
    ConnectionRole,
    LogicalConnection,
    LogicalNode,
    NodeRole,
    RedundancyCharacteristics,
    TopologyRecommendationResponse,
    TopologyType,
)
from app.models.vlsm import AllocatedSubnet

client = TestClient(app)


# =============================================================================
# Helper Fixtures & Test Data
# =============================================================================

def build_sample_subnets():
    return [
        AllocatedSubnet(
            name="Engineering",
            required_hosts=50,
            allocated_hosts=62,
            total_addresses=64,
            prefix_length=26,
            subnet_mask="255.255.255.192",
            wildcard_mask="0.0.0.63",
            network_address="192.168.10.0",
            broadcast_address="192.168.10.63",
            first_usable_ip="192.168.10.1",
            last_usable_ip="192.168.10.62",
            usable_range="192.168.10.1 - 192.168.10.62",
            gateway_ip="192.168.10.1",
            efficiency_percentage=80.65,
            rationale="Subnet 50 hosts",
        ),
        AllocatedSubnet(
            name="Sales",
            required_hosts=25,
            allocated_hosts=30,
            total_addresses=32,
            prefix_length=27,
            subnet_mask="255.255.255.224",
            wildcard_mask="0.0.0.31",
            network_address="192.168.10.64",
            broadcast_address="192.168.10.95",
            first_usable_ip="192.168.10.65",
            last_usable_ip="192.168.10.94",
            usable_range="192.168.10.65 - 192.168.10.94",
            gateway_ip="192.168.10.65",
            efficiency_percentage=83.33,
            rationale="Subnet 25 hosts",
        ),
    ]


def build_sample_topology():
    nodes = [
        LogicalNode(node_id="core-sw-01", name="Core Switch 01", role=NodeRole.CORE_ROUTER, site_id="site-campus", tier="core"),
        LogicalNode(node_id="dist-sw-1a", name="Dist Switch 1A", role=NodeRole.DISTRIBUTION_ROUTER, site_id="bldg-1", tier="distribution"),
        LogicalNode(node_id="acc-sw-1a", name="Access Switch 1A", role=NodeRole.ACCESS_SWITCH, site_id="bldg-1", tier="access"),
    ]
    conns = [
        LogicalConnection(
            connection_id="link-dist1a-core1",
            source_node="dist-sw-1a",
            target_node="core-sw-01",
            connection_type="trunk_uplink",
            is_redundant=False,
            link_role=ConnectionRole.PRIMARY,
            bandwidth_capacity="10 Gbps",
        ),
        LogicalConnection(
            connection_id="link-acc1a-dist1a",
            source_node="acc-sw-1a",
            target_node="dist-sw-1a",
            connection_type="trunk_uplink",
            is_redundant=False,
            link_role=ConnectionRole.PRIMARY,
            bandwidth_capacity="1 Gbps",
        ),
    ]
    return TopologyRecommendationResponse(
        topology_type=TopologyType.HIERARCHICAL,
        total_nodes_count=len(nodes),
        total_connections_count=len(conns),
        logical_nodes=nodes,
        logical_connections=conns,
        redundancy_characteristics=RedundancyCharacteristics(
            resiliency_level=ResiliencyLevel.STANDARD,
            is_fault_tolerant=False,
            dual_homed_spokes=False,
            single_points_of_failure_count=2,
            spof_nodes=["dist-sw-1a", "acc-sw-1a"],
            redundancy_mechanism="Standard",
            failover_description="SPOFs present",
        ),
        rationale="Hierarchical campus model",
    )


def build_sample_routing():
    return RoutingRecommendationResponse(
        architecture_type=RoutingArchitectureType.SINGLE_AREA_OSPF,
        primary_protocol="OSPFv2 (Single Backbone Area 0)",
        interior_gateway_protocol="OSPFv2",
        exterior_gateway_protocol=None,
        is_multi_area=False,
        ospf_areas=[
            OSPFAreaDesign(
                area_id="0",
                area_type=OSPFAreaType.BACKBONE,
                description="Backbone Area 0",
                is_backbone=True,
                assigned_sites=["site-campus", "bldg-1"],
                abr_routers=[],
                summary_routes=[],
                rationale="Single area backbone",
            )
        ],
        technical_justification="Single campus area",
        dijkstra_link_state_explanation="Dijkstra SPF link state algorithm",
    )


# =============================================================================
# 1. VLAN & Access Port Generation Tests
# =============================================================================

def test_vlan_creation_and_access_port_configuration():
    subnets = build_sample_subnets()
    topology = build_sample_topology()
    request = ConfigGenerationRequest(
        network_name="Campus-Config",
        scenario_type=ScenarioType.CAMPUS_LAN,
        topology=topology,
        subnets=subnets,
    )
    result = CiscoConfigEngine.generate(request)

    # Find access switch config
    acc_config = next(d for d in result.device_configurations if d.device_id == "acc-sw-1a")
    raw = acc_config.raw_config

    # Verify VLAN database commands created
    assert "vlan 10" in raw
    assert "name ENGINEERING" in raw
    assert "vlan 20" in raw
    assert "name SALES" in raw

    # Verify Access Ports configured
    assert "switchport mode access" in raw
    assert "switchport access vlan 10" in raw
    assert "spanning-tree portfast" in raw


# =============================================================================
# 2. 802.1Q Trunk Configurations with Explicit Allowed VLAN Lists
# =============================================================================

def test_trunk_allowed_vlan_restrictions():
    subnets = build_sample_subnets()
    topology = build_sample_topology()
    request = ConfigGenerationRequest(
        network_name="Campus-Trunk-Test",
        scenario_type=ScenarioType.CAMPUS_LAN,
        topology=topology,
        subnets=subnets,
    )
    result = CiscoConfigEngine.generate(request)

    dist_config = next(d for d in result.device_configurations if d.device_id == "dist-sw-1a")
    raw = dist_config.raw_config

    assert "switchport mode trunk" in raw
    assert "switchport trunk allowed vlan 10,20" in raw
    assert "switchport trunk encapsulation dot1q" in raw


# =============================================================================
# 3. Rapid Spanning Tree (RSTP) Generation
# =============================================================================

def test_rstp_generation_with_proper_root_priorities():
    topology = build_sample_topology()
    subnets = build_sample_subnets()
    request = ConfigGenerationRequest(
        network_name="RSTP-Test",
        scenario_type=ScenarioType.CAMPUS_LAN,
        topology=topology,
        subnets=subnets,
        enable_rstp=True,
    )
    result = CiscoConfigEngine.generate(request)

    core_config = next(d for d in result.device_configurations if d.device_id == "core-sw-01")
    dist_config = next(d for d in result.device_configurations if d.device_id == "dist-sw-1a")
    acc_config = next(d for d in result.device_configurations if d.device_id == "acc-sw-1a")

    # Spanning tree mode
    assert "spanning-tree mode rapid-pvst" in core_config.raw_config
    assert "spanning-tree mode rapid-pvst" in dist_config.raw_config
    assert "spanning-tree mode rapid-pvst" in acc_config.raw_config

    # Core is primary root (priority 4096)
    assert "spanning-tree vlan 10,20 priority 4096" in core_config.raw_config

    # Distribution switch root priority
    assert "spanning-tree vlan 10,20 priority 8192" in dist_config.raw_config

    # Access switch portfast and bpduguard
    assert "spanning-tree portfast default" in acc_config.raw_config
    assert "spanning-tree portfast bpduguard default" in acc_config.raw_config


# =============================================================================
# 4. SVI and Gateway Consistency
# =============================================================================

def test_svi_and_gateway_consistency():
    topology = build_sample_topology()
    subnets = build_sample_subnets()
    request = ConfigGenerationRequest(
        network_name="SVI-Test",
        scenario_type=ScenarioType.CAMPUS_LAN,
        topology=topology,
        subnets=subnets,
    )
    result = CiscoConfigEngine.generate(request)

    dist_config = next(d for d in result.device_configurations if d.device_id == "dist-sw-1a")
    raw = dist_config.raw_config

    # SVI for VLAN 10 matches allocated gateway and subnet mask
    assert "interface Vlan10" in raw
    assert "ip address 192.168.10.1 255.255.255.192" in raw

    # SVI for VLAN 20 matches allocated gateway and subnet mask
    assert "interface Vlan20" in raw
    assert "ip address 192.168.10.65 255.255.255.224" in raw


# =============================================================================
# 5. ACL Generation
# =============================================================================

def test_standard_management_acl_generation():
    topology = build_sample_topology()
    subnets = build_sample_subnets()
    request = ConfigGenerationRequest(
        network_name="ACL-Test",
        scenario_type=ScenarioType.CAMPUS_LAN,
        topology=topology,
        subnets=subnets,
        include_acl=True,
    )
    result = CiscoConfigEngine.generate(request)

    core_config = next(d for d in result.device_configurations if d.device_id == "core-sw-01")
    raw = core_config.raw_config

    assert "ip access-list standard VTY_MGMT_ACCESS" in raw
    # Permits the primary management/engineering subnet with exact wildcard
    assert "permit 192.168.10.0 0.0.0.63" in raw
    assert "deny any log" in raw
    assert "access-class VTY_MGMT_ACCESS in" in raw


# =============================================================================
# 6. OSPF Area 0 and Multi-Area Configurations
# =============================================================================

def test_ospf_configuration_single_area():
    topology = build_sample_topology()
    subnets = build_sample_subnets()
    routing = build_sample_routing()

    request = ConfigGenerationRequest(
        network_name="OSPF-SingleArea",
        scenario_type=ScenarioType.CAMPUS_LAN,
        topology=topology,
        subnets=subnets,
        routing=routing,
        ospf_process_id=1,
    )
    result = CiscoConfigEngine.generate(request)

    core_config = next(d for d in result.device_configurations if d.device_id == "core-sw-01")
    raw = core_config.raw_config

    assert "router ospf 1" in raw
    assert "router-id 10.255.0.1" in raw
    assert "network 192.168.10.0 0.0.0.63 area 0" in raw
    assert "network 192.168.10.64 0.0.0.31 area 0" in raw


def test_ospf_configuration_multi_area_abr():
    nodes = [
        LogicalNode(node_id="rtr-hq-core", name="HQ Core", role=NodeRole.CORE_ROUTER, site_id="hq", tier="core"),
        LogicalNode(node_id="rtr-branch1-edge", name="Branch 1 Edge", role=NodeRole.ABR_ROUTER, site_id="branch1", tier="wan_edge"),
    ]
    conns = [
        LogicalConnection(
            connection_id="wan-link-1",
            source_node="rtr-hq-core",
            target_node="rtr-branch1-edge",
            connection_type="wan_carrier_circuit",
            is_redundant=False,
            link_role=ConnectionRole.PRIMARY,
        )
    ]
    routing = RoutingRecommendationResponse(
        architecture_type=RoutingArchitectureType.MULTI_AREA_OSPF,
        primary_protocol="OSPFv2 (Multi-Area Hierarchical)",
        interior_gateway_protocol="OSPFv2",
        exterior_gateway_protocol=None,
        is_multi_area=True,
        ospf_areas=[
            OSPFAreaDesign(
                area_id="0",
                area_type=OSPFAreaType.BACKBONE,
                description="Backbone Area 0",
                is_backbone=True,
                assigned_sites=["hq"],
                abr_routers=["rtr-branch1-edge"],
                summary_routes=[],
                rationale="Backbone",
            ),
            OSPFAreaDesign(
                area_id="1",
                area_type=OSPFAreaType.STANDARD,
                description="Branch 1 Area",
                is_backbone=False,
                assigned_sites=["branch1"],
                abr_routers=["rtr-branch1-edge"],
                summary_routes=[],
                rationale="Regional area",
            ),
        ],
        technical_justification="Multi-area WAN",
        dijkstra_link_state_explanation="Dijkstra SPF",
    )
    subnets = build_sample_subnets()

    request = ConfigGenerationRequest(
        network_name="MultiArea-OSPF",
        scenario_type=ScenarioType.GLOBAL_WAN,
        devices=nodes,
        connections=conns,
        routing=routing,
        subnets=subnets,
        ospf_process_id=10,
    )
    result = CiscoConfigEngine.generate(request)

    abr_config = next(d for d in result.device_configurations if d.device_id == "rtr-branch1-edge")
    raw = abr_config.raw_config

    assert "router ospf 10" in raw
    # ABR connects to both Area 0 and Area 1
    assert "area 0" in raw
    assert "area 1" in raw


# =============================================================================
# 7. BGP Configuration and ASN Consistency
# =============================================================================

def test_bgp_generation_when_routing_recommends_ebgp():
    nodes = [
        LogicalNode(node_id="rtr-edge-01", name="Edge Router 01", role=NodeRole.CORE_ROUTER, site_id="hq", tier="core"),
    ]
    conns = []
    routing = RoutingRecommendationResponse(
        architecture_type=RoutingArchitectureType.HYBRID_OSPF_EBGP,
        primary_protocol="OSPFv2 + eBGP",
        interior_gateway_protocol="OSPFv2",
        exterior_gateway_protocol="eBGP",
        is_multi_area=False,
        ospf_areas=[],
        bgp_design=BGPDesign(
            bgp_enabled=True,
            local_asn=65001,
            bgp_type="ebgp",
            neighbors=[
                BGPNeighbor(
                    peer_name="Tier-1-ISP",
                    remote_asn=7018,
                    peering_type=BGPPeerType.EBGP,
                    peer_ip="198.51.100.1",
                    description="Primary ISP Transit",
                    route_policy="Inbound default route",
                ),
            ],
            redistribution_policy="Mutual redistribution",
            rationale="eBGP peering",
        ),
        technical_justification="Hybrid OSPF eBGP",
        dijkstra_link_state_explanation="SPF",
    )

    request = ConfigGenerationRequest(
        network_name="BGP-Test",
        scenario_type=ScenarioType.GLOBAL_WAN,
        devices=nodes,
        connections=conns,
        routing=routing,
    )
    result = CiscoConfigEngine.generate(request)

    edge_config = next(d for d in result.device_configurations if d.device_id == "rtr-edge-01")
    raw = edge_config.raw_config

    assert "router bgp 65001" in raw
    assert "neighbor 198.51.100.1 remote-as 7018" in raw
    assert "neighbor 198.51.100.1 description Tier-1-ISP" in raw
    assert "redistribute ospf 1 metric 100 subnets" in raw


# =============================================================================
# 8. Missing Subnet Allocation Information
# =============================================================================

def test_missing_subnet_allocation_omits_svi_and_emits_assumption():
    topology = build_sample_topology()
    request = ConfigGenerationRequest(
        network_name="No-Subnets-Test",
        scenario_type=ScenarioType.CAMPUS_LAN,
        topology=topology,
        # No subnets provided
    )
    result = CiscoConfigEngine.generate(request)

    # Must append an assumption explaining that subnets are omitted
    assert any("Subnet allocation list not provided" in a for a in result.assumptions)

    dist_config = next(d for d in result.device_configurations if d.device_id == "dist-sw-1a")
    raw = dist_config.raw_config

    # SVI should NOT have invented IP addresses
    assert "interface Vlan10" not in raw


# =============================================================================
# 9. Invalid or Conflicting Inputs Validation
# =============================================================================

def test_reject_missing_devices_and_topology():
    with pytest.raises(ValueError, match="No devices available for configuration generation"):
        ConfigGenerationRequest(
            network_name="Empty-Test",
            scenario_type=ScenarioType.CAMPUS_LAN,
            # No devices or topology provided
        )


def test_reject_invalid_target_device_id():
    topology = build_sample_topology()
    request = ConfigGenerationRequest(
        network_name="Bad-Target",
        scenario_type=ScenarioType.CAMPUS_LAN,
        topology=topology,
        target_device_ids=["non-existent-device"],
    )
    with pytest.raises(ValueError, match="Target device ID 'non-existent-device' not found"):
        CiscoConfigEngine.generate(request)


def test_reject_invalid_vlan_id():
    with pytest.raises(ValueError, match="vlan_id cannot exceed 4094"):
        VlanDefinition(vlan_id=5000, name="INVALID_VLAN")


def test_reject_boolean_ospf_process_id():
    topology = build_sample_topology()
    with pytest.raises(ValueError, match="must be an integer, not a boolean"):
        ConfigGenerationRequest(
            network_name="Bool-OSPF",
            scenario_type=ScenarioType.CAMPUS_LAN,
            topology=topology,
            ospf_process_id=True,
        )


# =============================================================================
# 10. Deterministic Repeated Generation
# =============================================================================

def test_deterministic_repeated_generation():
    topology = build_sample_topology()
    subnets = build_sample_subnets()
    routing = build_sample_routing()

    request = ConfigGenerationRequest(
        network_name="Determinism-Check",
        scenario_type=ScenarioType.CAMPUS_LAN,
        topology=topology,
        subnets=subnets,
        routing=routing,
    )
    res1 = CiscoConfigEngine.generate(request)
    res2 = CiscoConfigEngine.generate(request)

    assert res1.total_devices_configured == res2.total_devices_configured
    assert [d.device_id for d in res1.device_configurations] == [d.device_id for d in res2.device_configurations]
    for d1, d2 in zip(res1.device_configurations, res2.device_configurations):
        assert d1.raw_config == d2.raw_config


# =============================================================================
# 11. API Endpoints
# =============================================================================

def test_api_config_generate_success():
    payload = {
        "network_name": "API-Config-Test",
        "scenario_type": "campus_lan",
        "devices": [
            {
                "node_id": "core-sw-01",
                "name": "Campus Core 01",
                "role": "core_router",
                "site_id": "site-campus",
                "tier": "core",
            }
        ],
        "ospf_process_id": 1,
    }
    response = client.post("/api/config/generate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["total_devices_configured"] == 1
    assert data["device_configurations"][0]["device_id"] == "core-sw-01"
    assert "hostname CORE-SW-01" in data["device_configurations"][0]["raw_config"]


def test_api_config_rules_endpoint():
    response = client.get("/api/config/rules")
    assert response.status_code == 200
    data = response.json()
    assert "Cisco IOS" in data["engine"]
    assert "vlan_trunking" in data["ios_standards"]
    assert "IEEE 802.1Q" in data["ios_standards"]["vlan_trunking"]["standard"]
    assert "spanning-tree mode rapid-pvst" in data["ios_standards"]["spanning_tree"]["command"]


def test_api_config_validation_error_422():
    # Missing required scenario_type
    payload = {
        "network_name": "Incomplete-Payload",
    }
    response = client.post("/api/config/generate", json=payload)
    assert response.status_code == 422


# =============================================================================
# 12. Audit Specific Fix Verification Tests
# =============================================================================

def test_pure_layer3_router_omits_vlan_database_and_spanning_tree():
    """Pure Layer 3 routers in WAN or non-campus environments must not receive switchport, VLAN or STP commands."""
    nodes = [
        LogicalNode(node_id="rtr-wan-core", name="WAN Core Router", role=NodeRole.CORE_ROUTER, site_id="site-hq", tier="core"),
        LogicalNode(node_id="rtr-branch-spoke", name="Branch Spoke Router", role=NodeRole.SPOKE_ROUTER, site_id="site-br1", tier="wan_edge"),
    ]
    conns = [
        LogicalConnection(
            connection_id="wan-link-1",
            source_node="rtr-wan-core",
            target_node="rtr-branch-spoke",
            connection_type="wan_carrier_circuit",
            is_redundant=False,
            link_role=ConnectionRole.PRIMARY,
        )
    ]
    subnets = build_sample_subnets()
    request = ConfigGenerationRequest(
        network_name="WAN-Layer3-Test",
        scenario_type=ScenarioType.GLOBAL_WAN,
        devices=nodes,
        connections=conns,
        subnets=subnets,
        enable_rstp=True,
    )
    result = CiscoConfigEngine.generate(request)

    core_config = next(d for d in result.device_configurations if d.device_id == "rtr-wan-core")
    spoke_config = next(d for d in result.device_configurations if d.device_id == "rtr-branch-spoke")

    for cfg in (core_config, spoke_config):
        raw = cfg.raw_config
        # Pure L3 routers must NOT have VLAN database commands
        assert "vlan 10" not in raw
        assert "name ENGINEERING" not in raw
        # Pure L3 routers must NOT have Spanning Tree commands
        assert "spanning-tree" not in raw
        assert "priority 4096" not in raw
        # Must have IP routing and routed interfaces
        assert "ip routing" in raw
        assert "no switchport" in raw


def test_bgp_missing_peer_ip_emits_todo_placeholder_and_warning():
    """When BGP peer IP is missing/unassigned, emits a TODO comment and warning instead of a live fabricated command."""
    nodes = [
        LogicalNode(node_id="rtr-border-01", name="Border Router 01", role=NodeRole.BORDER_ROUTER, site_id="hq", tier="core"),
    ]
    routing = RoutingRecommendationResponse(
        architecture_type=RoutingArchitectureType.HYBRID_OSPF_EBGP,
        primary_protocol="OSPFv2 + eBGP",
        interior_gateway_protocol="OSPFv2",
        exterior_gateway_protocol="eBGP",
        is_multi_area=False,
        ospf_areas=[],
        bgp_design=BGPDesign(
            bgp_enabled=True,
            local_asn=65000,
            bgp_type="ebgp",
            neighbors=[
                BGPNeighbor(
                    peer_name="ISP-Transit-A",
                    remote_asn=64500,
                    peering_type=BGPPeerType.EBGP,
                    peer_ip=None,  # Peer IP omitted
                    description="Carrier Transit",
                    route_policy="Default route",
                ),
            ],
            redistribution_policy="Mutual redistribution",
            rationale="eBGP peering",
        ),
        technical_justification="Hybrid OSPF eBGP",
        dijkstra_link_state_explanation="SPF",
    )
    request = ConfigGenerationRequest(
        network_name="BGP-Missing-Peer-IP",
        scenario_type=ScenarioType.GLOBAL_WAN,
        devices=nodes,
        routing=routing,
    )
    result = CiscoConfigEngine.generate(request)

    border_config = next(d for d in result.device_configurations if d.device_id == "rtr-border-01")
    raw = border_config.raw_config

    # Must contain TODO comment
    assert "! TODO: BGP neighbor peering IP unassigned for ISP-Transit-A" in raw
    # Must NOT fabricate 192.0.2.X
    assert "192.0.2." not in raw
    assert "neighbor 192.0.2." not in raw
    # Warning must be emitted
    assert any("lacks a configured peering IP address" in w for w in result.warnings)


def test_missing_management_subnet_omits_acl_and_emits_warning():
    """When no subnets are provided, management ACL is omitted rather than fabricating 10.0.0.0/8."""
    topology = build_sample_topology()
    request = ConfigGenerationRequest(
        network_name="No-Subnets-ACL-Test",
        scenario_type=ScenarioType.CAMPUS_LAN,
        topology=topology,
        subnets=None,
        include_acl=True,
    )
    result = CiscoConfigEngine.generate(request)

    core_config = next(d for d in result.device_configurations if d.device_id == "core-sw-01")
    raw = core_config.raw_config

    # Must NOT fabricate 10.0.0.0/8
    assert "10.0.0.0 0.255.255.255" not in raw
    assert "ip access-list standard VTY_MGMT_ACCESS" not in raw
    # VTY lines must NOT have access-class applied
    assert "access-class VTY_MGMT_ACCESS in" not in raw
    # Warning must be present
    assert any("Management Access Control List (ACL) omitted" in w for w in result.warnings)


def test_ssh_hardening_and_vty_range_coverage():
    """Verifies complete SSHv2 prerequisites, local authentication, and VTY 0-15 line hardening."""
    topology = build_sample_topology()
    subnets = build_sample_subnets()
    request = ConfigGenerationRequest(
        network_name="SSH-Hardening-Test",
        scenario_type=ScenarioType.CAMPUS_LAN,
        topology=topology,
        subnets=subnets,
    )
    result = CiscoConfigEngine.generate(request)

    core_config = next(d for d in result.device_configurations if d.device_id == "core-sw-01")
    raw = core_config.raw_config

    # SSH prerequisites
    assert "ip ssh version 2" in raw
    assert "crypto key generate rsa modulus 2048" in raw
    assert "username admin privilege 15 secret <SPECIFY_SECURE_PASSWORD>" in raw

    # VTY line range 0-15 with local login and SSH transport
    assert "line vty 0 15" in raw
    assert "login local" in raw
    assert "transport input ssh" in raw


def test_access_switch_omits_dot1q_encapsulation_command():
    """Fixed-dot1q access switches must omit 'switchport trunk encapsulation dot1q'."""
    topology = build_sample_topology()
    subnets = build_sample_subnets()
    request = ConfigGenerationRequest(
        network_name="Dot1q-Access-Test",
        scenario_type=ScenarioType.CAMPUS_LAN,
        topology=topology,
        subnets=subnets,
    )
    result = CiscoConfigEngine.generate(request)

    acc_config = next(d for d in result.device_configurations if d.device_id == "acc-sw-1a")
    raw = acc_config.raw_config

    assert "switchport mode trunk" in raw
    assert "switchport trunk allowed vlan 10,20" in raw
    # Access switch MUST NOT emit dot1q encapsulation command
    assert "switchport trunk encapsulation dot1q" not in raw


def test_asbr_and_border_router_handling():
    """ASBR and Border router roles must receive ip routing, routed interconnects, OSPF, and BGP."""
    nodes = [
        LogicalNode(node_id="rtr-asbr-01", name="ASBR Router 01", role=NodeRole.ASBR_ROUTER, site_id="hq", tier="core"),
    ]
    conns = [
        LogicalConnection(
            connection_id="asbr-link-1",
            source_node="rtr-asbr-01",
            target_node="remote-peer",
            connection_type="wan_circuit",
            is_redundant=False,
            link_role=ConnectionRole.PRIMARY,
        )
    ]
    routing = RoutingRecommendationResponse(
        architecture_type=RoutingArchitectureType.HYBRID_OSPF_EBGP,
        primary_protocol="OSPFv2 + eBGP",
        interior_gateway_protocol="OSPFv2",
        exterior_gateway_protocol="eBGP",
        is_multi_area=False,
        ospf_areas=[
            OSPFAreaDesign(
                area_id="0",
                area_type=OSPFAreaType.BACKBONE,
                description="Backbone Area 0",
                is_backbone=True,
                assigned_sites=["hq"],
                abr_routers=[],
                summary_routes=[],
                rationale="Backbone",
            )
        ],
        bgp_design=BGPDesign(
            bgp_enabled=True,
            local_asn=65100,
            bgp_type="ebgp",
            neighbors=[
                BGPNeighbor(
                    peer_name="Transit-Provider",
                    remote_asn=174,
                    peering_type=BGPPeerType.EBGP,
                    peer_ip="198.51.100.2",
                    description="Cogent Transit",
                    route_policy="Inbound default",
                ),
            ],
            redistribution_policy="Mutual redistribution",
            rationale="ASBR eBGP peering",
        ),
        technical_justification="Hybrid OSPF eBGP",
        dijkstra_link_state_explanation="SPF",
    )
    subnets = build_sample_subnets()
    request = ConfigGenerationRequest(
        network_name="ASBR-Test",
        scenario_type=ScenarioType.GLOBAL_WAN,
        devices=nodes,
        connections=conns,
        routing=routing,
        subnets=subnets,
    )
    result = CiscoConfigEngine.generate(request)

    asbr_config = next(d for d in result.device_configurations if d.device_id == "rtr-asbr-01")
    raw = asbr_config.raw_config

    assert "ip routing" in raw
    assert "no switchport" in raw
    assert "router ospf 1" in raw
    assert "router bgp 65100" in raw
    assert "neighbor 198.51.100.2 remote-as 174" in raw
