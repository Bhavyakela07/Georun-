"""
Battle system router for TerraRun.

Provides endpoints for challenging territory owners, resolving battles
based on running performance, and viewing battle history.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import PaginationParams
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.battle import (
    BattleChallengeRequest,
    BattleHistoryResponse,
    BattleResolveRequest,
    BattleResponse,
)
from app.services.battle_service import (
    create_challenge,
    get_active_battles,
    get_battle_history,
    resolve_battle,
)

router = APIRouter(prefix="/api/battles", tags=["battles"])


@router.post(
    "/challenge",
    response_model=BattleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Challenge a territory owner",
)
async def challenge_territory(
    payload: BattleChallengeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> BattleResponse:
    """Issue a battle challenge for a territory cell.

    The challenger initiates a distance-based duel with the current
    owner of the specified H3 cell. Both players must complete a run
    to resolve the battle.

    Args:
        payload: Challenge request containing the target territory H3 index.
        current_user: The authenticated user (injected via dependency).
        db: Async database session.

    Returns:
        The newly created battle record.

    Raises:
        HTTPException 400: If the challenge is invalid (e.g. challenging own territory).
        HTTPException 404: If the territory does not exist or has no owner.
    """
    result = await create_challenge(db, current_user, payload.territory_h3)

    if not result.get("success", False):
        message = result.get("message", "Challenge failed")
        # Determine appropriate status code based on message
        if "not found" in message.lower() or "no owner" in message.lower():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=message,
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message,
        )

    return result["battle"]


@router.get(
    "/active",
    response_model=list[BattleResponse],
    summary="Get active battles",
)
async def active_battles(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[BattleResponse]:
    """Retrieve all active (unresolved) battles for the authenticated user.

    Includes battles where the user is either the challenger or the defender.

    Args:
        current_user: The authenticated user (injected via dependency).
        db: Async database session.

    Returns:
        List of active battle records.
    """
    battles = await get_active_battles(db, current_user.id)
    return battles


@router.post(
    "/{battle_id}/resolve",
    response_model=BattleResponse,
    summary="Resolve a battle",
)
async def resolve(
    battle_id: int,
    payload: BattleResolveRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> BattleResponse:
    """Resolve an active battle by submitting run distances.

    Compares the challenger's and defender's distances to determine
    the winner, who then gains ownership of the contested territory.

    Args:
        battle_id: ID of the battle to resolve.
        payload: Resolution data with challenger and defender distances.
        current_user: The authenticated user (injected via dependency).
        db: Async database session.

    Returns:
        The resolved battle with winner information.

    Raises:
        HTTPException 404: If the battle does not exist.
        HTTPException 400: If the battle cannot be resolved.
    """
    result = await resolve_battle(
        db,
        battle_id=battle_id,
        user_id=current_user.id,
        challenger_distance=payload.challenger_distance,
        defender_distance=payload.defender_distance,
    )

    if not isinstance(result, dict):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Battle {battle_id} not found",
        )

    if not result.get("success", False):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.get("message", "Battle resolution failed"),
        )

    return result["battle"]


@router.get(
    "/history",
    response_model=BattleHistoryResponse,
    summary="Get paginated battle history",
)
async def battle_history(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> BattleHistoryResponse:
    """Retrieve the authenticated user's battle history with pagination.

    Returns past battles along with aggregate win/loss statistics.

    Args:
        pagination: Pagination parameters (skip, limit).
        current_user: The authenticated user (injected via dependency).
        db: Async database session.

    Returns:
        Paginated battle history with win/loss summary.
    """
    return await get_battle_history(
        db,
        user_id=current_user.id,
        skip=pagination.skip,
        limit=pagination.limit,
    )
