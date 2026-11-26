from fastapi import APIRouter, HTTPException, status
from app.engines.vlsm_engine import (
    AddressExhaustionError,
    InvalidRootNetworkError,
    VLSMEngine,
)
from app.models.vlsm import (
    VLSMAllocationRequest,
    VLSMAllocationResponse,
)

router = APIRouter(prefix="/api/vlsm", tags=["VLSM Subnetting"])


@router.post("/allocate", response_model=VLSMAllocationResponse)
def allocate_subnets(request: VLSMAllocationRequest) -> VLSMAllocationResponse:
    """Perform deterministic Variable Length Subnet Masking (VLSM) allocation across requested subnets."""
    try:
        return VLSMEngine.allocate(request)
    except AddressExhaustionError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error_type": "AddressExhaustionError",
                "subnet_name": exc.subnet_name,
                "required_hosts": exc.required_hosts,
                "required_block_size": exc.required_block_size,
                "root_network": exc.root_network,
                "available_capacity": exc.available_capacity,
                "message": exc.message,
            },
        )
    except InvalidRootNetworkError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error_type": "InvalidRootNetworkError",
                "message": str(exc),
            },
        )
