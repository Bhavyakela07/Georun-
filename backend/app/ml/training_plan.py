"""
Adaptive training plan generator.

Analyses a runner's history to classify fitness level and produces a
structured weekly training plan with progressive overload, varied workout
types, and personalised tips.
"""

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# ── Workout templates per fitness level ────────────────────────────────

_BEGINNER_PLAN = [
    {
        "day": "Monday",
        "workout_type": "Easy Run",
        "description": "Comfortable pace conversational run. Focus on form and breathing.",
        "target_distance_km": 3.0,
        "target_duration_min": 25.0,
        "intensity": "easy",
    },
    {
        "day": "Tuesday",
        "workout_type": "Rest / Cross-train",
        "description": "Active recovery: light walking, yoga, or stretching.",
        "target_distance_km": None,
        "target_duration_min": 30.0,
        "intensity": "rest",
    },
    {
        "day": "Wednesday",
        "workout_type": "Easy Run",
        "description": "Steady easy pace. Practice nasal breathing.",
        "target_distance_km": 3.0,
        "target_duration_min": 25.0,
        "intensity": "easy",
    },
    {
        "day": "Thursday",
        "workout_type": "Rest",
        "description": "Full rest day. Hydrate and focus on nutrition.",
        "target_distance_km": None,
        "target_duration_min": None,
        "intensity": "rest",
    },
    {
        "day": "Friday",
        "workout_type": "Tempo Run",
        "description": "Warm up 5 min, then 15 min at comfortably hard pace, cool down 5 min.",
        "target_distance_km": 3.5,
        "target_duration_min": 30.0,
        "intensity": "moderate",
    },
    {
        "day": "Saturday",
        "workout_type": "Long Run",
        "description": "Slow, sustained effort. Build endurance gradually.",
        "target_distance_km": 5.0,
        "target_duration_min": 40.0,
        "intensity": "easy",
    },
    {
        "day": "Sunday",
        "workout_type": "Rest",
        "description": "Full rest. Foam rolling and mobility work recommended.",
        "target_distance_km": None,
        "target_duration_min": None,
        "intensity": "rest",
    },
]

_INTERMEDIATE_PLAN = [
    {
        "day": "Monday",
        "workout_type": "Easy Run",
        "description": "Recovery-paced run to start the week. Stay in Zone 2.",
        "target_distance_km": 6.0,
        "target_duration_min": 35.0,
        "intensity": "easy",
    },
    {
        "day": "Tuesday",
        "workout_type": "Intervals",
        "description": "Warm up 10 min. 6×800m at 5K pace with 400m jog recovery. Cool down 10 min.",
        "target_distance_km": 8.0,
        "target_duration_min": 50.0,
        "intensity": "hard",
    },
    {
        "day": "Wednesday",
        "workout_type": "Easy Run",
        "description": "Easy effort run. Good day to work on running form drills.",
        "target_distance_km": 5.0,
        "target_duration_min": 30.0,
        "intensity": "easy",
    },
    {
        "day": "Thursday",
        "workout_type": "Tempo Run",
        "description": "Warm up 10 min, 20 min at lactate threshold pace, cool down 10 min.",
        "target_distance_km": 7.0,
        "target_duration_min": 42.0,
        "intensity": "moderate",
    },
    {
        "day": "Friday",
        "workout_type": "Rest / Cross-train",
        "description": "Swimming, cycling, or yoga for active recovery.",
        "target_distance_km": None,
        "target_duration_min": 40.0,
        "intensity": "rest",
    },
    {
        "day": "Saturday",
        "workout_type": "Long Run",
        "description": "Progressive long run: start easy, finish at marathon pace for the last 3 km.",
        "target_distance_km": 12.0,
        "target_duration_min": 75.0,
        "intensity": "moderate",
    },
    {
        "day": "Sunday",
        "workout_type": "Rest",
        "description": "Full rest day. Focus on sleep quality and hydration.",
        "target_distance_km": None,
        "target_duration_min": None,
        "intensity": "rest",
    },
]

_ADVANCED_PLAN = [
    {
        "day": "Monday",
        "workout_type": "Easy Run",
        "description": "Recovery jog. Keep heart rate below 65% max. Add strides at the end.",
        "target_distance_km": 8.0,
        "target_duration_min": 45.0,
        "intensity": "easy",
    },
    {
        "day": "Tuesday",
        "workout_type": "Intervals",
        "description": "Warm up 15 min. 10×400m at mile pace with 200m jog recovery. Cool down 15 min.",
        "target_distance_km": 12.0,
        "target_duration_min": 65.0,
        "intensity": "hard",
    },
    {
        "day": "Wednesday",
        "workout_type": "Easy Run + Strength",
        "description": "Morning easy run, afternoon strength session (squats, lunges, core).",
        "target_distance_km": 8.0,
        "target_duration_min": 45.0,
        "intensity": "easy",
    },
    {
        "day": "Thursday",
        "workout_type": "Tempo Run",
        "description": "Warm up 15 min, 30 min at half-marathon pace, cool down 15 min.",
        "target_distance_km": 12.0,
        "target_duration_min": 65.0,
        "intensity": "moderate",
    },
    {
        "day": "Friday",
        "workout_type": "Easy Run",
        "description": "Pre-long-run shakeout. Very easy, short distance.",
        "target_distance_km": 6.0,
        "target_duration_min": 35.0,
        "intensity": "easy",
    },
    {
        "day": "Saturday",
        "workout_type": "Long Run",
        "description": "Long run with marathon-pace segments: 5 km easy, 10 km at MP, 3 km easy.",
        "target_distance_km": 18.0,
        "target_duration_min": 110.0,
        "intensity": "moderate",
    },
    {
        "day": "Sunday",
        "workout_type": "Rest / Active Recovery",
        "description": "Light jog or walk. Foam rolling, stretching, and mobility work.",
        "target_distance_km": None,
        "target_duration_min": 30.0,
        "intensity": "rest",
    },
]

# ── Tips per fitness level ─────────────────────────────────────────────

_TIPS: Dict[str, List[str]] = {
    "beginner": [
        "Don't increase weekly mileage by more than 10% per week.",
        "Focus on consistency over speed – just get out there!",
        "Invest in proper running shoes fitted at a specialty store.",
        "Warm up with 5 minutes of brisk walking before each run.",
        "Hydrate well throughout the day, not just during runs.",
    ],
    "intermediate": [
        "Incorporate tempo runs to improve your lactate threshold.",
        "Start doing strides (100m pickups) after easy runs.",
        "Consider a sports watch to track heart rate zones.",
        "Add strength training 2× per week to prevent injuries.",
        "Practice race-day nutrition on your long runs.",
    ],
    "advanced": [
        "Periodise your training into base, build, peak, and taper phases.",
        "Use double days strategically to increase volume without intensity.",
        "Monitor HRV and resting heart rate for early overtraining signs.",
        "Dial in your race-day fueling strategy: 30-60g carbs/hour.",
        "Consider altitude training or heat acclimation for performance gains.",
    ],
}


class TrainingPlanGenerator:
    """
    Generates personalised weekly training plans based on the runner's
    profile and run history.

    Parameters
    ----------
    user_profile : dict
        Must contain ``weight_kg``, ``age``, ``fitness_level`` (optional).
    run_history : list[dict]
        Each dict should have ``distance_km``, ``duration_min``, and
        ``avg_pace`` (min/km).
    """

    def __init__(
        self,
        user_profile: Dict[str, Any],
        run_history: List[Dict[str, Any]],
    ) -> None:
        self.user_profile = user_profile
        self.run_history = run_history

        self.weight_kg: float = user_profile.get("weight_kg", 70.0)
        self.age: int = user_profile.get("age", 25)
        self.user_fitness_level: Optional[str] = user_profile.get("fitness_level")

    # ── Fitness level classification ───────────────────────────────────

    def _classify_fitness_level(self) -> str:
        """
        Classify the runner as beginner / intermediate / advanced based on
        average weekly distance over recent run history.

        Thresholds:
        - beginner:     < 15 km/week
        - intermediate: 15–40 km/week
        - advanced:     > 40 km/week
        """
        if self.user_fitness_level and self.user_fitness_level in (
            "beginner",
            "intermediate",
            "advanced",
        ):
            return self.user_fitness_level

        if not self.run_history:
            return "beginner"

        total_distance = sum(
            r.get("distance_km", 0.0) for r in self.run_history
        )

        # Estimate weeks from the run count (assume 3-5 runs per week)
        num_runs = len(self.run_history)
        estimated_weeks = max(num_runs / 4.0, 1.0)
        weekly_distance = total_distance / estimated_weeks

        if weekly_distance >= 40.0:
            return "advanced"
        elif weekly_distance >= 15.0:
            return "intermediate"
        else:
            return "beginner"

    # ── Progressive overload ───────────────────────────────────────────

    def _apply_progressive_overload(
        self, base_plan: List[Dict[str, Any]], weekly_km: float
    ) -> List[Dict[str, Any]]:
        """
        Scale distances in the base plan using the 10% progressive
        overload rule.

        The template distances are scaled so the total planned distance
        matches *weekly_km* × 1.10 (10% increase).
        """
        # Calculate template total distance (non-rest days)
        template_total = sum(
            d.get("target_distance_km", 0.0) or 0.0 for d in base_plan
        )

        if template_total <= 0:
            return base_plan

        # Target: 10% more than the runner's current weekly average
        target_total = weekly_km * 1.10
        scale_factor = target_total / template_total

        # Clamp scale factor to avoid absurd plans
        scale_factor = max(0.5, min(scale_factor, 2.5))

        adjusted: List[Dict[str, Any]] = []
        for day in base_plan:
            day_copy = dict(day)
            if day_copy.get("target_distance_km"):
                day_copy["target_distance_km"] = round(
                    day_copy["target_distance_km"] * scale_factor, 1
                )
            if day_copy.get("target_duration_min") and day_copy.get(
                "target_distance_km"
            ):
                # Rough estimate: adjust duration proportionally
                day_copy["target_duration_min"] = round(
                    day_copy["target_duration_min"] * scale_factor, 0
                )
            adjusted.append(day_copy)

        return adjusted

    # ── Average stats from history ─────────────────────────────────────

    def _compute_history_stats(self) -> Dict[str, float]:
        """Compute summary stats from run history."""
        if not self.run_history:
            return {
                "total_distance_km": 0.0,
                "avg_distance_km": 0.0,
                "avg_pace": 7.0,
                "weekly_distance_km": 0.0,
            }

        total_distance = sum(r.get("distance_km", 0.0) for r in self.run_history)
        avg_distance = total_distance / len(self.run_history)

        paces = [
            r.get("avg_pace", 0.0)
            for r in self.run_history
            if r.get("avg_pace", 0.0) > 0
        ]
        avg_pace = sum(paces) / len(paces) if paces else 7.0

        num_runs = len(self.run_history)
        estimated_weeks = max(num_runs / 4.0, 1.0)
        weekly_distance = total_distance / estimated_weeks

        return {
            "total_distance_km": round(total_distance, 2),
            "avg_distance_km": round(avg_distance, 2),
            "avg_pace": round(avg_pace, 2),
            "weekly_distance_km": round(weekly_distance, 2),
        }

    # ── Main plan generation ───────────────────────────────────────────

    def generate_weekly_plan(self) -> Dict[str, Any]:
        """
        Generate a complete weekly training plan.

        Returns
        -------
        dict
            Matches the ``TrainingPlan`` Pydantic schema with keys:
            ``plan_name``, ``weekly_distance_km``, ``days``, ``tips``.
        """
        fitness_level = self._classify_fitness_level()
        stats = self._compute_history_stats()

        # Select base template
        template_map = {
            "beginner": _BEGINNER_PLAN,
            "intermediate": _INTERMEDIATE_PLAN,
            "advanced": _ADVANCED_PLAN,
        }
        base_plan = template_map[fitness_level]

        # Apply progressive overload
        weekly_km = stats["weekly_distance_km"]
        if weekly_km > 0:
            adjusted_plan = self._apply_progressive_overload(base_plan, weekly_km)
        else:
            # First-timer: use template distances as-is
            adjusted_plan = [dict(d) for d in base_plan]

        # Calculate final weekly distance
        planned_weekly_km = round(
            sum(d.get("target_distance_km", 0.0) or 0.0 for d in adjusted_plan),
            1,
        )

        # Build plan name
        plan_names = {
            "beginner": "Foundation Builder",
            "intermediate": "Performance Booster",
            "advanced": "Peak Performance",
        }
        plan_name = f"{plan_names[fitness_level]} – Week Plan"

        # Select tips
        tips = _TIPS.get(fitness_level, _TIPS["beginner"])

        # Age-specific tips
        age = self.age
        if age > 45:
            tips = tips + [
                "Allow extra recovery time between hard sessions.",
                "Include mobility work to maintain range of motion.",
            ]
        elif age < 20:
            tips = tips + [
                "Focus on fun and variety – don't over-specialise yet.",
                "Make sure you're eating enough to fuel growth and training.",
            ]

        return {
            "plan_name": plan_name,
            "weekly_distance_km": planned_weekly_km,
            "days": adjusted_plan,
            "tips": tips,
        }
