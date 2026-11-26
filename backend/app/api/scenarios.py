from typing import List
from fastapi import APIRouter, HTTPException, status
from app.engines.scenario_catalog import ScenarioCatalog
from app.models.scenario import (
    NetworkInputRequest,
    ResiliencyLevel,
    ScenarioPreset,
    ScenarioSchemaResponse,
    ScenarioType,
    SchemaFieldMetadata,
    ValidationResponse,
)

router = APIRouter(prefix="/api/scenarios", tags=["Scenarios"])


@router.get("", response_model=List[ScenarioPreset])
def list_scenarios() -> List[ScenarioPreset]:
    """Retrieve all authoritative CIC-307 preset network scenarios."""
    return ScenarioCatalog.get_all()


@router.get("/schema", response_model=ScenarioSchemaResponse)
def get_scenario_schema() -> ScenarioSchemaResponse:
    """Retrieve the formal schema definition for custom network parameter inputs."""
    fields = [
        SchemaFieldMetadata(
            field_name="scenario_type",
            data_type="string (enum)",
            required=True,
            description="Scenario profile archetype: campus_lan, metro_man, global_wan, or custom",
            constraints="Must be one of the supported scenario types",
            accepted_values=[e.value for e in ScenarioType],
            default_value=None,
        ),
        SchemaFieldMetadata(
            field_name="network_name",
            data_type="string",
            required=True,
            description="Human-readable network project or site designation",
            constraints="Length between 1 and 100 characters; cannot be blank",
            accepted_values=None,
            default_value=None,
        ),
        SchemaFieldMetadata(
            field_name="sites_count",
            data_type="integer",
            required=True,
            description="Total count of distinct geographic buildings, campus nodes, or remote sites",
            constraints="Strictly positive integer (sites_count > 0)",
            accepted_values=None,
            default_value=None,
        ),
        SchemaFieldMetadata(
            field_name="endpoints_count",
            data_type="integer",
            required=True,
            description="Total count of connected hardware endpoints (workstations, APs, IoT devices)",
            constraints="Non-negative integer (endpoints_count >= 0)",
            accepted_values=None,
            default_value=None,
        ),
        SchemaFieldMetadata(
            field_name="users_count",
            data_type="integer (optional)",
            required=False,
            description="Total count of concurrent human users (distinguished from endpoints)",
            constraints="Non-negative integer (users_count >= 0)",
            accepted_values=None,
            default_value=None,
        ),
        SchemaFieldMetadata(
            field_name="max_link_distance_m",
            data_type="float (optional)",
            required=False,
            description="Maximum individual physical link or fiber transit run distance in metres",
            constraints="Non-negative number (max_link_distance_m >= 0.0)",
            accepted_values=None,
            default_value=None,
        ),
        SchemaFieldMetadata(
            field_name="endpoint_density",
            data_type="string (optional)",
            required=False,
            description="Descriptive endpoint density indicator",
            constraints="Max length 50 characters",
            accepted_values=["low", "medium", "high", "very_high"],
            default_value=None,
        ),
        SchemaFieldMetadata(
            field_name="required_bandwidth_mbps",
            data_type="float (optional)",
            required=False,
            description="Target interconnect or WAN bandwidth in Mbps",
            constraints="Strictly positive number (> 0.0)",
            accepted_values=None,
            default_value=None,
        ),
        SchemaFieldMetadata(
            field_name="resiliency_level",
            data_type="string (enum)",
            required=False,
            description="Target infrastructure availability and redundancy tier",
            constraints="standard, high, or mission_critical",
            accepted_values=[e.value for e in ResiliencyLevel],
            default_value=ResiliencyLevel.STANDARD.value,
        ),
        SchemaFieldMetadata(
            field_name="redundancy_requirements",
            data_type="string (optional)",
            required=False,
            description="Specific failover or secondary uplink requirement details",
            constraints="Max length 200 characters",
            accepted_values=None,
            default_value=None,
        ),
        SchemaFieldMetadata(
            field_name="descriptive_requirements",
            data_type="array of strings (optional)",
            required=False,
            description="List of freeform descriptive engineering constraints or notes",
            constraints="Array of non-empty strings",
            accepted_values=None,
            default_value=[],
        ),
    ]

    return ScenarioSchemaResponse(
        supported_scenario_types=[e.value for e in ScenarioType],
        supported_resiliency_levels=[e.value for e in ResiliencyLevel],
        fields=fields,
    )


@router.get("/{scenario_id}", response_model=ScenarioPreset)
def get_scenario_by_id(scenario_id: str) -> ScenarioPreset:
    """Retrieve detailed definition of a single preset scenario by ID."""
    preset = ScenarioCatalog.get_by_id(scenario_id)
    if not preset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Scenario preset with ID '{scenario_id}' was not found. Valid presets are: campus_lan, metro_man, global_wan",
        )
    return preset


@router.post("/validate", response_model=ValidationResponse)
def validate_scenario(request: NetworkInputRequest) -> ValidationResponse:
    """Validate a preset or custom network parameter specification."""
    from app.services.scenario_validator import ScenarioValidator
    return ScenarioValidator.validate(request)
