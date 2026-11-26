from typing import Any, Dict, List, Optional, Set
from app.engines.scenario_catalog import ScenarioCatalog
from app.models.routing import (
    BGPDesign,
    BGPNeighbor,
    BGPPeerType,
    OSPFAreaDesign,
    OSPFAreaType,
    RoutingArchitectureType,
    RoutingDomain,
    RoutingRecommendationRequest,
    RoutingRecommendationResponse,
)
from app.models.scenario import ScenarioType


class RoutingEngineError(Exception):
    """Base exception for routing engine failures."""
    pass


class DisconnectedAreaError(RoutingEngineError):
    """Raised when an OSPF non-backbone area lacks valid Area 0 backbone connectivity."""
    def __init__(self, area_id: str, message: Optional[str] = None):
        self.area_id = area_id
        super().__init__(
            message or f"OSPF Area {area_id} is disconnected from Area 0 backbone. "
                       f"All non-backbone OSPF areas must connect directly to Area 0 via an Area Border Router (ABR)."
        )


class InvalidRoutingConfigurationError(RoutingEngineError):
    """Raised when routing parameters violate fundamental networking rules."""
    pass


class RoutingEngine:
    """Deterministic, rule-based Routing Recommendation Engine."""

    # NetArchitect project design heuristic: subnet scale benchmark for single-area vs multi-area evaluation
    OSPF_SUBNET_BOUNDARY_THRESHOLD = 50

    @classmethod
    def recommend(cls, request: RoutingRecommendationRequest) -> RoutingRecommendationResponse:
        assumptions: List[str] = []
        warnings: List[str] = []

        # 1. Parameter Normalization and Baseline Inference
        subnets_count = request.subnets_count
        if subnets_count is None:
            preset = ScenarioCatalog.get_by_id(request.scenario_type.value)
            if preset and request.scenario_type == ScenarioType.CAMPUS_LAN:
                subnets_count = 16
                assumptions.append(
                    f"Subnets count not explicitly supplied; derived baseline of {subnets_count} subnets "
                    f"from CIC-307 Campus LAN reference architecture (VLANs per building)."
                )
            elif preset and request.scenario_type == ScenarioType.METRO_MAN:
                subnets_count = 12
                assumptions.append(
                    f"Subnets count not explicitly supplied; derived baseline of {subnets_count} subnets "
                    f"from CIC-307 Metro MAN reference architecture."
                )
            elif preset and request.scenario_type == ScenarioType.GLOBAL_WAN:
                subnets_count = 64
                assumptions.append(
                    f"Subnets count not explicitly supplied; derived baseline of {subnets_count} subnets "
                    f"from CIC-307 Global WAN reference architecture (hierarchical multi-region)."
                )
            else:
                subnets_count = max(4, request.sites_count * 4)
                assumptions.append(
                    f"Subnets count not explicitly supplied; estimated {subnets_count} subnets "
                    f"based on {request.sites_count} sites (~4 subnets per site) for routing complexity evaluation."
                )

        # 2. Evaluate External Routing Domain / BGP Requirements
        has_explicit_bgp = (
            request.explicit_routing_protocol is not None
            and "bgp" in request.explicit_routing_protocol.lower()
        )
        has_external_as = len(request.external_autonomous_systems) > 0
        has_cloud = request.has_cloud_connectivity

        requires_ebgp = has_external_as or has_cloud or has_explicit_bgp

        local_asn = request.local_asn
        if requires_ebgp and local_asn is None:
            local_asn = 64512  # Illustrative RFC 6996 private ASN placeholder
            assumptions.append(
                "Local enterprise Autonomous System Number not specified; assigned illustrative RFC 6996 private ASN 64512 "
                "placeholder for internal BGP routing boundary. Must be confirmed with network operations prior to deployment."
            )

        # 3. Evaluate Internal Routing Architecture (Decoupled from Scenario Enum Strings)
        force_multi_area = request.explicit_multi_area is True
        force_single_area = request.explicit_multi_area is False

        # Multi-area OSPF selection rule:
        # A. Single-site networks (sites_count == 1) remain Single-Area OSPF Area 0 regardless of subnet count,
        #    because subnet count alone does not create physical or functional routing boundaries or ABRs.
        # B. Multi-site distributed networks (sites_count >= 3) trigger Multi-Area OSPF for internal routing
        #    across all scenario types (Metro MAN, Global WAN, Custom), partitioning remote sites into regional areas.
        # C. Networks with 2 sites use multi-area only if subnets_count reaches the 50-subnet design heuristic.
        # D. When explicitly requested, multi-area is honored only if multiple sites exist to support ABR partitioning.
        if force_single_area:
            should_use_multi_area = False
        elif force_multi_area:
            if request.sites_count <= 1:
                should_use_multi_area = False
                warnings.append(
                    "Explicit multi-area OSPF requested for a single-site network. Without distinct physical sites, "
                    "inter-building distribution routing boundaries, or defined ABRs, the network operates within single backbone Area 0."
                )
            else:
                should_use_multi_area = True
        elif request.sites_count <= 1:
            should_use_multi_area = False
            if subnets_count >= cls.OSPF_SUBNET_BOUNDARY_THRESHOLD:
                assumptions.append(
                    f"Single-site network contains {subnets_count} subnets (at or above the project {cls.OSPF_SUBNET_BOUNDARY_THRESHOLD}-subnet heuristic). "
                    "However, because the network is located at a single physical site without distinct distribution routing boundaries or ABRs, "
                    "it remains configured as single-area OSPF Area 0. In enterprise OSPF engineering, subnet count alone does not mandate "
                    "multi-area partitioning without topological or administrative boundaries."
                )
        elif request.sites_count >= 3:
            # Consistent across all scenario types: 3+ distributed sites justify hierarchical multi-area OSPF
            should_use_multi_area = True
        elif subnets_count >= cls.OSPF_SUBNET_BOUNDARY_THRESHOLD:
            should_use_multi_area = True
        else:
            should_use_multi_area = False

        # 4. Construct Architecture Classification
        if requires_ebgp:
            architecture_type = RoutingArchitectureType.HYBRID_OSPF_EBGP
            primary_protocol = "OSPFv2 + eBGP"
            igp_protocol = "OSPFv2"
            egp_protocol = "eBGP"
        else:
            if should_use_multi_area:
                architecture_type = RoutingArchitectureType.MULTI_AREA_OSPF
                primary_protocol = "OSPFv2 (Multi-Area Hierarchical)"
            else:
                architecture_type = RoutingArchitectureType.SINGLE_AREA_OSPF
                primary_protocol = "OSPFv2 (Single Backbone Area 0)"
            igp_protocol = "OSPFv2"
            egp_protocol = None

        # 5. Build OSPF Area Design & Reconciled Router Identifiers
        ospf_areas: List[OSPFAreaDesign] = []
        site_names = [s.name for s in request.sites] if request.sites else [f"Site-{i+1}" for i in range(request.sites_count)]
        site_ids = [s.site_id.lower() for s in request.sites] if request.sites else [f"site-{i+1}" for i in range(request.sites_count)]

        if not should_use_multi_area:
            # Single-Area OSPF Design
            ospf_areas.append(
                OSPFAreaDesign(
                    area_id="0",
                    area_type=OSPFAreaType.BACKBONE,
                    description="OSPF Backbone Area 0 containing all internal core, distribution, and access routers.",
                    is_backbone=True,
                    assigned_sites=site_names,
                    abr_routers=[],
                    summary_routes=[],
                    rationale=(
                        f"Single backbone Area 0 is recommended for this network containing {subnets_count} subnets across {request.sites_count} site(s). "
                        "All routers participate in an identical Link-State Database (LSDB) within Area 0. "
                        "Without multiple distributed sites or inter-area boundaries, operating a single backbone eliminates "
                        "Area Border Router (ABR) configuration, virtual link requirements, and inter-area route leaking complexities."
                    ),
                )
            )
            summarization_strategy = (
                "No inter-area route summarization required within a single OSPF Area 0. "
                "All internal subnets are directly advertised as Type-1 (Router) and Type-2 (Network) LSAs. "
                "If external BGP transit is enabled, internal prefixes should be aggregated into a single supernet "
                "block at the ASBR edge before outbound advertisement."
            )
        else:
            # Multi-Area OSPF Design
            backbone_sites = [site_names[0]]
            abr_router_names: List[str] = []

            # Area 0 Backbone
            area_0 = OSPFAreaDesign(
                area_id="0",
                area_type=OSPFAreaType.BACKBONE,
                description="OSPF Backbone Area 0 providing transit between Area Border Routers (ABRs) and core routing facilities.",
                is_backbone=True,
                assigned_sites=backbone_sites,
                abr_routers=[],
                summary_routes=[],
                rationale=(
                    "Area 0 forms the central OSPF transit backbone. By OSPF design standards (RFC 2328), all non-backbone "
                    "areas must connect directly to Area 0 through Area Border Routers (ABRs) to prevent routing loops."
                ),
            )
            ospf_areas.append(area_0)

            # Assign non-backbone areas for remote sites
            for idx in range(1, len(site_names)):
                site_name = site_names[idx]
                s_id = site_ids[idx]
                area_id_num = idx
                area_id_str = str(area_id_num)

                # Reconciled deterministic ABR router ID matching topology engine device convention
                abr_name = f"rtr-{s_id}-edge"
                abr_router_names.append(abr_name)
                area_0.abr_routers.append(abr_name)

                ospf_areas.append(
                    OSPFAreaDesign(
                        area_id=area_id_str,
                        area_type=OSPFAreaType.STANDARD,
                        description=f"OSPF Standard Area {area_id_str} dedicated to {site_name}.",
                        is_backbone=False,
                        assigned_sites=[site_name],
                        abr_routers=[abr_name],
                        summary_routes=[],  # Never emit fabricated 10.X.0.0/16 prefixes!
                        rationale=(
                            f"Hierarchical segmentation of {site_name} into Area {area_id_str} confines local SPF "
                            f"recalculations to this region. Link flaps within {site_name} do not trigger SPF recalculations "
                            f"in Area 0 or adjacent areas, significantly reducing control-plane overhead."
                        ),
                    )
                )

            # Explicit advisory on summarization when IP allocation is absent
            assumptions.append(
                "Subnet allocation IP prefixes not provided in routing request; summary routes list returned empty to prevent "
                "fabricated prefix assumptions. Inter-area summarization requires contiguous VLSM address planning."
            )
            summarization_strategy = (
                "Inter-area route summarization should be configured at Area Border Routers (ABRs) using Type-3 Summary LSAs. "
                "Because specific contiguous IP subnet allocations were not supplied in this routing request, explicit summary prefixes "
                "are omitted. Once IP subnet blocks are allocated (e.g. from Phase 5 VLSM), configure each ABR to advertise the site's "
                "aggregate CIDR block into Area 0 to shield the backbone from intra-area topology churn."
            )

        # 6. Build BGP Design (if applicable)
        bgp_design: Optional[BGPDesign] = None
        routing_domains: List[RoutingDomain] = []

        routing_domains.append(
            RoutingDomain(
                domain_id="domain-internal-igp",
                name=f"Enterprise-Interior-OSPF (AS{local_asn or 'Private'})",
                protocol="OSPFv2",
                asn=local_asn,
                scope="internal_igp",
                description="Interior Gateway Protocol routing domain providing low-latency, loop-free internal reachability.",
            )
        )

        if requires_ebgp:
            bgp_neighbors: List[BGPNeighbor] = []

            for ext_as in request.external_autonomous_systems:
                bgp_neighbors.append(
                    BGPNeighbor(
                        peer_name=ext_as.name,
                        remote_asn=ext_as.asn,
                        peering_type=BGPPeerType.EBGP,
                        peer_ip=None,
                        description=f"External BGP transit peer to {ext_as.name} (ASN {ext_as.asn}) for {ext_as.peering_type}.",
                        route_policy="Inbound default route or full table acceptance with strict prefix-list filtering; outbound export of enterprise summary prefixes only.",
                    )
                )
                routing_domains.append(
                    RoutingDomain(
                        domain_id=f"domain-ext-as{ext_as.asn}",
                        name=f"External-Transit-{ext_as.name}-AS{ext_as.asn}",
                        protocol="eBGP",
                        asn=ext_as.asn,
                        scope="external_transit",
                        description=f"External autonomous system boundary with {ext_as.name}.",
                    )
                )

            if has_cloud:
                cloud_provider_name = request.cloud_provider or "Public Cloud Provider"
                cloud_asn = 64513
                if local_asn == cloud_asn:
                    cloud_asn = 64514

                has_cloud_peer = any("cloud" in n.peer_name.lower() or n.remote_asn == cloud_asn for n in bgp_neighbors)
                if not has_cloud_peer:
                    assumptions.append(
                        f"Cloud connectivity requested with {cloud_provider_name}; assigned illustrative placeholder private ASN {cloud_asn} "
                        f"(RFC 6996) for Cloud Virtual Private Gateway (VGW). This is an unconfirmed placeholder; production deployment "
                        f"requires verifying the actual customer and cloud provider assigned ASNs."
                    )
                    warnings.append(
                        f"Unconfirmed ASN placeholder: Cloud interconnect ({cloud_provider_name}) requires confirming production BGP peering parameters "
                        f"before deployment: Cloud Gateway ASN (placeholder {cloud_asn}), local enterprise ASN (placeholder {local_asn}), and /30 point-to-point transit interconnect."
                    )
                    bgp_neighbors.append(
                        BGPNeighbor(
                            peer_name=f"{cloud_provider_name} VPC Gateway",
                            remote_asn=cloud_asn,
                            peering_type=BGPPeerType.EBGP,
                            peer_ip=None,
                            description=f"Dedicated BGP peering to {cloud_provider_name} Virtual Private Cloud gateway for hybrid cloud transit.",
                            route_policy="Export internal enterprise summaries; import cloud VPC VPC-CIDR prefixes only. Reject all external transit prefixes.",
                        )
                    )
                    routing_domains.append(
                        RoutingDomain(
                            domain_id=f"domain-cloud-as{cloud_asn}",
                            name=f"Cloud-VPC-Peering-AS{cloud_asn}",
                            protocol="eBGP",
                            asn=cloud_asn,
                            scope="cloud_peering",
                            description=f"Hybrid cloud routing domain interconnecting {cloud_provider_name}.",
                        )
                    )

            bgp_design = BGPDesign(
                bgp_enabled=True,
                local_asn=local_asn,
                bgp_type="ebgp",
                neighbors=bgp_neighbors,
                redistribution_policy=(
                    "Mutual redistribution at Autonomous System Boundary Routers (ASBRs): "
                    "1. Internal OSPF routes are aggregated into a single supernet prefix before outbound eBGP advertisement. "
                    "2. External eBGP routes (or a negotiated default route 0.0.0.0/0) are injected into OSPF as Type-5 External LSAs. "
                    "3. Route tagging (e.g. tag 65001) applied to prevent two-way redistribution routing loops."
                ),
                rationale=(
                    f"eBGP is recommended because the network interconnects with external autonomous entities "
                    f"({len(bgp_neighbors)} peering sessions: {', '.join(n.peer_name for n in bgp_neighbors)}). "
                    "eBGP establishes explicit administrative policy boundaries, path-vector loop prevention via AS-Path, "
                    "and granular ingress/egress route filtering that link-state protocols cannot provide."
                ),
            )
        else:
            if request.sites_count > 1:
                assumptions.append(
                    f"Network spans {request.sites_count} physical sites under unified enterprise administration "
                    "without external transit or independent autonomous system boundaries. "
                    "Internal OSPF hierarchy is recommended; eBGP is not warranted."
                )

        # 7. Construct Qualified Technical Justifications (No Unsupported Absolute Performance Claims)
        technical_justification = cls._build_technical_justification(
            architecture_type=architecture_type,
            subnets_count=subnets_count,
            sites_count=request.sites_count,
            should_use_multi_area=should_use_multi_area,
            requires_ebgp=requires_ebgp,
            resiliency=request.resiliency_level,
        )

        dijkstra_link_state_explanation = cls._build_dijkstra_explanation(
            should_use_multi_area=should_use_multi_area,
            subnets_count=subnets_count,
        )

        return RoutingRecommendationResponse(
            architecture_type=architecture_type,
            primary_protocol=primary_protocol,
            interior_gateway_protocol=igp_protocol,
            exterior_gateway_protocol=egp_protocol,
            is_multi_area=should_use_multi_area,
            ospf_areas=ospf_areas,
            bgp_design=bgp_design,
            routing_domains=routing_domains,
            summarization_strategy=summarization_strategy,
            technical_justification=technical_justification,
            dijkstra_link_state_explanation=dijkstra_link_state_explanation,
            assumptions=assumptions,
            warnings=warnings,
        )

    @classmethod
    def _build_technical_justification(
        cls,
        architecture_type: RoutingArchitectureType,
        subnets_count: int,
        sites_count: int,
        should_use_multi_area: bool,
        requires_ebgp: bool,
        resiliency: Any,
    ) -> str:
        parts: List[str] = []

        if architecture_type == RoutingArchitectureType.SINGLE_AREA_OSPF:
            parts.append(
                f"Single-Area OSPF (Area 0) is recommended for this network containing {subnets_count} subnets across {sites_count} site(s). "
                "All routers maintain a single synchronized Link-State Database (LSDB). For networks with small site counts or contained campus "
                "perimeters, Dijkstra SPF calculation overhead remains modest on modern router control planes. "
                "A single-area design minimizes operational complexity by eliminating Area Border Router (ABR) configuration, virtual links, "
                "and inter-area routing policies."
            )
        elif architecture_type == RoutingArchitectureType.MULTI_AREA_OSPF:
            parts.append(
                f"Multi-Area OSPF is recommended due to the network scale ({subnets_count} subnets across {sites_count} distributed sites). "
                "Hierarchical OSPF partitions the network into a central backbone (Area 0) and isolated regional/site standard areas. "
                "This isolates topology churn: an interface flap in a branch area only triggers local SPF recalculations within that specific area, "
                "while Area Border Routers (ABRs) summarize routing information into Area 0, minimizing routing-table footprint across the enterprise."
            )
        elif architecture_type == RoutingArchitectureType.HYBRID_OSPF_EBGP:
            parts.append(
                f"A Hybrid OSPFv2 Interior Gateway Protocol (IGP) + eBGP Exterior Gateway Protocol (EGP) architecture is recommended. "
                f"Internal routing across the {sites_count} site(s) is handled via {'Multi-Area' if should_use_multi_area else 'Single-Area'} OSPF "
                "for rapid convergence, equal-cost multi-path (ECMP) load balancing, and dynamic neighbor adjacency. "
                "At the autonomous system perimeter, eBGP is deployed to exchange prefixes with external entities (ISPs, partner ASNs, or Cloud VPCs) "
                "using AS-Path loop prevention and policy-based route filtering."
            )

        if not requires_ebgp and sites_count > 1:
            parts.append(
                "Notice on BGP: eBGP is strictly reserved for routing between distinct Autonomous Systems. "
                f"Although this network spans {sites_count} physical sites, they operate within a single administrative authority. "
                "Deploying BGP internally without external multi-homing would introduce unnecessary administrative complexity without convergence benefits."
            )

        return " ".join(parts)

    @classmethod
    def _build_dijkstra_explanation(cls, should_use_multi_area: bool, subnets_count: int) -> str:
        base = (
            "OSPF is an open standard link-state routing protocol based on Dijkstra's Shortest Path First (SPF) algorithm (RFC 2328). "
            "Every router originates Link-State Advertisements (LSAs) describing its active interfaces, operational link costs, and neighbor adjacencies. "
            "These LSAs are flooded throughout the area via reliable Link-State Update (LSU) packets, ensuring every router within the area builds an "
            "identical Link-State Database (LSDB) representing the complete network topology graph. "
            "Each router independently places itself at the root of the tree and executes Dijkstra's algorithm to compute the shortest loop-free path "
            "to each destination prefix, populating the IP Routing Information Base (RIB) and Forwarding Information Base (FIB)."
        )

        area0_role = (
            "Role of Area 0: Area 0 (0.0.0.0) is the OSPF backbone area. In OSPF architecture, all non-backbone areas must connect directly to Area 0. "
            "Traffic between two non-backbone areas must always traverse Area 0 to prevent inter-area routing loops, forming a logical star topology of areas. "
            "Area Border Routers (ABRs) maintain separate LSDBs for Area 0 and each attached non-backbone area, translating intra-area Type-1 and Type-2 LSAs "
            "into Type-3 Summary LSAs."
        )

        if should_use_multi_area:
            scale_benefit = (
                f"For multi-site routing environments ({subnets_count} subnets), multi-area partitioning bounds Dijkstra computation time: OSPF SPF algorithm complexity is O(E + V log V), "
                "where V is routers and E is links. Segmenting sites into discrete areas keeps V and E small within each area, limiting SPF execution "
                "scope when local link state changes occur."
            )
        else:
            scale_benefit = (
                f"For contained networks ({subnets_count} subnets), total graph size is modest, meaning Dijkstra execution overhead is low "
                "on modern router control planes. Area 0 alone provides complete loop-free optimality without the need for area boundaries. "
                "Note that NetArchitect's 50-subnet threshold is an engineering design heuristic; in enterprise practice, OSPF area boundaries are primarily "
                "governed by topological failure domains, router scale, and administrative requirements rather than an absolute subnet count mandate."
            )

        return f"{base} {area0_role} {scale_benefit}"
