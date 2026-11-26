import math
from enum import Enum
from typing import Any, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from app.models.scenario import ResiliencyLevel, ScenarioType


class TopologyType(str, Enum):
    HIERARCHICAL = "hierarchical"
    HUB_AND_SPOKE = "hub_and_spoke"
    PARTIAL_MESH = "partial_mesh"
    FULL_MESH = "full_mesh"
    DUAL_HOMED_STAR = "dual_homed_star"


class NodeRole(str, Enum):
    CORE_ROUTER = "core_router"
    DISTRIBUTION_ROUTER = "distribution_router"
    ACCESS_SWITCH = "access_switch"
    ABR_ROUTER = "abr_router"
    ASBR_ROUTER = "asbr_router"
    HUB_ROUTER = "hub_router"
    SPOKE_ROUTER = "spoke_router"
    BORDER_ROUTER = "border_router"
    CLOUD_GATEWAY = "cloud_gateway"


class ConnectionRole(str, Enum):
    PRIMARY = "primary"
    SECONDARY = "secondary"
    CROSS_LINK = "cross_link"
    PEER = "peer"


def validate_strict_positive_int(v: Any, field_name: str) -> int:
    """Strictly validates positive integer: rejects booleans, floats, strings, and non-positive numbers."""
    if isinstance(v, bool):
        raise ValueError(f"{field_name} must be an integer, not a boolean")
    if not isinstance(v, int):
        raise ValueError(f"{field_name} must be a strict integer")
    if v < 1:
        raise ValueError(f"{field_name} must be a strictly positive integer (>= 1); received {v}")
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


class SiteTopologyInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    site_id: str = Field(..., min_length=1, max_length=50, description="Unique site identifier")
    name: str = Field(..., min_length=1, max_length=100, description="Site name")
    role: str = Field(default="branch", description="Role: 'headquarters', 'branch', 'datacenter', 'cloud_vpc', 'campus_building'")
    is_cloud: bool = Field(default=False, description="Whether this node represents a cloud VPC/VNet")
    endpoints_count: Optional[int] = Field(default=None, description="Local endpoint device count")

    @field_validator("site_id", "name")
    @classmethod
    def check_non_empty(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("Identifier or name cannot be blank")
        return trimmed

    @field_validator("endpoints_count", mode="before")
    @classmethod
    def check_endpoints(cls, v: Any) -> Optional[int]:
        if v is None:
            return None
        return validate_strict_non_negative_int(v, "endpoints_count")


class TopologyRecommendationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    network_name: str = Field(..., min_length=1, max_length=100, description="Network title or project identifier")
    scenario_type: ScenarioType = Field(..., description="Target architectural scenario type")
    sites_count: int = Field(..., description="Total number of sites (strict integer >= 1)")
    endpoints_count: Optional[int] = Field(default=None, description="Total number of network endpoints")
    required_bandwidth_mbps: Optional[float] = Field(default=None, gt=0.0, description="Required interconnect bandwidth in Mbps (> 0)")
    resiliency_level: ResiliencyLevel = Field(default=ResiliencyLevel.STANDARD, description="Desired system fault tolerance tier")
    has_cloud_connectivity: bool = Field(default=False, description="Whether network interconnects with a public cloud VPC")
    cloud_provider: Optional[str] = Field(default=None, max_length=50, description="Cloud provider (e.g. AWS, Azure, GCP)")
    max_link_distance_m: Optional[float] = Field(default=None, ge=0.0, description="Maximum inter-site link distance in metres")
    explicit_topology_type: Optional[TopologyType] = Field(default=None, description="Explicit requested topology constraint")
    redundancy_requirements: Optional[str] = Field(default=None, max_length=200, description="Specific redundancy or failover notes")
    sites: Optional[List[SiteTopologyInput]] = Field(default=None, description="Optional custom site breakdown")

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

    @field_validator("endpoints_count", mode="before")
    @classmethod
    def check_endpoints_count(cls, v: Any) -> Optional[int]:
        if v is None:
            return None
        return validate_strict_non_negative_int(v, "endpoints_count")

    @field_validator("required_bandwidth_mbps")
    @classmethod
    def check_finite_bandwidth(cls, v: Optional[float]) -> Optional[float]:
        if v is not None:
            if not math.isfinite(v):
                raise ValueError("required_bandwidth_mbps must be a finite number (NaN and Inf are not allowed)")
        return v

    @field_validator("max_link_distance_m")
    @classmethod
    def check_finite_distance(cls, v: Optional[float]) -> Optional[float]:
        if v is not None:
            if not math.isfinite(v):
                raise ValueError("max_link_distance_m must be a finite number (NaN and Inf are not allowed)")
        return v

    @model_validator(mode="after")
    def validate_sites_list(self) -> "TopologyRecommendationRequest":
        if self.sites:
            seen_ids = set()
            for site in self.sites:
                lowered = site.site_id.lower()
                if lowered in seen_ids:
                    raise ValueError(f"Duplicate site_id detected: '{site.site_id}'. Site IDs must be unique.")
                seen_ids.add(lowered)

            if len(self.sites) != self.sites_count:
                raise ValueError(
                    f"Provided sites list length ({len(self.sites)}) does not match sites_count ({self.sites_count})."
                )
        return self


# =============================================================================
# Response Models
# =============================================================================

class LogicalNode(BaseModel):
    node_id: str = Field(..., description="Unique node identifier (e.g. 'rtr-hq-core-1')")
    name: str = Field(..., description="Human-readable device title")
    role: NodeRole = Field(..., description="Functional role of the device")
    site_id: str = Field(..., description="Physical or logical site to which this node belongs")
    tier: str = Field(..., description="Network tier: 'core', 'distribution', 'access', 'wan_edge', 'cloud'")
    redundancy_group: Optional[str] = Field(default=None, description="Identifier of the HA peer group (e.g. 'core-pair-1')")


class LogicalConnection(BaseModel):
    connection_id: str = Field(..., description="Unique link identifier (e.g. 'link-hq-to-branch1')")
    source_node: str = Field(..., description="Origin node identifier")
    target_node: str = Field(..., description="Destination node identifier")
    connection_type: str = Field(..., description="Link type: 'routed_point_to_point', 'trunk_uplink', 'wan_carrier_circuit', 'cloud_peering', 'inter_core_crosslink'")
    is_redundant: bool = Field(..., description="Whether this connection provides redundant failover capacity")
    link_role: ConnectionRole = Field(..., description="'primary', 'secondary', 'cross_link', or 'peer'")
    bandwidth_capacity: Optional[str] = Field(default=None, description="Recommended link speed (e.g. '10 Gbps', '1 Gbps')")
    rationale: Optional[str] = Field(default=None, description="Explanation for this specific connection")


class RedundancyCharacteristics(BaseModel):
    resiliency_level: ResiliencyLevel = Field(..., description="Requested resiliency level")
    is_fault_tolerant: bool = Field(..., description="Whether the topology survives any single node or link failure")
    dual_homed_spokes: bool = Field(..., description="Whether all non-core or spoke sites possess dual independent uplinks")
    single_points_of_failure_count: int = Field(..., description="Number of nodes whose failure isolates one or more downstream segments")
    spof_nodes: List[str] = Field(default_factory=list, description="List of node IDs identified as single points of failure")
    redundancy_mechanism: str = Field(..., description="Primary failover protocol or mechanism (e.g. ECMP, VRRP, OSPF multi-path)")
    failover_description: str = Field(..., description="Detailed description of traffic failover and recovery behavior")


class TopologyRecommendationResponse(BaseModel):
    topology_type: TopologyType = Field(..., description="Recommended network topology classification")
    total_nodes_count: int = Field(..., description="Total logical devices in topology")
    total_connections_count: int = Field(..., description="Total logical point-to-point connections")
    logical_nodes: List[LogicalNode] = Field(default_factory=list, description="Logical devices in the network graph")
    logical_connections: List[LogicalConnection] = Field(default_factory=list, description="Logical links interconnecting nodes")
    redundancy_characteristics: RedundancyCharacteristics = Field(..., description="Algorithmic verification of redundancy and fault tolerance")
    rationale: str = Field(..., description="Technical justification for the recommended topology")
    trade_offs: List[str] = Field(default_factory=list, description="Identified architectural trade-offs, costs, and constraints")
    assumptions: List[str] = Field(default_factory=list, description="Explicit assumptions made regarding unprovided inputs")
    warnings: List[str] = Field(default_factory=list, description="Design warnings or operational recommendations")
