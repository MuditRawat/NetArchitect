import copy
from typing import Dict, List, Optional
from app.models.scenario import ScenarioPreset, ScenarioType


_OFFICIAL_PRESETS: Dict[str, ScenarioPreset] = {
    "campus_lan": ScenarioPreset(
        id="campus_lan",
        title="Campus LAN",
        scenario_type=ScenarioType.CAMPUS_LAN,
        category="Local Area Network",
        badge="Enterprise Campus",
        summary="High-density multi-building academic or enterprise environment.",
        description=(
            "Standard multi-building campus network operating across 3 interconnected facilities. "
            "Engineered for high-density PoE access points, Rapid Spanning Tree loop prevention, "
            "IEEE 802.1Q segmentation, and single-area OSPF routing."
        ),
        sites_count=3,
        endpoints_count=1600,
        users_count=None,  # Preserving specification: 1,600 endpoints specified; user count unspecified
        scale_description="Campus scale below 400 metres inter-building perimeter",
        max_link_distance_m=400.0,
        environment_type="Academic / Corporate Multi-Building Campus",
        networking_focus=[
            "Cat6a",
            "OM4/MMF",
            "VLANs",
            "802.1Q",
            "RSTP",
            "Single-Area OSPF",
            "PoE Access Points",
        ],
        technical_requirements={
            "facility_distribution": "3 campus buildings (Core/Distribution interconnect)",
            "endpoint_target": "1,600 endpoints (workstations, labs, IP phones, and PoE APs)",
            "geographic_span": "Campus footprint bounded within 400 metres",
            "access_layer_power": "802.3at PoE+ for wireless access points",
            "layer2_resiliency": "Rapid Spanning Tree Protocol (IEEE 802.1w)",
            "routing_domain": "Single-Area OSPF (Area 0)",
        },
        specified_parameters=[
            "scenario_type",
            "sites_count",
            "endpoints_count",
            "scale_description",
            "max_link_distance_m",
            "environment_type",
            "networking_focus",
        ],
        unspecified_parameters=[
            "users_count",
            "required_bandwidth_mbps",
            "endpoint_density",
            "redundancy_requirements",
        ],
    ),
    "metro_man": ScenarioPreset(
        id="metro_man",
        title="Metro MAN",
        scenario_type=ScenarioType.METRO_MAN,
        category="Metropolitan Area Network",
        badge="Carrier Ethernet / FinTech Colo",
        summary="Low-latency metropolitan financial services interconnection.",
        description=(
            "Metropolitan network connecting corporate Headquarters with 2 remote branch/data center sites. "
            "Optimized for financial services colocation, dedicated single-mode optical transit (OS2), "
            "strict sub-5ms Quality of Service targets, and dual-homed failover paths."
        ),
        sites_count=3,
        endpoints_count=450,  # Based on 450 enterprise users
        users_count=450,      # Preserving specification: explicitly specifies 450 users
        scale_description="Remote connectivity distance range: 15–35 km",
        max_link_distance_m=35000.0,
        environment_type="FinTech Colocation & Metropolitan Enterprise",
        networking_focus=[
            "OS2 SMF",
            "EVPL",
            "Sub-5ms QoS Target",
            "Dual-Homed Failover",
            "Carrier Ethernet",
        ],
        technical_requirements={
            "facility_distribution": "Corporate Headquarters plus 2 remote colocation facilities (3 sites total)",
            "user_population": "450 enterprise users",
            "metro_distance_span": "15 to 35 km remote interconnect radius",
            "latency_sla": "Sub-5ms end-to-end Quality of Service (QoS) guarantee",
            "transport_medium": "OS2 Single-Mode Fiber (SMF) with Ethernet Virtual Private Line (EVPL)",
            "high_availability": "Dual-homed redundant carrier uplinks with automatic failover",
        },
        specified_parameters=[
            "scenario_type",
            "sites_count",
            "users_count",
            "endpoints_count",
            "scale_description",
            "max_link_distance_m",
            "environment_type",
            "networking_focus",
        ],
        unspecified_parameters=[
            "required_bandwidth_mbps",
            "endpoint_density",
            "redundancy_requirements",
        ],
    ),
    "global_wan": ScenarioPreset(
        id="global_wan",
        title="Global WAN",
        scenario_type=ScenarioType.GLOBAL_WAN,
        category="Wide Area Network & Cloud",
        badge="Multi-Region & Cloud VPC",
        summary="Distributed international logistics backbone with public cloud peering.",
        description=(
            "Transcontinental enterprise WAN interconnecting 4 international metropolitan facilities and a "
            "public cloud VPC. Supports 2,000 distributed IoT and logistics scanner endpoints through "
            "IPsec tunnels, Multi-Area OSPF/BGP peering, and hierarchical route summarization."
        ),
        sites_count=5,  # 4 cities plus cloud VPC = 5 sites
        endpoints_count=2000,
        users_count=None,  # Preserving specification: 2,000 IoT/scanner endpoints specified; human user count unspecified
        scale_description="Global multi-region topology across 4 cities plus cloud VPC",
        max_link_distance_m=None,  # Not specified as a single link distance; geographical scale is not a single link
        environment_type="Global Distributed Enterprise & Cloud Hybrid",
        networking_focus=[
            "IPsec VPN",
            "Multi-Area OSPF",
            "BGP",
            "Route Summarization",
            "Cloud VPC Peering",
        ],
        technical_requirements={
            "facility_distribution": "4 international cities plus 1 Cloud Virtual Private Cloud (5 sites total)",
            "endpoint_profile": "2,000 IoT sensor and handheld warehouse scanner endpoints",
            "wan_encapsulation": "IPsec site-to-site encrypted VPN overlay",
            "routing_architecture": "Exterior BGP (eBGP) WAN edge peering with Multi-Area OSPF backbone",
            "scalability_features": "Inter-area prefix route summarization and CIDR aggregation",
        },
        specified_parameters=[
            "scenario_type",
            "sites_count",
            "endpoints_count",
            "scale_description",
            "environment_type",
            "networking_focus",
        ],
        unspecified_parameters=[
            "users_count",
            "max_link_distance_m",
            "required_bandwidth_mbps",
            "endpoint_density",
            "redundancy_requirements",
        ],
    ),
}


class ScenarioCatalog:
    """Authoritative catalog for official NetArchitect reference scenarios."""

    @classmethod
    def get_all(cls) -> List[ScenarioPreset]:
        """Returns deep copies of all official presets to guarantee immutability."""
        return [copy.deepcopy(preset) for preset in _OFFICIAL_PRESETS.values()]

    @classmethod
    def get_by_id(cls, scenario_id: str) -> Optional[ScenarioPreset]:
        """Returns a deep copy of a specific preset by ID (normalized), or None."""
        normalized_id = scenario_id.strip().lower().replace("-", "_")
        preset = _OFFICIAL_PRESETS.get(normalized_id)
        if preset is None:
            return None
        return copy.deepcopy(preset)

    @classmethod
    def exists(cls, scenario_id: str) -> bool:
        normalized_id = scenario_id.strip().lower().replace("-", "_")
        return normalized_id in _OFFICIAL_PRESETS
