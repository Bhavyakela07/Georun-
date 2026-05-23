"""
Leaderboard router for TerraRun.

Provides public endpoints for viewing ranked player leaderboards
across different categories: territories, distance, battles, and overall XP.
"""

from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import PaginationParams
from app.schemas.user import LeaderboardEntry
from app.services.leaderboard_service import get_leaderboard

router = APIRouter(prefix="/api/leaderboard", tags=["leaderboard"])


@router.get(
    "/territories",
    response_model=List[LeaderboardEntry],
    summary="Leaderboard by territories held",
)
async def leaderboard_territories(
    pagination: PaginationParams = Depends(),
    db: AsyncSession = Depends(get_db),
) -> List[LeaderboardEntry]:
    """Return the leaderboard ranked by number of territories currently held.

    This is a public endpoint — no authentication required.

    Args:
        pagination: Pagination parameters (skip, limit).
        db: Async database session.

    Returns:
        Ranked list of players by territory count.
    """
    return await get_leaderboard(
        db,
        sort_by="territories",
        skip=pagination.skip,
        limit=pagination.limit,
    )


@router.get(
    "/distance",
    response_model=List[LeaderboardEntry],
    summary="Leaderboard by total distance",
)
async def leaderboard_distance(
    pagination: PaginationParams = Depends(),
    db: AsyncSession = Depends(get_db),
) -> List[LeaderboardEntry]:
    """Return the leaderboard ranked by total running distance.

    This is a public endpoint — no authentication required.

    Args:
        pagination: Pagination parameters (skip, limit).
        db: Async database session.

    Returns:
        Ranked list of players by total distance run.
    """
    return await get_leaderboard(
        db,
        sort_by="distance",
        skip=pagination.skip,
        limit=pagination.limit,
    )


@router.get(
    "/battles",
    response_model=List[LeaderboardEntry],
    summary="Leaderboard by battles won",
)
async def leaderboard_battles(
    pagination: PaginationParams = Depends(),
    db: AsyncSession = Depends(get_db),
) -> List[LeaderboardEntry]:
    """Return the leaderboard ranked by number of battles won.

    This is a public endpoint — no authentication required.

    Args:
        pagination: Pagination parameters (skip, limit).
        db: Async database session.

    Returns:
        Ranked list of players by battle victories.
    """
    return await get_leaderboard(
        db,
        sort_by="battles",
        skip=pagination.skip,
        limit=pagination.limit,
    )


@router.get(
    "/overall",
    response_model=List[LeaderboardEntry],
    summary="Overall leaderboard by XP",
)
async def leaderboard_overall(
    pagination: PaginationParams = Depends(),
    db: AsyncSession = Depends(get_db),
) -> List[LeaderboardEntry]:
    """Return the overall leaderboard ranked by total experience points (XP).

    This is a public endpoint — no authentication required.

    Args:
        pagination: Pagination parameters (skip, limit).
        db: Async database session.

    Returns:
        Ranked list of players by XP points.
    """
    return await get_leaderboard(
        db,
        sort_by="xp",
        skip=pagination.skip,
        limit=pagination.limit,
    )
