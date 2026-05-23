"""
Battle service – challenge, resolve, and query battles.
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.battle import Battle
from app.models.territory import TerritoryCell
from app.models.user import User


async def create_challenge(
    db: AsyncSession,
    challenger: User,
    territory_h3: str,
) -> Dict[str, Any]:
    """
    Create a battle challenge for a territory.

    The territory must be owned by someone other than the challenger.
    """
    # Check territory exists and is owned by another user
    result = await db.execute(
        select(TerritoryCell).where(TerritoryCell.h3_index == territory_h3)
    )
    cell = result.scalar_one_or_none()

    if not cell:
        return {"success": False, "message": "Territory not found"}

    if cell.owner_id is None:
        return {"success": False, "message": "Territory is unclaimed – capture it directly"}

    if cell.owner_id == challenger.id:
        return {"success": False, "message": "You already own this territory"}

    # Check no active battle on this territory already
    existing = await db.execute(
        select(Battle).where(
            and_(
                Battle.territory_h3 == territory_h3,
                Battle.status.in_(["pending", "active"]),
            )
        )
    )
    if existing.scalar_one_or_none():
        return {"success": False, "message": "Battle already in progress for this territory"}

    now = datetime.now(timezone.utc)
    battle = Battle(
        challenger_id=challenger.id,
        defender_id=cell.owner_id,
        territory_h3=territory_h3,
        status="active",
        started_at=now,
        expires_at=now + timedelta(hours=24),
    )
    db.add(battle)
    await db.flush()

    return {"success": True, "message": "Battle started!", "battle": battle}


async def resolve_battle(
    db: AsyncSession,
    battle_id: int,
    user_id: int,
    challenger_distance: Optional[float] = None,
    defender_distance: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Resolve a battle – the player who ran more distance in the contested
    territory zone wins.
    """
    result = await db.execute(
        select(Battle).where(Battle.id == battle_id)
    )
    battle = result.scalar_one_or_none()

    if not battle:
        return {"success": False, "message": "Battle not found"}

    if battle.status not in ("pending", "active"):
        return {"success": False, "message": f"Battle is already {battle.status}"}

    # Only participants can resolve
    if user_id not in (battle.challenger_id, battle.defender_id):
        return {"success": False, "message": "You are not a participant in this battle"}

    # Update distances if provided
    if challenger_distance is not None:
        battle.challenger_distance = challenger_distance
    if defender_distance is not None:
        battle.defender_distance = defender_distance

    # Determine winner
    if battle.challenger_distance > battle.defender_distance:
        winner_id = battle.challenger_id
        loser_id = battle.defender_id
    elif battle.defender_distance > battle.challenger_distance:
        winner_id = battle.defender_id
        loser_id = battle.challenger_id
    else:
        # Tie goes to defender
        winner_id = battle.defender_id
        loser_id = battle.challenger_id

    battle.winner_id = winner_id
    battle.status = "resolved"
    battle.resolved_at = datetime.now(timezone.utc)

    # Update user stats
    winner_result = await db.execute(select(User).where(User.id == winner_id))
    winner = winner_result.scalar_one_or_none()
    loser_result = await db.execute(select(User).where(User.id == loser_id))
    loser = loser_result.scalar_one_or_none()

    if winner:
        winner.battles_won += 1
        winner.xp_points += 50  # Battle victory XP

    if loser:
        loser.battles_lost += 1

    # Transfer territory if challenger won
    if winner_id == battle.challenger_id:
        cell_result = await db.execute(
            select(TerritoryCell).where(
                TerritoryCell.h3_index == battle.territory_h3
            )
        )
        cell = cell_result.scalar_one_or_none()
        if cell:
            if loser:
                loser.territories_held = max(0, loser.territories_held - 1)
            cell.owner_id = winner_id
            cell.captured_at = datetime.now(timezone.utc)
            cell.defense_points = 10
            if winner:
                winner.territories_held += 1

    await db.flush()

    return {
        "success": True,
        "message": "Battle resolved!",
        "winner_id": winner_id,
        "battle": battle,
    }


async def get_active_battles(
    db: AsyncSession, user_id: int
) -> List[Dict[str, Any]]:
    """Get all active/pending battles for a user."""
    result = await db.execute(
        select(
            Battle,
            User.username.label("challenger_username"),
        )
        .join(User, Battle.challenger_id == User.id)
        .where(
            and_(
                or_(
                    Battle.challenger_id == user_id,
                    Battle.defender_id == user_id,
                ),
                Battle.status.in_(["pending", "active"]),
            )
        )
        .order_by(Battle.started_at.desc())
    )
    rows = result.all()

    battles = []
    for battle, challenger_username in rows:
        # Fetch defender username
        def_result = await db.execute(
            select(User.username).where(User.id == battle.defender_id)
        )
        defender_username = def_result.scalar_one_or_none()

        battles.append({
            "id": battle.id,
            "challenger_id": battle.challenger_id,
            "challenger_username": challenger_username,
            "defender_id": battle.defender_id,
            "defender_username": defender_username,
            "territory_h3": battle.territory_h3,
            "status": battle.status,
            "challenger_distance": battle.challenger_distance,
            "defender_distance": battle.defender_distance,
            "started_at": battle.started_at,
            "expires_at": battle.expires_at,
        })

    return battles


async def get_battle_history(
    db: AsyncSession,
    user_id: int,
    skip: int = 0,
    limit: int = 20,
) -> Dict[str, Any]:
    """Get paginated battle history and aggregate stats."""
    # Total count
    count_result = await db.execute(
        select(func.count(Battle.id)).where(
            or_(
                Battle.challenger_id == user_id,
                Battle.defender_id == user_id,
            )
        )
    )
    total = count_result.scalar() or 0

    # Wins/losses
    wins_result = await db.execute(
        select(func.count(Battle.id)).where(
            and_(Battle.winner_id == user_id, Battle.status == "resolved")
        )
    )
    wins = wins_result.scalar() or 0

    losses_result = await db.execute(
        select(func.count(Battle.id)).where(
            and_(
                Battle.status == "resolved",
                Battle.winner_id != user_id,
                or_(
                    Battle.challenger_id == user_id,
                    Battle.defender_id == user_id,
                ),
            )
        )
    )
    losses = losses_result.scalar() or 0

    # Paginated battles
    result = await db.execute(
        select(Battle)
        .where(
            or_(
                Battle.challenger_id == user_id,
                Battle.defender_id == user_id,
            )
        )
        .order_by(Battle.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    battles = result.scalars().all()

    # Enrich with usernames
    enriched = []
    for b in battles:
        ch_result = await db.execute(
            select(User.username).where(User.id == b.challenger_id)
        )
        def_result = await db.execute(
            select(User.username).where(User.id == b.defender_id)
        )
        win_result = None
        if b.winner_id:
            win_result_q = await db.execute(
                select(User.username).where(User.id == b.winner_id)
            )
            win_result = win_result_q.scalar_one_or_none()

        enriched.append({
            "id": b.id,
            "challenger_id": b.challenger_id,
            "challenger_username": ch_result.scalar_one_or_none(),
            "defender_id": b.defender_id,
            "defender_username": def_result.scalar_one_or_none(),
            "territory_h3": b.territory_h3,
            "status": b.status,
            "challenger_distance": b.challenger_distance,
            "defender_distance": b.defender_distance,
            "winner_id": b.winner_id,
            "winner_username": win_result,
            "started_at": b.started_at,
            "expires_at": b.expires_at,
            "resolved_at": b.resolved_at,
        })

    return {
        "battles": enriched,
        "total": total,
        "wins": wins,
        "losses": losses,
    }
