import ipaddress
import math
from typing import List, Tuple
from app.models.vlsm import (
    AllocatedSubnet,
    GatewayPosition,
    SubnetRequirementInput,
    VLSMAllocationRequest,
    VLSMAllocationResponse,
)


class VLSMError(Exception):
    """Base exception for VLSM allocation errors."""
    pass


class InvalidRootNetworkError(VLSMError):
    """Raised when a root network is syntactically invalid or improperly aligned."""
    pass


class AddressExhaustionError(VLSMError):
    """Raised when root network address space is exhausted or a block cannot fit."""

    def __init__(
        self,
        subnet_name: str,
        required_hosts: int,
        required_block_size: int,
        root_network: str,
        available_capacity: int,
        message: str,
    ):
        super().__init__(message)
        self.subnet_name = subnet_name
        self.required_hosts = required_hosts
        self.required_block_size = required_block_size
        self.root_network = root_network
        self.available_capacity = available_capacity
        self.message = message


class VLSMEngine:
    """Deterministic Variable Length Subnet Masking (VLSM) allocation engine.

    Adheres strictly to IPv4 network mathematics and conventional LAN subnet rules:
    - Reserves Network Address (all host bits 0) and Broadcast Address (all host bits 1).
    - Usable host capacity for h host bits is 2^h - 2.
    - Most specific permitted allocation is /30 (4 total addresses, 2 usable).
    - Subnet requests are sorted descending by host requirements before allocation
      to maintain contiguous power-of-two CIDR alignment and prevent fragmentation.
    - Deterministic tie-breaking by case-insensitive subnet name.
    """

    MAX_CONVENTIONAL_PREFIX = 30  # /30 yields 2 usable hosts; /31 and /32 not supported for LANs

    @classmethod
    def calculate_prefix_and_block_size(cls, required_hosts: int) -> Tuple[int, int, int]:
        """Calculates (prefix_length, block_size, host_bits) for a required host count.

        Formula:
            Total addresses needed = required_hosts + 2 (for network and broadcast).
            host_bits h = max(2, ceil(log2(required_hosts + 2)))
            prefix_length = 32 - h
            block_size = 2^h
        """
        # Minimum 2 host bits for conventional /30 subnet (4 addresses, 2 usable)
        needed = required_hosts + 2
        host_bits = max(2, math.ceil(math.log2(needed)))
        prefix_len = 32 - host_bits

        if prefix_len > cls.MAX_CONVENTIONAL_PREFIX:
            prefix_len = cls.MAX_CONVENTIONAL_PREFIX
            host_bits = 2

        block_size = 1 << host_bits
        return prefix_len, block_size, host_bits

    @classmethod
    def allocate(cls, request: VLSMAllocationRequest) -> VLSMAllocationResponse:
        """Executes deterministic VLSM allocation on the validated request."""
        try:
            root_net = ipaddress.IPv4Network(request.root_network, strict=True)
        except ValueError as exc:
            raise InvalidRootNetworkError(f"Invalid root network '{request.root_network}': {exc}")

        total_root_addresses = root_net.num_addresses
        root_base_int = int(root_net.network_address)
        root_end_int = int(root_net.broadcast_address) + 1  # Exclusive upper boundary

        # 1. Sort subnet requirements descending by required_hosts, then ascending by name
        sorted_requirements: List[SubnetRequirementInput] = sorted(
            request.subnets,
            key=lambda s: (-s.required_hosts, s.name.lower()),
        )

        allocated_subnets: List[AllocatedSubnet] = []
        cursor_int = root_base_int
        total_hosts_requested = 0
        total_usable_allocated = 0
        allocated_address_count = 0

        # Track unallocated blocks using hierarchical address exclusion
        remaining_free_blocks = [root_net]

        for req in sorted_requirements:
            prefix_len, block_size, host_bits = cls.calculate_prefix_and_block_size(req.required_hosts)
            usable_hosts = block_size - 2
            total_hosts_requested += req.required_hosts

            # Ensure alignment to block_size boundary
            if cursor_int % block_size != 0:
                # Advance cursor to next valid multiple of block_size
                remainder = cursor_int % block_size
                cursor_int += (block_size - remainder)

            # Check capacity within root network
            if cursor_int + block_size > root_end_int:
                available_remaining = max(0, root_end_int - cursor_int)
                raise AddressExhaustionError(
                    subnet_name=req.name,
                    required_hosts=req.required_hosts,
                    required_block_size=block_size,
                    root_network=str(root_net),
                    available_capacity=available_remaining,
                    message=(
                        f"Address exhaustion in root network {root_net}: Subnet '{req.name}' requires {req.required_hosts} usable hosts "
                        f"(allocating /{prefix_len} block of {block_size} addresses), but only {available_remaining} addresses remain available. "
                        f"Allocations cannot overflow root boundaries."
                    ),
                )

            # Construct IPv4Network for allocated block
            subnet_net = ipaddress.IPv4Network((cursor_int, prefix_len))

            # Verify containment and non-overlap
            if not subnet_net.subnet_of(root_net):
                available_remaining = max(0, root_end_int - cursor_int)
                raise AddressExhaustionError(
                    subnet_name=req.name,
                    required_hosts=req.required_hosts,
                    required_block_size=block_size,
                    root_network=str(root_net),
                    available_capacity=available_remaining,
                    message=f"Subnet '{req.name}' ({subnet_net}) exceeds boundary of root network {root_net}.",
                )

            # Extract addresses
            net_addr_str = str(subnet_net.network_address)
            bcast_addr_str = str(subnet_net.broadcast_address)
            first_usable_str = str(subnet_net.network_address + 1)
            last_usable_str = str(subnet_net.broadcast_address - 1)
            usable_range_str = f"{first_usable_str} - {last_usable_str}"

            # Assign Gateway IP based on preference
            if request.gateway_preference == GatewayPosition.FIRST_USABLE:
                gateway_ip = first_usable_str
            elif request.gateway_preference == GatewayPosition.LAST_USABLE:
                gateway_ip = last_usable_str
            else:
                gateway_ip = None

            efficiency = round((req.required_hosts / usable_hosts) * 100, 2)

            subnet_rationale = (
                f"Requested {req.required_hosts} usable hosts. Adding 2 reserved addresses (network + broadcast) requires at least "
                f"{req.required_hosts + 2} addresses. The smallest power-of-two block is 2^{host_bits} = {block_size} addresses, "
                f"corresponding to a /{prefix_len} prefix yielding {usable_hosts} usable host addresses ({efficiency}% efficiency). "
                f"Assigned contiguous CIDR block {subnet_net} aligned on a {block_size}-address boundary."
            )

            allocated_subnets.append(
                AllocatedSubnet(
                    name=req.name,
                    required_hosts=req.required_hosts,
                    allocated_hosts=usable_hosts,
                    total_addresses=block_size,
                    prefix_length=prefix_len,
                    subnet_mask=str(subnet_net.netmask),
                    wildcard_mask=str(subnet_net.hostmask),
                    network_address=net_addr_str,
                    broadcast_address=bcast_addr_str,
                    first_usable_ip=first_usable_str,
                    last_usable_ip=last_usable_str,
                    usable_range=usable_range_str,
                    gateway_ip=gateway_ip,
                    efficiency_percentage=efficiency,
                    rationale=subnet_rationale,
                )
            )

            # Update free blocks hierarchy: exclude allocated block from parent
            new_free_blocks = []
            excluded = False
            for fb in remaining_free_blocks:
                if not excluded and subnet_net.subnet_of(fb):
                    new_free_blocks.extend(fb.address_exclude(subnet_net))
                    excluded = True
                else:
                    new_free_blocks.append(fb)
            remaining_free_blocks = sorted(new_free_blocks, key=lambda b: int(b.network_address))

            total_usable_allocated += usable_hosts
            allocated_address_count += block_size
            cursor_int += block_size

        unallocated_address_count = total_root_addresses - allocated_address_count
        address_utilization_pct = round((allocated_address_count / total_root_addresses) * 100, 2)
        unallocated_block_strings = [str(b) for b in remaining_free_blocks]

        # Overall allocation summary rationale
        overall_rationale = (
            f"Successfully allocated {len(allocated_subnets)} subnets in root network {root_net} using largest-first "
            f"variable-length subnet masking (VLSM). Largest-first ordering guarantees that larger power-of-two address blocks "
            f"are allocated without alignment gaps, preventing fragmentation. Each subnet reserves its network address and broadcast "
            f"address per conventional IPv4 standards. Total consumed CIDR address space: {allocated_address_count}/{total_root_addresses} "
            f"addresses ({address_utilization_pct}% utilization). Remaining free address capacity: {unallocated_address_count} addresses "
            f"partitioned across {len(unallocated_block_strings)} canonical CIDR block(s)."
        )

        return VLSMAllocationResponse(
            root_network=str(root_net),
            root_netmask=str(root_net.netmask),
            root_prefix_length=root_net.prefixlen,
            total_root_addresses=total_root_addresses,
            total_hosts_requested=total_hosts_requested,
            total_usable_allocated=total_usable_allocated,
            allocated_address_count=allocated_address_count,
            unallocated_address_count=unallocated_address_count,
            address_utilization_percentage=address_utilization_pct,
            subnets=allocated_subnets,
            unallocated_blocks=unallocated_block_strings,
            allocation_rationale=overall_rationale,
        )
