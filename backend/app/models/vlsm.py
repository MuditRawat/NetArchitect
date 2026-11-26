import ipaddress
import math
from enum import Enum
from typing import Any, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class GatewayPosition(str, Enum):
    FIRST_USABLE = "first_usable"
    LAST_USABLE = "last_usable"
    NONE = "none"


class SubnetRequirementInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, max_length=50, description="Unique subnet identifier or name")
    required_hosts: int = Field(..., description="Required usable host count (strictly positive integer >= 1)")
    description: Optional[str] = Field(default=None, max_length=200, description="Optional description of subnet purpose")

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("Subnet name cannot be blank or whitespace only")
        return trimmed

    @field_validator("required_hosts", mode="before")
    @classmethod
    def validate_required_hosts(cls, v: Any) -> int:
        # Strictly reject boolean values which Python subclasses from int
        if isinstance(v, bool):
            raise ValueError("Required hosts must be an integer, not a boolean")
        # Strictly reject non-int types (e.g. floats like 10.0, fractional numbers, strings)
        if not isinstance(v, int):
            raise ValueError("Required hosts must be a strict integer, not a float or string")

        if v < 1:
            raise ValueError(f"Required hosts must be at least 1; received {v}")
        if v > 4_294_967_294:  # (2**32 - 2)
            raise ValueError(
                f"Required hosts value of {v} exceeds IPv4 capacity limits (maximum 4,294,967,294 usable hosts)"
            )
        return v


class VLSMAllocationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    root_network: str = Field(..., description="IPv4 root network in CIDR notation (e.g. 192.168.10.0/24)")
    subnets: List[SubnetRequirementInput] = Field(..., min_length=1, description="List of subnet requirements to allocate")
    gateway_preference: GatewayPosition = Field(
        default=GatewayPosition.FIRST_USABLE,
        description="Policy for default gateway address assignment ('first_usable', 'last_usable', or 'none')",
    )

    @field_validator("root_network")
    @classmethod
    def validate_root_network(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("Root network cannot be blank or whitespace only")
        try:
            # strict=True strictly enforces that no host bits are set
            network = ipaddress.IPv4Network(trimmed, strict=True)
        except ipaddress.AddressValueError as err:
            raise ValueError(f"Invalid IPv4 root network: {err}")
        except ipaddress.NetmaskValueError as err:
            raise ValueError(f"Invalid CIDR prefix or netmask: {err}")
        except ValueError as err:
            raise ValueError(f"Invalid root network CIDR: {err}. Ensure no host bits are set.")

        # Ensure root is an IPv4 network
        if network.version != 4:
            raise ValueError("Only IPv4 root networks are supported")

        # Conventional root networks cannot be /31 or /32
        if network.prefixlen > 30:
            raise ValueError(
                f"Root network prefix /{network.prefixlen} is too small to allocate subnets. "
                "Minimum prefix length for conventional IPv4 allocation is /30."
            )

        return str(network)

    @model_validator(mode="after")
    def validate_unique_subnet_names(self) -> "VLSMAllocationRequest":
        seen_names = set()
        duplicates = []
        for subnet in self.subnets:
            lowered = subnet.name.lower()
            if lowered in seen_names:
                duplicates.append(subnet.name)
            seen_names.add(lowered)
        if duplicates:
            raise ValueError(f"Duplicate subnet names detected: {', '.join(duplicates)}. Subnet names must be unique.")
        return self


class AllocatedSubnet(BaseModel):
    name: str
    required_hosts: int
    allocated_hosts: int = Field(description="Usable host capacity (2^(32 - prefix) - 2)")
    total_addresses: int = Field(description="Total addresses in the power-of-two CIDR block (2^(32 - prefix))")
    prefix_length: int
    subnet_mask: str
    wildcard_mask: str
    network_address: str
    broadcast_address: str
    first_usable_ip: str
    last_usable_ip: str
    usable_range: str
    gateway_ip: Optional[str] = None
    efficiency_percentage: float = Field(description="Host allocation efficiency: (required_hosts / allocated_hosts) * 100")
    rationale: str = Field(description="Technical rationale explaining host-bits calculation and boundary selection")


class VLSMAllocationResponse(BaseModel):
    root_network: str
    root_netmask: str
    root_prefix_length: int
    total_root_addresses: int
    total_hosts_requested: int
    total_usable_allocated: int
    allocated_address_count: int
    unallocated_address_count: int
    address_utilization_percentage: float
    subnets: List[AllocatedSubnet]
    unallocated_blocks: List[str] = Field(description="Canonical list of remaining free CIDR blocks inside the root network")
    allocation_rationale: str
