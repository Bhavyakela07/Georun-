"""
Common FastAPI dependencies shared across routers.
"""

from typing import Optional

from fastapi import Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User


# ── Pagination dependency ──────────────────────────────────────────────
class PaginationParams:
    """Extracts ``skip`` / ``limit`` from query parameters."""

    def __init__(
        self,
        skip: int = Query(0, ge=0, description="Records to skip"),
        limit: int = Query(20, ge=1, le=100, description="Max records to return"),
    ):
        self.skip = skip
        self.limit = limit


# ── Bounds dependency (for map viewport) ───────────────────────────────
class BoundsParams:
    """Extracts ``west, south, east, north`` bounding-box from a single query param."""

    def __init__(
        self,
        bounds: Optional[str] = Query(
            None,
            description="Map viewport bounds as 'west,south,east,north'",
        ),
    ):
        if bounds:
            parts = [float(p) for p in bounds.split(",")]
            if len(parts) != 4:
                raise ValueError("bounds must have exactly 4 comma-separated floats")
            self.west, self.south, self.east, self.north = parts
            self.has_bounds = True
        else:
            self.west = self.south = self.east = self.north = 0.0
            self.has_bounds = False


# Re-export for convenience so routers can do:
#   from app.core.dependencies import DbSession, CurrentUser
DbSession = Depends(get_db)
CurrentUser = Depends(get_current_user)
