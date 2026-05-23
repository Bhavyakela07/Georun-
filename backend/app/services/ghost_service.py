"""
Ghost Runner – AI-simulated opponent that runs virtually alongside the user.

Spawns a background asyncio task that moves a virtual runner along a
pre-computed route through nearby territories, broadcasting its position
via WebSocket every few seconds.
"""

import asyncio
import logging
import math
import random
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import h3

from app.core.config import settings

logger = logging.getLogger(__name__)

# ── Constants ──────────────────────────────────────────────────────────
GHOST_TICK_INTERVAL = 3          # seconds between position updates
GHOST_DEFAULT_PACE = 5.0         # min/km  (adjustable difficulty)
GHOST_NAMES = [
    "Phantom", "ShadowStrike", "NightHawk", "BlitzGhost",
    "SpeedWraith", "HexSpecter", "GridReaper", "NeonShade",
]
GHOST_COLORS = [
    "#ff4444", "#ff6600", "#cc00ff", "#ff0066",
    "#e63946", "#d90429", "#ff006e", "#8338ec",
]

# ── In-memory registry of active ghost sessions ────────────────────────
# Maps ghost_session_id → GhostSession
_active_ghosts: Dict[str, "GhostSession"] = {}


def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in km."""
    R = 6371.0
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


def _interpolate_point(
    start: Tuple[float, float],
    end: Tuple[float, float],
    fraction: float,
) -> Tuple[float, float]:
    """Linearly interpolate between two (lat, lng) points."""
    lat = start[0] + (end[0] - start[0]) * fraction
    lng = start[1] + (end[1] - start[1]) * fraction
    return (lat, lng)


def _generate_ghost_route(
    start_lat: float,
    start_lng: float,
    num_waypoints: int = 8,
) -> List[Tuple[float, float]]:
    """
    Generate a plausible running route for the ghost around the start point.
    
    The ghost spirals outward through nearby H3 cells to simulate
    a runner trying to capture territory.
    """
    route: List[Tuple[float, float]] = [(start_lat, start_lng)]
    
    # Get the center H3 cell and expand outward
    center_h3 = h3.latlng_to_cell(start_lat, start_lng, settings.H3_RESOLUTION)
    
    # Use grid_disk with increasing radius to get territory targets
    ring_cells = list(h3.grid_disk(center_h3, 3))
    random.shuffle(ring_cells)
    
    # Pick a subset as waypoints
    selected = ring_cells[:num_waypoints]
    for cell in selected:
        lat, lng = h3.cell_to_latlng(cell)
        route.append((lat, lng))
    
    # Close the loop by heading back toward start
    route.append((start_lat, start_lng))
    
    return route


class GhostSession:
    """Represents a single active ghost runner simulation."""

    def __init__(
        self,
        session_id: str,
        user_id: int,
        start_lat: float,
        start_lng: float,
        pace_min_per_km: float = GHOST_DEFAULT_PACE,
        ghost_name: Optional[str] = None,
        ghost_color: Optional[str] = None,
    ) -> None:
        self.session_id = session_id
        self.user_id = user_id
        self.ghost_name = ghost_name or random.choice(GHOST_NAMES)
        self.ghost_color = ghost_color or random.choice(GHOST_COLORS)
        self.pace = pace_min_per_km
        self.started_at = datetime.now(timezone.utc)
        self.is_active = True

        # Route & position tracking
        self.route = _generate_ghost_route(start_lat, start_lng)
        self.current_segment_idx = 0
        self.segment_progress = 0.0  # 0.0 → 1.0 within current segment
        self.total_distance_km = 0.0
        self.breadcrumbs: List[Tuple[float, float]] = [(start_lat, start_lng)]
        self.territories_captured: List[str] = []
        self.current_lat = start_lat
        self.current_lng = start_lng

        # Background task handle
        self._task: Optional[asyncio.Task] = None

    @property
    def speed_km_per_sec(self) -> float:
        """Convert pace (min/km) to km/s."""
        return 1.0 / (self.pace * 60.0)

    def start(self, broadcast_fn) -> None:
        """Launch the background simulation loop."""
        self._task = asyncio.create_task(self._run_loop(broadcast_fn))
        _active_ghosts[self.session_id] = self
        logger.info(
            "Ghost '%s' started for user %d (session %s)",
            self.ghost_name, self.user_id, self.session_id,
        )

    async def stop(self) -> Dict[str, Any]:
        """Stop the ghost simulation and return final stats."""
        self.is_active = False
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

        _active_ghosts.pop(self.session_id, None)
        logger.info(
            "Ghost '%s' stopped. Distance: %.2f km, Territories: %d",
            self.ghost_name, self.total_distance_km, len(self.territories_captured),
        )
        return self.get_summary()

    def get_summary(self) -> Dict[str, Any]:
        """Return current ghost state as a JSON-serialisable dict."""
        return {
            "session_id": self.session_id,
            "ghost_name": self.ghost_name,
            "ghost_color": self.ghost_color,
            "total_distance_km": round(self.total_distance_km, 3),
            "territories_captured": len(self.territories_captured),
            "breadcrumbs": [
                [lng, lat] for lat, lng in self.breadcrumbs  # GeoJSON format
            ],
            "current_position": {
                "latitude": self.current_lat,
                "longitude": self.current_lng,
            },
            "is_active": self.is_active,
        }

    # ── Simulation loop ────────────────────────────────────────────────

    async def _run_loop(self, broadcast_fn) -> None:
        """
        Core simulation tick loop.

        Every GHOST_TICK_INTERVAL seconds, advance the ghost along its route
        and broadcast the new position via WebSocket.
        """
        try:
            while self.is_active and self.current_segment_idx < len(self.route) - 1:
                await asyncio.sleep(GHOST_TICK_INTERVAL)
                if not self.is_active:
                    break

                # Calculate distance to travel this tick
                distance_this_tick = self.speed_km_per_sec * GHOST_TICK_INTERVAL

                # Advance along segments
                remaining = distance_this_tick
                while remaining > 0 and self.current_segment_idx < len(self.route) - 1:
                    seg_start = self.route[self.current_segment_idx]
                    seg_end = self.route[self.current_segment_idx + 1]
                    seg_length = _haversine_km(
                        seg_start[0], seg_start[1], seg_end[0], seg_end[1]
                    )

                    if seg_length < 0.001:
                        # Degenerate segment, skip
                        self.current_segment_idx += 1
                        continue

                    distance_left_in_seg = seg_length * (1.0 - self.segment_progress)

                    if remaining >= distance_left_in_seg:
                        # Finish this segment, move to next
                        remaining -= distance_left_in_seg
                        self.total_distance_km += distance_left_in_seg
                        self.current_segment_idx += 1
                        self.segment_progress = 0.0
                    else:
                        # Advance within current segment
                        self.segment_progress += remaining / seg_length
                        self.total_distance_km += remaining
                        remaining = 0

                # Update current position
                if self.current_segment_idx < len(self.route) - 1:
                    seg_start = self.route[self.current_segment_idx]
                    seg_end = self.route[self.current_segment_idx + 1]
                    pos = _interpolate_point(seg_start, seg_end, self.segment_progress)
                else:
                    pos = self.route[-1]

                self.current_lat, self.current_lng = pos
                self.breadcrumbs.append(pos)

                # Check territory capture
                h3_index = h3.latlng_to_cell(
                    self.current_lat, self.current_lng, settings.H3_RESOLUTION
                )
                if h3_index not in self.territories_captured:
                    self.territories_captured.append(h3_index)

                # Broadcast position update
                await broadcast_fn({
                    "type": "ghost_location_update",
                    "data": {
                        "session_id": self.session_id,
                        "ghost_name": self.ghost_name,
                        "ghost_color": self.ghost_color,
                        "latitude": self.current_lat,
                        "longitude": self.current_lng,
                        "total_distance_km": round(self.total_distance_km, 3),
                        "territories_captured": len(self.territories_captured),
                        "breadcrumbs": [
                            [lng, lat] for lat, lng in self.breadcrumbs[-50:]
                        ],
                    },
                })

            # Ghost finished its route
            if self.is_active:
                self.is_active = False
                await broadcast_fn({
                    "type": "ghost_finished",
                    "data": self.get_summary(),
                })
                _active_ghosts.pop(self.session_id, None)

        except asyncio.CancelledError:
            logger.info("Ghost '%s' task cancelled", self.ghost_name)
        except Exception as exc:
            logger.error("Ghost simulation error: %s", exc, exc_info=True)
            self.is_active = False
            _active_ghosts.pop(self.session_id, None)


# ── Module-level helpers ───────────────────────────────────────────────

def get_active_ghost(session_id: str) -> Optional[GhostSession]:
    """Look up an active ghost session by ID."""
    return _active_ghosts.get(session_id)


def get_ghosts_for_user(user_id: int) -> List[GhostSession]:
    """Return all active ghost sessions for a given user."""
    return [g for g in _active_ghosts.values() if g.user_id == user_id]


def list_all_ghosts() -> List[Dict[str, Any]]:
    """Return summaries of all active ghost sessions."""
    return [g.get_summary() for g in _active_ghosts.values()]
