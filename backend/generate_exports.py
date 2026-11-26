import os
from pathlib import Path
from app.engines.scenario_catalog import ScenarioCatalog
from app.services.scenario_validator import ScenarioValidator
from app.engines.vlsm_engine import VLSMEngine
from app.engines.routing_engine import RoutingEngine
from app.engines.topology_engine import TopologyEngine
from app.engines.config_engine import CiscoConfigEngine
from app.models.scenario import NetworkInputRequest, ResiliencyLevel
from app.models.vlsm import VLSMAllocationRequest, SubnetRequirementInput, GatewayPosition
from app.models.routing import RoutingRecommendationRequest, ExternalASInput
from app.models.topology import TopologyRecommendationRequest
from app.models.config import ConfigGenerationRequest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
EXPORTS_DIR = PROJECT_ROOT / "exports"


def generate_campus_lan_exports():
    out_dir = EXPORTS_DIR / "campus_lan"
    out_dir.mkdir(parents=True, exist_ok=True)

    preset = ScenarioCatalog.get_by_id("campus_lan")
    scenario_input = NetworkInputRequest(
        scenario_type=preset.scenario_type,
        network_name="Campus LAN Academic Enterprise",
        sites_count=preset.sites_count,
        endpoints_count=preset.endpoints_count,
        max_link_distance_m=preset.max_link_distance_m,
        resiliency_level=ResiliencyLevel.STANDARD,
    )
    val_res = ScenarioValidator.validate(scenario_input)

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

    routing_req = RoutingRecommendationRequest(
        network_name=scenario_input.network_name,
        scenario_type=preset.scenario_type,
        sites_count=preset.sites_count,
        subnets_count=len(vlsm_res.subnets),
        endpoints_count=preset.endpoints_count,
        resiliency_level=ResiliencyLevel.STANDARD,
    )
    routing_res = RoutingEngine.recommend(routing_req)

    topology_req = TopologyRecommendationRequest(
        network_name=scenario_input.network_name,
        scenario_type=preset.scenario_type,
        sites_count=preset.sites_count,
        endpoints_count=preset.endpoints_count,
        resiliency_level=ResiliencyLevel.STANDARD,
    )
    topology_res = TopologyEngine.recommend(topology_req)

    config_req = ConfigGenerationRequest(
        network_name=scenario_input.network_name,
        scenario_type=preset.scenario_type,
        topology=topology_res,
        routing=routing_res,
        vlsm_allocation=vlsm_res,
        ospf_process_id=1,
        enable_rstp=True,
        include_acl=True,
    )
    config_res = CiscoConfigEngine.generate(config_req)

    combined_lines = [
        "! =============================================================================",
        f"! NetArchitect Complete Configuration Export — {preset.title}",
        f"! Scenario: {preset.category} | Archetype: {preset.scenario_type.value}",
        "! Standards: IEEE 802.1Q, IEEE 802.1w Rapid-PVST+, OSPFv2 (RFC 2328), SSHv2",
        "! =============================================================================\n",
    ]

    for dev in config_res.device_configurations:
        filename = f"{dev.hostname}.cfg"
        dev_path = out_dir / filename
        dev_path.write_text(dev.raw_config, encoding="utf-8")
        combined_lines.append(f"! *** START CONFIGURATION: {dev.hostname} ({dev.role.value}) ***")
        combined_lines.append(dev.raw_config)
        combined_lines.append(f"! *** END CONFIGURATION: {dev.hostname} ***\n")

    (out_dir / "combined_campus_lan.cfg").write_text("\n".join(combined_lines), encoding="utf-8")

    readme_content = f"""# NetArchitect — Campus LAN Configuration Export Set

## Scenario Profile
- **Title:** {preset.title}
- **Category:** {preset.category}
- **Scale:** {preset.sites_count} Buildings, {preset.endpoints_count} Endpoints
- **Root Network Plan:** 10.10.0.0/16 (Allocated across {len(vlsm_res.subnets)} subnets)

## Devices Generated ({len(config_res.device_configurations)} total)
{chr(10).join(f"- `{d.hostname}.cfg`: {d.name if hasattr(d, 'name') else d.hostname} (Role: {d.role.value}, Tier: {d.tier})" for d in config_res.device_configurations)}

## Key Architectural Decisions
1. **Layer 2 VLAN & Trunking:** IEEE 802.1Q trunks with explicit allowed VLAN lists (`10,20,30,40,50`). DTP disabled with `switchport nonegotiate`.
2. **Spanning Tree:** IEEE 802.1w Rapid-PVST+ enabled globally. Campus Core is root bridge (priority 4096); Distribution switches are secondary roots (priority 8192/16384). Access ports protected with PortFast and BPDU Guard default.
3. **Layer 3 Gateways:** SVI interfaces on Distribution switches terminating default gateways for each VLSM subnet.
4. **Routing:** OSPFv2 (Process 1) in Area 0 backbone.
5. **Security:** SSHv2 on VTY lines 0-15 with local authentication (`login local`) and standard management ACL `VTY_MGMT_ACCESS`.

## Configuration Assumptions & Placeholders
- **Router IDs:** Emitted with illustrative format `10.255.0.X`; physical deployment requires configuring explicit Loopback0 interfaces.
- **Port Ranges:** Access client port range `GigabitEthernet0/10 - 24` is an illustrative template to be mapped to physical switch port density.
- **Credentials:** Administrative secret placeholder `<SPECIFY_SECURE_PASSWORD>` must be replaced and RSA keys generated (`crypto key generate rsa modulus 2048`).
"""
    (out_dir / "README.md").write_text(readme_content, encoding="utf-8")
    print(f"Generated {len(config_res.device_configurations)} device configs in {out_dir}")


def generate_metro_man_exports():
    out_dir = EXPORTS_DIR / "metro_man"
    out_dir.mkdir(parents=True, exist_ok=True)

    preset = ScenarioCatalog.get_by_id("metro_man")
    scenario_input = NetworkInputRequest(
        scenario_type=preset.scenario_type,
        network_name="Metro MAN FinTech Ring",
        sites_count=preset.sites_count,
        endpoints_count=preset.endpoints_count,
        users_count=preset.users_count,
        max_link_distance_m=preset.max_link_distance_m,
        resiliency_level=ResiliencyLevel.HIGH,
    )
    val_res = ScenarioValidator.validate(scenario_input)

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

    routing_req = RoutingRecommendationRequest(
        network_name=scenario_input.network_name,
        scenario_type=preset.scenario_type,
        sites_count=preset.sites_count,
        subnets_count=len(vlsm_res.subnets),
        resiliency_level=ResiliencyLevel.HIGH,
    )
    routing_res = RoutingEngine.recommend(routing_req)

    topology_req = TopologyRecommendationRequest(
        network_name=scenario_input.network_name,
        scenario_type=preset.scenario_type,
        sites_count=preset.sites_count,
        resiliency_level=ResiliencyLevel.HIGH,
    )
    topology_res = TopologyEngine.recommend(topology_req)

    config_req = ConfigGenerationRequest(
        network_name=scenario_input.network_name,
        scenario_type=preset.scenario_type,
        topology=topology_res,
        routing=routing_res,
        vlsm_allocation=vlsm_res,
        ospf_process_id=5,
    )
    config_res = CiscoConfigEngine.generate(config_req)

    combined_lines = [
        "! =============================================================================",
        f"! NetArchitect Complete Configuration Export — {preset.title}",
        f"! Scenario: {preset.category} | Archetype: {preset.scenario_type.value}",
        "! Standards: OS2 Optical Transit, Resilient Hub-and-Spoke, OSPFv2, SSHv2",
        "! =============================================================================\n",
    ]

    for dev in config_res.device_configurations:
        filename = f"{dev.hostname}.cfg"
        dev_path = out_dir / filename
        dev_path.write_text(dev.raw_config, encoding="utf-8")
        combined_lines.append(f"! *** START CONFIGURATION: {dev.hostname} ({dev.role.value}) ***")
        combined_lines.append(dev.raw_config)
        combined_lines.append(f"! *** END CONFIGURATION: {dev.hostname} ***\n")

    (out_dir / "combined_metro_man.cfg").write_text("\n".join(combined_lines), encoding="utf-8")

    readme_content = f"""# NetArchitect — Metro MAN Configuration Export Set

## Scenario Profile
- **Title:** {preset.title}
- **Category:** {preset.category}
- **Scale:** {preset.sites_count} Sites (HQ + 2 Colocation Facilities), {preset.endpoints_count} Endpoints
- **Interconnect Reach:** Up to 35 km (10GBASE-ER OS2 Single-Mode Fiber)
- **Root Network Plan:** 172.16.0.0/16 ({len(vlsm_res.subnets)} subnets)

## Devices Generated ({len(config_res.device_configurations)} total)
{chr(10).join(f"- `{d.hostname}.cfg`: {d.name if hasattr(d, 'name') else d.hostname} (Role: {d.role.value}, Tier: {d.tier})" for d in config_res.device_configurations)}

## Key Architectural Decisions
1. **Optical Media:** OS2 Single-Mode Fiber with 10GBASE-ER optics (1550 nm laser) to meet the 15–35 km span.
2. **Topology:** Dual-Homed Resilient Star with primary and secondary core hub routers.
3. **Routing:** Low-latency OSPFv2 area design.
4. **Security & Management:** Hardened VTY 0-15 lines with SSHv2 enforcement and local authentication.

## Configuration Assumptions & Placeholders
- **Illustrative Router IDs:** 10.255.0.X format requires explicit loopback interface assignment prior to production deployment.
- **Physical Carrier Circuits:** Routed interconnects (`no switchport`) represent logical carrier Ethernet circuits.
"""
    (out_dir / "README.md").write_text(readme_content, encoding="utf-8")
    print(f"Generated {len(config_res.device_configurations)} device configs in {out_dir}")


def generate_global_wan_exports():
    out_dir = EXPORTS_DIR / "global_wan"
    out_dir.mkdir(parents=True, exist_ok=True)

    preset = ScenarioCatalog.get_by_id("global_wan")
    scenario_input = NetworkInputRequest(
        scenario_type=preset.scenario_type,
        network_name="Global Logistics WAN Multi-Region",
        sites_count=preset.sites_count,
        endpoints_count=preset.endpoints_count,
        resiliency_level=ResiliencyLevel.HIGH,
    )
    val_res = ScenarioValidator.validate(scenario_input)

    vlsm_req = VLSMAllocationRequest(
        root_network="10.0.0.0/12",
        subnets=[
            SubnetRequirementInput(name="HQ_Core_Services", required_hosts=800),
            SubnetRequirementInput(name="Regional_Hub_EU", required_hosts=400),
            SubnetRequirementInput(name="Regional_Hub_APAC", required_hosts=300),
            SubnetRequirementInput(name="Warehouse_Scanners", required_hosts=250),
            SubnetRequirementInput(name="Cloud_Transit_VPC", required_hosts=100),
        ],
        gateway_preference=GatewayPosition.FIRST_USABLE,
    )
    vlsm_res = VLSMEngine.allocate(vlsm_req)

    routing_req = RoutingRecommendationRequest(
        network_name=scenario_input.network_name,
        scenario_type=preset.scenario_type,
        sites_count=preset.sites_count,
        subnets_count=len(vlsm_res.subnets),
        has_cloud_connectivity=True,
        cloud_provider="AWS",
        local_asn=65001,
        external_autonomous_systems=[
            ExternalASInput(asn=7018, name="Tier-1-ISP", peering_type="isp_transit"),
        ],
    )
    routing_res = RoutingEngine.recommend(routing_req)

    topology_req = TopologyRecommendationRequest(
        network_name=scenario_input.network_name,
        scenario_type=preset.scenario_type,
        sites_count=preset.sites_count,
        resiliency_level=ResiliencyLevel.HIGH,
    )
    topology_res = TopologyEngine.recommend(topology_req)

    config_req = ConfigGenerationRequest(
        network_name=scenario_input.network_name,
        scenario_type=preset.scenario_type,
        topology=topology_res,
        routing=routing_res,
        vlsm_allocation=vlsm_res,
        ospf_process_id=10,
    )
    config_res = CiscoConfigEngine.generate(config_req)

    combined_lines = [
        "! =============================================================================",
        f"! NetArchitect Complete Configuration Export — {preset.title}",
        f"! Scenario: {preset.category} | Archetype: {preset.scenario_type.value}",
        "! Standards: Multi-Area OSPFv2, Exterior BGP-4 (RFC 4271), IPsec Overlay, SSHv2",
        "! =============================================================================\n",
    ]

    for dev in config_res.device_configurations:
        filename = f"{dev.hostname}.cfg"
        dev_path = out_dir / filename
        dev_path.write_text(dev.raw_config, encoding="utf-8")
        combined_lines.append(f"! *** START CONFIGURATION: {dev.hostname} ({dev.role.value}) ***")
        combined_lines.append(dev.raw_config)
        combined_lines.append(f"! *** END CONFIGURATION: {dev.hostname} ***\n")

    (out_dir / "combined_global_wan.cfg").write_text("\n".join(combined_lines), encoding="utf-8")

    readme_content = f"""# NetArchitect — Global WAN Configuration Export Set

## Scenario Profile
- **Title:** {preset.title}
- **Category:** {preset.category}
- **Scale:** {preset.sites_count} Distributed Sites (4 International Cities + 1 Cloud VPC), {preset.endpoints_count} Endpoints
- **Root Network Plan:** 10.0.0.0/12 ({len(vlsm_res.subnets)} subnets)

## Devices Generated ({len(config_res.device_configurations)} total)
{chr(10).join(f"- `{d.hostname}.cfg`: {d.name if hasattr(d, 'name') else d.hostname} (Role: {d.role.value}, Tier: {d.tier})" for d in config_res.device_configurations)}

## Key Architectural Decisions
1. **Pure Layer 3 Isolation:** WAN Hub and Spoke routers do NOT receive Layer 2 switchport, VLAN database, or Spanning Tree commands.
2. **Multi-Area OSPF:** Area 0 backbone connects regional ABRs and Hub routers.
3. **BGP Exterior Gateway Routing:** BGP-4 (Local ASN 65001) peers with external transit provider (Remote AS 7018) with mutual OSPF redistribution.
4. **Zero-Hallucination BGP:** Unassigned carrier peering IPs emit explicit `! TODO:` comments rather than fabricated test IP addresses.
5. **Security:** Management access restricted via standard ACL and VTY lines 0-15 secured with SSHv2.

## Configuration Assumptions & Placeholders
- **Carrier Peering IP:** BGP neighbor IP requires ISP coordination (`! TODO: BGP neighbor peering IP unassigned`).
- **Illustrative Router IDs:** 10.255.0.X requires Loopback0 interface allocation.
"""
    (out_dir / "README.md").write_text(readme_content, encoding="utf-8")
    print(f"Generated {len(config_res.device_configurations)} device configs in {out_dir}")


if __name__ == "__main__":
    generate_campus_lan_exports()
    generate_metro_man_exports()
    generate_global_wan_exports()
    print("All exports successfully generated!")
