from typing import Any, Dict
from fastapi import APIRouter, HTTPException, status
from app.engines.config_engine import CiscoConfigEngine
from app.models.config import (
    ConfigGenerationRequest,
    ConfigGenerationResponse,
)

router = APIRouter(prefix="/api/config", tags=["Cisco IOS Configuration Generator"])


@router.post("/generate", response_model=ConfigGenerationResponse)
def generate_configurations(request: ConfigGenerationRequest) -> ConfigGenerationResponse:
    """Generate deterministic, deployment-oriented Cisco IOS configurations from NetArchitect engine parameters."""
    try:
        return CiscoConfigEngine.generate(request)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error_type": "ConfigurationGenerationError",
                "message": str(exc),
            },
        )


@router.get("/rules")
def get_config_rules() -> Dict[str, Any]:
    """Returns authoritative deterministic rules and engineering criteria governing Cisco IOS syntax synthesis."""
    return {
        "engine": "NetArchitect Cisco IOS Configuration Synthesis Engine",
        "version": "1.0.0",
        "supported_roles": [
            "core_router",
            "hub_router",
            "distribution_router",
            "access_switch",
            "spoke_router",
            "border_router",
            "abr_router",
            "asbr_router",
            "cloud_gateway",
        ],
        "ios_standards": {
            "vlan_trunking": {
                "standard": "IEEE 802.1Q",
                "commands": [
                    "switchport mode trunk",
                    "switchport trunk allowed vlan <vlan-list>",
                    "switchport nonegotiate",
                ],
                "encapsulation_note": "Dual-encapsulation distribution switches emit 'switchport trunk encapsulation dot1q'; fixed-dot1q access switches omit it.",
                "security": "Dynamic Trunking Protocol (DTP) disabled with 'switchport nonegotiate'.",
            },
            "spanning_tree": {
                "standard": "IEEE 802.1w Rapid-PVST+",
                "command": "spanning-tree mode rapid-pvst",
                "bridge_priorities": {
                    "campus_core_root_primary": 4096,
                    "distribution_root_primary": 8192,
                    "distribution_root_secondary": 16384,
                },
                "edge_protection": "PortFast and BPDU Guard enabled on access interfaces.",
                "device_scope": "Applied to Layer 2/3 LAN switches; omitted on pure Layer 3 routers.",
            },
            "svi_gateways": {
                "description": "Layer 3 Switched Virtual Interfaces terminating VLAN default gateways on distribution and campus core switches.",
                "format": "interface Vlan<id> -> ip address <gateway_ip> <netmask>",
            },
            "ospfv2_routing": {
                "rfc": "RFC 2328",
                "process_id_range": "1 to 65535",
                "router_id_format": "Illustrative loopback placeholder format (10.255.0.X)",
                "network_advertisements": "Network statements with bitwise-inverted wildcard masks derived from VLSM subnet allocations.",
            },
            "bgp_routing": {
                "rfc": "RFC 4271 / RFC 6793",
                "peering_type": "eBGP across Autonomous System boundaries",
                "redistribution": "Mutual redistribution with OSPF using metric 100 subnets.",
                "peering_safety": "Requires confirmed peering IP; unassigned peers emit TODO placeholder comments instead of live commands.",
            },
            "access_control": {
                "type": "Standard IP Access Control List",
                "target": "VTY lines 0-15 SSH management enforcement",
                "policy": "Restricts VTY access to authorized management subnet; omitted when no subnet is supplied.",
            },
            "ssh_management": {
                "version": "SSHv2",
                "line_coverage": "VTY lines 0-15",
                "authentication": "Local database authentication ('login local') with administrative username template.",
            },
        },
    }
