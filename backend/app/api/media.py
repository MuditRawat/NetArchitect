from typing import Any, Dict
from fastapi import APIRouter, HTTPException, status
from app.engines.media_engine import PhysicalDistanceViolationError, PhysicalMediaEngine
from app.models.media import (
    MediaRecommendationRequest,
    MediaRecommendationResponse,
)

router = APIRouter(prefix="/api/media", tags=["Physical Media"])


@router.post("/recommend", response_model=MediaRecommendationResponse)
def recommend_media(request: MediaRecommendationRequest) -> MediaRecommendationResponse:
    """Evaluate physical links and recommend optimal media, Ethernet standards, and transceivers."""
    try:
        return PhysicalMediaEngine.recommend_all(request)
    except PhysicalDistanceViolationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error_type": "PhysicalDistanceViolationError",
                "link_id": exc.link_id,
                "distance_m": exc.distance_m,
                "requested_medium": exc.requested_medium,
                "message": exc.message,
            },
        )


@router.get("/rules")
def get_media_rules() -> Dict[str, Any]:
    """Expose deterministic physical media boundary rules and optical transceiver standards."""
    return {
        "engine_version": "1.0.0",
        "assignment_standard": "CIC-307 Computer Networks",
        "rules": [
            {
                "distance_range": "<= 100.0 m",
                "medium": "Cat6a copper",
                "ethernet_standard": "10GBASE-T (IEEE 802.3an)",
                "transceiver": "10GBASE-T RJ-45",
                "wavelength": None,
                "reach_limit_m": 100.0,
                "rationale": "Cost-effective structured cabling for horizontal runs up to 100 m with PoE capability.",
            },
            {
                "distance_range": "100.0 m < distance <= 400.0 m",
                "medium": "OM4 multimode fiber",
                "ethernet_standard": "10GBASE-SR (IEEE 802.3ae, 850 nm)",
                "transceiver": "10GBASE-SR SFP+",
                "wavelength": 850,
                "reach_limit_m": 400.0,
                "rationale": "High-bandwidth 850 nm VCSEL optics for inter-building campus and datacenter distribution.",
            },
            {
                "distance_range": "400.0 m < distance <= 10,000.0 m",
                "medium": "OS2 single-mode fiber",
                "ethernet_standard": "10GBASE-LR (IEEE 802.3ae, 1310 nm)",
                "transceiver": "10GBASE-LR SFP+",
                "wavelength": 1310,
                "reach_limit_m": 10000.0,
                "rationale": "Low-water-peak single-mode optical fiber overcoming modal dispersion up to 10 km.",
            },
            {
                "distance_range": "> 10,000.0 m (up to 40 km)",
                "medium": "OS2 single-mode fiber",
                "ethernet_standard": "10GBASE-ER (IEEE 802.3ae, 1550 nm)",
                "transceiver": "10GBASE-ER SFP+",
                "wavelength": 1550,
                "reach_limit_m": 40000.0,
                "rationale": "1550 nm cooled laser operating in low-loss silica optical window for MAN and regional transit.",
            },
        ],
    }
