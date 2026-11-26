import pytest
from app.engines.scenario_catalog import ScenarioCatalog
from app.services.scenario_validator import ScenarioValidator
from app.engines.media_engine import PhysicalMediaEngine, PhysicalDistanceViolationError
from app.engines.vlsm_engine import VLSMEngine, AddressExhaustionError
from app.engines.routing_engine import RoutingEngine
from app.engines.topology_engine import TopologyEngine
from app.engines.config_engine import CiscoConfigEngine
from app.models.scenario import NetworkInputRequest, ScenarioType, ResiliencyLevel
from app.models.media import (
    MediaRecommendationRequest,
    PhysicalLinkInput,
    PhysicalMedium,
    RequestedMedium,
)
from app.models.vlsm import (
    VLSMAllocationRequest,
    SubnetRequirementInput,
    GatewayPosition,
)
from app.models.routing import (
    RoutingRecommendationRequest,
    RoutingArchitectureType,
    ExternalASInput,
)
from app.models.topology import (
    TopologyRecommendationRequest,
    TopologyType,
    NodeRole,
)
from app.models.config import (
    ConfigGenerationRequest,
    ConfigSectionType,
)


# =============================================================================
# 1. Campus LAN Complete Pipeline Integration
# =============================================================================

def test_campus_lan_complete_pipeline():
    """End-to-end integration for Campus LAN: Scenario -> Validation -> Media -> VLSM -> Routing -> Topology -> Config."""
    preset = ScenarioCatalog.get_by_id("campus_lan")
    assert preset is not None

    # Step 1: Scenario Validation
    scenario_input = NetworkInputRequest(
        scenario_type=preset.scenario_type,
        network_name="Campus Academic Core",
        sites_count=preset.sites_count,
        endpoints_count=preset.endpoints_count,
        max_link_distance_m=preset.max_link_distance_m,
        resiliency_level=ResiliencyLevel.STANDARD,
    )
    validation_res = ScenarioValidator.validate(scenario_input)
    assert validation_res.is_valid is True

    # Step 2: Physical Media Recommendation
    media_req = MediaRecommendationRequest(
        links=[
            PhysicalLinkInput(link_id="link-bldg1-core", source="bldg-1", destination="core-sw", distance_m=350.0, requested_medium=RequestedMedium.AUTO),
            PhysicalLinkInput(link_id="link-bldg2-core", source="bldg-2", destination="core-sw", distance_m=80.0, requested_medium=RequestedMedium.AUTO),
        ]
    )
    media_res = PhysicalMediaEngine.recommend_all(media_req)
    assert len(media_res.recommendations) == 2
    # 350m -> OM4 optical fiber
    assert media_res.recommendations[0].recommended_medium == PhysicalMedium.OM4
    # 80m -> Cat6a copper
    assert media_res.recommendations[1].recommended_medium == PhysicalMedium.CAT6A

    # Step 3: VLSM Allocation
    vlsm_req = VLSMAllocationRequest(
        root_network="10.10.0.0/16",
        subnets=[
            SubnetRequirementInput(name="Academic_Faculty", required_hosts=500),
            SubnetRequirementInput(name="Student_Labs", required_hosts=400),
            SubnetRequirementInput(name="WiFi_Access_Points", required_hosts=250),
            SubnetRequirementInput(name="Campus_VoIP", required_hosts=120),
            SubnetRequirementInput(name="Infrastructure_Mgmt", required_hosts=30),
        ],
        gateway_preference=GatewayPosition.FIRST_USABLE,
    )
    vlsm_res = VLSMEngine.allocate(vlsm_req)
    assert len(vlsm_res.subnets) == 5
    assert vlsm_res.root_network == "10.10.0.0/16"

    # Step 4: Routing Architecture Recommendation
    routing_req = RoutingRecommendationRequest(
        network_name="Campus Academic Core",
        scenario_type=preset.scenario_type,
        sites_count=preset.sites_count,
        subnets_count=len(vlsm_res.subnets),
        endpoints_count=preset.endpoints_count,
        resiliency_level=ResiliencyLevel.STANDARD,
    )
    routing_res = RoutingEngine.recommend(routing_req)
    # Campus LAN with multiple sites -> Multi-Area OSPF (or Single-Area if 1 site)
    assert "OSPFv2" in routing_res.primary_protocol
    assert len(routing_res.ospf_areas) >= 1

    # Step 5: Topology Recommendation
    topology_req = TopologyRecommendationRequest(
        network_name="Campus Academic Core",
        scenario_type=preset.scenario_type,
        sites_count=preset.sites_count,
        endpoints_count=preset.endpoints_count,
        resiliency_level=ResiliencyLevel.STANDARD,
    )
    topology_res = TopologyEngine.recommend(topology_req)
    assert topology_res.topology_type == TopologyType.HIERARCHICAL
    assert topology_res.total_nodes_count >= 3

    # Step 6: Cisco IOS Configuration Synthesis
    config_req = ConfigGenerationRequest(
        network_name="Campus Academic Core",
        scenario_type=preset.scenario_type,
        topology=topology_res,
        routing=routing_res,
        vlsm_allocation=vlsm_res,
        ospf_process_id=1,
        enable_rstp=True,
        include_acl=True,
    )
    config_res = CiscoConfigEngine.generate(config_req)
    assert config_res.total_devices_configured == topology_res.total_nodes_count

    # Consistency Verifications across engines:
    # 1. Gateways in VLSM match SVI commands in Distribution Switch
    dist_dev = next(d for d in config_res.device_configurations if d.role == NodeRole.DISTRIBUTION_ROUTER)
    for subnet in vlsm_res.subnets:
        assert f"ip address {subnet.gateway_ip} {subnet.subnet_mask}" in dist_dev.raw_config

    # 2. Campus Core and Distribution Switches receive RSTP and VLAN database
    assert "spanning-tree mode rapid-pvst" in dist_dev.raw_config
    assert "vlan 10" in dist_dev.raw_config

    # 3. Access switch uplinks do not emit invalid dot1q encapsulation
    acc_dev = next(d for d in config_res.device_configurations if d.role == NodeRole.ACCESS_SWITCH)
    assert "switchport trunk encapsulation dot1q" not in acc_dev.raw_config
    assert "switchport mode trunk" in acc_dev.raw_config

    # 4. SSHv2 and local authentication configured
    assert "ip ssh version 2" in dist_dev.raw_config
    assert "login local" in dist_dev.raw_config
    assert "line vty 0 15" in dist_dev.raw_config


# =============================================================================
# 2. Metro MAN Complete Pipeline Integration
# =============================================================================

def test_metro_man_complete_pipeline():
    """End-to-end integration for Metro MAN: Scenario -> Validation -> Media -> VLSM -> Routing -> Topology -> Config."""
    preset = ScenarioCatalog.get_by_id("metro_man")
    assert preset is not None

    # Step 1: Scenario Validation
    scenario_input = NetworkInputRequest(
        scenario_type=preset.scenario_type,
        network_name="Metro FinTech Colocation",
        sites_count=preset.sites_count,
        endpoints_count=preset.endpoints_count,
        users_count=preset.users_count,
        max_link_distance_m=preset.max_link_distance_m,
        resiliency_level=ResiliencyLevel.HIGH,
    )
    validation_res = ScenarioValidator.validate(scenario_input)
    assert validation_res.is_valid is True

    # Step 2: Physical Media Recommendation (25 km -> OS2 10GBASE-ER)
    media_req = MediaRecommendationRequest(
        links=[
            PhysicalLinkInput(link_id="link-hq-colo1", source="hq", destination="colo-1", distance_m=25000.0, requested_medium=RequestedMedium.AUTO),
            PhysicalLinkInput(link_id="link-hq-colo2", source="hq", destination="colo-2", distance_m=18000.0, requested_medium=RequestedMedium.AUTO),
        ]
    )
    media_res = PhysicalMediaEngine.recommend_all(media_req)
    assert media_res.recommendations[0].recommended_medium == PhysicalMedium.OS2
    assert "10GBASE-ER" in media_res.recommendations[0].ethernet_standard

    # Step 3: VLSM Allocation
    vlsm_req = VLSMAllocationRequest(
        root_network="172.16.0.0/16",
        subnets=[
            SubnetRequirementInput(name="Trading_Floor", required_hosts=200),
            SubnetRequirementInput(name="Colo_Analytics", required_hosts=100),
            SubnetRequirementInput(name="Corporate_Ops", required_hosts=60),
            SubnetRequirementInput(name="Management_OOB", required_hosts=20),
        ],
        gateway_preference=GatewayPosition.FIRST_USABLE,
    )
    vlsm_res = VLSMEngine.allocate(vlsm_req)
    assert len(vlsm_res.subnets) == 4

    # Step 4: Routing Recommendation
    routing_req = RoutingRecommendationRequest(
        network_name="Metro FinTech Colocation",
        scenario_type=preset.scenario_type,
        sites_count=preset.sites_count,
        subnets_count=len(vlsm_res.subnets),
        resiliency_level=ResiliencyLevel.HIGH,
    )
    routing_res = RoutingEngine.recommend(routing_req)
    assert "OSPFv2" in routing_res.primary_protocol

    # Step 5: Topology Recommendation (Dual Homed Star / Resilient Hub and Spoke)
    topology_req = TopologyRecommendationRequest(
        network_name="Metro FinTech Colocation",
        scenario_type=preset.scenario_type,
        sites_count=preset.sites_count,
        resiliency_level=ResiliencyLevel.HIGH,
    )
    topology_res = TopologyEngine.recommend(topology_req)
    assert topology_res.total_nodes_count >= 3

    # Step 6: Config Generation
    config_req = ConfigGenerationRequest(
        network_name="Metro FinTech Colocation",
        scenario_type=preset.scenario_type,
        topology=topology_res,
        routing=routing_res,
        vlsm_allocation=vlsm_res,
        ospf_process_id=5,
    )
    config_res = CiscoConfigEngine.generate(config_req)
    assert config_res.total_devices_configured == topology_res.total_nodes_count


# =============================================================================
# 3. Global WAN Complete Pipeline Integration
# =============================================================================

def test_global_wan_complete_pipeline():
    """End-to-end integration for Global WAN: Scenario -> Validation -> VLSM -> Routing -> Topology -> Config."""
    preset = ScenarioCatalog.get_by_id("global_wan")
    assert preset is not None

    # Step 1: Scenario Validation
    scenario_input = NetworkInputRequest(
        scenario_type=preset.scenario_type,
        network_name="Global Logistics WAN",
        sites_count=preset.sites_count,
        endpoints_count=preset.endpoints_count,
        resiliency_level=ResiliencyLevel.HIGH,
    )
    validation_res = ScenarioValidator.validate(scenario_input)
    assert validation_res.is_valid is True

    # Step 2: VLSM Allocation
    vlsm_req = VLSMAllocationRequest(
        root_network="10.0.0.0/12",
        subnets=[
            SubnetRequirementInput(name="HQ_Core_Services", required_hosts=800),
            SubnetRequirementInput(name="Regional_Hub_EU", required_hosts=400),
            SubnetRequirementInput(name="Regional_Hub_APAC", required_hosts=300),
            SubnetRequirementInput(name="Cloud_Transit_VPC", required_hosts=100),
            SubnetRequirementInput(name="Warehouse_Scanners", required_hosts=250),
        ],
        gateway_preference=GatewayPosition.FIRST_USABLE,
    )
    vlsm_res = VLSMEngine.allocate(vlsm_req)
    assert len(vlsm_res.subnets) == 5

    # Step 3: Routing Architecture (Multi-Area OSPF + eBGP Transit)
    routing_req = RoutingRecommendationRequest(
        network_name="Global Logistics WAN",
        scenario_type=preset.scenario_type,
        sites_count=preset.sites_count,
        subnets_count=len(vlsm_res.subnets),
        has_cloud_connectivity=True,
        cloud_provider="AWS",
        local_asn=65001,
        external_autonomous_systems=[
            ExternalASInput(asn=7018, name="Tier-1-Transit", peering_type="isp_transit"),
        ],
    )
    routing_res = RoutingEngine.recommend(routing_req)
    assert routing_res.is_multi_area is True
    assert routing_res.bgp_design is not None
    assert routing_res.bgp_design.bgp_enabled is True

    # Step 4: Topology Recommendation
    topology_req = TopologyRecommendationRequest(
        network_name="Global Logistics WAN",
        scenario_type=preset.scenario_type,
        sites_count=preset.sites_count,
        resiliency_level=ResiliencyLevel.HIGH,
    )
    topology_res = TopologyEngine.recommend(topology_req)
    assert topology_res.total_nodes_count >= 5

    # Step 5: Configuration Synthesis
    config_req = ConfigGenerationRequest(
        network_name="Global Logistics WAN",
        scenario_type=preset.scenario_type,
        topology=topology_res,
        routing=routing_res,
        vlsm_allocation=vlsm_res,
        ospf_process_id=10,
    )
    config_res = CiscoConfigEngine.generate(config_req)
    assert config_res.total_devices_configured == topology_res.total_nodes_count

    # Critical Consistency & Architecture Verifications:
    # 1. Pure WAN hub/core routers MUST NOT have Layer 2 VLAN databases or Spanning Tree
    core_dev = next(d for d in config_res.device_configurations if d.role in (NodeRole.CORE_ROUTER, NodeRole.HUB_ROUTER))
    assert "vlan 10" not in core_dev.raw_config
    assert "spanning-tree" not in core_dev.raw_config
    assert "ip routing" in core_dev.raw_config

    # 2. BGP enabled on core with TODO comment for unassigned peer IP
    assert "router bgp 65001" in core_dev.raw_config
    assert "! TODO: BGP neighbor peering IP unassigned" in core_dev.raw_config

    # 3. Router IDs explicitly marked as illustrative placeholders
    assert "! Illustrative Loopback Router ID placeholder" in core_dev.raw_config
    assert any("Router IDs formatted as 10.255.0.X are illustrative placeholders" in a for a in config_res.assumptions)


# =============================================================================
# 4. Boundary and Negative Integration Tests
# =============================================================================

def test_negative_physical_distance_copper_violation():
    """Requesting copper Cat6a beyond 100 metres raises PhysicalDistanceViolationError."""
    req = MediaRecommendationRequest(
        links=[
            PhysicalLinkInput(link_id="bad-copper", source="node-a", destination="node-b", distance_m=105.0, requested_medium=RequestedMedium.COPPER)
        ]
    )
    with pytest.raises(PhysicalDistanceViolationError, match="exceeds the physical 100.0-metre channel limit"):
        PhysicalMediaEngine.recommend_all(req)


def test_negative_vlsm_root_address_space_exhaustion():
    """Requesting more addresses than available in root prefix raises AddressSpaceExhaustionError."""
    req = VLSMAllocationRequest(
        root_network="192.168.1.0/24",  # 256 total addresses
        subnets=[
            SubnetRequirementInput(name="HugeSubnet1", required_hosts=200),
            SubnetRequirementInput(name="HugeSubnet2", required_hosts=200),
        ],
    )
    with pytest.raises(AddressExhaustionError, match="cannot overflow root boundaries"):
        VLSMEngine.allocate(req)
