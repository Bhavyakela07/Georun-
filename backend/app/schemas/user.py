"""
Pydantic schemas for user-related requests and responses.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


# ── Auth requests ──────────────────────────────────────────────────────
class UserRegister(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: str = Field(..., max_length=255)
    password: str = Field(..., min_length=6, max_length=128)


class UserLogin(BaseModel):
    username: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ── Profile ───────────────────────────────────────────────────────────
class UserProfileUpdate(BaseModel):
    weight_kg: Optional[float] = None
    height_cm: Optional[float] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    avatar_color: Optional[str] = None


class UserProfile(BaseModel):
    id: int
    username: str
    email: str
    weight_kg: float
    height_cm: float
    age: int
    gender: str
    avatar_color: str
    total_distance_km: float
    total_runs: int
    total_calories: float
    territories_held: int
    battles_won: int
    battles_lost: int
    xp_points: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class UserPublic(BaseModel):
    """Public view – no email or password."""

    id: int
    username: str
    avatar_color: str
    total_distance_km: float
    total_runs: int
    territories_held: int
    battles_won: int
    battles_lost: int
    xp_points: int

    model_config = {"from_attributes": True}


class LeaderboardEntry(BaseModel):
    rank: int
    user: UserPublic
    value: float
