import math
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator


class ScenarioType(str, Enum):
    CAMPUS_LAN = "campus_lan"
    METRO_MAN = "metro_man"
    GLOBAL_WAN = "global_wan"
    CUSTOM = "custom"


class ResiliencyLevel(str, Enum):
    STANDARD = "standard"
    HIGH = "high"
    MISSION_CRITICAL = "mission_critical"


class ValidationStatus(str, Enum):
    VALID = "valid"
    VALID_WITH_WARNINGS = "valid_with_warnings"
    INVALID = "invalid"


class ScenarioPreset(BaseModel):
    id: str
    title: str
    scenario_type: ScenarioType
    category: str
    badge: str
    summary: str
    description: str
    sites_count: int = Field(gt=0)
    endpoints_count: int = Field(ge=0)
    users_count: Optional[int] = Field(default=None, ge=0)
    scale_description: str
    max_link_distance_m: Optional[float] = Field(default=None, ge=0.0)
    environment_type: str
    networking_focus: List[str]
    technical_requirements: Dict[str, Any]
    specified_parameters: List[str]
    unspecified_parameters: List[str]


class NetworkInputRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenario_type: ScenarioType
    network_name: str = Field(..., min_length=1, max_length=100, description="Network or project title")
    sites_count: StrictInt = Field(..., gt=0, description="Number of physical or virtual sites (> 0)")
    endpoints_count: StrictInt = Field(..., ge=0, description="Total endpoint device count (workstations, APs, IoT, etc.)")
    users_count: Optional[StrictInt] = Field(default=None, ge=0, description="Estimated concurrent human user count")
    max_link_distance_m: Optional[float] = Field(default=None, ge=0.0, description="Maximum individual physical link distance in metres")
    endpoint_density: Optional[str] = Field(default=None, max_length=50, description="Endpoint density indicator (e.g. low, medium, high)")
    required_bandwidth_mbps: Optional[float] = Field(default=None, gt=0.0, description="Required interconnect bandwidth in Mbps (> 0)")
    resiliency_level: ResiliencyLevel = Field(default=ResiliencyLevel.STANDARD, description="Desired system fault tolerance level")
    redundancy_requirements: Optional[str] = Field(default=None, max_length=200, description="Specific redundancy or failover notes")
    descriptive_requirements: Optional[List[str]] = Field(default_factory=list, description="Descriptive architectural constraints")

    @field_validator("network_name")
    @classmethod
    def validate_network_name(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("Network name cannot be blank or whitespace only")
        return trimmed

    @field_validator("max_link_distance_m")
    @classmethod
    def validate_finite_distance(cls, v: Optional[float]) -> Optional[float]:
        if v is not None:
            if not math.isfinite(v):
                raise ValueError("Maximum link distance must be a finite number (NaN and Inf are not allowed)")
        return v

    @field_validator("required_bandwidth_mbps")
    @classmethod
    def validate_finite_bandwidth(cls, v: Optional[float]) -> Optional[float]:
        if v is not None:
            if not math.isfinite(v):
                raise ValueError("Required bandwidth must be a finite number (NaN and Inf are not allowed)")
        return v

    @field_validator("endpoint_density")
    @classmethod
    def validate_endpoint_density(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            trimmed = v.strip()
            return trimmed if trimmed else None
        return None

    @field_validator("redundancy_requirements")
    @classmethod
    def validate_redundancy_requirements(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            trimmed = v.strip()
            return trimmed if trimmed else None
        return None

    @field_validator("descriptive_requirements")
    @classmethod
    def clean_descriptive_requirements(cls, v: Optional[List[str]]) -> List[str]:
        if not v:
            return []
        return [item.strip() for item in v if item and item.strip()]


class ValidationResponse(BaseModel):
    is_valid: bool
    validation_status: ValidationStatus
    scenario_type: ScenarioType
    scenario_name: str
    normalized_parameters: Dict[str, Any]
    specified_parameters: List[str]
    unspecified_parameters: List[str]
    errors: List[str]
    warnings: List[str]
    messages: List[str]
    field_errors: Dict[str, List[str]]


class SchemaFieldMetadata(BaseModel):
    field_name: str
    data_type: str
    required: bool
    description: str
    constraints: str
    accepted_values: Optional[List[str]] = None
    default_value: Optional[Any] = None


class ScenarioSchemaResponse(BaseModel):
    supported_scenario_types: List[str]
    supported_resiliency_levels: List[str]
    fields: List[SchemaFieldMetadata]
