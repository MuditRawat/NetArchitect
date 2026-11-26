import math
import pytest
from pydantic import ValidationError
from fastapi.testclient import TestClient
from app.main import app
from app.engines.scenario_catalog import ScenarioCatalog
from app.models.scenario import ScenarioType, ResiliencyLevel, ValidationStatus, NetworkInputRequest

client = TestClient(app)


def test_list_scenarios_returns_all_presets():
    response = client.get("/api/scenarios")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 3
    ids = [item["id"] for item in data]
    assert "campus_lan" in ids
    assert "metro_man" in ids
    assert "global_wan" in ids


def test_get_scenario_by_id_success():
    response = client.get("/api/scenarios/campus_lan")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "campus_lan"
    assert data["title"] == "Campus LAN"
    assert data["sites_count"] == 3
    assert data["endpoints_count"] == 1600
    assert "OM4/MMF" in data["networking_focus"]

    # Also test dash normalization
    response_dash = client.get("/api/scenarios/campus-lan")
    assert response_dash.status_code == 200
    assert response_dash.json()["id"] == "campus_lan"


def test_get_scenario_by_id_not_found():
    response = client.get("/api/scenarios/non_existent_scenario")
    assert response.status_code == 404
    assert "was not found" in response.json()["detail"]


def test_get_scenario_schema():
    response = client.get("/api/scenarios/schema")
    assert response.status_code == 200
    data = response.json()
    assert "supported_scenario_types" in data
    assert "campus_lan" in data["supported_scenario_types"]
    assert "custom" in data["supported_scenario_types"]
    assert "supported_resiliency_levels" in data
    assert len(data["fields"]) >= 10

    field_names = [f["field_name"] for f in data["fields"]]
    assert "sites_count" in field_names
    assert "endpoints_count" in field_names
    assert "required_bandwidth_mbps" in field_names


def test_validate_campus_lan_valid():
    payload = {
        "scenario_type": "campus_lan",
        "network_name": "Main University Campus",
        "sites_count": 3,
        "endpoints_count": 1600,
        "max_link_distance_m": 350.0,
        "resiliency_level": "high",
    }
    response = client.post("/api/scenarios/validate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["is_valid"] is True
    assert data["validation_status"] == ValidationStatus.VALID.value
    assert len(data["errors"]) == 0
    assert "sites_count" in data["specified_parameters"]
    assert "users_count" in data["unspecified_parameters"]


def test_validate_campus_lan_invalid_endpoints():
    payload = {
        "scenario_type": "campus_lan",
        "network_name": "Invalid Campus",
        "sites_count": 3,
        "endpoints_count": 500,  # Must be 1600 for official preset
    }
    response = client.post("/api/scenarios/validate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["is_valid"] is False
    assert data["validation_status"] == ValidationStatus.INVALID.value
    assert any("Campus LAN specification requires exactly 1,600 endpoints" in err for err in data["errors"])
    assert "endpoints_count" in data["field_errors"]


def test_validate_campus_lan_invalid_sites():
    payload = {
        "scenario_type": "campus_lan",
        "network_name": "Invalid Campus",
        "sites_count": 2,  # Must be 3
        "endpoints_count": 1600,
    }
    response = client.post("/api/scenarios/validate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["is_valid"] is False
    assert any("Campus LAN specification requires exactly 3 buildings" in err for err in data["errors"])


def test_validate_metro_man_valid():
    payload = {
        "scenario_type": "metro_man",
        "network_name": "FinTech Regional Hub",
        "sites_count": 3,
        "endpoints_count": 450,
        "users_count": 450,
        "max_link_distance_m": 25000.0,
        "required_bandwidth_mbps": 10000.0,
        "resiliency_level": "mission_critical",
        "redundancy_requirements": "Dual-homed EVPL carrier optical loops",
    }
    response = client.post("/api/scenarios/validate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["is_valid"] is True
    assert data["validation_status"] == ValidationStatus.VALID.value
    assert len(data["errors"]) == 0


def test_validate_metro_man_invalid_users():
    payload = {
        "scenario_type": "metro_man",
        "network_name": "FinTech Hub",
        "sites_count": 3,
        "endpoints_count": 450,
        "users_count": 100,  # Must be 450
    }
    response = client.post("/api/scenarios/validate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["is_valid"] is False
    assert any("Metro MAN specification requires exactly 450 users" in err for err in data["errors"])


def test_validate_global_wan_valid():
    payload = {
        "scenario_type": "global_wan",
        "network_name": "International Logistics Spine",
        "sites_count": 5,
        "endpoints_count": 2000,
        "resiliency_level": "high",
    }
    response = client.post("/api/scenarios/validate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["is_valid"] is True
    assert data["validation_status"] == ValidationStatus.VALID.value
    assert data["normalized_parameters"]["sites_count"] == 5


def test_validate_global_wan_invalid_sites():
    payload = {
        "scenario_type": "global_wan",
        "network_name": "International WAN",
        "sites_count": 4,  # Must be 5 (4 cities + cloud VPC)
        "endpoints_count": 2000,
    }
    response = client.post("/api/scenarios/validate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["is_valid"] is False
    assert any("Global WAN specification requires exactly 5 sites" in err for err in data["errors"])


def test_validate_custom_scenario_valid():
    payload = {
        "scenario_type": "custom",
        "network_name": "Regional Hospital Network",
        "sites_count": 2,
        "endpoints_count": 750,
        "users_count": 500,
        "max_link_distance_m": 85.0,
        "required_bandwidth_mbps": 1000.0,
        "resiliency_level": "high",
        "descriptive_requirements": ["VoIP QoS priority", "Radiology PACS VLAN"],
    }
    response = client.post("/api/scenarios/validate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["is_valid"] is True
    assert data["validation_status"] == ValidationStatus.VALID.value
    assert data["scenario_type"] == "custom"
    assert "Radiology PACS VLAN" in data["normalized_parameters"]["descriptive_requirements"]


def test_validate_custom_scenario_warnings():
    # Long link distance > 100m on custom triggers fiber warning
    payload = {
        "scenario_type": "custom",
        "network_name": "Warehouse Link",
        "sites_count": 1,
        "endpoints_count": 6000,  # High single-site device volume warning
        "max_link_distance_m": 450.0,  # Exceeds 100m UTP warning
        "resiliency_level": "mission_critical",  # Mission critical without redundancy note warning
    }
    response = client.post("/api/scenarios/validate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["is_valid"] is True
    assert data["validation_status"] == ValidationStatus.VALID_WITH_WARNINGS.value
    assert len(data["warnings"]) >= 2
    assert len(data["errors"]) == 0


def test_validate_negative_endpoints_rejected():
    payload = {
        "scenario_type": "custom",
        "network_name": "Invalid Endpoints",
        "sites_count": 2,
        "endpoints_count": -10,
    }
    response = client.post("/api/scenarios/validate", json=payload)
    # Pydantic schema validation rejects negative values with 422
    assert response.status_code == 422


def test_validate_zero_sites_rejected():
    payload = {
        "scenario_type": "custom",
        "network_name": "Zero Sites",
        "sites_count": 0,
        "endpoints_count": 100,
    }
    response = client.post("/api/scenarios/validate", json=payload)
    assert response.status_code == 422


def test_validate_negative_distance_rejected():
    payload = {
        "scenario_type": "custom",
        "network_name": "Negative Distance",
        "sites_count": 1,
        "endpoints_count": 10,
        "max_link_distance_m": -50.0,
    }
    response = client.post("/api/scenarios/validate", json=payload)
    assert response.status_code == 422


def test_validate_negative_bandwidth_rejected():
    payload = {
        "scenario_type": "custom",
        "network_name": "Negative Bandwidth",
        "sites_count": 1,
        "endpoints_count": 10,
        "required_bandwidth_mbps": -100.0,
    }
    response = client.post("/api/scenarios/validate", json=payload)
    assert response.status_code == 422


def test_validate_zero_bandwidth_rejected():
    payload = {
        "scenario_type": "custom",
        "network_name": "Zero Bandwidth",
        "sites_count": 1,
        "endpoints_count": 10,
        "required_bandwidth_mbps": 0.0,
    }
    response = client.post("/api/scenarios/validate", json=payload)
    assert response.status_code == 422


def test_validate_invalid_resiliency_rejected():
    payload = {
        "scenario_type": "custom",
        "network_name": "Invalid Resiliency",
        "sites_count": 1,
        "endpoints_count": 10,
        "resiliency_level": "ultra_extreme",
    }
    response = client.post("/api/scenarios/validate", json=payload)
    assert response.status_code == 422


def test_validate_malformed_json_rejected():
    response = client.post(
        "/api/scenarios/validate",
        content="This is not JSON",
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422


def test_preset_immutability():
    preset1 = ScenarioCatalog.get_by_id("campus_lan")
    assert preset1 is not None
    # Attempt to mutate returned preset
    preset1.networking_focus.append("FakeProtocol")

    # Fetch fresh preset from catalog
    preset2 = ScenarioCatalog.get_by_id("campus_lan")
    assert preset2 is not None
    assert "FakeProtocol" not in preset2.networking_focus


# ==============================================================================
# Regression Tests for Minimal Validation Corrections
# ==============================================================================

def test_strict_int_rejects_booleans_api():
    """Booleans supplied where integers are expected must be rejected with 422."""
    # sites_count = True
    res1 = client.post("/api/scenarios/validate", json={
        "scenario_type": "custom",
        "network_name": "Bool Sites",
        "sites_count": True,
        "endpoints_count": 100,
    })
    assert res1.status_code == 422

    # endpoints_count = False
    res2 = client.post("/api/scenarios/validate", json={
        "scenario_type": "custom",
        "network_name": "Bool Endpoints",
        "sites_count": 2,
        "endpoints_count": False,
    })
    assert res2.status_code == 422

    # users_count = True
    res3 = client.post("/api/scenarios/validate", json={
        "scenario_type": "custom",
        "network_name": "Bool Users",
        "sites_count": 2,
        "endpoints_count": 100,
        "users_count": True,
    })
    assert res3.status_code == 422


def test_strict_int_rejects_booleans_model():
    """Direct model validation must raise ValidationError for boolean inputs."""
    with pytest.raises(ValidationError):
        NetworkInputRequest(
            scenario_type=ScenarioType.CUSTOM,
            network_name="Bool Sites Model",
            sites_count=True,  # type: ignore
            endpoints_count=100,
        )

    with pytest.raises(ValidationError):
        NetworkInputRequest(
            scenario_type=ScenarioType.CUSTOM,
            network_name="Bool Endpoints Model",
            sites_count=2,
            endpoints_count=False,  # type: ignore
        )

    with pytest.raises(ValidationError):
        NetworkInputRequest(
            scenario_type=ScenarioType.CUSTOM,
            network_name="Bool Users Model",
            sites_count=2,
            endpoints_count=100,
            users_count=True,  # type: ignore
        )


def test_reject_infinity_distance():
    """Positive and negative infinity must be rejected for max_link_distance_m."""
    # Direct model check
    with pytest.raises(ValidationError):
        NetworkInputRequest(
            scenario_type=ScenarioType.CUSTOM,
            network_name="Inf Distance Model",
            sites_count=2,
            endpoints_count=100,
            max_link_distance_m=float("inf"),
        )

    with pytest.raises(ValidationError):
        NetworkInputRequest(
            scenario_type=ScenarioType.CUSTOM,
            network_name="-Inf Distance Model",
            sites_count=2,
            endpoints_count=100,
            max_link_distance_m=float("-inf"),
        )

    # API check: positive infinity in JSON (sent via string or raw)
    # Note: JSON standard doesn't support Inf literals, but Python requests/httpx sends 1e9999 or Inf in some runtimes
    with pytest.raises(ValidationError):
        NetworkInputRequest.model_validate({
            "scenario_type": "custom",
            "network_name": "Inf Distance",
            "sites_count": 2,
            "endpoints_count": 100,
            "max_link_distance_m": float("inf"),
        })


def test_reject_infinity_bandwidth():
    """Positive and negative infinity must be rejected for required_bandwidth_mbps."""
    with pytest.raises(ValidationError):
        NetworkInputRequest(
            scenario_type=ScenarioType.CUSTOM,
            network_name="Inf Bandwidth Model",
            sites_count=2,
            endpoints_count=100,
            required_bandwidth_mbps=float("inf"),
        )

    with pytest.raises(ValidationError):
        NetworkInputRequest.model_validate({
            "scenario_type": "custom",
            "network_name": "Inf Bandwidth",
            "sites_count": 2,
            "endpoints_count": 100,
            "required_bandwidth_mbps": float("inf"),
        })


def test_reject_nan_numeric_fields():
    """NaN must be rejected for numeric distance and bandwidth fields."""
    with pytest.raises(ValidationError):
        NetworkInputRequest(
            scenario_type=ScenarioType.CUSTOM,
            network_name="NaN Distance Model",
            sites_count=2,
            endpoints_count=100,
            max_link_distance_m=float("nan"),
        )

    with pytest.raises(ValidationError):
        NetworkInputRequest(
            scenario_type=ScenarioType.CUSTOM,
            network_name="NaN Bandwidth Model",
            sites_count=2,
            endpoints_count=100,
            required_bandwidth_mbps=float("nan"),
        )


def test_reject_unexpected_json_fields_api():
    """Unknown fields must produce a 422 validation error due to extra='forbid'."""
    payload = {
        "scenario_type": "custom",
        "network_name": "Extra Fields Network",
        "sites_count": 2,
        "endpoints_count": 100,
        "unexpected_bogus_field": "disallowed_value",
    }
    response = client.post("/api/scenarios/validate", json=payload)
    assert response.status_code == 422
    err_body = response.json()
    assert any("extra_forbidden" in str(e) or "extra" in str(e).lower() for e in err_body.get("detail", []))


def test_reject_unexpected_json_fields_model():
    """Direct model validation must raise ValidationError with extra_forbidden."""
    with pytest.raises(ValidationError) as exc_info:
        NetworkInputRequest.model_validate({
            "scenario_type": "custom",
            "network_name": "Extra Fields Model",
            "sites_count": 2,
            "endpoints_count": 100,
            "unknown_attribute": 1234,
        })
    assert any("extra_forbidden" in str(err) for err in exc_info.value.errors())


def test_high_single_site_device_volume_warning_wording():
    """Warning for single site with >5000 endpoints must describe volume, not mathematical density."""
    payload = {
        "scenario_type": "custom",
        "network_name": "High Volume Warehouse",
        "sites_count": 1,
        "endpoints_count": 6000,
    }
    response = client.post("/api/scenarios/validate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["is_valid"] is True
    # Verify warning phrasing
    warnings = data["warnings"]
    assert len(warnings) >= 1
    volume_warning = [w for w in warnings if "volume" in w.lower()]
    assert len(volume_warning) == 1
    assert "single-site device volume" in volume_warning[0].lower()
    # Ensure it does NOT claim to represent mathematical endpoint density
    assert not any("endpoint density" in w.lower() for w in warnings)
