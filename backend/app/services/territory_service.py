"""
Territory service – capture, spatial queries, and H3 grid operations.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import h3
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.territory import TerritoryCell
from app.models.user import User
from app.models.run import RunTerritoryCapture


async def capture_territory(
    db: AsyncSession,
    user: User,
    h3_index: str,
    latitude: float,
    longitude: float,
    run_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Capture or re-capture a territory cell.

    Returns a dict with capture result info.
    """
    # Validate the H3 index
    if not h3.is_valid_cell(h3_index):
        return {"success": False, "message": "Invalid H3 index", "xp_gained": 0}

    # Look up existing cell
    result = await db.execute(
        select(TerritoryCell).where(TerritoryCell.h3_index == h3_index)
    )
    cell = result.scalar_one_or_none()

    xp_gained = 0

    if cell is None:
        # New territory – create it
        center = h3.cell_to_latlng(h3_index)  # returns (lat, lng)
        cell = TerritoryCell(
            h3_index=h3_index,
            owner_id=user.id,
            center_lat=center[0],
            center_lng=center[1],
            capture_count=1,
            defense_points=10,
            xp_value=10,
        )
        db.add(cell)
        xp_gained = 10
        user.territories_held += 1
        user.xp_points += xp_gained
        message = "Territory captured!"

    elif cell.owner_id == user.id:
        # User already owns it – reinforce
        cell.defense_points += 5
        cell.capture_count += 1
        xp_gained = 5
        user.xp_points += xp_gained
        message = "Territory reinforced!"

    elif cell.owner_id is None:
        # Unclaimed territory
        cell.owner_id = user.id
        cell.captured_at = datetime.now(timezone.utc)
        cell.capture_count += 1
        xp_gained = 10
        user.territories_held += 1
        user.xp_points += xp_gained
        message = "Unclaimed territory captured!"

    else:
        # Contested – take from another player
        old_owner_id = cell.owner_id

        # Decrease old owner's count
        old_owner_result = await db.execute(
            select(User).where(User.id == old_owner_id)
        )
        old_owner = old_owner_result.scalar_one_or_none()
        if old_owner:
            old_owner.territories_held = max(0, old_owner.territories_held - 1)

        cell.owner_id = user.id
        cell.captured_at = datetime.now(timezone.utc)
        cell.capture_count += 1
        cell.defense_points = 10  # Reset defense
        xp_gained = 15  # Extra XP for taking from opponent
        user.territories_held += 1
        user.xp_points += xp_gained
        message = "Territory conquered from another player!"

    # Log capture in run if applicable
    if run_id:
        run_capture = RunTerritoryCapture(
            run_id=run_id,
            territory_h3=h3_index,
        )
        db.add(run_capture)

    await db.flush()

    return {
        "success": True,
        "message": message,
        "territory": cell,
        "xp_gained": xp_gained,
    }


async def get_territories_in_bounds(
    db: AsyncSession,
    west: float,
    south: float,
    east: float,
    north: float,
) -> List[Dict[str, Any]]:
    """
    Fetch all territory cells whose center falls within the given bounding box.
    Returns GeoJSON-ready feature dicts.
    """
    query = (
        select(TerritoryCell, User.username, User.avatar_color)
        .outerjoin(User, TerritoryCell.owner_id == User.id)
        .where(
            and_(
                TerritoryCell.center_lat >= south,
                TerritoryCell.center_lat <= north,
                TerritoryCell.center_lng >= west,
                TerritoryCell.center_lng <= east,
            )
        )
    )

    result = await db.execute(query)
    rows = result.all()

    features = []
    for cell, username, avatar_color in rows:
        # Build hex boundary polygon for GeoJSON
        boundary = h3.cell_to_boundary(cell.h3_index)
        # Convert to [lng, lat] and close the ring
        coords = [[lng, lat] for lat, lng in boundary]
        coords.append(coords[0])

        feature = {
            "type": "Feature",
            "properties": {
                "id": cell.id,
                "h3_index": cell.h3_index,
                "owner_id": cell.owner_id,
                "owner_username": username,
                "owner_avatar_color": avatar_color,
                "capture_count": cell.capture_count,
                "defense_points": cell.defense_points,
                "xp_value": cell.xp_value,
                "captured_at": cell.captured_at.isoformat() if cell.captured_at else None,
            },
            "geometry": {
                "type": "Polygon",
                "coordinates": [coords],
            },
        }
        features.append(feature)

    return features


async def get_nearby_territories(
    db: AsyncSession,
    latitude: float,
    longitude: float,
    radius: int = 2,
) -> List[Dict[str, Any]]:
    """
    Get territories near a point using H3 grid_disk.

    *radius* is the number of hex rings (1 = immediate neighbors only).
    """
    center_h3 = h3.latlng_to_cell(latitude, longitude, settings.H3_RESOLUTION)
    disk_indices = h3.grid_disk(center_h3, radius)

    # Fetch existing cells
    result = await db.execute(
        select(TerritoryCell, User.username, User.avatar_color)
        .outerjoin(User, TerritoryCell.owner_id == User.id)
        .where(TerritoryCell.h3_index.in_(disk_indices))
    )
    existing = result.all()
    existing_indices = {row[0].h3_index for row in existing}

    territories = []

    # Return existing territories
    for cell, username, avatar_color in existing:
        boundary = h3.cell_to_boundary(cell.h3_index)
        coords = [[lng, lat] for lat, lng in boundary]
        coords.append(coords[0])
        territories.append({
            "type": "Feature",
            "properties": {
                "id": cell.id,
                "h3_index": cell.h3_index,
                "owner_id": cell.owner_id,
                "owner_username": username,
                "owner_avatar_color": avatar_color,
                "capture_count": cell.capture_count,
                "defense_points": cell.defense_points,
                "xp_value": cell.xp_value,
                "captured_at": cell.captured_at.isoformat() if cell.captured_at else None,
                "status": "captured",
            },
            "geometry": {
                "type": "Polygon",
                "coordinates": [coords],
            },
        })

    # Also return unclaimed hexes so the frontend can render the grid
    for idx in disk_indices:
        if idx not in existing_indices:
            boundary = h3.cell_to_boundary(idx)
            coords = [[lng, lat] for lat, lng in boundary]
            coords.append(coords[0])
            territories.append({
                "type": "Feature",
                "properties": {
                    "h3_index": idx,
                    "owner_id": None,
                    "owner_username": None,
                    "owner_avatar_color": None,
                    "capture_count": 0,
                    "defense_points": 0,
                    "xp_value": 10,
                    "status": "unclaimed",
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [coords],
                },
            })

    return territories


async def get_territory_stats(
    db: AsyncSession, user_id: int
) -> Dict[str, Any]:
    """Return aggregate territory stats for a user."""
    result = await db.execute(
        select(
            func.count(TerritoryCell.id).label("total"),
            func.coalesce(func.sum(TerritoryCell.xp_value), 0).label("total_xp"),
            func.coalesce(func.sum(TerritoryCell.capture_count), 0).label("total_captures"),
        ).where(TerritoryCell.owner_id == user_id)
    )
    row = result.one()

    # Most-captured territory
    most_result = await db.execute(
        select(TerritoryCell.h3_index)
        .where(TerritoryCell.owner_id == user_id)
        .order_by(TerritoryCell.capture_count.desc())
        .limit(1)
    )
    most = most_result.scalar_one_or_none()

    return {
        "total_territories": row.total,
        "total_xp_from_territories": row.total_xp,
        "most_captured_territory": most,
        "total_capture_count": row.total_captures,
    }
