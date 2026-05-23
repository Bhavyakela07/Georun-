"""
Fitness analytics router for TerraRun.

Provides ML-powered endpoints for calorie estimation, pace trend
analysis, personalised training plans, and aggregated fitness summaries.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.ml.fitness_predictor import estimate_calories_met, predict_pace_trend
from app.ml.training_plan import TrainingPlanGenerator
from app.models.run import Run
from app.models.user import User
from app.schemas.fitness import (
    CaloriePredictionRequest,
    CaloriePredictionResponse,
    FitnessSummary,
    PaceTrendResponse,
    TrainingPlan,
)

router = APIRouter(prefix="/api/fitness", tags=["fitness"])


@router.post(
    "/predict-calories",
    response_model=CaloriePredictionResponse,
    summary="Predict calories burned for a run",
)
async def predict_calories(
    payload: CaloriePredictionRequest,
    current_user: User = Depends(get_current_user),
) -> CaloriePredictionResponse:
    """Estimate calories burned using the MET formula.

    Takes the run distance, duration, and user weight to compute
    pace and then estimate calorie expenditure.
    """
    weight = payload.weight_kg or current_user.weight_kg or 70.0
    duration_hours = payload.duration_min / 60.0
    pace = payload.duration_min / payload.distance_km if payload.distance_km > 0 else 7.0

    try:
        calories, met_value = estimate_calories_met(
            weight_kg=weight,
            duration_hours=duration_hours,
            pace_min_per_km=pace,
        )
    except (ValueError, ZeroDivisionError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid input for calorie prediction: {exc}",
        )

    return CaloriePredictionResponse(
        estimated_calories=calories,
        met_value=met_value,
    )


@router.get(
    "/pace-trend",
    response_model=PaceTrendResponse,
    summary="Get pace trend analysis",
)
async def pace_trend(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaceTrendResponse:
    """Analyse the authenticated user's pace data to identify trends."""
    result = await db.execute(
        select(Run)
        .where(Run.user_id == current_user.id)
        .order_by(Run.created_at.asc())
    )
    runs = result.scalars().all()

    if not runs:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No run data available. Complete at least one run to see pace trends.",
        )

    trend_data = predict_pace_trend(runs)
    return PaceTrendResponse(**trend_data)


@router.get(
    "/training-plan",
    response_model=TrainingPlan,
    summary="Get a personalised training plan",
)
async def training_plan(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TrainingPlan:
    """Generate a personalised weekly training plan."""
    result = await db.execute(
        select(Run)
        .where(Run.user_id == current_user.id)
        .order_by(Run.created_at.desc())
    )
    runs = result.scalars().all()

    # Build user profile dict and run history dicts for the generator
    user_profile = {
        "weight_kg": current_user.weight_kg or 70.0,
        "age": current_user.age or 25,
    }
    run_history = [
        {
            "distance_km": r.distance_km or 0.0,
            "duration_min": r.duration_min or 0.0,
            "avg_pace": r.avg_pace_min_per_km or 0.0,
        }
        for r in runs
    ]

    generator = TrainingPlanGenerator(
        user_profile=user_profile,
        run_history=run_history,
    )
    plan_data = generator.generate_weekly_plan()
    return TrainingPlan(**plan_data)


@router.get(
    "/summary",
    response_model=FitnessSummary,
    summary="Get aggregated fitness summary",
)
async def fitness_summary(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FitnessSummary:
    """Return an aggregated fitness summary for the authenticated user."""
    result = await db.execute(
        select(
            func.count(Run.id).label("run_count"),
            func.coalesce(func.sum(Run.distance_km), 0.0).label("total_distance"),
            func.coalesce(func.sum(Run.calories_burned), 0.0).label("total_calories"),
            func.avg(Run.avg_pace_min_per_km).label("avg_pace"),
            func.avg(Run.avg_heart_rate).label("avg_hr"),
        ).where(Run.user_id == current_user.id)
    )
    row = result.one()

    total_runs = row.run_count or 0
    total_distance = float(row.total_distance or 0.0)
    total_calories = float(row.total_calories or 0.0)
    avg_pace = float(row.avg_pace) if row.avg_pace else None
    avg_hr = int(row.avg_hr) if row.avg_hr else None
    avg_distance = total_distance / total_runs if total_runs > 0 else None

    # Classify fitness level
    if total_distance > 200:
        fitness_level = "advanced"
    elif total_distance > 50:
        fitness_level = "intermediate"
    else:
        fitness_level = "beginner"

    return FitnessSummary(
        total_distance_km=round(total_distance, 2),
        total_runs=total_runs,
        total_calories=round(total_calories, 1),
        avg_pace_min_per_km=round(avg_pace, 2) if avg_pace else None,
        avg_heart_rate=avg_hr,
        avg_distance_per_run=round(avg_distance, 2) if avg_distance else None,
        territories_held=current_user.territories_held or 0,
        xp_points=current_user.xp_points or 0,
        fitness_level=fitness_level,
    )
