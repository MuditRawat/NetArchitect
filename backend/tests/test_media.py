import pytest
from pydantic import ValidationError
from fastapi.testclient import TestClient
from app.main import app
from app.engines.media_engine import PhysicalDistanceViolationError, PhysicalMediaEngine
from app.models.media import (
    EthernetStandard,
    LinkRole,
    MediaRecommendationRequest,
    PhysicalLinkInput,
    PhysicalMedium,
    RequestedMedium,
)

client = TestClient(app)


# ==============================================================================
# Automatic Selection Boundary Tests
# ==============================================================================

def test_exact_100m_recommends_cat6a():
    """At exactly 100.0 m (auto), Cat6a copper (10GBASE-T) must be recommended."""
    link = PhysicalLinkInput(
        link_id="link-100m",
        source="Access-SW1",
        destination="Workstation-Cluster",
        distance_m=100.0,
        link_role=LinkRole.ACCESS,
    )
    rec = PhysicalMediaEngine.recommend_link(link)
    assert rec.recommended_medium == PhysicalMedium.CAT6A
    assert rec.ethernet_standard == EthernetStandard.TEN_GBASE_T.value
    assert rec.transceiver is not None
    assert rec.transceiver.transceiver_type == "10GBASE-T RJ-45"
    assert rec.transceiver.wavelength_nm is None
    assert rec.transceiver.standard_reach_m == 100.0
    assert rec.selection_mode == "automatic"
    assert rec.is_explicit_request is False
    assert rec.request_honored is None
    assert rec.reach_supported is True


def test_just_above_100m_recommends_om4():
    """Just above 100.0 m (100.1 m, auto), OM4 multimode fiber (10GBASE-SR) must be recommended."""
    link = PhysicalLinkInput(
        link_id="link-100-1m",
        source="Dist-SW1",
        destination="Access-SW2",
        distance_m=100.1,
        link_role=LinkRole.DISTRIBUTION,
    )
    rec = PhysicalMediaEngine.recommend_link(link)
    assert rec.recommended_medium == PhysicalMedium.OM4
    assert rec.ethernet_standard == EthernetStandard.TEN_GBASE_SR.value
    assert rec.transceiver is not None
    assert rec.transceiver.transceiver_type == "10GBASE-SR SFP+"
    assert rec.transceiver.wavelength_nm == 850
    assert rec.transceiver.standard_reach_m == 400.0
    assert rec.reach_supported is True


def test_exact_400m_recommends_om4():
    """At exactly 400.0 m (auto), OM4 multimode fiber (10GBASE-SR) must be recommended."""
    link = PhysicalLinkInput(
        link_id="link-400m",
        source="Core-SW1",
        destination="Dist-BldgB",
        distance_m=400.0,
        link_role=LinkRole.DISTRIBUTION,
    )
    rec = PhysicalMediaEngine.recommend_link(link)
    assert rec.recommended_medium == PhysicalMedium.OM4
    assert rec.ethernet_standard == EthernetStandard.TEN_GBASE_SR.value
    assert rec.transceiver is not None
    assert rec.transceiver.transceiver_type == "10GBASE-SR SFP+"
    assert rec.transceiver.wavelength_nm == 850
    assert rec.transceiver.standard_reach_m == 400.0
    assert rec.reach_supported is True


def test_just_above_400m_recommends_os2_lr():
    """Just above 400.0 m (400.5 m, auto), OS2 single-mode fiber (10GBASE-LR) must be recommended."""
    link = PhysicalLinkInput(
        link_id="link-400-5m",
        source="Core-SW1",
        destination="Core-SW2",
        distance_m=400.5,
        link_role=LinkRole.CORE,
    )
    rec = PhysicalMediaEngine.recommend_link(link)
    assert rec.recommended_medium == PhysicalMedium.OS2
    assert rec.ethernet_standard == EthernetStandard.TEN_GBASE_LR.value
    assert rec.transceiver is not None
    assert rec.transceiver.transceiver_type == "10GBASE-LR SFP+"
    assert rec.transceiver.wavelength_nm == 1310
    assert rec.transceiver.standard_reach_m == 10000.0
    assert rec.reach_supported is True


def test_exact_10km_recommends_os2_lr():
    """At exactly 10,000.0 m (10 km, auto), OS2 with 10GBASE-LR (1310 nm) must be selected."""
    link = PhysicalLinkInput(
        link_id="link-exact-10km",
        source="Campus-Border",
        destination="Metro-POP",
        distance_m=10000.0,
        link_role=LinkRole.WAN,
    )
    rec = PhysicalMediaEngine.recommend_link(link)
    assert rec.recommended_medium == PhysicalMedium.OS2
    assert rec.ethernet_standard == EthernetStandard.TEN_GBASE_LR.value
    assert rec.transceiver is not None
    assert rec.transceiver.transceiver_type == "10GBASE-LR SFP+"
    assert rec.transceiver.standard_reach_m == 10000.0
    assert rec.reach_supported is True


def test_just_above_10km_recommends_os2_er():
    """Just above 10 km (10,000.1 m, auto), OS2 with 10GBASE-ER (1550 nm) must be selected."""
    link = PhysicalLinkInput(
        link_id="link-10000-1m",
        source="Campus-Border",
        destination="Metro-POP",
        distance_m=10000.1,
        link_role=LinkRole.WAN,
    )
    rec = PhysicalMediaEngine.recommend_link(link)
    assert rec.recommended_medium == PhysicalMedium.OS2
    assert rec.ethernet_standard == EthernetStandard.TEN_GBASE_ER.value
    assert rec.transceiver is not None
    assert rec.transceiver.transceiver_type == "10GBASE-ER SFP+"
    assert rec.transceiver.wavelength_nm == 1550
    assert rec.transceiver.standard_reach_m == 40000.0
    assert rec.reach_supported is True


def test_exact_40km_recommends_os2_er():
    """At exactly 40,000.0 m (40 km, auto), OS2 with 10GBASE-ER (1550 nm) must be selected and reach_supported is True."""
    link = PhysicalLinkInput(
        link_id="link-exact-40km",
        source="HQ-Gateway",
        destination="RemoteColo-1",
        distance_m=40000.0,
        link_role=LinkRole.WAN,
    )
    rec = PhysicalMediaEngine.recommend_link(link)
    assert rec.recommended_medium == PhysicalMedium.OS2
    assert rec.ethernet_standard == EthernetStandard.TEN_GBASE_ER.value
    assert rec.transceiver is not None
    assert rec.transceiver.transceiver_type == "10GBASE-ER SFP+"
    assert rec.reach_supported is True


def test_above_40km_unsupported_reach():
    """A link exceeding 40 km (e.g. 50 km) must return an unsupported-reach result, NOT a valid 10GBASE-ER."""
    link = PhysicalLinkInput(
        link_id="link-50km-unsupported",
        source="HQ-Gateway",
        destination="Continental-Office",
        distance_m=50000.0,
        link_role=LinkRole.WAN,
    )
    rec = PhysicalMediaEngine.recommend_link(link)
    assert rec.reach_supported is False
    assert rec.recommended_medium is None
    assert rec.ethernet_standard is None
    assert rec.transceiver is None
    assert any("exceeds the maximum 40.0 km reach" in w for w in rec.warnings)
    assert "Unsupported reach" in rec.optical_budget_status


def test_explicit_os2_above_40km_unsupported_reach():
    """Explicit OS2 request at 50,000 m must return an unsupported-reach result with request_honored=False."""
    link = PhysicalLinkInput(
        link_id="link-os2-50km",
        source="HQ-Gateway",
        destination="Regional-Branch",
        distance_m=50000.0,
        link_role=LinkRole.WAN,
        requested_medium=RequestedMedium.OS2,
    )
    rec = PhysicalMediaEngine.recommend_link(link)
    assert rec.reach_supported is False
    assert rec.requested_medium == RequestedMedium.OS2
    assert rec.selection_mode == "explicit"
    assert rec.is_explicit_request is True
    assert rec.request_honored is False
    assert rec.recommended_medium is None
    assert rec.ethernet_standard is None
    assert rec.transceiver is None
    assert any("exceeds the maximum 40.0 km reach" in w for w in rec.warnings)
    assert "Unsupported reach" in rec.optical_budget_status


# ==============================================================================
# Explicit Requested Medium Constraints Tests
# ==============================================================================

def test_explicit_copper_at_100m_honored():
    """Explicit Cat6a copper request at 100 m must be honored."""
    link = PhysicalLinkInput(
        link_id="link-copper-100",
        source="SW-Access",
        destination="AP-01",
        distance_m=100.0,
        requested_medium=RequestedMedium.CAT6A,
    )
    rec = PhysicalMediaEngine.recommend_link(link)
    assert rec.recommended_medium == PhysicalMedium.CAT6A
    assert rec.is_explicit_request is True
    assert rec.selection_mode == "explicit"
    assert rec.request_honored is True


def test_explicit_copper_above_100m_raises_violation():
    """Explicit Cat6a copper request above 100 m must raise PhysicalDistanceViolationError."""
    link = PhysicalLinkInput(
        link_id="link-copper-105",
        source="SW-Access",
        destination="Far-AP",
        distance_m=105.0,
        requested_medium=RequestedMedium.CAT6A,
    )
    with pytest.raises(PhysicalDistanceViolationError) as exc_info:
        PhysicalMediaEngine.recommend_link(link)
    assert exc_info.value.link_id == "link-copper-105"
    assert exc_info.value.distance_m == 105.0


def test_explicit_om4_short_distance_honored():
    """Explicit OM4 request at 50 m and 100 m must be honored as OM4, not replaced with Cat6a, and include advisory."""
    for dist in [50.0, 100.0]:
        link = PhysicalLinkInput(
            link_id=f"link-om4-{int(dist)}m",
            source="Switch-Core",
            destination="Switch-Dist",
            distance_m=dist,
            link_role=LinkRole.BACKBONE,
            requested_medium=RequestedMedium.OM4,
        )
        rec = PhysicalMediaEngine.recommend_link(link)
        assert rec.recommended_medium == PhysicalMedium.OM4
        assert rec.ethernet_standard == EthernetStandard.TEN_GBASE_SR.value
        assert rec.transceiver is not None
        assert rec.transceiver.transceiver_type == "10GBASE-SR SFP+"
        assert rec.is_explicit_request is True
        assert rec.selection_mode == "explicit"
        assert rec.request_honored is True
        # Verify advisory warning regarding copper cost-effectiveness under 100 m
        assert any("Cat6a copper is typically more cost-effective" in w for w in rec.warnings)


def test_explicit_om4_within_range_honored():
    """Explicit OM4 request at 200 m and 400 m must be honored."""
    for dist in [200.0, 400.0]:
        link = PhysicalLinkInput(
            link_id=f"link-om4-{int(dist)}m",
            source="Switch-Core",
            destination="Switch-Dist",
            distance_m=dist,
            requested_medium=RequestedMedium.OM4,
        )
        rec = PhysicalMediaEngine.recommend_link(link)
        assert rec.recommended_medium == PhysicalMedium.OM4
        assert rec.request_honored is True


def test_explicit_om4_above_400m_raises_violation():
    """Explicit OM4 request above 400 m (e.g. 450 m) must raise PhysicalDistanceViolationError."""
    link = PhysicalLinkInput(
        link_id="link-om4-invalid",
        source="Core-1",
        destination="Dist-Remote",
        distance_m=450.0,
        requested_medium=RequestedMedium.OM4,
    )
    with pytest.raises(PhysicalDistanceViolationError) as exc_info:
        PhysicalMediaEngine.recommend_link(link)
    assert exc_info.value.link_id == "link-om4-invalid"
    assert exc_info.value.distance_m == 450.0
    assert "exceeds the physical 400.0-metre modal bandwidth reach" in exc_info.value.message


def test_explicit_os2_short_and_medium_distances_honored():
    """Explicit OS2 request at 50 m, 200 m, 500 m, and 25 km must be honored as OS2, with advisories for short runs."""
    test_cases = [
        (50.0, "10GBASE-LR (IEEE 802.3ae, 1310 nm)"),
        (200.0, "10GBASE-LR (IEEE 802.3ae, 1310 nm)"),
        (500.0, "10GBASE-LR (IEEE 802.3ae, 1310 nm)"),
        (25000.0, "10GBASE-ER (IEEE 802.3ae, 1550 nm)"),
    ]
    for dist, expected_std in test_cases:
        link = PhysicalLinkInput(
            link_id=f"link-os2-{int(dist)}m",
            source="Node-A",
            destination="Node-B",
            distance_m=dist,
            link_role=LinkRole.CORE,
            requested_medium=RequestedMedium.OS2,
        )
        rec = PhysicalMediaEngine.recommend_link(link)
        assert rec.recommended_medium == PhysicalMedium.OS2
        assert rec.ethernet_standard == expected_std
        assert rec.is_explicit_request is True
        assert rec.selection_mode == "explicit"
        assert rec.request_honored is True

        # Assert advisory warnings for short distances
        if dist <= 100.0:
            assert any("more cost-effective for runs under 100 m" in w for w in rec.warnings)
        elif dist <= 400.0:
            assert any("OM4 multimode fiber with lower-cost 850 nm VCSEL optics is typically standard" in w for w in rec.warnings)


# ==============================================================================
# Input Validation & Pydantic Edge Cases
# ==============================================================================

def test_reject_zero_distance():
    with pytest.raises(ValidationError):
        PhysicalLinkInput(link_id="l0", source="A", destination="B", distance_m=0.0)


def test_reject_negative_distance():
    with pytest.raises(ValidationError):
        PhysicalLinkInput(link_id="lneg", source="A", destination="B", distance_m=-10.0)


def test_reject_boolean_distance():
    with pytest.raises(ValidationError):
        PhysicalLinkInput(link_id="lbool", source="A", destination="B", distance_m=True)  # type: ignore


def test_reject_nan_and_inf_distance():
    with pytest.raises(ValidationError):
        PhysicalLinkInput(link_id="lnan", source="A", destination="B", distance_m=float("nan"))
    with pytest.raises(ValidationError):
        PhysicalLinkInput(link_id="linf", source="A", destination="B", distance_m=float("inf"))


def test_reject_blank_identifiers():
    with pytest.raises(ValidationError):
        PhysicalLinkInput(link_id="   ", source="A", destination="B", distance_m=50.0)
    with pytest.raises(ValidationError):
        PhysicalLinkInput(link_id="l1", source="", destination="B", distance_m=50.0)
    with pytest.raises(ValidationError):
        PhysicalLinkInput(link_id="l1", source="A", destination="   ", distance_m=50.0)


def test_reject_empty_link_collection():
    """An empty links array must be rejected with ValidationError / 422."""
    with pytest.raises(ValidationError):
        MediaRecommendationRequest(links=[])


def test_reject_invalid_link_role():
    with pytest.raises(ValidationError):
        PhysicalLinkInput(link_id="l1", source="A", destination="B", distance_m=50.0, link_role="invalid_role")  # type: ignore


def test_link_role_backbone_accepted():
    """LinkRole.BACKBONE must be a valid, accepted link role."""
    link = PhysicalLinkInput(
        link_id="link-bb",
        source="Core1",
        destination="Core2",
        distance_m=200.0,
        link_role=LinkRole.BACKBONE,
    )
    assert link.link_role == LinkRole.BACKBONE
    rec = PhysicalMediaEngine.recommend_link(link)
    assert rec.link_role == LinkRole.BACKBONE


def test_reject_duplicate_link_ids():
    links = [
        PhysicalLinkInput(link_id="dup-link", source="A", destination="B", distance_m=50.0),
        PhysicalLinkInput(link_id="DUP-LINK", source="C", destination="D", distance_m=200.0),
    ]
    with pytest.raises(ValidationError):
        MediaRecommendationRequest(links=links)


def test_reject_unexpected_fields():
    with pytest.raises(ValidationError):
        PhysicalLinkInput.model_validate({
            "link_id": "l1",
            "source": "A",
            "destination": "B",
            "distance_m": 50.0,
            "disallowed_extra_field": 123,
        })


# ==============================================================================
# Multi-Link Independence Tests
# ==============================================================================

def test_mixed_multi_link_independent_recommendations():
    """Batch containing explicit Cat6a, explicit OM4, explicit OS2, and auto links evaluated independently."""
    req = MediaRecommendationRequest(
        links=[
            PhysicalLinkInput(link_id="l-auto-copper", source="A", destination="B", distance_m=70.0),
            PhysicalLinkInput(link_id="l-explicit-om4", source="C", destination="D", distance_m=80.0, requested_medium=RequestedMedium.OM4),
            PhysicalLinkInput(link_id="l-explicit-os2", source="E", destination="F", distance_m=300.0, requested_medium=RequestedMedium.OS2),
            PhysicalLinkInput(link_id="l-auto-er", source="G", destination="H", distance_m=15000.0),
            PhysicalLinkInput(link_id="l-unsupported", source="I", destination="J", distance_m=60000.0),
        ]
    )
    res = PhysicalMediaEngine.recommend_all(req)
    assert res.total_links == 5
    rec_by_id = {r.link_id: r for r in res.recommendations}

    assert rec_by_id["l-auto-copper"].recommended_medium == PhysicalMedium.CAT6A
    assert rec_by_id["l-auto-copper"].selection_mode == "automatic"

    assert rec_by_id["l-explicit-om4"].recommended_medium == PhysicalMedium.OM4
    assert rec_by_id["l-explicit-om4"].selection_mode == "explicit"
    assert rec_by_id["l-explicit-om4"].request_honored is True

    assert rec_by_id["l-explicit-os2"].recommended_medium == PhysicalMedium.OS2
    assert rec_by_id["l-explicit-os2"].selection_mode == "explicit"
    assert rec_by_id["l-explicit-os2"].request_honored is True

    assert rec_by_id["l-auto-er"].recommended_medium == PhysicalMedium.OS2
    assert rec_by_id["l-auto-er"].transceiver is not None
    assert rec_by_id["l-auto-er"].transceiver.transceiver_type == "10GBASE-ER SFP+"

    assert rec_by_id["l-unsupported"].reach_supported is False
    assert rec_by_id["l-unsupported"].recommended_medium is None


# ==============================================================================
# FastAPI API Endpoint Tests
# ==============================================================================

def test_api_media_recommend_success():
    payload = {
        "links": [
            {
                "link_id": "api-link-1",
                "source": "SW1",
                "destination": "PC1",
                "distance_m": 45.0,
                "link_role": "access",
            },
            {
                "link_id": "api-link-2",
                "source": "SW1",
                "destination": "SW2",
                "distance_m": 80.0,
                "link_role": "backbone",
                "requested_medium": "om4",
            },
        ]
    }
    response = client.post("/api/media/recommend", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["total_links"] == 2
    assert data["recommendations"][0]["recommended_medium"] == "Cat6a copper"
    assert data["recommendations"][0]["selection_mode"] == "automatic"
    assert data["recommendations"][1]["recommended_medium"] == "OM4 multimode fiber"
    assert data["recommendations"][1]["selection_mode"] == "explicit"
    assert data["recommendations"][1]["request_honored"] is True


def test_api_media_recommend_copper_violation_400():
    payload = {
        "links": [
            {
                "link_id": "api-bad-copper",
                "source": "SW1",
                "destination": "FarAP",
                "distance_m": 125.0,
                "requested_medium": "cat6a",
            }
        ]
    }
    response = client.post("/api/media/recommend", json=payload)
    assert response.status_code == 400
    detail = response.json()["detail"]
    assert detail["error_type"] == "PhysicalDistanceViolationError"
    assert detail["link_id"] == "api-bad-copper"
    assert detail["distance_m"] == 125.0


def test_api_media_recommend_om4_violation_400():
    payload = {
        "links": [
            {
                "link_id": "api-bad-om4",
                "source": "BldgA",
                "destination": "BldgB",
                "distance_m": 500.0,
                "requested_medium": "om4",
            }
        ]
    }
    response = client.post("/api/media/recommend", json=payload)
    assert response.status_code == 400
    detail = response.json()["detail"]
    assert detail["error_type"] == "PhysicalDistanceViolationError"
    assert detail["link_id"] == "api-bad-om4"
    assert "400.0-metre modal bandwidth reach" in detail["message"]


def test_api_media_empty_links_rejected_422():
    response = client.post("/api/media/recommend", json={"links": []})
    assert response.status_code == 422


def test_api_media_rules_endpoint():
    response = client.get("/api/media/rules")
    assert response.status_code == 200
    data = response.json()
    assert "rules" in data
    assert len(data["rules"]) == 4
