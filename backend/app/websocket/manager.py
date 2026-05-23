"""
WebSocket connection manager for real-time event broadcasting.

Manages per-user WebSocket connections and provides helpers for sending
territory capture events, battle events, and arbitrary messages to
individual users or all connected clients.
"""

import logging
from typing import Any, Dict, List

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """
    Manages active WebSocket connections, keyed by user ID.

    A single user may have multiple connections (e.g. multiple browser tabs),
    so the internal data structure maps ``user_id → list[WebSocket]``.
    """

    def __init__(self) -> None:
        # user_id → list of active WebSocket connections
        self._connections: Dict[int, List[WebSocket]] = {}

    # ── Connection lifecycle ───────────────────────────────────────────

    async def connect(self, websocket: WebSocket, user_id: int) -> None:
        """Accept a WebSocket connection and register it for *user_id*."""
        await websocket.accept()

        if user_id not in self._connections:
            self._connections[user_id] = []
        self._connections[user_id].append(websocket)

        logger.info(
            "WebSocket connected: user_id=%d (total connections for user: %d)",
            user_id,
            len(self._connections[user_id]),
        )

    def disconnect(self, websocket: WebSocket, user_id: int) -> None:
        """Remove a WebSocket connection for *user_id*."""
        if user_id in self._connections:
            try:
                self._connections[user_id].remove(websocket)
            except ValueError:
                pass  # already removed

            # Clean up empty lists
            if not self._connections[user_id]:
                del self._connections[user_id]

        logger.info("WebSocket disconnected: user_id=%d", user_id)

    # ── Messaging primitives ───────────────────────────────────────────

    async def broadcast(self, message: Dict[str, Any]) -> None:
        """Send *message* as JSON to every connected client."""
        stale: List[tuple[int, WebSocket]] = []

        for user_id, sockets in self._connections.items():
            for ws in sockets:
                try:
                    await ws.send_json(message)
                except Exception:
                    stale.append((user_id, ws))

        # Clean up any broken connections discovered during broadcast
        for user_id, ws in stale:
            self.disconnect(ws, user_id)

    async def send_to_user(
        self, user_id: int, message: Dict[str, Any]
    ) -> None:
        """Send *message* as JSON to a specific user's connections."""
        sockets = self._connections.get(user_id, [])
        stale: List[WebSocket] = []

        for ws in sockets:
            try:
                await ws.send_json(message)
            except Exception:
                stale.append(ws)

        for ws in stale:
            self.disconnect(ws, user_id)

    # ── Domain-specific broadcasts ─────────────────────────────────────

    async def broadcast_territory_capture(
        self,
        h3_index: str,
        owner_id: int,
        owner_username: str,
        owner_color: str,
    ) -> None:
        """
        Broadcast a territory capture event to all connected clients.

        The frontend uses this to update the map in real time.
        """
        message = {
            "type": "territory_capture",
            "data": {
                "h3_index": h3_index,
                "owner_id": owner_id,
                "owner_username": owner_username,
                "owner_color": owner_color,
            },
        }
        await self.broadcast(message)
        logger.info(
            "Broadcast territory_capture: %s → user %d (%s)",
            h3_index,
            owner_id,
            owner_username,
        )

    async def broadcast_battle_event(self, battle_data: Dict[str, Any]) -> None:
        """
        Broadcast a battle event (challenge issued, resolved, etc.) to
        all connected clients.
        """
        message = {
            "type": "battle_event",
            "data": battle_data,
        }
        await self.broadcast(message)
        logger.info(
            "Broadcast battle_event: %s",
            battle_data.get("status", "unknown"),
        )

    # ── Introspection ──────────────────────────────────────────────────

    @property
    def active_connections_count(self) -> int:
        """Total number of active WebSocket connections across all users."""
        return sum(len(socks) for socks in self._connections.values())

    @property
    def connected_user_ids(self) -> List[int]:
        """List of user IDs with at least one active connection."""
        return list(self._connections.keys())


# ── Global singleton instance ──────────────────────────────────────────
# Imported by the main app and routers that need to push real-time events.
connection_manager = ConnectionManager()
