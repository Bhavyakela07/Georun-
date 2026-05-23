"""
Run tracking router for TerraRun.

Provides endpoints for starting, tracking, and completing runs,
as well as retrieving run history.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import PaginationParams
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.route import (
    RunEndRequest,
    RunHistoryResponse,
    RunPointRequest,
    RunResponse,
    RunStartRequest,
)
from app.services.run_service import add_point, end_run, get_run_history, start_run

router = APIRouter(prefix="/api/runs", tags=["runs"])


@router.post(
    "/start",
    response_model=RunResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Start a new run",
)
async def start_new_run(
    payload: RunStartRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RunResponse:
    """Begin a new GPS-tracked run session.

    Creates a run record and returns it with a unique run ID that must
    be used for subsequent point logging and run completion.

    Args:
        payload: Initial run data (e.g. starting coordinates).
        current_user: The authenticated user (injected via dependency).
        db: Async database session.

    Returns:
        The newly created run with its assigned ID.
    """
    run = await start_run(db, current_user, payload.latitude, payload.longitude)
    return run


@router.post(
    "/{run_id}/point",
    response_model=dict,
    summary="Log a GPS point during a run",
)
async def log_run_point(
    run_id: int,
    payload: RunPointRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Record a GPS data point for an active run.

    Each point includes latitude, longitude, and optional metadata
    such as altitude, heart rate, and timestamp.

    Args:
        run_id: ID of the active run.
        payload: GPS point data to record.
        current_user: The authenticated user (injected via dependency).
        db: Async database session.

    Returns:
        Confirmation dict with point acceptance status.

    Raises:
        HTTPException 404: If the run does not exist.
        HTTPException 403: If the run does not belong to the current user.
    """
    result = await add_point(
        db,
        run_id,
        current_user.id,
        payload.latitude,
        payload.longitude,
        payload.accuracy,
        payload.speed,
        payload.altitude,
        payload.heart_rate,
    )

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Run {run_id} not found",
        )

    if result.get("error") == "forbidden":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not own this run",
        )

    return result


@router.post(
    "/{run_id}/end",
    response_model=RunResponse,
    summary="End an active run",
)
async def finish_run(
    run_id: int,
    payload: RunEndRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RunResponse:
    """Complete an active run and calculate final statistics.

    Finalises the run record with total distance, duration, average pace,
    calories burned, and any territories captured during the run.

    Args:
        run_id: ID of the active run to complete.
        payload: End-of-run data (e.g. final coordinates, notes).
        current_user: The authenticated user (injected via dependency).
        db: Async database session.

    Returns:
        The completed run with final statistics.

    Raises:
        HTTPException 404: If the run does not exist.
        HTTPException 403: If the run does not belong to the current user.
    """
    result = await end_run(db, run_id, current_user)

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Run {run_id} not found",
        )

    if isinstance(result, dict) and result.get("error") == "forbidden":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not own this run",
        )

    return result


@router.get(
    "/history",
    response_model=RunHistoryResponse,
    summary="Get paginated run history",
)
async def run_history(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RunHistoryResponse:
    """Retrieve the authenticated user's run history with pagination.

    Args:
        pagination: Pagination parameters (skip, limit).
        current_user: The authenticated user (injected via dependency).
        db: Async database session.

    Returns:
        Paginated list of past runs with summary statistics.
    """
    return await get_run_history(
        db,
        current_user.id,
        skip=pagination.skip,
        limit=pagination.limit,
    )


# ── Ghost Runner endpoints ─────────────────────────────────────────────

import uuid
from pydantic import BaseModel
from app.services.ghost_service import GhostSession, get_active_ghost, get_ghosts_for_user
from app.websocket.manager import connection_manager


class GhostStartRequest(BaseModel):
    latitude: float
    longitude: float
    difficulty: str = "medium"  # "easy", "medium", "hard"


DIFFICULTY_PACE = {
    "easy": 7.0,      # 7:00 min/km – casual jogger
    "medium": 5.5,    # 5:30 min/km – decent runner
    "hard": 4.2,      # 4:12 min/km – competitive
}


@router.post(
    "/ghost/start",
    summary="Start a ghost battle",
    status_code=status.HTTP_201_CREATED,
)
async def start_ghost_battle(
    payload: GhostStartRequest,
    current_user: User = Depends(get_current_user),
) -> dict:
    """Spawn an AI Ghost Runner that competes alongside the user.

    The ghost will begin moving through nearby territories in real-time,
    broadcasting its position via WebSocket events.
    """
    # Check if user already has an active ghost
    existing = get_ghosts_for_user(current_user.id)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You already have an active ghost battle. End it first.",
        )

    pace = DIFFICULTY_PACE.get(payload.difficulty, 5.5)
    session_id = f"ghost-{uuid.uuid4().hex[:8]}"

    ghost = GhostSession(
        session_id=session_id,
        user_id=current_user.id,
        start_lat=payload.latitude,
        start_lng=payload.longitude,
        pace_min_per_km=pace,
    )

    # Start the background simulation, broadcasting via WebSocket
    ghost.start(broadcast_fn=connection_manager.broadcast)

    return {
        "session_id": ghost.session_id,
        "ghost_name": ghost.ghost_name,
        "ghost_color": ghost.ghost_color,
        "difficulty": payload.difficulty,
        "pace_min_per_km": pace,
        "message": f"Ghost '{ghost.ghost_name}' is now running!",
    }


@router.post(
    "/ghost/{session_id}/stop",
    summary="Stop a ghost battle",
)
async def stop_ghost_battle(
    session_id: str,
    current_user: User = Depends(get_current_user),
) -> dict:
    """Stop a running ghost simulation and get final results."""
    ghost = get_active_ghost(session_id)
    if not ghost:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ghost session '{session_id}' not found.",
        )

    if ghost.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This ghost does not belong to you.",
        )

    summary = await ghost.stop()
    return summary


@router.get(
    "/ghost/active",
    summary="Get active ghost session",
)
async def get_active_ghost_session(
    current_user: User = Depends(get_current_user),
) -> dict:
    """Return the user's currently active ghost session, if any."""
    ghosts = get_ghosts_for_user(current_user.id)
    if not ghosts:
        return {"active": False, "ghost": None}

    return {"active": True, "ghost": ghosts[0].get_summary()}
