"""
Seed demo data into the TerraRun database.

Works with both SQLite (local dev) and PostgreSQL.
Run with: python -m seed.seed_demo   (from the backend/ directory)
"""

import asyncio
import hashlib
import os
import sys
from datetime import datetime, timedelta, timezone
from typing import List

# Add parent directory to path so we can import app modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import h3
from passlib.context import CryptContext

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import async_session_factory, create_tables, engine
from app.models.user import User
from app.models.territory import TerritoryCell
from app.models.run import Run, RunPoint
from app.models.battle import Battle

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# ── Demo users ─────────────────────────────────────────────────────────

DEMO_USERS = [
    {
        "username": "shadowrunner",
        "email": "shadow@terrarun.dev",
        "avatar_color": "#00ff88",
        "weight_kg": 72.0,
        "height_cm": 178.0,
        "age": 28,
        "gender": "male",
        "total_distance_km": 142.5,
        "total_runs": 23,
        "total_calories": 9850.0,
        "battles_won": 8,
        "battles_lost": 3,
        "xp_points": 2450,
    },
    {
        "username": "neonblaze",
        "email": "neon@terrarun.dev",
        "avatar_color": "#ff4444",
        "weight_kg": 65.0,
        "height_cm": 165.0,
        "age": 25,
        "gender": "female",
        "total_distance_km": 98.3,
        "total_runs": 18,
        "total_calories": 6720.0,
        "battles_won": 5,
        "battles_lost": 4,
        "xp_points": 1890,
    },
    {
        "username": "gridmaster",
        "email": "grid@terrarun.dev",
        "avatar_color": "#9b59ff",
        "weight_kg": 80.0,
        "height_cm": 182.0,
        "age": 32,
        "gender": "male",
        "total_distance_km": 210.7,
        "total_runs": 35,
        "total_calories": 15200.0,
        "battles_won": 12,
        "battles_lost": 2,
        "xp_points": 3800,
    },
    {
        "username": "hexqueen",
        "email": "hex@terrarun.dev",
        "avatar_color": "#ffd700",
        "weight_kg": 58.0,
        "height_cm": 162.0,
        "age": 27,
        "gender": "female",
        "total_distance_km": 175.2,
        "total_runs": 28,
        "total_calories": 11500.0,
        "battles_won": 10,
        "battles_lost": 5,
        "xp_points": 3200,
    },
    {
        "username": "terrabot",
        "email": "bot@terrarun.dev",
        "avatar_color": "#00bfff",
        "weight_kg": 75.0,
        "height_cm": 175.0,
        "age": 30,
        "gender": "other",
        "total_distance_km": 55.8,
        "total_runs": 10,
        "total_calories": 3800.0,
        "battles_won": 2,
        "battles_lost": 6,
        "xp_points": 950,
    },
    {
        "username": "speedfreak",
        "email": "speed@terrarun.dev",
        "avatar_color": "#ff6b35",
        "weight_kg": 68.0,
        "height_cm": 170.0,
        "age": 23,
        "gender": "male",
        "total_distance_km": 320.1,
        "total_runs": 52,
        "total_calories": 22000.0,
        "battles_won": 15,
        "battles_lost": 1,
        "xp_points": 5100,
    },
]

# Parul University Vadodara center for demo territories
CENTER_LAT = 22.2887
CENTER_LNG = 73.3634


async def seed_users(db: AsyncSession) -> List[User]:
    """Create demo users."""
    users = []
    hashed_pw = pwd_context.hash("demo1234")

    for u_data in DEMO_USERS:
        user = User(
            username=u_data["username"],
            email=u_data["email"],
            hashed_password=hashed_pw,
            avatar_color=u_data["avatar_color"],
            weight_kg=u_data["weight_kg"],
            height_cm=u_data["height_cm"],
            age=u_data["age"],
            gender=u_data["gender"],
            total_distance_km=u_data["total_distance_km"],
            total_runs=u_data["total_runs"],
            total_calories=u_data["total_calories"],
            battles_won=u_data["battles_won"],
            battles_lost=u_data["battles_lost"],
            xp_points=u_data["xp_points"],
        )
        db.add(user)
        users.append(user)

    await db.flush()
    print(f"  ✓ Created {len(users)} demo users (password: demo1234)")
    return users


async def seed_territories(db: AsyncSession, users: List[User]) -> List[TerritoryCell]:
    """Create ~60 territory cells around Bangalore."""
    cells = []

    # Get center hex and surrounding hexes
    center_h3 = h3.latlng_to_cell(CENTER_LAT, CENTER_LNG, 9)

    # Ring 0-3 gives us roughly 60 hexes
    all_hexes = set()
    for ring in range(4):
        ring_hexes = h3.grid_disk(center_h3, ring)
        all_hexes.update(ring_hexes)

    hex_list = list(all_hexes)

    # Distribute territories among users + some unclaimed
    for i, hex_idx in enumerate(hex_list):
        center = h3.cell_to_latlng(hex_idx)

        if i < len(hex_list) * 0.7:
            # 70% owned by demo users
            owner = users[i % len(users)]
            cell = TerritoryCell(
                h3_index=hex_idx,
                owner_id=owner.id,
                center_lat=center[0],
                center_lng=center[1],
                capture_count=(i % 5) + 1,
                defense_points=10 + (i % 20),
                xp_value=10,
            )
        else:
            # 30% unclaimed
            cell = TerritoryCell(
                h3_index=hex_idx,
                owner_id=None,
                center_lat=center[0],
                center_lng=center[1],
                capture_count=0,
                defense_points=0,
                xp_value=10,
            )

        db.add(cell)
        cells.append(cell)

    await db.flush()

    # Update territory counts for users
    for user in users:
        count = sum(1 for c in cells if c.owner_id == user.id)
        user.territories_held = count

    await db.flush()
    print(f"  ✓ Created {len(cells)} territory cells ({int(len(hex_list) * 0.7)} owned, {len(hex_list) - int(len(hex_list) * 0.7)} unclaimed)")
    return cells


async def seed_runs(db: AsyncSession, users: List[User]) -> List[Run]:
    """Create sample run history."""
    runs = []
    now = datetime.now(timezone.utc)

    run_templates = [
        {"distance_km": 5.2, "duration_min": 28.5, "pace": 5.48, "calories": 380, "territories": 3},
        {"distance_km": 8.1, "duration_min": 45.0, "pace": 5.56, "calories": 590, "territories": 5},
        {"distance_km": 3.0, "duration_min": 18.0, "pace": 6.00, "calories": 220, "territories": 2},
        {"distance_km": 10.5, "duration_min": 55.0, "pace": 5.24, "calories": 750, "territories": 7},
        {"distance_km": 6.7, "duration_min": 38.0, "pace": 5.67, "calories": 480, "territories": 4},
        {"distance_km": 4.2, "duration_min": 24.0, "pace": 5.71, "calories": 310, "territories": 2},
        {"distance_km": 12.0, "duration_min": 68.0, "pace": 5.67, "calories": 870, "territories": 8},
        {"distance_km": 7.5, "duration_min": 42.0, "pace": 5.60, "calories": 540, "territories": 5},
        {"distance_km": 2.5, "duration_min": 16.0, "pace": 6.40, "calories": 180, "territories": 1},
        {"distance_km": 15.0, "duration_min": 82.0, "pace": 5.47, "calories": 1080, "territories": 10},
    ]

    for i, template in enumerate(run_templates):
        user = users[i % len(users)]
        start_time = now - timedelta(days=len(run_templates) - i, hours=8)
        end_time = start_time + timedelta(minutes=template["duration_min"])

        run = Run(
            user_id=user.id,
            status="completed",
            start_time=start_time,
            end_time=end_time,
            distance_km=template["distance_km"],
            duration_min=template["duration_min"],
            avg_pace_min_per_km=template["pace"],
            calories_burned=template["calories"],
            elevation_gain_m=float(i * 15 + 20),
            territories_captured=template["territories"],
            route_geojson={
                "type": "Feature",
                "geometry": {
                    "type": "LineString",
                    "coordinates": [
                        [CENTER_LNG + (j * 0.001), CENTER_LAT + (j * 0.001)]
                        for j in range(10)
                    ],
                },
                "properties": {
                    "distance_km": template["distance_km"],
                    "duration_min": template["duration_min"],
                },
            },
        )
        db.add(run)
        runs.append(run)

    await db.flush()
    print(f"  ✓ Created {len(runs)} sample runs")
    return runs


async def seed_battles(db: AsyncSession, users: List[User], cells: List[TerritoryCell]):
    """Create sample battles."""
    now = datetime.now(timezone.utc)
    owned_cells = [c for c in cells if c.owner_id is not None]

    battles = [
        # 3 resolved battles
        Battle(
            challenger_id=users[0].id,
            defender_id=users[1].id,
            territory_h3=owned_cells[0].h3_index if owned_cells else "892a1008003ffff",
            status="resolved",
            challenger_distance=5.2,
            defender_distance=3.8,
            winner_id=users[0].id,
            started_at=now - timedelta(days=5),
            expires_at=now - timedelta(days=4),
            resolved_at=now - timedelta(days=4, hours=12),
        ),
        Battle(
            challenger_id=users[2].id,
            defender_id=users[3].id,
            territory_h3=owned_cells[1].h3_index if len(owned_cells) > 1 else "892a1008007ffff",
            status="resolved",
            challenger_distance=7.1,
            defender_distance=8.4,
            winner_id=users[3].id,
            started_at=now - timedelta(days=3),
            expires_at=now - timedelta(days=2),
            resolved_at=now - timedelta(days=2, hours=6),
        ),
        Battle(
            challenger_id=users[4].id,
            defender_id=users[0].id,
            territory_h3=owned_cells[2].h3_index if len(owned_cells) > 2 else "892a100800bffff",
            status="resolved",
            challenger_distance=4.0,
            defender_distance=6.5,
            winner_id=users[0].id,
            started_at=now - timedelta(days=2),
            expires_at=now - timedelta(days=1),
            resolved_at=now - timedelta(days=1, hours=8),
        ),
        # 2 active battles
        Battle(
            challenger_id=users[1].id,
            defender_id=users[2].id,
            territory_h3=owned_cells[3].h3_index if len(owned_cells) > 3 else "892a100800fffff",
            status="active",
            challenger_distance=2.3,
            defender_distance=1.5,
            started_at=now - timedelta(hours=12),
            expires_at=now + timedelta(hours=12),
        ),
        Battle(
            challenger_id=users[5].id,
            defender_id=users[3].id,
            territory_h3=owned_cells[4].h3_index if len(owned_cells) > 4 else "892a1008013ffff",
            status="active",
            challenger_distance=0.0,
            defender_distance=0.0,
            started_at=now - timedelta(hours=2),
            expires_at=now + timedelta(hours=22),
        ),
    ]

    for b in battles:
        db.add(b)

    await db.flush()
    print(f"  ✓ Created {len(battles)} sample battles (3 resolved, 2 active)")


async def main():
    """Run the seeding process."""
    print("\n🌱 TerraRun Demo Data Seeder")
    print("=" * 40)

    # Create tables first
    await create_tables()
    print("  ✓ Database tables created/verified")

    async with async_session_factory() as db:
        try:
            # Check if data already exists
            from sqlalchemy import select, func
            result = await db.execute(select(func.count(User.id)))
            user_count = result.scalar() or 0

            if user_count > 0:
                print(f"\n  ⚠ Database already has {user_count} users.")
                print("  Clearing existing data and re-seeding...\n")

                # Clear existing data in order (respect FK constraints)
                await db.execute(text("DELETE FROM battles"))
                await db.execute(text("DELETE FROM run_territory_captures"))
                await db.execute(text("DELETE FROM run_points"))
                await db.execute(text("DELETE FROM runs"))
                await db.execute(text("DELETE FROM territory_cells"))
                await db.execute(text("DELETE FROM users"))
                await db.commit()

            # Seed in order
            users = await seed_users(db)
            cells = await seed_territories(db, users)
            runs = await seed_runs(db, users)
            await seed_battles(db, users, cells)

            await db.commit()

            print("\n" + "=" * 40)
            print("✅ Demo data seeded successfully!")
            print(f"\n📋 Login credentials for all users:")
            print(f"   Password: demo1234")
            print(f"   Users: {', '.join(u['username'] for u in DEMO_USERS)}")
            print(f"\n🗺️  Territories centered at: Parul University ({CENTER_LAT}, {CENTER_LNG})")
            print()

        except Exception as e:
            await db.rollback()
            print(f"\n❌ Seeding failed: {e}")
            raise
        finally:
            await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
