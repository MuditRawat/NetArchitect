import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.engines.topology_engine import (
    DisconnectedNodeError,
    InvalidConnectionError,
    TopologyEngine,
)
from app.models.scenario import ResiliencyLevel, ScenarioType
from app.models.topology import (
    ConnectionRole,
    LogicalConnection,
    LogicalNode,
    NodeRole,
    SiteTopologyInput,
    TopologyRecommendationRequest,
    TopologyType,
)

client = TestClient(app)


# =============================================================================
# 1. Failure Analysis: Bridges and Articulation Points (Req 1, 2, 3, 4)
# =============================================================================

def test_graph_with_bridge_not_reported_fault_tolerant():
    """1. A graph with a bridge must not be reported as fully single-link fault-tolerant."""
    nodes = [
        LogicalNode(node_id="n1", name="N1", role=NodeRole.CORE_ROUTER, site_id="s1", tier="core"),
        LogicalNode(node_id="n2", name="N2", role=NodeRole.CORE_ROUTER, site_id="s1", tier="core"),
        LogicalNode(node_id="leaf", name="Leaf", role=NodeRole.SPOKE_ROUTER, site_id="s2", tier="wan_edge"),
    ]
    # n1 and n2 are crosslinked, but leaf connects only to n1 (bridge link)
    connections = [
        LogicalConnection(connection_id="c1", source_node="n1", target_node="n2", connection_type="inter_core_crosslink", is_redundant=True, link_role=ConnectionRole.CROSS_LINK),
        LogicalConnection(connection_id="c2", source_node="leaf", target_node="n1", connection_type="wan_carrier_circuit", is_redundant=False, link_role=ConnectionRole.PRIMARY),
    ]
    result = TopologyEngine._verify_redundancy_and_fault_tolerance(
        nodes=nodes,
        connections=connections,
        resiliency_level=ResiliencyLevel.HIGH,
        topology_type=TopologyType.HUB_AND_SPOKE,
    )
    # Link c2 is a bridge, so topology must NOT be reported as fault-tolerant
    assert result.is_fault_tolerant is False
    assert result.single_points_of_failure_count > 0
    assert "leaf" in result.spof_nodes


def test_graph_with_articulation_point_not_reported_fault_tolerant():
    """2. A graph with an articulation point must not be reported as fully single-router fault-tolerant."""
    nodes = [
        LogicalNode(node_id="spoke1", name="Spoke1", role=NodeRole.SPOKE_ROUTER, site_id="s1", tier="wan_edge"),
        LogicalNode(node_id="spoke2", name="Spoke2", role=NodeRole.SPOKE_ROUTER, site_id="s2", tier="wan_edge"),
        LogicalNode(node_id="pivot", name="Pivot", role=NodeRole.HUB_ROUTER, site_id="s3", tier="core"),
        LogicalNode(node_id="spoke3", name="Spoke3", role=NodeRole.SPOKE_ROUTER, site_id="s4", tier="wan_edge"),
        LogicalNode(node_id="spoke4", name="Spoke4", role=NodeRole.SPOKE_ROUTER, site_id="s5", tier="wan_edge"),
    ]
    # Triangle (spoke1, spoke2, pivot) and Triangle (pivot, spoke3, spoke4)
    # Every node has degree >= 2! But 'pivot' is an articulation point (cut vertex).
    connections = [
        LogicalConnection(connection_id="e1", source_node="spoke1", target_node="spoke2", connection_type="routed_point_to_point", is_redundant=True, link_role=ConnectionRole.PEER),
        LogicalConnection(connection_id="e2", source_node="spoke1", target_node="pivot", connection_type="routed_point_to_point", is_redundant=True, link_role=ConnectionRole.PRIMARY),
        LogicalConnection(connection_id="e3", source_node="spoke2", target_node="pivot", connection_type="routed_point_to_point", is_redundant=True, link_role=ConnectionRole.PRIMARY),
        LogicalConnection(connection_id="e4", source_node="pivot", target_node="spoke3", connection_type="routed_point_to_point", is_redundant=True, link_role=ConnectionRole.PRIMARY),
        LogicalConnection(connection_id="e5", source_node="pivot", target_node="spoke4", connection_type="routed_point_to_point", is_redundant=True, link_role=ConnectionRole.PRIMARY),
        LogicalConnection(connection_id="e6", source_node="spoke3", target_node="spoke4", connection_type="routed_point_to_point", is_redundant=True, link_role=ConnectionRole.PEER),
    ]
    result = TopologyEngine._verify_redundancy_and_fault_tolerance(
        nodes=nodes,
        connections=connections,
        resiliency_level=ResiliencyLevel.HIGH,
        topology_type=TopologyType.PARTIAL_MESH,
    )
    # 'pivot' is an articulation point whose failure disconnects {spoke1, spoke2} from {spoke3, spoke4}
    assert result.is_fault_tolerant is False
    assert "pivot" in result.spof_nodes


def test_properly_redundant_dual_homed_graph_passes_failure_checks():
    """3. A properly redundant dual-homed graph should pass the relevant failure checks."""
    req = TopologyRecommendationRequest(
        network_name="Dual-Homed-Verified",
        scenario_type=ScenarioType.CUSTOM,
        sites_count=3,
        resiliency_level=ResiliencyLevel.HIGH,
    )
    res = TopologyEngine.recommend(req)
    assert res.redundancy_characteristics.is_fault_tolerant is True
    assert res.redundancy_characteristics.single_points_of_failure_count == 0
    assert len(res.redundancy_characteristics.spof_nodes) == 0


def test_standard_hub_and_spoke_reports_single_points_of_failure():
    """4. Standard hub-and-spoke should correctly report its single points of failure."""
    req = TopologyRecommendationRequest(
        network_name="Standard-Hub-Spoke",
        scenario_type=ScenarioType.CUSTOM,
        sites_count=3,
        resiliency_level=ResiliencyLevel.STANDARD,
    )
    res = TopologyEngine.recommend(req)
    assert res.topology_type == TopologyType.HUB_AND_SPOKE
    assert res.redundancy_characteristics.is_fault_tolerant is False
    assert res.redundancy_characteristics.single_points_of_failure_count > 0
    # Spoke edge routers must be listed in spof_nodes
    spoke_ids = [n.node_id for n in res.logical_nodes if n.role == NodeRole.SPOKE_ROUTER]
    for s_id in spoke_ids:
        assert s_id in res.redundancy_characteristics.spof_nodes


# =============================================================================
# 2. Campus Mission-Critical Access Redundancy & Physical Diversity (Req 5, 6)
# =============================================================================

def test_campus_mission_critical_access_redundancy_fault_tolerant():
    """5. Mission-critical campus access design must provide valid logical redundancy."""
    req = TopologyRecommendationRequest(
        network_name="Campus-MC",
        scenario_type=ScenarioType.CAMPUS_LAN,
        sites_count=3,
        resiliency_level=ResiliencyLevel.MISSION_CRITICAL,
    )
    res = TopologyEngine.recommend(req)
    assert res.topology_type == TopologyType.HIERARCHICAL
    # Under mission critical, access switches have dual uplinks to Dist A and Dist B
    assert res.redundancy_characteristics.is_fault_tolerant is True
    assert res.redundancy_characteristics.single_points_of_failure_count == 0


def test_campus_high_resiliency_reports_access_spof_limitation():
    """5b. High resiliency campus access remains single-homed and explicitly reports limitation."""
    req = TopologyRecommendationRequest(
        network_name="Campus-High",
        scenario_type=ScenarioType.CAMPUS_LAN,
        sites_count=3,
        resiliency_level=ResiliencyLevel.HIGH,
    )
    res = TopologyEngine.recommend(req)
    # High resiliency dual-homes distribution to core, but access switches have 1 uplink
    assert res.redundancy_characteristics.is_fault_tolerant is False
    assert res.redundancy_characteristics.single_points_of_failure_count > 0
    # Must contain warning explaining access switch single homing
    assert any("single-homed to distribution tier" in w for w in res.warnings)


def test_physical_path_diversity_caveat_in_assumptions():
    """6. Physical path diversity must not be claimed without supporting input."""
    req = TopologyRecommendationRequest(
        network_name="Physical-Diversity-Check",
        scenario_type=ScenarioType.METRO_MAN,
        sites_count=3,
        resiliency_level=ResiliencyLevel.MISSION_CRITICAL,
    )
    res = TopologyEngine.recommend(req)
    # Must explicitly state logical redundancy assumes physical diversity
    assert any("conduits" in a.lower() and "physical" in a.lower() for a in res.assumptions)


# =============================================================================
# 3. Input-Aware Bandwidth Sizing & Cloud Attachment (Req 7, 8, 9)
# =============================================================================

def test_bandwidth_recommendations_respond_to_required_bandwidth():
    """7. Bandwidth recommendations must respond correctly to different required_bandwidth_mbps values."""
    # Low bandwidth requirement (50 Mbps)
    req_low = TopologyRecommendationRequest(
        network_name="BW-Low",
        scenario_type=ScenarioType.METRO_MAN,
        sites_count=3,
        resiliency_level=ResiliencyLevel.MISSION_CRITICAL,
        required_bandwidth_mbps=50.0,
    )
    res_low = TopologyEngine.recommend(req_low)
    mesh_links_low = [c for c in res_low.logical_connections if c.connection_type == "routed_point_to_point"]
    assert len(mesh_links_low) > 0
    assert mesh_links_low[0].bandwidth_capacity == "1 Gbps"

    # High bandwidth requirement (5000 Mbps = 5 Gbps)
    req_high = TopologyRecommendationRequest(
        network_name="BW-High",
        scenario_type=ScenarioType.METRO_MAN,
        sites_count=3,
        resiliency_level=ResiliencyLevel.MISSION_CRITICAL,
        required_bandwidth_mbps=5000.0,
    )
    res_high = TopologyEngine.recommend(req_high)
    mesh_links_high = [c for c in res_high.logical_connections if c.connection_type == "routed_point_to_point"]
    assert len(mesh_links_high) > 0
    assert mesh_links_high[0].bandwidth_capacity == "10 Gbps"


def test_missing_core_router_candidate_produces_controlled_error():
    """8. Missing core-router candidates must produce a controlled error, not an index failure."""
    # Directly test that if cloud is enabled on nodes without core/hub, it raises InvalidConnectionError
    req = TopologyRecommendationRequest(
        network_name="No-Core-Test",
        scenario_type=ScenarioType.CUSTOM,
        sites_count=2,
        has_cloud_connectivity=True,
    )
    # Standard flow works because core/hub is generated
    res = TopologyEngine.recommend(req)
    assert any(n.role == NodeRole.CLOUD_GATEWAY for n in res.logical_nodes)

    # Unit verification of controlled error when no core router is present in list
    with pytest.raises(InvalidConnectionError, match="no core or hub router found"):
        TopologyEngine._generate_topology_graph(
            topology_type="unsupported",
            request=TopologyRecommendationRequest(network_name="E", scenario_type=ScenarioType.CUSTOM, sites_count=2, has_cloud_connectivity=True),
            bw_profile={"core_crosslink": "10G", "core_dist": "1G", "wan_circuit": "1G", "access_uplink": "1G", "cloud_peering": "1G"},
            assumptions=[],
            warnings=[],
        )


def test_no_unsupported_numerical_guarantees_in_text():
    """9. No unsupported numerical latency or failover guarantee should remain in recommendation text."""
    req = TopologyRecommendationRequest(
        network_name="Text-Audit",
        scenario_type=ScenarioType.METRO_MAN,
        sites_count=3,
        resiliency_level=ResiliencyLevel.MISSION_CRITICAL,
    )
    res = TopologyEngine.recommend(req)
    combined_text = res.rationale + " " + res.redundancy_characteristics.failover_description + " " + res.redundancy_characteristics.redundancy_mechanism
    # Must NOT claim guaranteed sub-50ms or guaranteed sub-5ms as facts
    assert "triggers sub-50ms failover" not in combined_text
    assert "deterministic sub-5ms" not in combined_text


# =============================================================================
# 4. API Endpoints
# =============================================================================

def test_api_topology_recommend_success():
    payload = {
        "network_name": "API-Metro-Test",
        "scenario_type": "metro_man",
        "sites_count": 3,
        "resiliency_level": "mission_critical",
        "max_link_distance_m": 30000.0,
    }
    response = client.post("/api/topology/recommend", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["topology_type"] == "full_mesh"
    assert data["redundancy_characteristics"]["is_fault_tolerant"] is True


def test_api_topology_rules_endpoint():
    response = client.get("/api/topology/rules")
    assert response.status_code == 200
    data = response.json()
    assert "hierarchical" in data["criteria"]
    assert "full_mesh" in data["criteria"]


# =============================================================================
# 5. Parallel-Edge Bridge Analysis Tests
# =============================================================================

def test_two_nodes_parallel_links_neither_is_bridge():
    """Two nodes connected by two parallel links: neither link is a bridge."""
    nodes = [
        LogicalNode(node_id="n1", name="N1", role=NodeRole.CORE_ROUTER, site_id="s1", tier="core"),
        LogicalNode(node_id="n2", name="N2", role=NodeRole.CORE_ROUTER, site_id="s2", tier="core"),
    ]
    conns = [
        LogicalConnection(connection_id="link-1", source_node="n1", target_node="n2", connection_type="routed_point_to_point", is_redundant=True, link_role=ConnectionRole.PRIMARY),
        LogicalConnection(connection_id="link-2", source_node="n1", target_node="n2", connection_type="routed_point_to_point", is_redundant=True, link_role=ConnectionRole.SECONDARY),
    ]
    res = TopologyEngine._verify_redundancy_and_fault_tolerance(
        nodes=nodes,
        connections=conns,
        resiliency_level=ResiliencyLevel.HIGH,
        topology_type=TopologyType.FULL_MESH,
    )
    assert res.is_fault_tolerant is True
    assert res.single_points_of_failure_count == 0
    assert len(res.spof_nodes) == 0


def test_two_nodes_single_link_is_bridge():
    """Two nodes connected by one link: that link is a bridge."""
    nodes = [
        LogicalNode(node_id="n1", name="N1", role=NodeRole.CORE_ROUTER, site_id="s1", tier="core"),
        LogicalNode(node_id="n2", name="N2", role=NodeRole.CORE_ROUTER, site_id="s2", tier="core"),
    ]
    conns = [
        LogicalConnection(connection_id="link-1", source_node="n1", target_node="n2", connection_type="routed_point_to_point", is_redundant=False, link_role=ConnectionRole.PRIMARY),
    ]
    res = TopologyEngine._verify_redundancy_and_fault_tolerance(
        nodes=nodes,
        connections=conns,
        resiliency_level=ResiliencyLevel.HIGH,
        topology_type=TopologyType.FULL_MESH,
    )
    assert res.is_fault_tolerant is False
    assert res.single_points_of_failure_count == 2
    assert "n1" in res.spof_nodes
    assert "n2" in res.spof_nodes


def test_triangle_with_parallel_edge_survives_removal():
    """A triangle with an additional parallel edge: removing one edge must not disconnect graph."""
    nodes = [
        LogicalNode(node_id="n1", name="N1", role=NodeRole.CORE_ROUTER, site_id="s1", tier="core"),
        LogicalNode(node_id="n2", name="N2", role=NodeRole.CORE_ROUTER, site_id="s2", tier="core"),
        LogicalNode(node_id="n3", name="N3", role=NodeRole.CORE_ROUTER, site_id="s3", tier="core"),
    ]
    conns = [
        LogicalConnection(connection_id="l1", source_node="n1", target_node="n2", connection_type="routed_point_to_point", is_redundant=True, link_role=ConnectionRole.PRIMARY),
        LogicalConnection(connection_id="l1-parallel", source_node="n1", target_node="n2", connection_type="routed_point_to_point", is_redundant=True, link_role=ConnectionRole.SECONDARY),
        LogicalConnection(connection_id="l2", source_node="n2", target_node="n3", connection_type="routed_point_to_point", is_redundant=True, link_role=ConnectionRole.PRIMARY),
        LogicalConnection(connection_id="l3", source_node="n3", target_node="n1", connection_type="routed_point_to_point", is_redundant=True, link_role=ConnectionRole.PRIMARY),
    ]
    res = TopologyEngine._verify_redundancy_and_fault_tolerance(
        nodes=nodes,
        connections=conns,
        resiliency_level=ResiliencyLevel.MISSION_CRITICAL,
        topology_type=TopologyType.FULL_MESH,
    )
    assert res.is_fault_tolerant is True
    assert res.single_points_of_failure_count == 0


# =============================================================================
# 6. Restored Topology Regression Tests
# =============================================================================

def test_single_site_hierarchical_topology():
    request = TopologyRecommendationRequest(
        network_name="Campus-Academic-Network",
        scenario_type=ScenarioType.CAMPUS_LAN,
        sites_count=3,
        resiliency_level=ResiliencyLevel.STANDARD,
    )
    result = TopologyEngine.recommend(request)

    assert result.topology_type == TopologyType.HIERARCHICAL
    assert result.total_nodes_count > 0
    assert result.total_connections_count > 0

    tiers = {n.tier for n in result.logical_nodes}
    assert "core" in tiers
    assert "distribution" in tiers
    assert "access" in tiers

    roles = {n.role for n in result.logical_nodes}
    assert NodeRole.CORE_ROUTER in roles
    assert NodeRole.DISTRIBUTION_ROUTER in roles
    assert NodeRole.ACCESS_SWITCH in roles

    assert "Hierarchical" in result.rationale
    assert len(result.trade_offs) > 0


def test_partial_mesh_topology():
    request = TopologyRecommendationRequest(
        network_name="Global-Partial-Mesh-WAN",
        scenario_type=ScenarioType.GLOBAL_WAN,
        sites_count=5,
        resiliency_level=ResiliencyLevel.HIGH,
        has_cloud_connectivity=True,
    )
    result = TopologyEngine.recommend(request)

    assert result.topology_type == TopologyType.PARTIAL_MESH
    cloud_gateways = [n for n in result.logical_nodes if n.role == NodeRole.CLOUD_GATEWAY]
    assert len(cloud_gateways) == 1

    peer_links = [c for c in result.logical_connections if c.link_role.value == "peer"]
    assert len(peer_links) >= 1


def test_full_mesh_justified_for_small_metro_man_mission_critical():
    request = TopologyRecommendationRequest(
        network_name="FinTech-Metro-Colo",
        scenario_type=ScenarioType.METRO_MAN,
        sites_count=3,
        resiliency_level=ResiliencyLevel.MISSION_CRITICAL,
        max_link_distance_m=35000.0,
    )
    result = TopologyEngine.recommend(request)

    assert result.topology_type == TopologyType.FULL_MESH
    assert result.total_nodes_count == 3
    assert result.total_connections_count == 3
    assert result.redundancy_characteristics.is_fault_tolerant is True
    assert result.redundancy_characteristics.single_points_of_failure_count == 0


def test_full_mesh_not_selected_for_large_site_counts():
    request = TopologyRecommendationRequest(
        network_name="Large-WAN-6-Sites",
        scenario_type=ScenarioType.CUSTOM,
        sites_count=6,
        resiliency_level=ResiliencyLevel.MISSION_CRITICAL,
    )
    result = TopologyEngine.recommend(request)

    assert result.topology_type != TopologyType.FULL_MESH
    assert result.topology_type == TopologyType.PARTIAL_MESH


def test_disconnected_node_error_raised_for_isolated_nodes():
    nodes = [
        LogicalNode(node_id="node-1", name="N1", role=NodeRole.CORE_ROUTER, site_id="s1", tier="core"),
        LogicalNode(node_id="isolated-node", name="N2", role=NodeRole.CORE_ROUTER, site_id="s2", tier="core"),
    ]
    connections: list[LogicalConnection] = []

    with pytest.raises(DisconnectedNodeError) as exc_info:
        TopologyEngine._verify_redundancy_and_fault_tolerance(
            nodes=nodes,
            connections=connections,
            resiliency_level=ResiliencyLevel.STANDARD,
            topology_type=TopologyType.HUB_AND_SPOKE,
        )
    assert "isolated-node" in str(exc_info.value)


def test_reject_self_loop_connection():
    nodes = [
        LogicalNode(node_id="node-1", name="N1", role=NodeRole.CORE_ROUTER, site_id="s1", tier="core"),
    ]
    connections = [
        LogicalConnection(
            connection_id="link-self",
            source_node="node-1",
            target_node="node-1",
            connection_type="routed_point_to_point",
            is_redundant=False,
            link_role=ConnectionRole.PRIMARY,
        )
    ]
    with pytest.raises(InvalidConnectionError, match="invalid self-loop"):
        TopologyEngine._verify_redundancy_and_fault_tolerance(
            nodes=nodes,
            connections=connections,
            resiliency_level=ResiliencyLevel.STANDARD,
            topology_type=TopologyType.HUB_AND_SPOKE,
        )


def test_reject_unknown_node_reference():
    nodes = [
        LogicalNode(node_id="node-1", name="N1", role=NodeRole.CORE_ROUTER, site_id="s1", tier="core"),
    ]
    connections = [
        LogicalConnection(
            connection_id="link-phantom",
            source_node="node-1",
            target_node="ghost-node",
            connection_type="routed_point_to_point",
            is_redundant=False,
            link_role=ConnectionRole.PRIMARY,
        )
    ]
    with pytest.raises(InvalidConnectionError, match="unknown target node 'ghost-node'"):
        TopologyEngine._verify_redundancy_and_fault_tolerance(
            nodes=nodes,
            connections=connections,
            resiliency_level=ResiliencyLevel.STANDARD,
            topology_type=TopologyType.HUB_AND_SPOKE,
        )


def test_deterministic_repeated_outputs():
    request = TopologyRecommendationRequest(
        network_name="Deterministic-Check",
        scenario_type=ScenarioType.GLOBAL_WAN,
        sites_count=5,
        resiliency_level=ResiliencyLevel.HIGH,
        has_cloud_connectivity=True,
    )
    res1 = TopologyEngine.recommend(request)
    res2 = TopologyEngine.recommend(request)

    assert res1.topology_type == res2.topology_type
    assert res1.total_nodes_count == res2.total_nodes_count
    assert res1.total_connections_count == res2.total_connections_count
    assert [n.node_id for n in res1.logical_nodes] == [n.node_id for n in res2.logical_nodes]
    assert [c.connection_id for c in res1.logical_connections] == [c.connection_id for c in res2.logical_connections]


def test_api_topology_validation_error_422():
    payload = {
        "network_name": "Bad-Payload",
        "scenario_type": "campus_lan",
        "sites_count": -5,
    }
    response = client.post("/api/topology/recommend", json=payload)
    assert response.status_code == 422
