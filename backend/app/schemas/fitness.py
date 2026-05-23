"""
Pydantic schemas for fitness / ML-related requests and responses.
"""

from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class CaloriePredictionRequest(BaseModel):
    distance_km: float = Field(..., gt=0)
    duration_min: float = Field(..., gt=0)
    weight_kg: Optional[float] = Field(70.0)
    age: Optional[int] = None
    gender: Optional[str] = None


class CaloriePredictionResponse(BaseModel):
    estimated_calories: float
    met_value: float
    method: str = "MET-based"


class PaceTrendPoint(BaseModel):
    date: str
    pace: float


class PaceTrendResponse(BaseModel):
    data_points: List[PaceTrendPoint]
    trend_direction: str  # "improving", "stable", "declining"
    avg_pace: float
    predicted_next_pace: Optional[float] = None


class TrainingDay(BaseModel):
    day: str
    workout_type: str
    description: str
    target_distance_km: Optional[float] = None
    target_duration_min: Optional[float] = None
    intensity: str  # "easy", "moderate", "hard", "rest"


class TrainingPlan(BaseModel):
    plan_name: str
    weekly_distance_km: float
    days: List[TrainingDay]
    tips: List[str]


class FitnessSummary(BaseModel):
    total_distance_km: float
    total_runs: int
    total_calories: float
    avg_pace_min_per_km: Optional[float] = None
    avg_heart_rate: Optional[int] = None
    avg_distance_per_run: Optional[float] = None
    current_streak_days: int = 0
    territories_held: int = 0
    xp_points: int = 0
    fitness_level: str = "beginner"
