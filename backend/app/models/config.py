import math
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from app.models.routing import (
    RoutingRecommendationResponse,
    validate_strict_positive_int,
)
from app.models.scenario import ScenarioType
from app.models.topology import (
    LogicalConnection,
    LogicalNode,
    NodeRole,
    TopologyRecommendationResponse,
)
from app.models.vlsm import AllocatedSubnet, VLSMAllocationResponse


class ConfigSectionType(str, Enum):
    SYSTEM = "system"
    VLAN = "vlan"
    SPANNING_TREE = "spanning_tree"
    INTERFACES = "interfaces"
    SVI = "svi"
    OSPF = "ospf"
    BGP = "bgp"
    ACL = "acl"
    MANAGEMENT = "management"


class VlanDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vlan_id: int = Field(..., description="VLAN number (1 to 4094)")
    name: str = Field(..., min_length=1, max_length=32, description="VLAN name (up to 32 characters)")
    subnet_cidr: Optional[str] = Field(default=None, description="Associated IP subnet in CIDR notation")
    gateway_ip: Optional[str] = Field(default=None, description="Default gateway SVI IP address")
    subnet_mask: Optional[str] = Field(default=None, description="Subnet mask")
    description: Optional[str] = Field(default=None, max_length=100)

    @field_validator("vlan_id", mode="before")
    @classmethod
    def validate_vlan_id(cls, v: Any) -> int:
        val = validate_strict_positive_int(v, "vlan_id")
        if val > 4094:
            raise ValueError(f"vlan_id cannot exceed 4094; received {val}")
        return val

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        trimmed = v.strip().replace(" ", "_")
        if not trimmed:
            raise ValueError("VLAN name cannot be blank")
        return trimmed


class ConfigSection(BaseModel):
    section_type: ConfigSectionType = Field(..., description="Configuration category")
    title: str = Field(..., description="Human-readable section header")
    commands: List[str] = Field(default_factory=list, description="Ordered Cisco IOS CLI commands")


class DeviceConfiguration(BaseModel):
    device_id: str = Field(..., description="Device identifier matching topology node ID")
    hostname: str = Field(..., description="Configured Cisco IOS hostname")
    role: NodeRole = Field(..., description="Device functional role")
    tier: str = Field(..., description="Network tier ('core', 'distribution', 'access', 'wan_edge', 'cloud')")
    sections: List[ConfigSection] = Field(default_factory=list, description="Modular configuration blocks")
    raw_config: str = Field(..., description="Complete executable Cisco IOS CLI text stanza")


class ConfigGenerationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    network_name: str = Field(..., min_length=1, max_length=100, description="Network title or project identifier")
    scenario_type: ScenarioType = Field(..., description="Target architectural scenario type")
    
    # Optional engine outputs for holistic synthesis
    topology: Optional[TopologyRecommendationResponse] = Field(default=None, description="Generated topology from Phase 6")
    routing: Optional[RoutingRecommendationResponse] = Field(default=None, description="Generated routing recommendation from Phase 6")
    vlsm_allocation: Optional[VLSMAllocationResponse] = Field(default=None, description="Allocated subnets from Phase 5")

    # Direct inputs if pre-calculated engine responses are not available
    devices: Optional[List[LogicalNode]] = Field(default=None, description="Explicit device nodes")
    connections: Optional[List[LogicalConnection]] = Field(default=None, description="Explicit logical connections")
    subnets: Optional[List[AllocatedSubnet]] = Field(default=None, description="Explicit allocated subnets")
    vlans: Optional[List[VlanDefinition]] = Field(default=None, description="Explicit VLAN definitions")

    # Synthesis parameters
    target_device_ids: Optional[List[str]] = Field(default=None, description="Filter to generate configs for specific device IDs only")
    ospf_process_id: int = Field(default=1, description="Cisco IOS OSPF process ID (1 to 65535)")
    enable_rstp: bool = Field(default=True, description="Enable IEEE 802.1w Rapid PVST+ spanning-tree")
    include_acl: bool = Field(default=True, description="Generate standard/extended Access Control Lists (ACLs)")
    domain_name: Optional[str] = Field(default="netarchitect.internal", description="IP domain name for SSH key generation")

    @field_validator("network_name")
    @classmethod
    def check_network_name(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("Network name cannot be blank or whitespace only")
        return trimmed

    @field_validator("ospf_process_id", mode="before")
    @classmethod
    def check_ospf_process_id(cls, v: Any) -> int:
        val = validate_strict_positive_int(v, "ospf_process_id")
        if val > 65535:
            raise ValueError(f"ospf_process_id cannot exceed 65535; received {val}")
        return val

    @model_validator(mode="after")
    def validate_device_availability(self) -> "ConfigGenerationRequest":
        has_devices = bool(self.devices) or (self.topology is not None and bool(self.topology.logical_nodes))
        if not has_devices:
            raise ValueError("No devices available for configuration generation. Provide either 'topology' or 'devices'.")
        return self


class ConfigGenerationResponse(BaseModel):
    network_name: str = Field(..., description="Network title")
    scenario_type: ScenarioType = Field(..., description="Scenario archetype")
    total_devices_configured: int = Field(..., description="Count of device configurations generated")
    device_configurations: List[DeviceConfiguration] = Field(default_factory=list, description="Per-device Cisco IOS configurations")
    assumptions: List[str] = Field(default_factory=list, description="Explicit engineering assumptions made during generation")
    warnings: List[str] = Field(default_factory=list, description="Warnings regarding missing parameters or unconfigured features")
    generation_metadata: Dict[str, Any] = Field(default_factory=dict, description="Metadata regarding protocols and standards used")
