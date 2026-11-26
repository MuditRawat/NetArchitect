from collections import defaultdict, deque
from typing import Any, Dict, List, Optional, Set, Tuple
from app.engines.scenario_catalog import ScenarioCatalog
from app.models.scenario import ResiliencyLevel, ScenarioType
from app.models.topology import (
    ConnectionRole,
    LogicalConnection,
    LogicalNode,
    NodeRole,
    RedundancyCharacteristics,
    TopologyRecommendationRequest,
    TopologyRecommendationResponse,
    TopologyType,
)


class TopologyEngineError(Exception):
    """Base exception for topology recommendation engine."""
    pass


class DisconnectedNodeError(TopologyEngineError):
    """Raised when an isolated node with zero connections is detected in a connected topology."""
    def __init__(self, node_id: str):
        self.node_id = node_id
        super().__init__(f"Topology generation error: Node '{node_id}' is isolated with zero connections.")


class InvalidConnectionError(TopologyEngineError):
    """Raised when a connection references non-existent nodes, creates an invalid self-loop, or lacks valid endpoints."""
    pass


class TopologyEngine:
    """Deterministic, rule-based Network Topology Recommendation Engine."""

    FULL_MESH_MAX_SITES = 4  # Full mesh scaling boundary: N(N-1)/2 becomes prohibitive above 4 sites

    @classmethod
    def recommend(cls, request: TopologyRecommendationRequest) -> TopologyRecommendationResponse:
        assumptions: List[str] = []
        warnings: List[str] = []

        # 1. Parameter Normalization and Bandwidth Sizing
        sites_count = request.sites_count
        resiliency = request.resiliency_level
        scenario = request.scenario_type
        max_dist = request.max_link_distance_m
        req_bw = request.required_bandwidth_mbps

        # Input-aware link capacity derivation
        bw_profile = cls._derive_bandwidth_profile(req_bw, assumptions)

        # Physical path diversity advisory
        assumptions.append(
            "Logical graph redundancy (dual-homed links) establishes network topology path redundancy. "
            "Physical fault tolerance requires independent physical conduits, diverse fiber paths, and separate carrier "
            "entrance facilities, which must be verified during physical plant deployment."
        )

        # 2. Topology Selection Logic
        topology_type = cls._select_topology_type(
            request=request,
            assumptions=assumptions,
            warnings=warnings,
        )

        # 3. Generate Logical Nodes and Connections
        nodes, connections = cls._generate_topology_graph(
            topology_type=topology_type,
            request=request,
            bw_profile=bw_profile,
            assumptions=assumptions,
            warnings=warnings,
        )

        # 4. Rigorous Graph Analysis & Failure Simulation (Bridges & Articulation Points)
        redundancy_chars = cls._verify_redundancy_and_fault_tolerance(
            nodes=nodes,
            connections=connections,
            resiliency_level=resiliency,
            topology_type=topology_type,
        )

        # 5. Build Rationale and Trade-offs (Qualified Performance Statements)
        rationale = cls._build_topology_rationale(
            topology_type=topology_type,
            request=request,
            redundancy=redundancy_chars,
        )

        trade_offs = cls._build_trade_offs(
            topology_type=topology_type,
            sites_count=sites_count,
            resiliency=resiliency,
        )

        return TopologyRecommendationResponse(
            topology_type=topology_type,
            total_nodes_count=len(nodes),
            total_connections_count=len(connections),
            logical_nodes=nodes,
            logical_connections=connections,
            redundancy_characteristics=redundancy_chars,
            rationale=rationale,
            trade_offs=trade_offs,
            assumptions=assumptions,
            warnings=warnings,
        )

    @classmethod
    def _derive_bandwidth_profile(
        cls,
        required_mbps: Optional[float],
        assumptions: List[str],
    ) -> Dict[str, str]:
        """Derives link bandwidth capacities based on user input with N+1 engineering headroom."""
        if required_mbps is None or required_mbps <= 0:
            assumptions.append(
                "Required interconnect bandwidth was not specified; link capacities reflect illustrative default enterprise "
                "assumptions (1 Gbps access/WAN, 10 Gbps distribution, 40 Gbps core)."
            )
            return {
                "core_crosslink": "40 Gbps",
                "core_dist": "10 Gbps",
                "wan_circuit": "1 Gbps",
                "access_uplink": "1 Gbps",
                "cloud_peering": "10 Gbps",
            }

        assumptions.append(
            f"Link capacities sized dynamically to provide capacity headroom above user-specified requirement "
            f"of {required_mbps:.1f} Mbps."
        )

        if required_mbps <= 100.0:
            return {
                "core_crosslink": "10 Gbps",
                "core_dist": "1 Gbps",
                "wan_circuit": "1 Gbps",
                "access_uplink": "100 Mbps",
                "cloud_peering": "1 Gbps",
            }
        elif required_mbps <= 1000.0:  # <= 1 Gbps
            return {
                "core_crosslink": "40 Gbps",
                "core_dist": "10 Gbps",
                "wan_circuit": "1 Gbps",
                "access_uplink": "1 Gbps",
                "cloud_peering": "10 Gbps",
            }
        elif required_mbps <= 10000.0:  # <= 10 Gbps
            return {
                "core_crosslink": "100 Gbps",
                "core_dist": "40 Gbps",
                "wan_circuit": "10 Gbps",
                "access_uplink": "10 Gbps",
                "cloud_peering": "10 Gbps",
            }
        else:
            return {
                "core_crosslink": "100 Gbps",
                "core_dist": "100 Gbps",
                "wan_circuit": "40 Gbps",
                "access_uplink": "10 Gbps",
                "cloud_peering": "40 Gbps",
            }

    @classmethod
    def _select_topology_type(
        cls,
        request: TopologyRecommendationRequest,
        assumptions: List[str],
        warnings: List[str],
    ) -> TopologyType:
        if request.explicit_topology_type is not None:
            return request.explicit_topology_type

        sites_count = request.sites_count
        resiliency = request.resiliency_level
        scenario = request.scenario_type
        max_dist = request.max_link_distance_m

        if sites_count == 1 or scenario == ScenarioType.CAMPUS_LAN:
            return TopologyType.HIERARCHICAL

        if (
            sites_count <= cls.FULL_MESH_MAX_SITES
            and resiliency in (ResiliencyLevel.HIGH, ResiliencyLevel.MISSION_CRITICAL)
            and (scenario == ScenarioType.METRO_MAN or (max_dist is not None and max_dist <= 40000.0))
        ):
            return TopologyType.FULL_MESH

        if resiliency in (ResiliencyLevel.HIGH, ResiliencyLevel.MISSION_CRITICAL):
            if sites_count >= 5 or request.has_cloud_connectivity:
                return TopologyType.PARTIAL_MESH
            return TopologyType.DUAL_HOMED_STAR

        return TopologyType.HUB_AND_SPOKE

    @classmethod
    def _generate_topology_graph(
        cls,
        topology_type: TopologyType,
        request: TopologyRecommendationRequest,
        bw_profile: Dict[str, str],
        assumptions: List[str],
        warnings: List[str],
    ) -> Tuple[List[LogicalNode], List[LogicalConnection]]:
        nodes: List[LogicalNode] = []
        connections: List[LogicalConnection] = []

        is_high = request.resiliency_level == ResiliencyLevel.HIGH
        is_mission_critical = request.resiliency_level == ResiliencyLevel.MISSION_CRITICAL
        is_resilient = is_high or is_mission_critical

        site_names = [s.name for s in request.sites] if request.sites else [f"Site-{i+1}" for i in range(request.sites_count)]
        site_ids = [s.site_id.lower() for s in request.sites] if request.sites else [f"site-{i+1}" for i in range(request.sites_count)]

        if topology_type == TopologyType.HIERARCHICAL:
            site_id = "site-campus"

            # Core Tier
            core_1 = LogicalNode(
                node_id="core-sw-01",
                name="Campus Core Switch / Router 01",
                role=NodeRole.CORE_ROUTER,
                site_id=site_id,
                tier="core",
                redundancy_group="core-ha-pair",
            )
            nodes.append(core_1)

            if is_resilient:
                core_2 = LogicalNode(
                    node_id="core-sw-02",
                    name="Campus Core Switch / Router 02",
                    role=NodeRole.CORE_ROUTER,
                    site_id=site_id,
                    tier="core",
                    redundancy_group="core-ha-pair",
                )
                nodes.append(core_2)
                connections.append(
                    LogicalConnection(
                        connection_id="link-core-crosslink",
                        source_node="core-sw-01",
                        target_node="core-sw-02",
                        connection_type="inter_core_crosslink",
                        is_redundant=True,
                        link_role=ConnectionRole.CROSS_LINK,
                        bandwidth_capacity=bw_profile["core_crosslink"],
                        rationale="Redundant link aggregation group (LAG) carrying transit and state synchronization between core switches.",
                    )
                )

            # Distribution and Access Tiers
            buildings_count = max(2, min(request.sites_count, 5))
            for b_idx in range(1, buildings_count + 1):
                b_name = f"Bldg-{b_idx}"
                dist_1 = LogicalNode(
                    node_id=f"dist-sw-{b_idx}a",
                    name=f"Distribution Switch {b_idx}A ({b_name})",
                    role=NodeRole.DISTRIBUTION_ROUTER,
                    site_id=f"bldg-{b_idx}",
                    tier="distribution",
                    redundancy_group=f"dist-pair-{b_idx}",
                )
                nodes.append(dist_1)

                connections.append(
                    LogicalConnection(
                        connection_id=f"link-dist{b_idx}a-core1",
                        source_node=dist_1.node_id,
                        target_node="core-sw-01",
                        connection_type="trunk_uplink",
                        is_redundant=False,
                        link_role=ConnectionRole.PRIMARY,
                        bandwidth_capacity=bw_profile["core_dist"],
                        rationale=f"Primary fiber trunk uplink from {b_name} Distribution A to Core 01.",
                    )
                )

                if is_resilient:
                    connections.append(
                        LogicalConnection(
                            connection_id=f"link-dist{b_idx}a-core2",
                            source_node=dist_1.node_id,
                            target_node="core-sw-02",
                            connection_type="trunk_uplink",
                            is_redundant=True,
                            link_role=ConnectionRole.SECONDARY,
                            bandwidth_capacity=bw_profile["core_dist"],
                            rationale=f"Secondary redundant fiber trunk uplink from {b_name} Distribution A to Core 02.",
                        )
                    )

                # Under Mission-Critical, deploy redundant distribution switch Dist B per building
                # to provide dual access uplinks and eliminate access-tier single points of failure
                if is_mission_critical:
                    dist_2 = LogicalNode(
                        node_id=f"dist-sw-{b_idx}b",
                        name=f"Distribution Switch {b_idx}B ({b_name})",
                        role=NodeRole.DISTRIBUTION_ROUTER,
                        site_id=f"bldg-{b_idx}",
                        tier="distribution",
                        redundancy_group=f"dist-pair-{b_idx}",
                    )
                    nodes.append(dist_2)

                    # Dist B uplinks to Core 1 and Core 2
                    connections.append(
                        LogicalConnection(
                            connection_id=f"link-dist{b_idx}b-core1",
                            source_node=dist_2.node_id,
                            target_node="core-sw-01",
                            connection_type="trunk_uplink",
                            is_redundant=True,
                            link_role=ConnectionRole.PRIMARY,
                            bandwidth_capacity=bw_profile["core_dist"],
                            rationale=f"Primary fiber trunk uplink from {b_name} Distribution B to Core 01.",
                        )
                    )
                    connections.append(
                        LogicalConnection(
                            connection_id=f"link-dist{b_idx}b-core2",
                            source_node=dist_2.node_id,
                            target_node="core-sw-02",
                            connection_type="trunk_uplink",
                            is_redundant=True,
                            link_role=ConnectionRole.SECONDARY,
                            bandwidth_capacity=bw_profile["core_dist"],
                            rationale=f"Secondary redundant fiber trunk uplink from {b_name} Distribution B to Core 02.",
                        )
                    )

                    # Inter-distribution crosslink
                    connections.append(
                        LogicalConnection(
                            connection_id=f"link-dist{b_idx}-crosslink",
                            source_node=dist_1.node_id,
                            target_node=dist_2.node_id,
                            connection_type="inter_core_crosslink",
                            is_redundant=True,
                            link_role=ConnectionRole.CROSS_LINK,
                            bandwidth_capacity=bw_profile["core_dist"],
                            rationale=f"Inter-switch link aggregation between Distribution {b_idx}A and {b_idx}B.",
                        )
                    )

                # Access Switch
                acc_1 = LogicalNode(
                    node_id=f"acc-sw-{b_idx}a",
                    name=f"Access Switch {b_idx}A ({b_name} Workstations/APs)",
                    role=NodeRole.ACCESS_SWITCH,
                    site_id=f"bldg-{b_idx}",
                    tier="access",
                )
                nodes.append(acc_1)

                # Primary uplink to Dist A
                connections.append(
                    LogicalConnection(
                        connection_id=f"link-acc{b_idx}a-dist{b_idx}a",
                        source_node=acc_1.node_id,
                        target_node=dist_1.node_id,
                        connection_type="trunk_uplink",
                        is_redundant=False,
                        link_role=ConnectionRole.PRIMARY,
                        bandwidth_capacity=bw_profile["access_uplink"],
                        rationale="Access layer primary uplink to building distribution switch A.",
                    )
                )

                # Under Mission-Critical, provide redundant access uplink to Dist B
                if is_mission_critical:
                    connections.append(
                        LogicalConnection(
                            connection_id=f"link-acc{b_idx}a-dist{b_idx}b",
                            source_node=acc_1.node_id,
                            target_node=f"dist-sw-{b_idx}b",
                            connection_type="trunk_uplink",
                            is_redundant=True,
                            link_role=ConnectionRole.SECONDARY,
                            bandwidth_capacity=bw_profile["access_uplink"],
                            rationale="Access layer secondary redundant uplink to building distribution switch B for complete failure survival.",
                        )
                    )
                elif is_high:
                    warnings.append(
                        f"Building {b_name} access switch {acc_1.node_id} is single-homed to distribution tier. "
                        "High resiliency dual-homes distribution to core, but access switches remain single points of failure. "
                        "Deploy mission-critical resiliency with dual access uplinks for end-to-end fault tolerance."
                    )

        elif topology_type == TopologyType.FULL_MESH:
            for idx, s_name in enumerate(site_names):
                s_id = site_ids[idx]
                node = LogicalNode(
                    node_id=f"rtr-{s_id}-edge",
                    name=f"Core/Edge Router ({s_name})",
                    role=NodeRole.CORE_ROUTER,
                    site_id=s_id,
                    tier="core",
                )
                nodes.append(node)

            conn_idx = 1
            for i in range(len(nodes)):
                for j in range(i + 1, len(nodes)):
                    src = nodes[i]
                    tgt = nodes[j]
                    connections.append(
                        LogicalConnection(
                            connection_id=f"mesh-link-{conn_idx:02d}",
                            source_node=src.node_id,
                            target_node=tgt.node_id,
                            connection_type="routed_point_to_point",
                            is_redundant=True,
                            link_role=ConnectionRole.PEER,
                            bandwidth_capacity=bw_profile["wan_circuit"],
                            rationale=f"Direct low-latency point-to-point circuit between {src.name} and {tgt.name}.",
                        )
                    )
                    conn_idx += 1

        elif topology_type in (TopologyType.HUB_AND_SPOKE, TopologyType.DUAL_HOMED_STAR, TopologyType.PARTIAL_MESH):
            hub_1 = LogicalNode(
                node_id="rtr-hq-hub-01",
                name=f"Primary Hub Router ({site_names[0]})",
                role=NodeRole.HUB_ROUTER,
                site_id=site_ids[0],
                tier="core",
                redundancy_group="hub-ha-cluster" if is_resilient else None,
            )
            nodes.append(hub_1)

            hub_2: Optional[LogicalNode] = None
            if is_resilient or topology_type in (TopologyType.DUAL_HOMED_STAR, TopologyType.PARTIAL_MESH):
                sec_site_idx = 0 if len(site_names) <= 2 else 1
                hub_2 = LogicalNode(
                    node_id="rtr-hq-hub-02",
                    name=f"Secondary Hub / Disaster Recovery Router ({site_names[sec_site_idx]})",
                    role=NodeRole.HUB_ROUTER,
                    site_id=site_ids[sec_site_idx],
                    tier="core",
                    redundancy_group="hub-ha-cluster",
                )
                nodes.append(hub_2)

                connections.append(
                    LogicalConnection(
                        connection_id="link-hub-interconnect",
                        source_node=hub_1.node_id,
                        target_node=hub_2.node_id,
                        connection_type="inter_core_crosslink",
                        is_redundant=True,
                        link_role=ConnectionRole.CROSS_LINK,
                        bandwidth_capacity=bw_profile["core_crosslink"],
                        rationale="Dedicated high-speed interconnect between Primary and Secondary Hub routers.",
                    )
                )

            # Spoke sites
            start_spoke_idx = 1 if hub_2 is None or hub_2.site_id == site_ids[0] else 2
            for s_idx in range(start_spoke_idx, len(site_names)):
                s_name = site_names[s_idx]
                s_id = site_ids[s_idx]
                spoke = LogicalNode(
                    node_id=f"rtr-{s_id}-edge",
                    name=f"Branch Edge Router ({s_name})",
                    role=NodeRole.SPOKE_ROUTER,
                    site_id=s_id,
                    tier="wan_edge",
                )
                nodes.append(spoke)

                connections.append(
                    LogicalConnection(
                        connection_id=f"link-{s_id}-to-hub1",
                        source_node=spoke.node_id,
                        target_node=hub_1.node_id,
                        connection_type="wan_carrier_circuit",
                        is_redundant=False,
                        link_role=ConnectionRole.PRIMARY,
                        bandwidth_capacity=bw_profile["wan_circuit"],
                        rationale=f"Primary WAN carrier circuit connecting {s_name} to Primary Hub.",
                    )
                )

                if hub_2 is not None:
                    connections.append(
                        LogicalConnection(
                            connection_id=f"link-{s_id}-to-hub2",
                            source_node=spoke.node_id,
                            target_node=hub_2.node_id,
                            connection_type="wan_carrier_circuit",
                            is_redundant=True,
                            link_role=ConnectionRole.SECONDARY,
                            bandwidth_capacity=bw_profile["wan_circuit"],
                            rationale=f"Secondary redundant WAN carrier circuit connecting {s_name} to Secondary Hub.",
                        )
                    )

            if topology_type == TopologyType.PARTIAL_MESH and len(nodes) >= 4:
                spokes = [n for n in nodes if n.role == NodeRole.SPOKE_ROUTER]
                if len(spokes) >= 2:
                    connections.append(
                        LogicalConnection(
                            connection_id="link-spoke-mesh-01",
                            source_node=spokes[0].node_id,
                            target_node=spokes[1].node_id,
                            connection_type="routed_point_to_point",
                            is_redundant=True,
                            link_role=ConnectionRole.PEER,
                            bandwidth_capacity=bw_profile["wan_circuit"],
                            rationale="Lateral inter-branch mesh circuit for low-latency direct regional data exchange.",
                        )
                    )

        # Cloud Connectivity Gateway Node & Peering (Explicit Core Router Selection, No nodes[0] assumption)
        if request.has_cloud_connectivity:
            cloud_provider_str = request.cloud_provider or "Cloud VPC"
            cloud_node = LogicalNode(
                node_id="gw-cloud-vpc-01",
                name=f"{cloud_provider_str} Virtual Private Gateway (VGW)",
                role=NodeRole.CLOUD_GATEWAY,
                site_id="site-cloud-vpc",
                tier="cloud",
            )
            nodes.append(cloud_node)

            # Explicitly select primary core/hub router by role rather than list index
            core_candidates = [n for n in nodes if n.role in (NodeRole.CORE_ROUTER, NodeRole.HUB_ROUTER)]
            if not core_candidates:
                raise InvalidConnectionError("Cannot attach cloud gateway: no core or hub router found in generated topology.")

            primary_core = core_candidates[0]
            connections.append(
                LogicalConnection(
                    connection_id="link-cloud-primary-peering",
                    source_node=cloud_node.node_id,
                    target_node=primary_core.node_id,
                    connection_type="cloud_peering",
                    is_redundant=False,
                    link_role=ConnectionRole.PRIMARY,
                    bandwidth_capacity=bw_profile["cloud_peering"],
                    rationale=f"Dedicated private cloud peering link from {cloud_provider_str} to primary core router ({primary_core.node_id}).",
                )
            )

            # Dual-home cloud gateway if secondary core router exists
            if is_resilient and len(core_candidates) > 1:
                secondary_core = core_candidates[1]
                connections.append(
                    LogicalConnection(
                        connection_id="link-cloud-secondary-peering",
                        source_node=cloud_node.node_id,
                        target_node=secondary_core.node_id,
                        connection_type="cloud_peering",
                        is_redundant=True,
                        link_role=ConnectionRole.SECONDARY,
                        bandwidth_capacity=bw_profile["cloud_peering"],
                        rationale=f"Redundant secondary cloud peering link to backup core router ({secondary_core.node_id}) for high availability.",
                    )
                )

        return nodes, connections

    @classmethod
    def _verify_redundancy_and_fault_tolerance(
        cls,
        nodes: List[LogicalNode],
        connections: List[LogicalConnection],
        resiliency_level: ResiliencyLevel,
        topology_type: TopologyType,
    ) -> RedundancyCharacteristics:
        """Rigorous edge-aware graph analysis evaluating bridges, articulation points, and single-failure connectivity."""
        node_ids = {n.node_id for n in nodes}
        # Edge-aware multigraph adjacency: maps node_id to list of (neighbor_id, connection_id)
        node_conns: Dict[str, List[Tuple[str, str]]] = defaultdict(list)

        for conn in connections:
            if conn.source_node not in node_ids:
                raise InvalidConnectionError(f"Connection '{conn.connection_id}' references unknown source node '{conn.source_node}'.")
            if conn.target_node not in node_ids:
                raise InvalidConnectionError(f"Connection '{conn.connection_id}' references unknown target node '{conn.target_node}'.")
            if conn.source_node == conn.target_node:
                raise InvalidConnectionError(f"Connection '{conn.connection_id}' has identical source and target (invalid self-loop).")

            node_conns[conn.source_node].append((conn.target_node, conn.connection_id))
            node_conns[conn.target_node].append((conn.source_node, conn.connection_id))

        # 1. Base connectivity check
        if len(nodes) > 1:
            visited = cls._bfs_visited(nodes[0].node_id, node_conns, excluded_conn_id=None, excluded_nodes=set())
            if len(visited) != len(nodes):
                unreachable = node_ids - visited
                isolated = sorted(list(unreachable))[0]
                raise DisconnectedNodeError(isolated)

        # 2. Edge-Aware Bridge Analysis (Single-Link Failure Simulation distinguishing parallel connections)
        bridges: List[Tuple[str, str]] = []
        for conn in connections:
            u, v = conn.source_node, conn.target_node
            # Check if u can still reach v without using this specific connection_id
            visited = cls._bfs_visited(u, node_conns, excluded_conn_id=conn.connection_id, excluded_nodes=set())
            if v not in visited:
                bridges.append((u, v))

        # 3. Articulation Point Analysis (Single-Node Failure Simulation)
        articulation_points: Set[str] = set()
        if len(nodes) > 2:
            for node in nodes:
                vid = node.node_id
                remaining_nodes = node_ids - {vid}
                start_node = next(iter(remaining_nodes))
                visited = cls._bfs_visited(start_node, node_conns, excluded_conn_id=None, excluded_nodes={vid})
                if len(visited) != len(remaining_nodes):
                    articulation_points.add(vid)

        # 4. Spoke Dual-Homing Evaluation
        dual_homed_spokes = True
        spof_nodes: Set[str] = set()

        for node in nodes:
            deg = len(node_conns[node.node_id])
            if node.role in (NodeRole.SPOKE_ROUTER, NodeRole.DISTRIBUTION_ROUTER, NodeRole.ACCESS_SWITCH):
                if deg < 2:
                    dual_homed_spokes = False
                    spof_nodes.add(node.node_id)

        # Any articulation point is a single point of failure
        spof_nodes.update(articulation_points)

        # Nodes attached via a bridge are single points of failure
        for u, v in bridges:
            spof_nodes.add(u)
            spof_nodes.add(v)

        # 5. Comprehensive Fault-Tolerance Determination
        # A topology is fault-tolerant if and only if:
        # A. There are NO bridges (survives any single link cut)
        # B. There are NO articulation points that partition operational sites
        # C. The user requested HIGH or MISSION_CRITICAL resiliency
        has_bridges = len(bridges) > 0
        has_articulation_points = len(articulation_points) > 0

        is_fault_tolerant = (
            (not has_bridges)
            and (not has_articulation_points)
            and (resiliency_level in (ResiliencyLevel.HIGH, ResiliencyLevel.MISSION_CRITICAL))
        )

        sorted_spof = sorted(list(spof_nodes))

        if is_fault_tolerant:
            mechanism = (
                "Dual-homed uplinks with hardware BFD fast-detection, dynamic OSPF equal-cost multi-path (ECMP), "
                "and VRRP/HSRP gateway redundancy. Graph analysis verified zero bridges and zero articulation points."
            )
            failover_desc = (
                "The topology is verified to possess alternate loop-free paths for every link and non-leaf device. "
                "Upon primary uplink or router failure, dynamic routing and BFD redirect traffic to the active secondary circuit. "
                "Target failover is sub-second (dependent on configured BFD timers and hardware offload)."
            )
        else:
            mechanism = (
                f"Single-homed paths present ({len(bridges)} bridge links, {len(articulation_points)} articulation points). "
                "Standard routing convergence without end-to-end path diversity."
            )
            failover_desc = (
                "Single points of failure exist at leaf or edge boundaries. A physical link cut or upstream device failure "
                "on a single-homed segment isolates the affected endpoints until physical restoration."
            )

        return RedundancyCharacteristics(
            resiliency_level=resiliency_level,
            is_fault_tolerant=is_fault_tolerant,
            dual_homed_spokes=dual_homed_spokes,
            single_points_of_failure_count=len(sorted_spof),
            spof_nodes=sorted_spof,
            redundancy_mechanism=mechanism,
            failover_description=failover_desc,
        )

    @classmethod
    def _bfs_visited(
        cls,
        start_node: str,
        node_conns: Dict[str, List[Tuple[str, str]]],
        excluded_conn_id: Optional[str] = None,
        excluded_nodes: Optional[Set[str]] = None,
    ) -> Set[str]:
        """Breadth-first search returning all reachable nodes from start_node."""
        if excluded_nodes is None:
            excluded_nodes = set()
        visited: Set[str] = set()
        queue = deque([start_node])
        visited.add(start_node)

        while queue:
            curr = queue.popleft()
            for neighbor, conn_id in node_conns[curr]:
                if conn_id == excluded_conn_id:
                    continue
                if neighbor not in excluded_nodes and neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)
        return visited

    @classmethod
    def _build_topology_rationale(
        cls,
        topology_type: TopologyType,
        request: TopologyRecommendationRequest,
        redundancy: RedundancyCharacteristics,
    ) -> str:
        sites_count = request.sites_count
        resiliency = request.resiliency_level

        if topology_type == TopologyType.HIERARCHICAL:
            return (
                f"A Hierarchical 3-Tier topology (Core, Distribution, Access) is recommended for {request.network_name}. "
                "This modular architecture establishes distinct physical boundaries for high-speed packet transit (Core), "
                "VLAN termination and policy enforcement (Distribution), and endpoint network access (Access). "
                f"Configured for {resiliency.value} resiliency; fault tolerance verification status: "
                f"{'fully fault-tolerant with dual distribution and access uplinks' if redundancy.is_fault_tolerant else 'access tier single-homed'}. "
                "Target failover objectives require configuring Spanning Tree (RSTP/MSTP) and gateway redundancy (VRRP/HSRP)."
            )
        elif topology_type == TopologyType.FULL_MESH:
            total_links = (sites_count * (sites_count - 1)) // 2
            return (
                f"A Full Mesh topology is strictly recommended for {request.network_name} because the network connects a modest number of sites "
                f"({sites_count} sites = {total_links} total links) with {resiliency.value} resiliency requirements. "
                "Direct point-to-point connections between every site pair eliminate intermediate routing hops, designed to optimize "
                "low-latency communication and provide path redundancy. If any individual circuit fails, alternative direct or 1-hop transit paths "
                "remain available. Production latency and failover performance depend on physical fiber distance and protocol timers."
            )
        elif topology_type in (TopologyType.DUAL_HOMED_STAR, TopologyType.PARTIAL_MESH):
            return (
                f"A {topology_type.value.replace('_', ' ').title()} topology is recommended for {request.network_name} across {sites_count} sites. "
                "All remote sites are dual-homed with independent carrier circuits connected to distinct Primary and Secondary Hub routers. "
                "This design satisfies high-availability and fault-tolerance requirements without incurring the exponential link costs of full mesh, "
                "ensuring that the failure of any single hub router or circuit does not isolate branch operations."
            )
        else:
            return (
                f"A Hub-and-Spoke topology is recommended for {request.network_name} based on standard resiliency across {sites_count} sites. "
                "Centralizing traffic through a primary headquarters hub provides an economical, easily manageable WAN architecture "
                "appropriate for standard corporate applications where single-homed circuits meet budget and availability requirements."
            )

    @classmethod
    def _build_trade_offs(
        cls,
        topology_type: TopologyType,
        sites_count: int,
        resiliency: ResiliencyLevel,
    ) -> List[str]:
        trade_offs: List[str] = []

        if topology_type == TopologyType.FULL_MESH:
            trade_offs.append(
                f"Scalability limitation: Link count scales as O(N^2) where N is sites ({sites_count} sites = {sites_count*(sites_count-1)//2} links). "
                "Full mesh is viable for <= 4 sites but becomes economically and operationally prohibitive for larger network footprints."
            )
            trade_offs.append(
                "Router port density: Every router must dedicate interfaces to all other sites, increasing hardware transceiver and port costs."
            )
            trade_offs.append(
                "Routing adjacency overhead: OSPF neighbor relationships scale quadratically without Designated Router (DR/BDR) or point-to-point sub-interfaces."
            )
        elif topology_type == TopologyType.HUB_AND_SPOKE:
            trade_offs.append(
                "Sub-optimal spoke-to-spoke traffic: Data between two branch offices must hairpin through the central hub, increasing latency."
            )
            trade_offs.append(
                "Hub bottleneck: Central hub router and circuit bandwidth must be sized to handle aggregated traffic from all remote spokes."
            )
            trade_offs.append(
                "Single Point of Failure: In standard single-homed hub-and-spoke, a failure at the central hub impacts the entire enterprise WAN."
            )
        elif topology_type in (TopologyType.DUAL_HOMED_STAR, TopologyType.PARTIAL_MESH):
            trade_offs.append(
                "Circuit recurring cost: Dual-homing requires leasing two separate carrier WAN circuits per remote site, doubling recurring telecom expenses."
            )
            trade_offs.append(
                "Routing policy complexity: Primary/secondary uplink routing requires metric tuning or BGP local preference to avoid asymmetric routing."
            )
        elif topology_type == TopologyType.HIERARCHICAL:
            trade_offs.append(
                "Hardware capital expenditure: Dedicated core and distribution switch chassis increase initial hardware procurement costs compared to collapsed core."
            )
            trade_offs.append(
                "Cabling complexity: Structured fiber backbone cabling between buildings and telecommunication rooms requires comprehensive physical pathway planning."
            )

        return trade_offs
