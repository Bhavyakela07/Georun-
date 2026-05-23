"""
Pydantic schemas for battle-related requests and responses.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class BattleChallengeRequest(BaseModel):
    territory_h3: str = Field(..., description="H3 index of the territory to contest")


class BattleResponse(BaseModel):
    id: int
    challenger_id: int
    challenger_username: Optional[str] = None
    defender_id: int
    defender_username: Optional[str] = None
    territory_h3: str
    status: str
    challenger_distance: float
    defender_distance: float
    winner_id: Optional[int] = None
    winner_username: Optional[str] = None
    started_at: datetime
    expires_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class BattleResolveRequest(BaseModel):
    challenger_distance: Optional[float] = Field(
        None, description="Override challenger distance (normally tracked automatically)"
    )
    defender_distance: Optional[float] = Field(
        None, description="Override defender distance"
    )


class BattleHistoryResponse(BaseModel):
    battles: list[BattleResponse]
    total: int
    wins: int
    losses: int
