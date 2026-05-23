"""
Pydantic schemas for route optimization requests and responses.
"""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class RouteOptimizeRequest(BaseModel):
    start_lat: float = Field(..., ge=-90, le=90)
    start_lng: float = Field(..., ge=-180, le=180)
    target_h3_indices: List[str] = Field(
        ...,
        min_length=1,
        max_length=20,
        description="H3 indices of territories to capture",
    )
    max_distance_km: Optional[float] = Field(
        10.0, description="Maximum route distance in km"
    )


class RouteWaypoint(BaseModel):
    latitude: float
    longitude: float
    h3_index: Optional[str] = None
    order: int


class RouteOptimizeResponse(BaseModel):
    total_distance_km: float
    estimated_duration_min: float
    waypoints: List[RouteWaypoint]
    route_geojson: Optional[Dict[str, Any]] = None
    territories_on_route: int


class RunStartRequest(BaseModel):
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)


class RunPointRequest(BaseModel):
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    accuracy: Optional[float] = None
    speed: Optional[float] = None
    altitude: Optional[float] = None
    heart_rate: Optional[int] = None


class RunEndRequest(BaseModel):
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class RunResponse(BaseModel):
    id: int
    user_id: int
    status: str
    start_time: Any
    end_time: Optional[Any] = None
    distance_km: float
    duration_min: float
    avg_pace_min_per_km: Optional[float] = None
    avg_heart_rate: Optional[int] = None
    calories_burned: float
    elevation_gain_m: float
    territories_captured: int
    route_geojson: Optional[Dict[str, Any]] = None
    created_at: Any

    model_config = {"from_attributes": True}


class RunHistoryResponse(BaseModel):
    runs: List[RunResponse]
    total: int
