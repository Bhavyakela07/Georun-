"""
Run service – start, end, and GPS breadcrumb tracking.
"""

import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import h3
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.run import Run, RunPoint
from app.models.user import User


def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance between two points on Earth in kilometres."""
    R = 6371.0  # Earth's radius in km
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlng / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


async def start_run(
    db: AsyncSession,
    user: User,
    latitude: float,
    longitude: float,
) -> Run:
    """Start a new run session and log the first GPS point."""
    run = Run(
        user_id=user.id,
        status="active",
        distance_km=0.0,
        duration_min=0.0,
        calories_burned=0.0,
        elevation_gain_m=0.0,
        territories_captured=0,
    )
    db.add(run)
    await db.flush()  # get the id

    # First breadcrumb
    h3_index = h3.latlng_to_cell(latitude, longitude, settings.H3_RESOLUTION)
    point = RunPoint(
        run_id=run.id,
        latitude=latitude,
        longitude=longitude,
        h3_index=h3_index,
    )
    db.add(point)
    await db.flush()

    return run


async def add_point(
    db: AsyncSession,
    run_id: int,
    user_id: int,
    latitude: float,
    longitude: float,
    accuracy: Optional[float] = None,
    speed: Optional[float] = None,
    altitude: Optional[float] = None,
    heart_rate: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Log a GPS breadcrumb for an active run.

    Updates cumulative distance, elevation, and auto-captures territories.
    """
    from app.services.territory_service import capture_territory

    # Verify run ownership and status
    result = await db.execute(
        select(Run).where(
            and_(Run.id == run_id, Run.user_id == user_id, Run.status == "active")
        )
    )
    run = result.scalar_one_or_none()
    if not run:
        return {"success": False, "message": "Active run not found"}

    # Fetch the user object for territory capture
    user_result = await db.execute(select(User).where(User.id == user_id))
    user = user_result.scalar_one_or_none()

    # Get the last point to compute incremental distance
    last_point_result = await db.execute(
        select(RunPoint)
        .where(RunPoint.run_id == run_id)
        .order_by(RunPoint.recorded_at.desc())
        .limit(1)
    )
    last_point = last_point_result.scalar_one_or_none()

    incremental_distance = 0.0
    if last_point:
        incremental_distance = _haversine_km(
            last_point.latitude, last_point.longitude, latitude, longitude
        )

    # Elevation gain
    elevation_gain = 0.0
    if altitude and last_point and last_point.altitude:
        diff = altitude - last_point.altitude
        if diff > 0:
            elevation_gain = diff

    # H3 index for this point
    h3_index = h3.latlng_to_cell(latitude, longitude, settings.H3_RESOLUTION)

    point = RunPoint(
        run_id=run_id,
        latitude=latitude,
        longitude=longitude,
        h3_index=h3_index,
        accuracy=accuracy,
        speed=speed,
        altitude=altitude,
        heart_rate=heart_rate,
    )
    db.add(point)

    # Update run totals
    run.distance_km += incremental_distance
    run.elevation_gain_m += elevation_gain

    # ── Auto-capture territory as the user runs through it ──────────
    capture_result = None
    if user:
        capture_result = await capture_territory(
            db, user, h3_index, latitude, longitude, run_id=run_id
        )

    await db.flush()

    return {
        "success": True,
        "message": "Point logged",
        "h3_index": h3_index,
        "distance_km": run.distance_km,
        "incremental_km": incremental_distance,
        "territory_captured": capture_result.get("success", False) if capture_result else False,
        "capture_message": capture_result.get("message", "") if capture_result else "",
        "xp_gained": capture_result.get("xp_gained", 0) if capture_result else 0,
    }


async def end_run(
    db: AsyncSession,
    run_id: int,
    user: User,
) -> Optional[Run]:
    """
    End a run session and finalize stats.

    Updates the user's aggregate totals.
    """
    result = await db.execute(
        select(Run).where(
            and_(Run.id == run_id, Run.user_id == user.id, Run.status == "active")
        )
    )
    run = result.scalar_one_or_none()
    if not run:
        return None

    now = datetime.now(timezone.utc)
    run.status = "completed"
    run.end_time = now

    # Duration
    if run.start_time:
        delta = now - run.start_time.replace(tzinfo=timezone.utc) if run.start_time.tzinfo is None else now - run.start_time
        run.duration_min = delta.total_seconds() / 60.0

    # Average pace
    if run.distance_km > 0 and run.duration_min > 0:
        run.avg_pace_min_per_km = run.duration_min / run.distance_km

    # Calorie estimation (simple MET-based)
    pace = run.avg_pace_min_per_km or 7.0
    if pace < 5:
        met = 12.0  # very fast running
    elif pace < 6:
        met = 10.0
    elif pace < 7:
        met = 8.5
    elif pace < 8:
        met = 7.0
    else:
        met = 5.0  # jogging/walking

    weight = user.weight_kg or 70.0
    duration_hours = run.duration_min / 60.0
    run.calories_burned = met * weight * duration_hours

    # Build route GeoJSON from breadcrumbs
    points_result = await db.execute(
        select(RunPoint)
        .where(RunPoint.run_id == run_id)
        .order_by(RunPoint.recorded_at)
    )
    points = points_result.scalars().all()

    if points:
        coords = [[p.longitude, p.latitude] for p in points]
        
        # Calculate average heart rate
        hr_points = [p.heart_rate for p in points if p.heart_rate is not None and p.heart_rate > 0]
        if hr_points:
            run.avg_heart_rate = int(sum(hr_points) / len(hr_points))

        run.route_geojson = {
            "type": "Feature",
            "geometry": {
                "type": "LineString",
                "coordinates": coords,
            },
            "properties": {
                "distance_km": run.distance_km,
                "duration_min": run.duration_min,
            },
        }

    # Count territory captures during this run
    from app.models.run import RunTerritoryCapture

    cap_result = await db.execute(
        select(func.count(RunTerritoryCapture.id)).where(
            RunTerritoryCapture.run_id == run_id
        )
    )
    run.territories_captured = cap_result.scalar() or 0

    # Update user aggregates
    user.total_distance_km += run.distance_km
    user.total_runs += 1
    user.total_calories += run.calories_burned
    user.xp_points += int(run.distance_km * 10)  # 10 XP per km

    await db.flush()
    return run


async def get_run_history(
    db: AsyncSession,
    user_id: int,
    skip: int = 0,
    limit: int = 20,
) -> Dict[str, Any]:
    """Return paginated run history for a user."""
    # Total count
    count_result = await db.execute(
        select(func.count(Run.id)).where(Run.user_id == user_id)
    )
    total = count_result.scalar() or 0

    # Paginated runs
    result = await db.execute(
        select(Run)
        .where(Run.user_id == user_id)
        .order_by(Run.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    runs = result.scalars().all()

    return {"runs": runs, "total": total}
