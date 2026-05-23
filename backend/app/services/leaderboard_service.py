"""
Leaderboard service – rankings by various criteria.
"""

from typing import Any, Dict, List

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


async def get_leaderboard(
    db: AsyncSession,
    sort_by: str = "xp_points",
    skip: int = 0,
    limit: int = 20,
) -> List[Dict[str, Any]]:
    """
    Retrieve ranked leaderboard sorted by the given column.

    Supported sort_by values:
        - "territories" → territories_held
        - "distance"    → total_distance_km
        - "battles"     → battles_won
        - "overall"     → xp_points  (default)
    """
    column_map = {
        "territories": User.territories_held,
        "distance": User.total_distance_km,
        "battles": User.battles_won,
        "overall": User.xp_points,
    }
    order_col = column_map.get(sort_by, User.xp_points)

    result = await db.execute(
        select(User)
        .order_by(order_col.desc())
        .offset(skip)
        .limit(limit)
    )
    users = result.scalars().all()

    entries = []
    for rank_index, user in enumerate(users, start=skip + 1):
        value = getattr(user, order_col.key, 0)
        entries.append({
            "rank": rank_index,
            "user": {
                "id": user.id,
                "username": user.username,
                "avatar_color": user.avatar_color,
                "total_distance_km": user.total_distance_km,
                "total_runs": user.total_runs,
                "territories_held": user.territories_held,
                "battles_won": user.battles_won,
                "battles_lost": user.battles_lost,
                "xp_points": user.xp_points,
            },
            "value": float(value) if value else 0.0,
        })

    return entries
