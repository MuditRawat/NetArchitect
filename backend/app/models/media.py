import math
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class PhysicalMedium(str, Enum):
    CAT6A = "Cat6a copper"
    OM4 = "OM4 multimode fiber"
    OS2 = "OS2 single-mode fiber"


class RequestedMedium(str, Enum):
    AUTO = "auto"
    CAT6A = "cat6a"
    COPPER = "copper"
    OM4 = "om4"
    MULTIMODE_FIBER = "multimode_fiber"
    OS2 = "os2"
    SINGLE_MODE_FIBER = "single_mode_fiber"


class LinkRole(str, Enum):
    ACCESS = "access"
    DISTRIBUTION = "distribution"
    CORE = "core"
    BACKBONE = "backbone"
    WAN = "wan"


class EthernetStandard(str, Enum):
    TEN_GBASE_T = "10GBASE-T (IEEE 802.3an)"
    TEN_GBASE_SR = "10GBASE-SR (IEEE 802.3ae, 850 nm)"
    TEN_GBASE_LR = "10GBASE-LR (IEEE 802.3ae, 1310 nm)"
    TEN_GBASE_ER = "10GBASE-ER (IEEE 802.3ae, 1550 nm)"


class PhysicalLinkInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    link_id: str = Field(..., min_length=1, max_length=50, description="Unique identifier for the physical link")
    source: str = Field(..., min_length=1, max_length=100, description="Source node, switch, or site")
    destination: str = Field(..., min_length=1, max_length=100, description="Destination node, switch, or site")
    distance_m: float = Field(..., description="Measured physical link distance in metres (> 0.0)")
    link_role: LinkRole = Field(default=LinkRole.ACCESS, description="Functional role of the link in the architecture")
    requested_medium: RequestedMedium = Field(
        default=RequestedMedium.AUTO,
        description="Optional explicitly requested medium constraint",
    )

    @field_validator("link_id", "source", "destination")
    @classmethod
    def validate_non_blank_string(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("Field cannot be blank or whitespace only")
        return trimmed

    @field_validator("distance_m", mode="before")
    @classmethod
    def validate_distance_type(cls, v: Any) -> float:
        # Strictly reject boolean values which Python subclasses from int
        if isinstance(v, bool):
            raise ValueError("Distance must be a numeric value, not a boolean")
        try:
            val = float(v)
        except (ValueError, TypeError):
            raise ValueError("Distance must be a valid floating-point number")

        if not math.isfinite(val):
            raise ValueError("Distance must be a finite number (NaN and Inf are not allowed)")

        if val <= 0.0:
            raise ValueError(f"Distance must be strictly positive (> 0.0 m); received {val}")

        return val


class MediaRecommendationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    links: List[PhysicalLinkInput] = Field(..., min_length=1, description="Collection of physical links to evaluate")

    @model_validator(mode="after")
    def validate_unique_link_ids(self) -> "MediaRecommendationRequest":
        seen_ids = set()
        duplicates = []
        for link in self.links:
            lid = link.link_id.lower()
            if lid in seen_ids:
                duplicates.append(link.link_id)
            seen_ids.add(lid)
        if duplicates:
            raise ValueError(f"Duplicate link identifiers detected within request: {', '.join(duplicates)}")
        return self


class TransceiverRecommendation(BaseModel):
    transceiver_type: str = Field(description="Standardized optical or electrical transceiver type")
    form_factor: str = Field(description="Physical pluggable form factor (e.g. SFP+, RJ-45)")
    wavelength_nm: Optional[int] = Field(default=None, description="Nominal laser operating wavelength in nanometres")
    standard_reach_m: float = Field(description="Maximum standard rated physical reach in metres")
    connector_type: str = Field(description="Physical interface termination (e.g. LC Duplex, RJ-45)")
    notes: str = Field(description="Transceiver operational characteristics and deployment notes")


class LinkRecommendation(BaseModel):
    link_id: str
    source: str
    destination: str
    distance_m: float
    link_role: LinkRole
    recommended_medium: Optional[PhysicalMedium] = Field(default=None, description="Selected physical medium, or null if distance is unsupported")
    ethernet_standard: Optional[str] = Field(default=None, description="Applicable IEEE Ethernet standard, or null if distance is unsupported")
    transceiver: Optional[TransceiverRecommendation] = Field(default=None, description="Recommended standard transceiver, or null if distance is unsupported")
    technical_rationale: str
    optical_budget_status: str
    warnings: List[str]

    # Backward-compatible fields for transparency & constraint auditing:
    requested_medium: RequestedMedium = Field(default=RequestedMedium.AUTO, description="The originally requested medium constraint")
    selection_mode: str = Field(default="automatic", description="'explicit' when user specified a constraint, 'automatic' otherwise")
    is_explicit_request: bool = Field(default=False, description="True if an explicit medium constraint was requested")
    request_honored: Optional[bool] = Field(
        default=None,
        description=(
            "True if explicit request was honored; False if explicit request was evaluated but returned as "
            "unsupported (e.g. distance > 40 km); None for automatic selection. Note: Explicit Cat6a/OM4 "
            "distance violations raise PhysicalDistanceViolationError (HTTP 400) rather than returning a recommendation payload."
        ),
    )
    reach_supported: bool = Field(default=True, description="True if link distance is within supported standard optical/copper reach, False otherwise")


class MediaRecommendationResponse(BaseModel):
    total_links: int
    media_summary: Dict[str, int]
    recommendations: List[LinkRecommendation]
