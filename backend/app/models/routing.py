import math
from enum import Enum
from typing import Any, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from app.models.scenario import ResiliencyLevel, ScenarioType


class RoutingArchitectureType(str, Enum):
    SINGLE_AREA_OSPF = "single_area_ospf"
    MULTI_AREA_OSPF = "multi_area_ospf"
    HYBRID_OSPF_EBGP = "hybrid_ospf_ebgp"
    EBGP_ONLY = "ebgp_only"
    STATIC_ROUTING = "static_routing"


class OSPFAreaType(str, Enum):
    BACKBONE = "backbone"
    STANDARD = "standard"
    STUB = "stub"
    TOTALLY_STUBBY = "totally_stubby"
    NSSA = "nssa"


class BGPPeerType(str, Enum):
    EBGP = "ebgp"
    IBGP = "ibgp"


def validate_strict_positive_int(v: Any, field_name: str, max_val: Optional[int] = None) -> int:
    """Strictly validates positive integer: rejects booleans, floats, strings, and non-positive numbers."""
    if isinstance(v, bool):
        raise ValueError(f"{field_name} must be an integer, not a boolean")
    if not isinstance(v, int):
        raise ValueError(f"{field_name} must be a strict integer")
    if v < 1:
        raise ValueError(f"{field_name} must be a strictly positive integer (>= 1); received {v}")
    if max_val is not None and v > max_val:
        raise ValueError(f"{field_name} cannot exceed {max_val}; received {v}")
    return v


def validate_strict_non_negative_int(v: Any, field_name: str) -> int:
    """Strictly validates non-negative integer: rejects booleans, floats, strings, and negative numbers."""
    if isinstance(v, bool):
        raise ValueError(f"{field_name} must be an integer, not a boolean")
    if not isinstance(v, int):
        raise ValueError(f"{field_name} must be a strict integer")
    if v < 0:
        raise ValueError(f"{field_name} cannot be negative; received {v}")
    return v


def validate_strict_asn(v: Any, field_name: str = "ASN") -> int:
    """Validates Autonomous System Number (1 to 4,294,967,294 per RFC 6793 / RFC 7300)."""
    if isinstance(v, bool):
        raise ValueError(f"{field_name} must be an integer, not a boolean")
    if not isinstance(v, int):
        raise ValueError(f"{field_name} must be a strict integer")
    if v < 1:
        raise ValueError(f"{field_name} must be at least 1 (ASN 0 is reserved by RFC 7607); received {v}")
    if v > 4_294_967_294:
        raise ValueError(f"{field_name} cannot exceed 4,294,967,294 (RFC 7300 reserved ceiling); received {v}")
    return v


class ExternalASInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    asn: int = Field(..., description="External Autonomous System Number (1 to 4,294,967,294)")
    name: str = Field(..., min_length=1, max_length=100, description="Organization or provider name")
    peering_type: str = Field(default="isp_transit", description="Transit role: 'isp_transit', 'cloud_peering', or 'partner_extranet'")
    description: Optional[str] = Field(default=None, max_length=200)

    @field_validator("asn", mode="before")
    @classmethod
    def check_asn(cls, v: Any) -> int:
        return validate_strict_asn(v, "External ASN")

    @field_validator("name")
    @classmethod
    def check_name(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("External AS name cannot be blank or whitespace only")
        return trimmed


class SiteRoutingInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    site_id: str = Field(..., min_length=1, max_length=50, description="Unique site identifier")
    name: str = Field(..., min_length=1, max_length=100, description="Descriptive site title")
    role: str = Field(default="branch", description="Site role: 'headquarters', 'branch', 'datacenter', 'cloud_vpc'")
    subnets_count: Optional[int] = Field(default=None, description="Number of local subnets at this site")
    is_cloud: bool = Field(default=False, description="Whether this site represents a public cloud VPC/VNet")

    @field_validator("site_id", "name")
    @classmethod
    def check_non_empty(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("Identifier or name cannot be blank")
        return trimmed

    @field_validator("subnets_count", mode="before")
    @classmethod
    def check_subnets(cls, v: Any) -> Optional[int]:
        if v is None:
            return None
        return validate_strict_positive_int(v, "subnets_count")


class RoutingRecommendationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    network_name: str = Field(..., min_length=1, max_length=100, description="Network or enterprise name")
    scenario_type: ScenarioType = Field(..., description="Target architectural scenario type")
    sites_count: int = Field(..., description="Total number of sites (strict integer >= 1)")
    subnets_count: Optional[int] = Field(default=None, description="Total number of subnets across the entire network")
    endpoints_count: Optional[int] = Field(default=None, description="Total number of network endpoints")
    resiliency_level: ResiliencyLevel = Field(default=ResiliencyLevel.STANDARD, description="Desired system resiliency tier")
    has_cloud_connectivity: bool = Field(default=False, description="Whether network requires public cloud VPC interconnection")
    cloud_provider: Optional[str] = Field(default=None, max_length=50, description="Cloud provider (e.g. AWS, Azure, GCP)")
    local_asn: Optional[int] = Field(default=None, description="Internal enterprise Autonomous System Number")
    external_autonomous_systems: List[ExternalASInput] = Field(default_factory=list, description="External AS peers for BGP routing")
    sites: Optional[List[SiteRoutingInput]] = Field(default=None, description="Optional per-site routing details")
    explicit_routing_protocol: Optional[str] = Field(default=None, description="Explicitly requested routing protocol constraint ('ospf', 'bgp', 'static')")
    explicit_multi_area: Optional[bool] = Field(default=None, description="Explicit request to force multi-area OSPF design")

    @field_validator("network_name")
    @classmethod
    def check_network_name(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("Network name cannot be blank or whitespace only")
        return trimmed

    @field_validator("sites_count", mode="before")
    @classmethod
    def check_sites_count(cls, v: Any) -> int:
        return validate_strict_positive_int(v, "sites_count")

    @field_validator("subnets_count", mode="before")
    @classmethod
    def check_subnets_count(cls, v: Any) -> Optional[int]:
        if v is None:
            return None
        return validate_strict_positive_int(v, "subnets_count")

    @field_validator("endpoints_count", mode="before")
    @classmethod
    def check_endpoints_count(cls, v: Any) -> Optional[int]:
        if v is None:
            return None
        return validate_strict_non_negative_int(v, "endpoints_count")

    @field_validator("local_asn", mode="before")
    @classmethod
    def check_local_asn(cls, v: Any) -> Optional[int]:
        if v is None:
            return None
        return validate_strict_asn(v, "local_asn")

    @model_validator(mode="after")
    def validate_collections_and_relations(self) -> "RoutingRecommendationRequest":
        # 1. Check duplicate external ASNs
        seen_asns = set()
        seen_as_names = set()
        for ext in self.external_autonomous_systems:
            if ext.asn in seen_asns:
                raise ValueError(f"Duplicate external ASN detected: {ext.asn}. External ASNs must be unique.")
            seen_asns.add(ext.asn)

            lowered_name = ext.name.lower()
            if lowered_name in seen_as_names:
                raise ValueError(f"Duplicate external AS name detected: '{ext.name}'. External AS names must be unique.")
            seen_as_names.add(lowered_name)

            if self.local_asn is not None and ext.asn == self.local_asn:
                raise ValueError(
                    f"External ASN {ext.asn} matches local_asn {self.local_asn}. "
                    "eBGP requires distinct Autonomous System Numbers between peering domains."
                )

        # 2. Check duplicate sites if provided
        if self.sites:
            seen_site_ids = set()
            for site in self.sites:
                lowered_id = site.site_id.lower()
                if lowered_id in seen_site_ids:
                    raise ValueError(f"Duplicate site_id detected: '{site.site_id}'. Site IDs must be unique.")
                seen_site_ids.add(lowered_id)

            if len(self.sites) != self.sites_count:
                raise ValueError(
                    f"Length of provided sites list ({len(self.sites)}) must match sites_count ({self.sites_count})."
                )

        return self


# =============================================================================
# Response Models
# =============================================================================

class OSPFAreaDesign(BaseModel):
    area_id: str = Field(..., description="OSPF area identifier ('0' or dotted-quad)")
    area_type: OSPFAreaType = Field(..., description="OSPF area type (backbone, standard, stub, nssa)")
    description: str = Field(..., description="Functional description of the area")
    is_backbone: bool = Field(..., description="Whether this area is the Area 0 transit backbone")
    assigned_sites: List[str] = Field(default_factory=list, description="List of site IDs or names assigned to this area")
    abr_routers: List[str] = Field(default_factory=list, description="Area Border Routers connecting this area to Area 0")
    summary_routes: List[str] = Field(default_factory=list, description="Aggregated prefix blocks summarized at ABRs")
    rationale: str = Field(..., description="Networking justification for this area assignment")


class BGPNeighbor(BaseModel):
    peer_name: str = Field(..., description="Identifier or name of the BGP neighbor")
    remote_asn: int = Field(..., description="Autonomous System Number of the peer")
    peering_type: BGPPeerType = Field(..., description="eBGP (external) or iBGP (internal)")
    peer_ip: Optional[str] = Field(default=None, description="Assigned or designated peering interface IP (if known)")
    description: str = Field(..., description="Role and connection context of the BGP peer")
    route_policy: str = Field(..., description="Policy applied (route-map, prefix-list, AS-path filter)")


class BGPDesign(BaseModel):
    bgp_enabled: bool = Field(..., description="Whether BGP routing is recommended for this network")
    local_asn: Optional[int] = Field(default=None, description="Local enterprise Autonomous System Number")
    bgp_type: Optional[str] = Field(default=None, description="'ebgp', 'ibgp', or 'hybrid'")
    neighbors: List[BGPNeighbor] = Field(default_factory=list, description="Configured BGP peering sessions")
    redistribution_policy: Optional[str] = Field(default=None, description="Mutual redistribution and loop prevention rules")
    rationale: str = Field(..., description="Architectural justification for BGP implementation")


class RoutingDomain(BaseModel):
    domain_id: str = Field(..., description="Unique routing domain identifier")
    name: str = Field(..., description="Domain name (e.g. 'AS65001-Enterprise-IGP')")
    protocol: str = Field(..., description="Routing protocol operating in this domain")
    asn: Optional[int] = Field(default=None, description="Autonomous System Number if applicable")
    scope: str = Field(..., description="'internal_igp', 'external_transit', or 'cloud_peering'")
    description: str = Field(..., description="Description of the routing domain")


class RoutingRecommendationResponse(BaseModel):
    architecture_type: RoutingArchitectureType = Field(..., description="Primary routing architecture categorization")
    primary_protocol: str = Field(..., description="Primary routing protocol (e.g. 'OSPFv2', 'OSPFv2 + eBGP')")
    interior_gateway_protocol: Optional[str] = Field(default=None, description="Recommended IGP for internal reachability")
    exterior_gateway_protocol: Optional[str] = Field(default=None, description="Recommended EGP for autonomous boundary transit")
    is_multi_area: bool = Field(..., description="Whether multi-area hierarchical OSPF is required")
    ospf_areas: List[OSPFAreaDesign] = Field(default_factory=list, description="Detailed OSPF area hierarchy and ABR layout")
    bgp_design: Optional[BGPDesign] = Field(default=None, description="BGP topology, ASN peering, and policy recommendations")
    routing_domains: List[RoutingDomain] = Field(default_factory=list, description="Identified autonomous routing domains")
    summarization_strategy: Optional[str] = Field(default=None, description="Route summarization and prefix aggregation design")
    technical_justification: str = Field(..., description="Primary technical rationale for the routing architecture")
    dijkstra_link_state_explanation: str = Field(..., description="Technical explanation of link-state OSPF and Area 0 operations")
    assumptions: List[str] = Field(default_factory=list, description="Explicit assumptions made regarding unprovided inputs")
    warnings: List[str] = Field(default_factory=list, description="Engineering warnings and required missing parameters")
