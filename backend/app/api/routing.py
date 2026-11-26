from typing import Any, Dict
from fastapi import APIRouter, HTTPException, status
from app.engines.routing_engine import (
    DisconnectedAreaError,
    InvalidRoutingConfigurationError,
    RoutingEngine,
)
from app.models.routing import (
    RoutingRecommendationRequest,
    RoutingRecommendationResponse,
)

router = APIRouter(prefix="/api/routing", tags=["Routing Recommendation"])


@router.post("/recommend", response_model=RoutingRecommendationResponse)
def recommend_routing(request: RoutingRecommendationRequest) -> RoutingRecommendationResponse:
    """Analyze network scenario parameters and return deterministic routing protocol and architecture recommendations."""
    try:
        return RoutingEngine.recommend(request)
    except DisconnectedAreaError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error_type": "DisconnectedAreaError",
                "area_id": exc.area_id,
                "message": str(exc),
            },
        )
    except InvalidRoutingConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error_type": "InvalidRoutingConfigurationError",
                "message": str(exc),
            },
        )


@router.get("/rules")
def get_routing_rules() -> Dict[str, Any]:
    """Returns authoritative deterministic rules and engineering criteria governing routing protocol selection."""
    return {
        "engine": "NetArchitect Routing Decision Engine",
        "version": "1.0.0",
        "criteria": {
            "single_area_ospf": {
                "subnet_threshold": "< 50 subnets (NetArchitect design heuristic, not an RFC/IEEE standard)",
                "area_assignment": "Backbone Area 0 (0.0.0.0)",
                "rationale": "SPF Dijkstra computation overhead is low on modern control planes; LSDB synchronization overhead is minimal; avoids ABR complexity without physical routing boundaries.",
            },
            "multi_area_ospf": {
                "subnet_threshold": ">= 50 subnets or >= 3 distributed sites (NetArchitect design heuristic, not an RFC/IEEE standard)",
                "area_assignment": "Backbone Area 0 for core transit; Standard Areas (Area 1, 2, ...) per site/region",
                "rationale": "Hierarchical Type-3 Summary LSAs isolate link flap SPF calculations and bound routing table sizes across distributed WAN sites.",
            },
            "ebgp_external": {
                "trigger": "External Autonomous Systems (ISP transit, partner extranet) or Cloud VPC peering",
                "rationale": "Autonomous domain boundary isolation; AS-Path loop prevention; granular ingress/egress policy filtering.",
                "distinction": "eBGP operates across distinct ASNs; internal multi-site connectivity without external peering uses OSPF IGP.",
            },
        },
        "asn_specifications": {
            "valid_range": "1 to 4,294,967,294 (RFC 6793 / RFC 7300)",
            "private_asn_16bit": "64512 to 65534 (RFC 6996)",
            "private_asn_32bit": "4200000000 to 4294967294",
        },
    }
