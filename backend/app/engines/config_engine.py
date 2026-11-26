import ipaddress
import re
from typing import Any, Dict, List, Optional, Set, Tuple
from app.models.config import (
    ConfigGenerationRequest,
    ConfigGenerationResponse,
    ConfigSection,
    ConfigSectionType,
    DeviceConfiguration,
    VlanDefinition,
)
from app.models.routing import (
    OSPFAreaDesign,
    RoutingArchitectureType,
    RoutingRecommendationResponse,
)
from app.models.scenario import ScenarioType
from app.models.topology import (
    ConnectionRole,
    LogicalConnection,
    LogicalNode,
    NodeRole,
    TopologyRecommendationResponse,
)
from app.models.vlsm import AllocatedSubnet, VLSMAllocationResponse


class CiscoConfigEngine:
    """Deterministic, deployment-oriented Cisco IOS Configuration Generation Engine."""

    @classmethod
    def generate(cls, request: ConfigGenerationRequest) -> ConfigGenerationResponse:
        assumptions: List[str] = []
        warnings: List[str] = []

        # 1. Normalize Devices and Topology Sources
        devices = cls._extract_devices(request, assumptions)
        connections = cls._extract_connections(request)
        subnets = cls._extract_subnets(request, assumptions, warnings)
        routing = request.routing

        # Filter by target_device_ids if specified
        if request.target_device_ids:
            device_id_set = {d.node_id for d in devices}
            for target_id in request.target_device_ids:
                if target_id not in device_id_set:
                    raise ValueError(
                        f"Target device ID '{target_id}' not found in available devices. "
                        f"Available devices: {', '.join(sorted(device_id_set))}"
                    )
            devices = [d for d in devices if d.node_id in request.target_device_ids]

        # 2. Derive VLAN Definitions
        vlans = cls._derive_vlans(request, subnets, assumptions)

        # 3. Append General Engineering Assumptions & Warnings
        assumptions.append(
            "Router IDs formatted as 10.255.0.X are illustrative placeholders. "
            "Production deployment requires allocating explicit Loopback0 IP addresses from the network addressing plan."
        )
        warnings.append(
            "Illustrative interface designations: Generated interface names (e.g. GigabitEthernet0/X, 1/0/X) and port ranges "
            "are illustrative templates. Physical deployment requires mapping logical connections to the target hardware port inventory."
        )
        warnings.append(
            "Administrative credentials placeholder: 'username admin privilege 15 secret <SPECIFY_SECURE_PASSWORD>' generated. "
            "A strong production secret must be configured and RSA keys generated ('crypto key generate rsa modulus 2048') prior to deployment."
        )

        # 4. Generate Per-Device Cisco IOS Stanzas
        device_configs: List[DeviceConfiguration] = []
        for idx, device in enumerate(devices, start=1):
            dev_config = cls._generate_device_config(
                device=device,
                device_index=idx,
                devices=devices,
                connections=connections,
                vlans=vlans,
                subnets=subnets,
                routing=routing,
                request=request,
                assumptions=assumptions,
                warnings=warnings,
            )
            device_configs.append(dev_config)

        # 4. Compile Response Metadata
        metadata = {
            "engine": "NetArchitect Cisco IOS Synthesis Engine v1.0",
            "ios_version": "Cisco IOS 15.x / IOS-XE 16.x Compatible",
            "spanning_tree_mode": "IEEE 802.1w Rapid-PVST+" if request.enable_rstp else "PVST",
            "vlan_count": len(vlans),
            "configured_devices_count": len(device_configs),
        }

        return ConfigGenerationResponse(
            network_name=request.network_name,
            scenario_type=request.scenario_type,
            total_devices_configured=len(device_configs),
            device_configurations=device_configs,
            assumptions=sorted(list(set(assumptions))),
            warnings=sorted(list(set(warnings))),
            generation_metadata=metadata,
        )

    @classmethod
    def _extract_devices(
        cls,
        request: ConfigGenerationRequest,
        assumptions: List[str],
    ) -> List[LogicalNode]:
        if request.devices:
            return request.devices
        if request.topology and request.topology.logical_nodes:
            return request.topology.logical_nodes
        raise ValueError("No devices available for configuration generation.")

    @classmethod
    def _extract_connections(cls, request: ConfigGenerationRequest) -> List[LogicalConnection]:
        if request.connections:
            return request.connections
        if request.topology and request.topology.logical_connections:
            return request.topology.logical_connections
        return []

    @classmethod
    def _extract_subnets(
        cls,
        request: ConfigGenerationRequest,
        assumptions: List[str],
        warnings: List[str],
    ) -> List[AllocatedSubnet]:
        if request.subnets:
            return request.subnets
        if request.vlsm_allocation and request.vlsm_allocation.subnets:
            return request.vlsm_allocation.subnets
        
        assumptions.append(
            "Subnet allocation list not provided in configuration request. IP addressing, default gateways, "
            "and SVI interfaces will be omitted from switch and router stanzas to prevent fabricating addresses."
        )
        return []

    @classmethod
    def _derive_vlans(
        cls,
        request: ConfigGenerationRequest,
        subnets: List[AllocatedSubnet],
        assumptions: List[str],
    ) -> List[VlanDefinition]:
        if request.vlans:
            return request.vlans

        vlans: List[VlanDefinition] = []
        if subnets:
            for idx, subnet in enumerate(subnets, start=1):
                vlan_id = 10 * idx
                if vlan_id > 4094:
                    vlan_id = 100 + idx
                clean_name = re.sub(r"[^A-Za-z0-9_]", "_", subnet.name).upper()[:32]
                vlans.append(
                    VlanDefinition(
                        vlan_id=vlan_id,
                        name=clean_name,
                        subnet_cidr=f"{subnet.network_address}/{subnet.prefix_length}",
                        gateway_ip=subnet.gateway_ip,
                        subnet_mask=subnet.subnet_mask,
                        description=f"VLAN mapped from subnet {subnet.name} ({subnet.allocated_hosts} usable hosts)",
                    )
                )
        return vlans

    @classmethod
    def _generate_device_config(
        cls,
        device: LogicalNode,
        device_index: int,
        devices: List[LogicalNode],
        connections: List[LogicalConnection],
        vlans: List[VlanDefinition],
        subnets: List[AllocatedSubnet],
        routing: Optional[RoutingRecommendationResponse],
        request: ConfigGenerationRequest,
        assumptions: List[str],
        warnings: List[str],
    ) -> DeviceConfiguration:
        sections: List[ConfigSection] = []
        hostname = device.node_id.upper().replace("_", "-")

        is_access_sw = device.role == NodeRole.ACCESS_SWITCH
        is_dist_sw = device.role == NodeRole.DISTRIBUTION_ROUTER
        is_core = device.role in (NodeRole.CORE_ROUTER, NodeRole.HUB_ROUTER)
        is_spoke = device.role == NodeRole.SPOKE_ROUTER
        is_abr = device.role == NodeRole.ABR_ROUTER
        is_asbr = device.role == NodeRole.ASBR_ROUTER
        is_border = device.role == NodeRole.BORDER_ROUTER
        is_cloud = device.role == NodeRole.CLOUD_GATEWAY

        # Layer 3 routing enabled on all router roles and Layer 3 distribution switches
        is_layer3 = is_dist_sw or is_core or is_spoke or is_abr or is_asbr or is_border or is_cloud

        # Pure Layer 3 router roles (excluding switches)
        is_routed_router = is_spoke or is_abr or is_asbr or is_border or is_cloud or (is_core and request.scenario_type != ScenarioType.CAMPUS_LAN)

        # Switches capable of Layer 2 VLANs and Spanning Tree (Access, Distribution, and Campus LAN core switches)
        is_switch = is_access_sw or is_dist_sw or (is_core and request.scenario_type == ScenarioType.CAMPUS_LAN)

        # 1. System Section
        sys_cmds = [
            f"! Device: {device.name}",
            f"! Role: {device.role.value} | Tier: {device.tier}",
            f"hostname {hostname}",
            f"ip domain-name {request.domain_name}",
            "no ip domain-lookup",
            "service password-encryption",
        ]
        if is_layer3:
            sys_cmds.append("ip routing")

        sections.append(
            ConfigSection(
                section_type=ConfigSectionType.SYSTEM,
                title="System Initialization & Hostname",
                commands=sys_cmds,
            )
        )

        # 2. VLAN Database Section (Switches only)
        if is_switch and vlans:
            vlan_cmds = ["! VLAN Database Configuration"]
            for vlan in vlans:
                vlan_cmds.extend([
                    f"vlan {vlan.vlan_id}",
                    f" name {vlan.name}",
                ])
            sections.append(
                ConfigSection(
                    section_type=ConfigSectionType.VLAN,
                    title="VLAN Database",
                    commands=vlan_cmds,
                )
            )

        # 3. Spanning Tree Section (RSTP - Switches only)
        if is_switch and request.enable_rstp:
            vlan_ids_str = ",".join(str(v.vlan_id) for v in vlans) if vlans else "1"
            stp_cmds = [
                "! IEEE 802.1w Rapid Per-VLAN Spanning Tree Protocol (Rapid-PVST+)",
                "spanning-tree mode rapid-pvst",
            ]

            if is_core:
                stp_cmds.append(f"spanning-tree vlan {vlan_ids_str} priority 4096")
            elif is_dist_sw:
                # Primary vs Secondary distribution root
                priority = 8192 if ("1" in device.node_id or "a" in device.node_id.lower()) else 16384
                stp_cmds.append(f"spanning-tree vlan {vlan_ids_str} priority {priority}")
            elif is_access_sw:
                stp_cmds.extend([
                    "spanning-tree portfast default",
                    "spanning-tree portfast bpduguard default",
                ])

            sections.append(
                ConfigSection(
                    section_type=ConfigSectionType.SPANNING_TREE,
                    title="Spanning Tree Protocol (RSTP)",
                    commands=stp_cmds,
                )
            )

        # 4. Interfaces & Trunks Section
        # Find connections incident to this device
        incident_conns = [
            c for c in connections
            if c.source_node == device.node_id or c.target_node == device.node_id
        ]
        intf_cmds: List[str] = []
        allowed_vlans_str = ",".join(str(v.vlan_id) for v in vlans) if vlans else "1"

        if is_access_sw:
            # Uplink ports to distribution (omit 'switchport trunk encapsulation dot1q' on access switches)
            for idx, conn in enumerate(incident_conns, start=1):
                remote_id = conn.target_node if conn.source_node == device.node_id else conn.source_node
                port_name = f"GigabitEthernet0/{idx}"
                intf_cmds.extend([
                    f"interface {port_name}",
                    f" description 802.1Q Trunk Uplink to {remote_id} ({conn.connection_id})",
                    " switchport mode trunk",
                    f" switchport trunk allowed vlan {allowed_vlans_str}",
                    " switchport nonegotiate",
                    " no shutdown",
                ])

            # Client Access Ports
            primary_vlan = vlans[0].vlan_id if vlans else 1
            intf_cmds.extend([
                "interface range GigabitEthernet0/10 - 24",
                " description Access Tier Ports for Host Endpoints",
                " switchport mode access",
                f" switchport access vlan {primary_vlan}",
                " spanning-tree portfast",
                " no shutdown",
            ])

        elif is_dist_sw:
            # Downlinks to access switches and uplinks to core
            for idx, conn in enumerate(incident_conns, start=1):
                remote_id = conn.target_node if conn.source_node == device.node_id else conn.source_node
                port_name = f"GigabitEthernet1/0/{idx}"
                if conn.connection_type == "inter_core_crosslink":
                    intf_cmds.extend([
                        f"interface {port_name}",
                        f" description Distribution Interconnect Crosslink to {remote_id}",
                        " switchport trunk encapsulation dot1q",
                        " switchport mode trunk",
                        f" switchport trunk allowed vlan {allowed_vlans_str}",
                        " no shutdown",
                    ])
                elif "core" in remote_id:
                    intf_cmds.extend([
                        f"interface {port_name}",
                        f" description Core Trunk Uplink to {remote_id}",
                        " switchport trunk encapsulation dot1q",
                        " switchport mode trunk",
                        f" switchport trunk allowed vlan {allowed_vlans_str}",
                        " no shutdown",
                    ])
                else:
                    intf_cmds.extend([
                        f"interface {port_name}",
                        f" description 802.1Q Downlink to Access Switch {remote_id}",
                        " switchport trunk encapsulation dot1q",
                        " switchport mode trunk",
                        f" switchport trunk allowed vlan {allowed_vlans_str}",
                        " no shutdown",
                    ])

        elif is_routed_router:
            for idx, conn in enumerate(incident_conns, start=1):
                remote_id = conn.target_node if conn.source_node == device.node_id else conn.source_node
                port_name = f"GigabitEthernet0/{idx}"
                speed_str = conn.bandwidth_capacity or "1 Gbps"
                intf_cmds.extend([
                    f"interface {port_name}",
                    f" description Routed Interconnect to {remote_id} ({conn.connection_id}) - {speed_str}",
                    " no switchport",
                    " no shutdown",
                ])

        if intf_cmds:
            sections.append(
                ConfigSection(
                    section_type=ConfigSectionType.INTERFACES,
                    title="Interface Configurations & Trunks",
                    commands=intf_cmds,
                )
            )

        # 5. SVI / Default Gateway Section
        if (is_dist_sw or (is_core and request.scenario_type == ScenarioType.CAMPUS_LAN)) and vlans:
            svi_cmds: List[str] = ["! Switched Virtual Interfaces (SVIs) and Default Gateways"]
            for vlan in vlans:
                if vlan.gateway_ip and vlan.subnet_mask:
                    svi_cmds.extend([
                        f"interface Vlan{vlan.vlan_id}",
                        f" description Gateway for {vlan.name}",
                        f" ip address {vlan.gateway_ip} {vlan.subnet_mask}",
                        " no shutdown",
                    ])
            if len(svi_cmds) > 1:
                sections.append(
                    ConfigSection(
                        section_type=ConfigSectionType.SVI,
                        title="VLAN SVI Default Gateways",
                        commands=svi_cmds,
                    )
                )

        # 6. OSPF Routing Section
        if routing and is_layer3:
            ospf_cmds = [
                f"! OSPFv2 Dynamic Routing (Process ID: {request.ospf_process_id})",
                f"router ospf {request.ospf_process_id}",
                f" ! Illustrative Loopback Router ID placeholder (requires explicit Loopback interface allocation)",
                f" router-id 10.255.0.{device_index}",
                " log-adjacency-changes",
            ]

            # Determine OSPF areas for this device
            device_areas = cls._find_device_ospf_areas(device, routing)
            if not device_areas:
                # Default to Area 0 if not explicitly mapped
                device_areas = ["0"]

            if subnets:
                for subnet in subnets:
                    for area_id in device_areas:
                        ospf_cmds.append(
                            f" network {subnet.network_address} {subnet.wildcard_mask} area {area_id}"
                        )
            else:
                for area_id in device_areas:
                    ospf_cmds.append(f" ! Note: Subnets unallocated; specify: network <ip> <wildcard> area {area_id}")

            sections.append(
                ConfigSection(
                    section_type=ConfigSectionType.OSPF,
                    title="OSPFv2 Routing Protocol",
                    commands=ospf_cmds,
                )
            )

        # 7. BGP Routing Section (When Routing Recommendation Enables BGP)
        if routing and routing.bgp_design and routing.bgp_design.bgp_enabled:
            # Deploy BGP on Core, Hub, ASBR, Spoke, or Border Edge Routers
            if is_core or is_asbr or is_border or is_spoke:
                local_asn = routing.bgp_design.local_asn or 64512
                bgp_cmds = [
                    f"! BGP-4 Routing (Local ASN: {local_asn})",
                    f"router bgp {local_asn}",
                    f" ! Illustrative BGP Router ID placeholder",
                    f" bgp router-id 10.255.0.{device_index}",
                    " bgp log-neighbor-changes",
                ]

                for neighbor in routing.bgp_design.neighbors:
                    if neighbor.peer_ip:
                        bgp_cmds.extend([
                            f" neighbor {neighbor.peer_ip} remote-as {neighbor.remote_asn}",
                            f" neighbor {neighbor.peer_ip} description {neighbor.peer_name}",
                        ])
                    else:
                        bgp_cmds.extend([
                            f" ! TODO: BGP neighbor peering IP unassigned for {neighbor.peer_name} (Remote AS: {neighbor.remote_asn})",
                            f" ! Production deployment requires specifying: neighbor <PEER_IP> remote-as {neighbor.remote_asn}",
                        ])
                        warnings.append(
                            f"BGP neighbor '{neighbor.peer_name}' (Remote AS {neighbor.remote_asn}) lacks a configured peering IP address. "
                            f"A TODO placeholder comment was generated instead of an active neighbor command."
                        )

                # Mutual redistribution
                bgp_cmds.append(f" redistribute ospf {request.ospf_process_id} metric 100 subnets")

                sections.append(
                    ConfigSection(
                        section_type=ConfigSectionType.BGP,
                        title="BGP Exterior Gateway Protocol",
                        commands=bgp_cmds,
                    )
                )

        # 8. Access Control Lists (ACLs)
        has_mgmt_acl = False
        if request.include_acl:
            if subnets:
                mgmt_subnet = next(
                    (s for s in subnets if any(k in s.name.lower() for k in ("mgmt", "management", "admin"))),
                    subnets[0],
                )
                acl_cmds = [
                    "! Standard Management Access Control List",
                    "ip access-list standard VTY_MGMT_ACCESS",
                    f" remark Permit authorized network administration hosts only (Subnet: {mgmt_subnet.name})",
                    f" permit {mgmt_subnet.network_address} {mgmt_subnet.wildcard_mask}",
                    " deny any log",
                ]
                has_mgmt_acl = True
                sections.append(
                    ConfigSection(
                        section_type=ConfigSectionType.ACL,
                        title="Access Control Lists (Security)",
                        commands=acl_cmds,
                    )
                )
            else:
                warnings.append(
                    "Management Access Control List (ACL) omitted: No management subnet supplied. "
                    "VTY lines are not restricted by an access-class filter."
                )

        # 9. Management Section & SSH Hardening
        mgmt_cmds = [
            "! --- Console Line ---",
            "line con 0",
            " exec-timeout 15 0",
            " logging synchronous",
            "!",
            "! --- SSH Prerequisites & Local Authentication ---",
            "ip ssh version 2",
            "! Note: Execute 'crypto key generate rsa modulus 2048' in privileged EXEC mode to generate host keys.",
            "! Missing Credential Placeholder: Replace with production administrative secret before deployment.",
            "username admin privilege 15 secret <SPECIFY_SECURE_PASSWORD>",
            "!",
            "! --- VTY Lines (SSH Only) ---",
            "line vty 0 15",
            " login local",
            " transport input ssh",
            " exec-timeout 15 0",
        ]
        if has_mgmt_acl:
            mgmt_cmds.append(" access-class VTY_MGMT_ACCESS in")

        sections.append(
            ConfigSection(
                section_type=ConfigSectionType.MANAGEMENT,
                title="Management Lines (Console & VTY SSH)",
                commands=mgmt_cmds,
            )
        )

        # Build raw config string
        raw_lines: List[str] = [
            "!",
            f"! NetArchitect Automated Cisco IOS Configuration for {hostname}",
            f"! Generated for Scenario: {request.scenario_type.value}",
            "!",
            "version 15.0",
            "service timestamps log datetime msec",
            "service timestamps debug datetime msec",
            "!",
        ]
        for sec in sections:
            raw_lines.append(f"! --- {sec.title} ---")
            raw_lines.extend(sec.commands)
            raw_lines.append("!")
        raw_lines.extend(["end", ""])

        raw_config = "\n".join(raw_lines)

        return DeviceConfiguration(
            device_id=device.node_id,
            hostname=hostname,
            role=device.role,
            tier=device.tier,
            sections=sections,
            raw_config=raw_config,
        )

    @classmethod
    def _find_device_ospf_areas(
        cls,
        device: LogicalNode,
        routing: RoutingRecommendationResponse,
    ) -> List[str]:
        """Finds all OSPF area IDs in which this device participates."""
        matched_areas: List[str] = []
        for area in routing.ospf_areas:
            # If device is an explicit ABR for this area
            if device.node_id in area.abr_routers:
                matched_areas.append(area.area_id)
            # If device site matches assigned sites
            elif device.site_id in area.assigned_sites or any(device.site_id in s for s in area.assigned_sites):
                matched_areas.append(area.area_id)

        # Core and Hub routers always participate in backbone Area 0
        if device.role in (NodeRole.CORE_ROUTER, NodeRole.HUB_ROUTER) and "0" not in matched_areas:
            matched_areas.insert(0, "0")

        return list(dict.fromkeys(matched_areas))

