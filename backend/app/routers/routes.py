"""
Route optimization router for TerraRun.

Provides an endpoint for computing optimal running routes that
maximise territory captures using OSRM-based path planning.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.ml.route_optimizer import RouteOptimizer
from app.models.user import User
from app.schemas.route import RouteOptimizeRequest, RouteOptimizeResponse

router = APIRouter(prefix="/api/routes", tags=["routes"])


@router.post(
    "/optimize",
    response_model=RouteOptimizeResponse,
    summary="Optimize a running route for territory capture",
)
async def optimize_route(
    payload: RouteOptimizeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RouteOptimizeResponse:
    """Compute an optimized running route that maximises territory captures.

    Uses OSRM for road-network-aware routing and considers target territories
    to suggest the most strategically valuable path.
    """
    optimizer = RouteOptimizer(osrm_base_url=settings.OSRM_BASE_URL)

    # Convert H3 indices to centroid coordinates
    territory_coords = optimizer.h3_indices_to_centroids(payload.target_h3_indices)

    if not territory_coords:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No valid territory H3 indices provided",
        )

    start_coords = (payload.start_lat, payload.start_lng)

    try:
        result = await optimizer.optimize_territory_route(
            start_coords=start_coords,
            territory_coords=territory_coords,
        )
    except ConnectionError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Route optimization service is currently unavailable",
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid route parameters: {exc}",
        )

    if not result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unable to compute an optimized route for the given parameters",
        )

    return RouteOptimizeResponse(**result)
