from typing import Any, Dict
from fastapi import APIRouter, HTTPException, status
from app.engines.topology_engine import (
    DisconnectedNodeError,
    InvalidConnectionError,
    TopologyEngine,
)
from app.models.topology import (
    TopologyRecommendationRequest,
    TopologyRecommendationResponse,
)

router = APIRouter(prefix="/api/topology", tags=["Topology Recommendation"])


@router.post("/recommend", response_model=TopologyRecommendationResponse)
def recommend_topology(request: TopologyRecommendationRequest) -> TopologyRecommendationResponse:
    """Analyze network scenario parameters and return deterministic logical topology and redundancy recommendations."""
    try:
        return TopologyEngine.recommend(request)
    except DisconnectedNodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error_type": "DisconnectedNodeError",
                "node_id": exc.node_id,
                "message": str(exc),
            },
        )
    except InvalidConnectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error_type": "InvalidConnectionError",
                "message": str(exc),
            },
        )


@router.get("/rules")
def get_topology_rules() -> Dict[str, Any]:
    """Returns authoritative deterministic rules and engineering criteria governing network topology selection."""
    return {
        "engine": "NetArchitect Topology Decision Engine",
        "version": "1.0.0",
        "criteria": {
            "hierarchical": {
                "applicability": "Single site, campus multi-building, or campus LAN scenarios",
                "tiers": ["Core Layer", "Distribution Layer", "Access Layer"],
                "rationale": "Modular fault-domain isolation, deterministic bandwidth aggregation, clear policy demarcation.",
            },
            "full_mesh": {
                "applicability": "Sites <= 4 with High or Mission-Critical resiliency and sub-40km metro spans",
                "formula": "Links = N * (N - 1) / 2",
                "rationale": "Zero intermediate hops and direct point-to-point path redundancy. Low propagation latency (e.g. sub-5ms target) depends on dark fiber physical distance, transceiver selection, and operational load.",
            },
            "partial_mesh_dual_homed": {
                "applicability": "Distributed multi-site enterprise (>= 5 sites or Cloud VPC) with High/Mission-Critical resiliency",
                "architecture": "Primary and Secondary Hub core mesh with dual-homed branch spokes",
                "rationale": "Dual-homed branch uplinks provide fast convergence and redundant path failover (sub-second target with hardware BFD) without the O(N^2) exponential link cost of full mesh. Actual failover times depend on carrier SLAs and router hardware offload.",
            },
            "hub_and_spoke": {
                "applicability": "Multi-site enterprise with standard resiliency",
                "rationale": "Cost-effective, centralized security enforcement and traffic aggregation for standard availability budgets.",
            },
        },
    }
