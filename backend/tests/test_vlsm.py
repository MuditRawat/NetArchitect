import ipaddress
import pytest
from pydantic import ValidationError
from fastapi.testclient import TestClient
from app.main import app
from app.engines.vlsm_engine import (
    AddressExhaustionError,
    VLSMEngine,
)
from app.models.vlsm import (
    GatewayPosition,
    SubnetRequirementInput,
    VLSMAllocationRequest,
)

client = TestClient(app)


# ==============================================================================
# 1. Prefix and Block Size Mathematics Tests
# ==============================================================================

@pytest.mark.parametrize(
    "required_hosts, expected_prefix, expected_block_size, expected_usable",
    [
        (1, 30, 4, 2),     # 1 host -> /30 (minimum conventional subnet)
        (2, 30, 4, 2),     # 2 hosts -> /30 (2 usable hosts)
        (5, 29, 8, 6),     # 5 hosts -> /29 (6 usable hosts)
        (14, 28, 16, 14),  # 14 hosts -> /28 (14 usable hosts)
        (50, 26, 64, 62),  # 50 hosts -> /26 (62 usable hosts)
        (100, 25, 128, 126),  # 100 hosts -> /25 (126 usable hosts)
    ],
)
def test_prefix_calculation_formula(required_hosts, expected_prefix, expected_block_size, expected_usable):
    prefix_len, block_size, _ = VLSMEngine.calculate_prefix_and_block_size(required_hosts)
    assert prefix_len == expected_prefix
    assert block_size == expected_block_size
    assert (block_size - 2) == expected_usable


def test_neither_31_nor_32_prefixes_are_generated():
    """Conventional IPv4 LAN subnetting must never assign /31 or /32."""
    for host_count in [1, 2]:
        prefix_len, block_size, _ = VLSMEngine.calculate_prefix_and_block_size(host_count)
        assert prefix_len <= 30
        assert prefix_len != 31
        assert prefix_len != 32
        assert block_size >= 4


def test_valid_request_requiring_slash_1_prefix():
    """A valid request requiring a /1 prefix (e.g. 1.5B hosts or 2^31 - 2) must be supported."""
    required = 1_500_000_000
    prefix_len, block_size, host_bits = VLSMEngine.calculate_prefix_and_block_size(required)
    assert prefix_len == 1
    assert host_bits == 31
    assert block_size == 2_147_483_648
    assert (block_size - 2) == 2_147_483_646

    # Test allocation against matching /1 root network (O(1), no massive lists generated)
    req = VLSMAllocationRequest(
        root_network="0.0.0.0/1",
        subnets=[SubnetRequirementInput(name="Subnet-Slash1", required_hosts=required)],
    )
    res = VLSMEngine.allocate(req)
    assert len(res.subnets) == 1
    sub = res.subnets[0]
    assert sub.prefix_length == 1
    assert sub.network_address == "0.0.0.0"
    assert sub.broadcast_address == "127.255.255.255"
    assert sub.first_usable_ip == "0.0.0.1"
    assert sub.last_usable_ip == "127.255.255.254"
    assert sub.total_addresses == 2_147_483_648
    assert sub.allocated_hosts == 2_147_483_646
    assert res.unallocated_address_count == 0
    assert res.unallocated_blocks == []


def test_valid_request_requiring_slash_0_prefix():
    """A valid request requiring a /0 prefix (e.g. 3B hosts or 2^32 - 2) must be supported."""
    required = 3_000_000_000
    prefix_len, block_size, host_bits = VLSMEngine.calculate_prefix_and_block_size(required)
    assert prefix_len == 0
    assert host_bits == 32
    assert block_size == 4_294_967_296
    assert (block_size - 2) == 4_294_967_294

    # Test allocation against matching /0 root network (O(1), no massive lists generated)
    req = VLSMAllocationRequest(
        root_network="0.0.0.0/0",
        subnets=[SubnetRequirementInput(name="Subnet-Slash0", required_hosts=required)],
    )
    res = VLSMEngine.allocate(req)
    assert len(res.subnets) == 1
    sub = res.subnets[0]
    assert sub.prefix_length == 0
    assert sub.network_address == "0.0.0.0"
    assert sub.broadcast_address == "255.255.255.255"
    assert sub.first_usable_ip == "0.0.0.1"
    assert sub.last_usable_ip == "255.255.255.254"
    assert sub.total_addresses == 4_294_967_296
    assert sub.allocated_hosts == 4_294_967_294
    assert res.unallocated_address_count == 0
    assert res.unallocated_blocks == []


# ==============================================================================
# 2. Exact Address Arithmetic & Output Field Verification
# ==============================================================================

def test_exact_address_arithmetic_calculations():
    """Verify network, broadcast, subnet mask, wildcard mask, and usable host ranges."""
    req = VLSMAllocationRequest(
        root_network="192.168.10.0/24",
        subnets=[
            SubnetRequirementInput(name="Sales-LAN", required_hosts=50),  # Needs /26 (64 addrs)
        ],
        gateway_preference=GatewayPosition.FIRST_USABLE,
    )
    res = VLSMEngine.allocate(req)
    assert len(res.subnets) == 1
    subnet = res.subnets[0]

    assert subnet.name == "Sales-LAN"
    assert subnet.required_hosts == 50
    assert subnet.allocated_hosts == 62
    assert subnet.total_addresses == 64
    assert subnet.prefix_length == 26
    assert subnet.subnet_mask == "255.255.255.192"
    assert subnet.wildcard_mask == "0.0.0.63"
    assert subnet.network_address == "192.168.10.0"
    assert subnet.broadcast_address == "192.168.10.63"
    assert subnet.first_usable_ip == "192.168.10.1"
    assert subnet.last_usable_ip == "192.168.10.62"
    assert subnet.usable_range == "192.168.10.1 - 192.168.10.62"
    assert subnet.gateway_ip == "192.168.10.1"
    assert subnet.efficiency_percentage == round((50 / 62) * 100, 2)
    assert "Requested 50 usable hosts" in subnet.rationale


# ==============================================================================
# 3. Gateway Preference Tests
# ==============================================================================

def test_gateway_preferences_first_last_and_none():
    base_subnets = [SubnetRequirementInput(name="Engineering", required_hosts=25)]

    # 1. First usable
    req_first = VLSMAllocationRequest(
        root_network="10.0.0.0/24",
        subnets=base_subnets,
        gateway_preference=GatewayPosition.FIRST_USABLE,
    )
    res_first = VLSMEngine.allocate(req_first)
    assert res_first.subnets[0].gateway_ip == "10.0.0.1"

    # 2. Last usable
    req_last = VLSMAllocationRequest(
        root_network="10.0.0.0/24",
        subnets=base_subnets,
        gateway_preference=GatewayPosition.LAST_USABLE,
    )
    res_last = VLSMEngine.allocate(req_last)
    assert res_last.subnets[0].gateway_ip == "10.0.0.30"

    # 3. None
    req_none = VLSMAllocationRequest(
        root_network="10.0.0.0/24",
        subnets=base_subnets,
        gateway_preference=GatewayPosition.NONE,
    )
    res_none = VLSMEngine.allocate(req_none)
    assert res_none.subnets[0].gateway_ip is None


def test_gateway_preference_last_usable_on_slash_30():
    """On a /30 subnet (2 usable hosts), last_usable must pick host #2 and NEVER the broadcast address."""
    req = VLSMAllocationRequest(
        root_network="192.168.1.0/30",
        subnets=[SubnetRequirementInput(name="P2P-Link", required_hosts=2)],
        gateway_preference=GatewayPosition.LAST_USABLE,
    )
    res = VLSMEngine.allocate(req)
    sub = res.subnets[0]
    assert sub.prefix_length == 30
    assert sub.network_address == "192.168.1.0"
    assert sub.broadcast_address == "192.168.1.3"
    assert sub.first_usable_ip == "192.168.1.1"
    assert sub.last_usable_ip == "192.168.1.2"
    assert sub.gateway_ip == "192.168.1.2"
    assert sub.gateway_ip != sub.broadcast_address


# ==============================================================================
# 4. Allocation Behavior, Largest-First Ordering & Determinism
# ==============================================================================

def test_largest_first_sorting_and_deterministic_order_independence():
    """Allocating subnets in arbitrary order produces identical, deterministic allocations."""
    subnets_asc = [
        SubnetRequirementInput(name="PointToPoint", required_hosts=2),    # /30 (4)
        SubnetRequirementInput(name="BranchOffice", required_hosts=20),   # /27 (32)
        SubnetRequirementInput(name="ServerFarm", required_hosts=50),     # /26 (64)
        SubnetRequirementInput(name="CampusUsers", required_hosts=100),   # /25 (128)
    ]
    subnets_desc = list(reversed(subnets_asc))

    res1 = VLSMEngine.allocate(VLSMAllocationRequest(root_network="172.16.0.0/24", subnets=subnets_asc))
    res2 = VLSMEngine.allocate(VLSMAllocationRequest(root_network="172.16.0.0/24", subnets=subnets_desc))

    # Allocation order must strictly be largest-first
    names1 = [s.name for s in res1.subnets]
    names2 = [s.name for s in res2.subnets]
    assert names1 == ["CampusUsers", "ServerFarm", "BranchOffice", "PointToPoint"]
    assert names2 == names1

    # Exact network assignments must match
    nets1 = [(s.name, s.network_address, s.prefix_length) for s in res1.subnets]
    nets2 = [(s.name, s.network_address, s.prefix_length) for s in res2.subnets]
    assert nets1 == nets2

    assert nets1[0] == ("CampusUsers", "172.16.0.0", 25)
    assert nets1[1] == ("ServerFarm", "172.16.0.128", 26)
    assert nets1[2] == ("BranchOffice", "172.16.0.192", 27)
    assert nets1[3] == ("PointToPoint", "172.16.0.224", 30)


def test_deterministic_tie_breaking_by_name():
    """Subnets with identical host counts are sorted alphabetically by name for deterministic results."""
    subnets = [
        SubnetRequirementInput(name="Zeta-VLAN", required_hosts=30),
        SubnetRequirementInput(name="Alpha-VLAN", required_hosts=30),
        SubnetRequirementInput(name="Beta-VLAN", required_hosts=30),
    ]
    req = VLSMAllocationRequest(root_network="192.168.1.0/24", subnets=subnets)
    res = VLSMEngine.allocate(req)

    allocated_names = [s.name for s in res.subnets]
    assert allocated_names == ["Alpha-VLAN", "Beta-VLAN", "Zeta-VLAN"]
    assert res.subnets[0].network_address == "192.168.1.0"
    assert res.subnets[1].network_address == "192.168.1.32"
    assert res.subnets[2].network_address == "192.168.1.64"


def test_no_overlapping_allocations_and_strict_root_containment():
    """Verify that every allocated subnet is completely contained in root and never overlaps."""
    root_cidr = "10.100.0.0/20"  # 4096 addresses
    root_net = ipaddress.IPv4Network(root_cidr)
    subnets = [
        SubnetRequirementInput(name="DataCenter", required_hosts=500),  # /23 (512)
        SubnetRequirementInput(name="Engineering", required_hosts=200), # /24 (256)
        SubnetRequirementInput(name="Marketing", required_hosts=100),   # /25 (128)
        SubnetRequirementInput(name="Voice", required_hosts=50),        # /26 (64)
        SubnetRequirementInput(name="Admin", required_hosts=25),        # /27 (32)
        SubnetRequirementInput(name="IoT", required_hosts=10),          # /28 (16)
        SubnetRequirementInput(name="PointToPoint1", required_hosts=2), # /30 (4)
        SubnetRequirementInput(name="PointToPoint2", required_hosts=2), # /30 (4)
    ]
    res = VLSMEngine.allocate(VLSMAllocationRequest(root_network=root_cidr, subnets=subnets))

    net_objects = [ipaddress.IPv4Network(f"{s.network_address}/{s.prefix_length}") for s in res.subnets]

    # 1. Root containment
    for net in net_objects:
        assert net.subnet_of(root_net)

    # 2. Pairwise non-overlap
    for i in range(len(net_objects)):
        for j in range(i + 1, len(net_objects)):
            assert not net_objects[i].overlaps(net_objects[j])


# ==============================================================================
# 5. Capacity, Exact Exhaustion, and Overflow Tests
# ==============================================================================

def test_exact_root_address_space_exhaustion():
    """Four subnets requiring 60 usable hosts each must exactly fill a /24 (100% utilization, 0 unallocated)."""
    subnets = [
        SubnetRequirementInput(name="Subnet-A", required_hosts=60),  # /26 (64 addrs)
        SubnetRequirementInput(name="Subnet-B", required_hosts=60),  # /26 (64 addrs)
        SubnetRequirementInput(name="Subnet-C", required_hosts=60),  # /26 (64 addrs)
        SubnetRequirementInput(name="Subnet-D", required_hosts=60),  # /26 (64 addrs)
    ]
    req = VLSMAllocationRequest(root_network="192.168.1.0/24", subnets=subnets)
    res = VLSMEngine.allocate(req)

    assert res.total_root_addresses == 256
    assert res.allocated_address_count == 256
    assert res.unallocated_address_count == 0
    assert res.address_utilization_percentage == 100.0
    assert res.unallocated_blocks == []
    assert len(res.subnets) == 4


def test_one_block_beyond_root_capacity_raises_exhaustion():
    """Five subnets requiring 60 hosts in a /24 (5 x 64 = 320 > 256) must raise AddressExhaustionError."""
    subnets = [
        SubnetRequirementInput(name="Subnet-1", required_hosts=60),
        SubnetRequirementInput(name="Subnet-2", required_hosts=60),
        SubnetRequirementInput(name="Subnet-3", required_hosts=60),
        SubnetRequirementInput(name="Subnet-4", required_hosts=60),
        SubnetRequirementInput(name="Subnet-5-Overflow", required_hosts=60),
    ]
    req = VLSMAllocationRequest(root_network="192.168.1.0/24", subnets=subnets)
    with pytest.raises(AddressExhaustionError) as exc_info:
        VLSMEngine.allocate(req)

    err = exc_info.value
    assert err.subnet_name == "Subnet-5-Overflow"
    assert err.required_block_size == 64
    assert err.available_capacity == 0
    assert "Address exhaustion" in err.message


def test_raw_host_sum_fits_but_cidr_blocks_exceed_capacity():
    """Raw host sum = 240 <= 256, but CIDR power-of-two rounded blocks require 384 addresses."""
    # 3 subnets of 80 hosts each:
    # Raw sum = 80 + 80 + 80 = 240 <= 256.
    # But each 80-host subnet requires a /25 (128 addresses).
    # 3 x 128 = 384 > 256!
    subnets = [
        SubnetRequirementInput(name="Dept-1", required_hosts=80),
        SubnetRequirementInput(name="Dept-2", required_hosts=80),
        SubnetRequirementInput(name="Dept-3", required_hosts=80),
    ]
    req = VLSMAllocationRequest(root_network="192.168.1.0/24", subnets=subnets)
    with pytest.raises(AddressExhaustionError) as exc_info:
        VLSMEngine.allocate(req)
    assert exc_info.value.subnet_name == "Dept-3"


def test_unallocated_free_blocks_calculation():
    """Verify that remaining unused address space is cleanly decomposed into canonical CIDR blocks."""
    # Root is /24 (256 addrs). Allocate one /25 (128 addrs) and one /26 (64 addrs).
    # Consumed = 192 addrs. Remaining = 64 addrs (exactly one /26: .192/26).
    subnets = [
        SubnetRequirementInput(name="NetA", required_hosts=100),  # /25 (.0 - .127)
        SubnetRequirementInput(name="NetB", required_hosts=50),   # /26 (.128 - .191)
    ]
    req = VLSMAllocationRequest(root_network="192.168.5.0/24", subnets=subnets)
    res = VLSMEngine.allocate(req)

    assert res.allocated_address_count == 192
    assert res.unallocated_address_count == 64
    assert res.address_utilization_percentage == 75.0
    assert res.unallocated_blocks == ["192.168.5.192/26"]


# ==============================================================================
# 6. Input Validation & Edge Case Rejections
# ==============================================================================

def test_reject_ipv6_root_network():
    with pytest.raises(ValidationError) as exc:
        VLSMAllocationRequest(
            root_network="2001:db8::/32",
            subnets=[SubnetRequirementInput(name="Sub1", required_hosts=10)],
        )
    assert "Invalid IPv4 root network" in str(exc.value)


def test_reject_malformed_cidr():
    with pytest.raises(ValidationError):
        VLSMAllocationRequest(
            root_network="192.168.1.0/35",
            subnets=[SubnetRequirementInput(name="Sub1", required_hosts=10)],
        )
    with pytest.raises(ValidationError):
        VLSMAllocationRequest(
            root_network="not-a-cidr",
            subnets=[SubnetRequirementInput(name="Sub1", required_hosts=10)],
        )


def test_reject_non_network_aligned_cidr():
    """Root network with host bits set (e.g. 192.168.1.25/24) must be rejected."""
    with pytest.raises(ValidationError) as exc:
        VLSMAllocationRequest(
            root_network="192.168.1.25/24",
            subnets=[SubnetRequirementInput(name="Sub1", required_hosts=10)],
        )
    assert "has host bits set" in str(exc.value)


def test_reject_too_small_root_network():
    """Root networks smaller than /30 cannot allocate conventional subnets."""
    with pytest.raises(ValidationError) as exc:
        VLSMAllocationRequest(
            root_network="192.168.1.0/31",
            subnets=[SubnetRequirementInput(name="Sub1", required_hosts=1)],
        )
    assert "too small to allocate subnets" in str(exc.value)


def test_reject_boolean_host_counts():
    with pytest.raises(ValidationError) as exc:
        SubnetRequirementInput(name="SubBool", required_hosts=True)  # type: ignore
    assert "not a boolean" in str(exc.value)


def test_reject_zero_and_negative_host_counts():
    with pytest.raises(ValidationError):
        SubnetRequirementInput(name="Sub0", required_hosts=0)
    with pytest.raises(ValidationError):
        SubnetRequirementInput(name="SubNeg", required_hosts=-5)


def test_reject_host_counts_above_ipv4_maximum():
    """Host counts strictly above 2^32 - 2 (4,294,967,294) must be rejected with ValidationError."""
    with pytest.raises(ValidationError) as exc:
        SubnetRequirementInput(name="OverIPv4", required_hosts=4_294_967_295)
    assert "exceeds IPv4 capacity limits" in str(exc.value)

    with pytest.raises(ValidationError) as exc:
        SubnetRequirementInput(name="WayOverIPv4", required_hosts=5_000_000_000)
    assert "exceeds IPv4 capacity limits" in str(exc.value)


def test_reject_integral_float_host_counts():
    """Integral floating-point values like 10.0 must be strictly rejected."""
    with pytest.raises(ValidationError) as exc:
        SubnetRequirementInput(name="Float10", required_hosts=10.0)  # type: ignore
    assert "strict integer, not a float or string" in str(exc.value)

    with pytest.raises(ValidationError) as exc:
        SubnetRequirementInput(name="Float50", required_hosts=50.0)  # type: ignore
    assert "strict integer, not a float or string" in str(exc.value)


def test_reject_numeric_string_host_counts():
    """Numeric string values like '10' must be strictly rejected."""
    with pytest.raises(ValidationError) as exc:
        SubnetRequirementInput(name="Str10", required_hosts="10")  # type: ignore
    assert "strict integer, not a float or string" in str(exc.value)


def test_reject_fractional_host_counts():
    with pytest.raises(ValidationError) as exc:
        SubnetRequirementInput(name="SubFrac", required_hosts=12.5)  # type: ignore
    assert "strict integer, not a float or string" in str(exc.value)


def test_reject_duplicate_subnet_names_case_insensitively():
    with pytest.raises(ValidationError) as exc:
        VLSMAllocationRequest(
            root_network="10.0.0.0/24",
            subnets=[
                SubnetRequirementInput(name="management", required_hosts=10),
                SubnetRequirementInput(name="MANAGEMENT", required_hosts=20),
            ],
        )
    assert "Duplicate subnet names detected" in str(exc.value)


def test_reject_empty_subnet_list():
    with pytest.raises(ValidationError):
        VLSMAllocationRequest(root_network="10.0.0.0/24", subnets=[])


def test_reject_blank_or_whitespace_subnet_names():
    with pytest.raises(ValidationError):
        SubnetRequirementInput(name="   ", required_hosts=10)
    with pytest.raises(ValidationError):
        SubnetRequirementInput(name="", required_hosts=10)


def test_reject_unexpected_fields():
    with pytest.raises(ValidationError):
        VLSMAllocationRequest.model_validate({
            "root_network": "10.0.0.0/24",
            "subnets": [{"name": "S1", "required_hosts": 10}],
            "extra_field": "disallowed",
        })
    with pytest.raises(ValidationError):
        SubnetRequirementInput.model_validate({
            "name": "S1",
            "required_hosts": 10,
            "extra_field": "disallowed",
        })


# ==============================================================================
# 7. FastAPI API Endpoint Integration Tests
# ==============================================================================

def test_api_vlsm_allocate_success_200():
    payload = {
        "root_network": "192.168.100.0/24",
        "gateway_preference": "first_usable",
        "subnets": [
            {"name": "Dev", "required_hosts": 60},
            {"name": "Test", "required_hosts": 25},
            {"name": "Prod", "required_hosts": 12},
        ],
    }
    response = client.post("/api/vlsm/allocate", json=payload)
    assert response.status_code == 200
    data = response.json()

    assert data["root_network"] == "192.168.100.0/24"
    assert data["root_prefix_length"] == 24
    assert len(data["subnets"]) == 3
    assert data["subnets"][0]["name"] == "Dev"
    assert data["subnets"][0]["prefix_length"] == 26
    assert data["subnets"][0]["gateway_ip"] == "192.168.100.1"
    assert data["subnets"][1]["name"] == "Test"
    assert data["subnets"][1]["prefix_length"] == 27
    assert data["subnets"][2]["name"] == "Prod"
    assert data["subnets"][2]["prefix_length"] == 28


def test_api_vlsm_allocate_address_exhaustion_400():
    payload = {
        "root_network": "192.168.1.0/26",  # 64 addresses
        "subnets": [
            {"name": "LargeSubnet1", "required_hosts": 50},  # Needs /26 (64 addresses)
            {"name": "LargeSubnet2", "required_hosts": 50},  # Needs /26 (overflow!)
        ],
    }
    response = client.post("/api/vlsm/allocate", json=payload)
    assert response.status_code == 400
    detail = response.json()["detail"]
    assert detail["error_type"] == "AddressExhaustionError"
    assert detail["subnet_name"] == "LargeSubnet2"
    assert "Address exhaustion in root network" in detail["message"]


def test_api_vlsm_allocate_malformed_json_422():
    response = client.post("/api/vlsm/allocate", json={"root_network": "invalid-cidr", "subnets": []})
    assert response.status_code == 422
