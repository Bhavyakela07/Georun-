"""
Pydantic schemas for territory-related requests and responses.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class TerritoryCaptureRequest(BaseModel):
    h3_index: str = Field(..., description="H3 hex index to capture")
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    run_id: Optional[int] = Field(None, description="Active run ID if capturing during a run")


class TerritoryCellResponse(BaseModel):
    id: int
    h3_index: str
    owner_id: Optional[int] = None
    owner_username: Optional[str] = None
    owner_avatar_color: Optional[str] = None
    captured_at: Optional[datetime] = None
    capture_count: int
    defense_points: int
    xp_value: int
    center_lat: float
    center_lng: float

    model_config = {"from_attributes": True}


class TerritoryGeoJSON(BaseModel):
    """GeoJSON FeatureCollection for map rendering."""

    type: str = "FeatureCollection"
    features: List[Dict[str, Any]]


class TerritoryStats(BaseModel):
    total_territories: int
    total_xp_from_territories: int
    most_captured_territory: Optional[str] = None
    total_capture_count: int


class TerritoryCaptureResponse(BaseModel):
    success: bool
    message: str
    territory: Optional[TerritoryCellResponse] = None
    xp_gained: int = 0


class NearbyRequest(BaseModel):
    latitude: float
    longitude: float
    radius: int = Field(2, ge=1, le=5, description="H3 grid_disk ring count")
