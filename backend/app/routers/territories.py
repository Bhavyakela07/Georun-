"""
Territory management router for TerraRun.

Provides endpoints for viewing, capturing, and querying territories
on the H3-based hex grid map.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import BoundsParams
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.territory import (
    TerritoryCaptureRequest,
    TerritoryCaptureResponse,
    TerritoryGeoJSON,
    TerritoryStats,
)
from app.services.territory_service import (
    capture_territory,
    get_nearby_territories,
    get_territories_in_bounds,
    get_territory_stats,
)

router = APIRouter(prefix="/api/territories", tags=["territories"])


@router.get(
    "",
    response_model=TerritoryGeoJSON,
    summary="Get territories in viewport",
)
async def get_territories(
    bounds: BoundsParams = Depends(),
    db: AsyncSession = Depends(get_db),
) -> TerritoryGeoJSON:
    """Retrieve all territories visible within the given map viewport bounds.

    Uses the BoundsParams dependency to extract bounding-box coordinates
    from query parameters.

    Args:
        bounds: Viewport bounding-box parameters (north, south, east, west).
        db: Async database session.

    Returns:
        GeoJSON feature collection of territories within the viewport.
    """
    territories = await get_territories_in_bounds(db, bounds)
    return territories


@router.post(
    "/capture",
    response_model=TerritoryCaptureResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Capture a territory cell",
)
async def capture(
    payload: TerritoryCaptureRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TerritoryCaptureResponse:
    """Capture or claim a territory cell for the authenticated user.

    Delegates to the territory service which handles ownership rules,
    XP calculations, and conflict detection.

    Args:
        payload: Capture request containing the target H3 cell index.
        current_user: The authenticated user (injected via dependency).
        db: Async database session.

    Returns:
        Capture result with updated cell information and XP gained.

    Raises:
        HTTPException 400: If the capture is invalid (e.g. already owned by user).
    """
    result = await capture_territory(db, current_user, payload)

    if not result.get("success", True):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.get("message", "Territory capture failed"),
        )

    return result


@router.get(
    "/stats",
    response_model=TerritoryStats,
    summary="Get territory statistics for current user",
)
async def stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TerritoryStats:
    """Return territory ownership statistics for the authenticated user.

    Includes counts of cells held, total area, capture streaks, etc.

    Args:
        current_user: The authenticated user (injected via dependency).
        db: Async database session.

    Returns:
        Aggregated territory statistics for the user.
    """
    return await get_territory_stats(db, current_user.id)


@router.get(
    "/nearby",
    response_model=TerritoryGeoJSON,
    summary="Get territories near a location",
)
async def nearby(
    lat: float = Query(..., ge=-90, le=90, description="Latitude of the center point"),
    lng: float = Query(..., ge=-180, le=180, description="Longitude of the center point"),
    radius: float = Query(2.0, gt=0, le=50, description="Search radius in kilometers"),
    db: AsyncSession = Depends(get_db),
) -> TerritoryGeoJSON:
    """Retrieve territories near a given geographic coordinate.

    Args:
        lat: Latitude of the center point.
        lng: Longitude of the center point.
        radius: Search radius in kilometers (default 2 km, max 50 km).
        db: Async database session.

    Returns:
        GeoJSON feature collection of nearby territories.
    """
    return await get_nearby_territories(db, lat, lng, radius)
