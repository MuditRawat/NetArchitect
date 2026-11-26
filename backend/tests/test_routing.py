import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.engines.routing_engine import (
    DisconnectedAreaError,
    InvalidRoutingConfigurationError,
    RoutingEngine,
)
from app.engines.topology_engine import TopologyEngine
from app.models.routing import (
    ExternalASInput,
    RoutingArchitectureType,
    RoutingRecommendationRequest,
    SiteRoutingInput,
)
from app.models.scenario import ResiliencyLevel, ScenarioType
from app.models.topology import SiteTopologyInput, TopologyRecommendationRequest

client = TestClient(app)


# =============================================================================
# 1. Single-Site OSPF Heuristics & Degeneracy Fixes (Req 1, 2, 3, 9, 10)
# =============================================================================

def test_single_site_49_subnets_single_area():
    """1. One site, 49 subnets -> single-area OSPF."""
    req = RoutingRecommendationRequest(
        network_name="Single-Site-49",
        scenario_type=ScenarioType.CAMPUS_LAN,
        sites_count=1,
        subnets_count=49,
    )
    res = RoutingEngine.recommend(req)
    assert res.architecture_type == RoutingArchitectureType.SINGLE_AREA_OSPF
    assert res.is_multi_area is False
    assert len(res.ospf_areas) == 1
    assert res.ospf_areas[0].area_id == "0"
    assert res.ospf_areas[0].abr_routers == []
    assert res.ospf_areas[0].summary_routes == []


def test_single_site_50_subnets_single_area_with_heuristic_advisory():
    """2. One site, 50 subnets -> single-area OSPF with heuristic advisory."""
    req = RoutingRecommendationRequest(
        network_name="Single-Site-50",
        scenario_type=ScenarioType.CAMPUS_LAN,
        sites_count=1,
        subnets_count=50,
    )
    res = RoutingEngine.recommend(req)
    assert res.architecture_type == RoutingArchitectureType.SINGLE_AREA_OSPF
    assert res.is_multi_area is False
    assert len(res.ospf_areas) == 1
    assert res.ospf_areas[0].area_id == "0"
    assert res.ospf_areas[0].abr_routers == []
    assert res.ospf_areas[0].summary_routes == []
    # Must contain explicit advisory explaining subnet count alone does not mandate multi-area
    assert any("heuristic" in a and "single physical site" in a for a in res.assumptions)


def test_single_site_100_subnets_single_area_with_heuristic_advisory():
    """3. One site, 100 subnets -> single-area OSPF with heuristic advisory."""
    req = RoutingRecommendationRequest(
        network_name="Single-Site-100",
        scenario_type=ScenarioType.CAMPUS_LAN,
        sites_count=1,
        subnets_count=100,
    )
    res = RoutingEngine.recommend(req)
    assert res.architecture_type == RoutingArchitectureType.SINGLE_AREA_OSPF
    assert res.is_multi_area is False
    assert len(res.ospf_areas) == 1
    assert res.ospf_areas[0].area_id == "0"
    assert res.ospf_areas[0].abr_routers == []
    assert res.ospf_areas[0].summary_routes == []
    assert any("heuristic" in a and "single physical site" in a for a in res.assumptions)


def test_single_site_output_does_not_claim_abrs_or_summary_routes():
    """9. Single-site output must not claim ABRs or summary routes without sufficient information."""
    req = RoutingRecommendationRequest(
        network_name="Single-Site-Check",
        scenario_type=ScenarioType.CUSTOM,
        sites_count=1,
        subnets_count=60,
    )
    res = RoutingEngine.recommend(req)
    assert res.is_multi_area is False
    for area in res.ospf_areas:
        assert area.abr_routers == []
        assert area.summary_routes == []


def test_summary_routes_never_contain_fabricated_prefixes():
    """10. Summary routes must never contain fabricated prefixes."""
    req = RoutingRecommendationRequest(
        network_name="Multi-Site-Summary-Check",
        scenario_type=ScenarioType.GLOBAL_WAN,
        sites_count=4,
        subnets_count=80,
    )
    res = RoutingEngine.recommend(req)
    assert res.is_multi_area is True
    # Every area's summary_routes must be empty list, not arbitrary 10.X.0.0/16
    for area in res.ospf_areas:
        assert area.summary_routes == []
        assert not any("10." in r for r in area.summary_routes)
    # Assumption must state summary routes omitted to prevent fabrication
    assert any("prevent fabricated prefix assumptions" in a for a in res.assumptions)


# =============================================================================
# 2. Scenario-Enum Independence & Equivalence (Req 4, 5, 6, 7, 8)
# =============================================================================

def test_three_sites_24_subnets_metro_man_triggers_multi_area():
    """4. Three sites, 24 subnets, Metro -> multi-area OSPF."""
    req = RoutingRecommendationRequest(
        network_name="Metro-3Sites-24Subnets",
        scenario_type=ScenarioType.METRO_MAN,
        sites_count=3,
        subnets_count=24,
    )
    res = RoutingEngine.recommend(req)
    assert res.architecture_type == RoutingArchitectureType.MULTI_AREA_OSPF
    assert res.is_multi_area is True
    assert len(res.ospf_areas) == 3


def test_three_sites_24_subnets_custom_matches_metro():
    """5. Three sites, 24 subnets, Custom -> same architecture as equivalent Metro input."""
    req_metro = RoutingRecommendationRequest(
        network_name="Metro-3Sites",
        scenario_type=ScenarioType.METRO_MAN,
        sites_count=3,
        subnets_count=24,
    )
    req_custom = RoutingRecommendationRequest(
        network_name="Custom-3Sites",
        scenario_type=ScenarioType.CUSTOM,
        sites_count=3,
        subnets_count=24,
    )
    res_metro = RoutingEngine.recommend(req_metro)
    res_custom = RoutingEngine.recommend(req_custom)
    assert res_custom.architecture_type == res_metro.architecture_type
    assert res_custom.is_multi_area == res_metro.is_multi_area == True
    assert len(res_custom.ospf_areas) == len(res_metro.ospf_areas) == 3


def test_three_sites_24_subnets_global_matches_metro_and_custom():
    """6. Three sites, 24 subnets, Global -> same architecture as equivalent Metro/Custom input."""
    req_global = RoutingRecommendationRequest(
        network_name="Global-3Sites",
        scenario_type=ScenarioType.GLOBAL_WAN,
        sites_count=3,
        subnets_count=24,
    )
    req_custom = RoutingRecommendationRequest(
        network_name="Custom-3Sites",
        scenario_type=ScenarioType.CUSTOM,
        sites_count=3,
        subnets_count=24,
    )
    res_global = RoutingEngine.recommend(req_global)
    res_custom = RoutingEngine.recommend(req_custom)
    assert res_global.architecture_type == res_custom.architecture_type == RoutingArchitectureType.MULTI_AREA_OSPF
    assert res_global.is_multi_area == res_custom.is_multi_area == True


def test_five_sites_24_subnets_custom_triggers_multi_area():
    """7. Five sites, 24 subnets, Custom -> multi-area OSPF."""
    req = RoutingRecommendationRequest(
        network_name="Custom-5Sites-24Subnets",
        scenario_type=ScenarioType.CUSTOM,
        sites_count=5,
        subnets_count=24,
    )
    res = RoutingEngine.recommend(req)
    assert res.architecture_type == RoutingArchitectureType.MULTI_AREA_OSPF
    assert res.is_multi_area is True
    assert len(res.ospf_areas) == 5


def test_three_sites_60_subnets_metro_triggers_multi_area():
    """8. Three sites, 60 subnets, Metro -> multi-area OSPF."""
    req = RoutingRecommendationRequest(
        network_name="Metro-3Sites-60Subnets",
        scenario_type=ScenarioType.METRO_MAN,
        sites_count=3,
        subnets_count=60,
    )
    res = RoutingEngine.recommend(req)
    assert res.architecture_type == RoutingArchitectureType.MULTI_AREA_OSPF
    assert res.is_multi_area is True
    assert len(res.ospf_areas) == 3


# =============================================================================
# 3. ABR-to-Topology Consistency & Cloud ASN Unconfirmed Status (Req 11, 12)
# =============================================================================

def test_abr_references_correspond_to_generated_topology_routers():
    """11. ABR references must correspond to generated topology routers when the two outputs are compatible."""
    routing_req = RoutingRecommendationRequest(
        network_name="ABR-Consistency-Test",
        scenario_type=ScenarioType.CUSTOM,
        sites_count=3,
        subnets_count=30,
        sites=[
            SiteRoutingInput(site_id="hq", name="Headquarters", role="headquarters"),
            SiteRoutingInput(site_id="branch1", name="Branch-1", role="branch"),
            SiteRoutingInput(site_id="branch2", name="Branch-2", role="branch"),
        ],
    )
    top_req = TopologyRecommendationRequest(
        network_name="ABR-Consistency-Test",
        scenario_type=ScenarioType.CUSTOM,
        sites_count=3,
        sites=[
            SiteTopologyInput(site_id="hq", name="Headquarters", role="headquarters"),
            SiteTopologyInput(site_id="branch1", name="Branch-1", role="branch"),
            SiteTopologyInput(site_id="branch2", name="Branch-2", role="branch"),
        ],
    )
    res_routing = RoutingEngine.recommend(routing_req)
    res_top = TopologyEngine.recommend(top_req)

    # Collect all router IDs from topology nodes
    top_node_ids = {n.node_id for n in res_top.logical_nodes}

    # Every ABR listed in routing OSPF areas must exist in the topology graph!
    for area in res_routing.ospf_areas:
        for abr in area.abr_routers:
            assert abr in top_node_ids, f"ABR '{abr}' from Area {area.area_id} does not exist in topology nodes {top_node_ids}"


def test_cloud_asn_placeholders_visibly_unconfirmed():
    """12. Cloud ASN placeholders must remain visibly unconfirmed."""
    req = RoutingRecommendationRequest(
        network_name="Cloud-Unconfirmed-ASN",
        scenario_type=ScenarioType.CUSTOM,
        sites_count=2,
        has_cloud_connectivity=True,
        cloud_provider="AWS",
    )
    res = RoutingEngine.recommend(req)
    assert res.bgp_design is not None
    assert res.bgp_design.bgp_enabled is True
    # Assumptions must explicitly state the ASN is an unconfirmed illustrative placeholder
    assert any("illustrative placeholder private ASN" in a for a in res.assumptions)
    assert any("must be confirmed" in a.lower() or "unconfirmed" in a.lower() for a in res.assumptions)
    # Warning must highlight unconfirmed ASN placeholder
    assert any("Unconfirmed ASN placeholder" in w for w in res.warnings)


# =============================================================================
# 4. Standard Validation & API Suite Regressions
# =============================================================================

def test_api_routing_recommend_success():
    payload = {
        "network_name": "API-Test-Campus",
        "scenario_type": "campus_lan",
        "sites_count": 3,
        "subnets_count": 16,
    }
    response = client.post("/api/routing/recommend", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["architecture_type"] == "multi_area_ospf"
    assert len(data["ospf_areas"]) == 3


def test_api_routing_rules_endpoint():
    response = client.get("/api/routing/rules")
    assert response.status_code == 200
    data = response.json()
    assert "heuristic" in data["criteria"]["single_area_ospf"]["subnet_threshold"]
    assert "heuristic" in data["criteria"]["multi_area_ospf"]["subnet_threshold"]


def test_reject_asn_zero():
    with pytest.raises(ValueError, match="ASN 0 is reserved"):
        ExternalASInput(asn=0, name="Invalid-Zero-ASN")


def test_reject_duplicate_external_asns():
    with pytest.raises(ValueError, match="Duplicate external ASN detected"):
        RoutingRecommendationRequest(
            network_name="Dup-ASN",
            scenario_type=ScenarioType.CUSTOM,
            sites_count=2,
            external_autonomous_systems=[
                ExternalASInput(asn=65100, name="ISP-1"),
                ExternalASInput(asn=65100, name="ISP-2"),
            ],
        )


def test_disconnected_area_error_handling():
    with pytest.raises(DisconnectedAreaError) as exc_info:
        raise DisconnectedAreaError(area_id="25")
    assert "OSPF Area 25 is disconnected from Area 0 backbone" in str(exc_info.value)
    assert exc_info.value.area_id == "25"


def test_ebgp_with_external_autonomous_systems():
    request = RoutingRecommendationRequest(
        network_name="Global-Logistics",
        scenario_type=ScenarioType.GLOBAL_WAN,
        sites_count=4,
        subnets_count=100,
        local_asn=65001,
        external_autonomous_systems=[
            ExternalASInput(asn=7018, name="Tier-1-Transit-ISP", peering_type="isp_transit"),
            ExternalASInput(asn=65100, name="Partner-Logistics-AS", peering_type="partner_extranet"),
        ],
    )
    result = RoutingEngine.recommend(request)

    assert result.architecture_type == RoutingArchitectureType.HYBRID_OSPF_EBGP
    assert result.exterior_gateway_protocol == "eBGP"
    assert result.interior_gateway_protocol == "OSPFv2"
    assert result.bgp_design is not None
    assert result.bgp_design.bgp_enabled is True
    assert result.bgp_design.local_asn == 65001
    assert len(result.bgp_design.neighbors) == 2

    peer_asns = {n.remote_asn for n in result.bgp_design.neighbors}
    assert 7018 in peer_asns
    assert 65100 in peer_asns

    for neighbor in result.bgp_design.neighbors:
        assert neighbor.peering_type.value == "ebgp"
        assert neighbor.remote_asn != 65001

    assert len(result.routing_domains) == 3


def test_multiple_sites_without_external_as_does_not_select_ebgp():
    request = RoutingRecommendationRequest(
        network_name="Multi-Site-Internal",
        scenario_type=ScenarioType.METRO_MAN,
        sites_count=3,
        subnets_count=24,
    )
    result = RoutingEngine.recommend(request)

    assert result.architecture_type in (RoutingArchitectureType.SINGLE_AREA_OSPF, RoutingArchitectureType.MULTI_AREA_OSPF)
    assert result.exterior_gateway_protocol is None
    assert result.bgp_design is None
    assert any("unified enterprise administration" in a or "internal" in a for a in result.assumptions)


def test_reject_negative_asn():
    with pytest.raises(ValueError, match="at least 1"):
        ExternalASInput(asn=-65000, name="Negative-ASN")


def test_reject_boolean_asn():
    with pytest.raises(ValueError, match="must be an integer, not a boolean"):
        ExternalASInput(asn=True, name="Boolean-ASN")


def test_reject_asn_above_ceiling():
    with pytest.raises(ValueError, match="cannot exceed 4,294,967,294"):
        ExternalASInput(asn=5_000_000_000, name="Huge-ASN")


def test_reject_external_asn_matching_local_asn():
    with pytest.raises(ValueError, match="External ASN 65001 matches local_asn 65001"):
        RoutingRecommendationRequest(
            network_name="Same-ASN",
            scenario_type=ScenarioType.CUSTOM,
            sites_count=2,
            local_asn=65001,
            external_autonomous_systems=[
                ExternalASInput(asn=65001, name="Conflicting-AS"),
            ],
        )


def test_reject_duplicate_site_ids():
    with pytest.raises(ValueError, match="Duplicate site_id detected"):
        RoutingRecommendationRequest(
            network_name="Dup-Site",
            scenario_type=ScenarioType.CUSTOM,
            sites_count=2,
            sites=[
                SiteRoutingInput(site_id="site-1", name="HQ"),
                SiteRoutingInput(site_id="SITE-1", name="Branch"),
            ],
        )


def test_reject_boolean_sites_count():
    with pytest.raises(ValueError, match="must be an integer, not a boolean"):
        RoutingRecommendationRequest(
            network_name="Bool-Site",
            scenario_type=ScenarioType.CAMPUS_LAN,
            sites_count=True,
        )


def test_reject_unexpected_fields():
    with pytest.raises(ValueError, match="Extra inputs are not permitted"):
        RoutingRecommendationRequest(
            network_name="Extra-Field",
            scenario_type=ScenarioType.CAMPUS_LAN,
            sites_count=2,
            unexpected_field=123,
        )


def test_api_routing_validation_error_422():
    payload = {
        "network_name": "Invalid-Payload",
        "scenario_type": "campus_lan",
    }
    response = client.post("/api/routing/recommend", json=payload)
    assert response.status_code == 422
