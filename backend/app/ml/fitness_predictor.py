"""
Fitness prediction utilities – calorie estimation, pace trend analysis,
and a generic model manager for scikit-learn models.
"""

import logging
import os
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

logger = logging.getLogger(__name__)


# ── MET-based calorie & energy estimation ──────────────────────────────


def estimate_calories_met(
    weight_kg: float,
    duration_hours: float,
    pace_min_per_km: float,
) -> Tuple[float, float]:
    """
    Estimate calories burned using MET (Metabolic Equivalent of Task) values.

    MET brackets (running pace → MET):
        - < 4 min/km  → 12.0  (elite sprint)
        - < 5 min/km  → 10.0  (fast running)
        - < 6 min/km  →  8.3  (moderate running)
        - < 7 min/km  →  7.0  (jogging)
        - ≥ 7 min/km  →  5.0  (slow jog / brisk walk)

    Parameters
    ----------
    weight_kg : float
        Runner's body weight in kilograms.
    duration_hours : float
        Exercise duration in hours.
    pace_min_per_km : float
        Average pace in minutes per kilometre.

    Returns
    -------
    tuple[float, float]
        ``(calories_burned, met_value)``
    """
    if pace_min_per_km < 4.0:
        met = 12.0
    elif pace_min_per_km < 5.0:
        met = 10.0
    elif pace_min_per_km < 6.0:
        met = 8.3
    elif pace_min_per_km < 7.0:
        met = 7.0
    else:
        met = 5.0

    calories = met * weight_kg * duration_hours
    return (round(calories, 2), met)


# ── Pace trend analysis ────────────────────────────────────────────────


def predict_pace_trend(runs: List[Any]) -> Dict[str, Any]:
    """
    Analyse pace trend over recent runs using linear regression.

    Parameters
    ----------
    runs : list
        A list of Run ORM objects (or any objects with ``avg_pace_min_per_km``
        and ``start_time`` attributes).  Objects with a ``None`` pace are
        silently skipped.

    Returns
    -------
    dict
        ``data_points``   – list of ``{date, pace}`` dicts
        ``trend_direction`` – ``"improving"`` | ``"stable"`` | ``"declining"``
        ``avg_pace``       – average pace across all data points
        ``predicted_next_pace`` – extrapolated pace for the next run
    """
    # Filter runs that have a valid pace
    valid_runs = [
        r for r in runs
        if getattr(r, "avg_pace_min_per_km", None) is not None
    ]

    if not valid_runs:
        return {
            "data_points": [],
            "trend_direction": "stable",
            "avg_pace": 0.0,
            "predicted_next_pace": None,
        }

    # Sort by start_time ascending
    valid_runs.sort(key=lambda r: r.start_time or datetime.min)

    data_points: List[Dict[str, Any]] = []
    paces: List[float] = []
    x_vals: List[float] = []  # ordinal day numbers for regression

    base_time = valid_runs[0].start_time

    for run in valid_runs:
        pace = float(run.avg_pace_min_per_km)
        paces.append(pace)

        start_time = run.start_time
        if start_time is None:
            start_time = base_time

        # Days since first run
        delta = (start_time - base_time).total_seconds() / 86400.0
        x_vals.append(delta)

        date_str = start_time.strftime("%Y-%m-%d") if start_time else "unknown"
        data_points.append({"date": date_str, "pace": round(pace, 2)})

    avg_pace = round(float(np.mean(paces)), 2)

    # Need at least 2 data points for a trend
    if len(paces) < 2:
        return {
            "data_points": data_points,
            "trend_direction": "stable",
            "avg_pace": avg_pace,
            "predicted_next_pace": round(paces[0], 2),
        }

    # Linear regression: pace = slope * day + intercept
    x = np.array(x_vals, dtype=np.float64)
    y = np.array(paces, dtype=np.float64)

    # Using numpy polyfit (degree 1)
    coeffs = np.polyfit(x, y, 1)
    slope = coeffs[0]
    intercept = coeffs[1]

    # Determine trend direction
    # Negative slope → pace is decreasing → runner is getting faster → improving
    # Threshold: ±0.01 min/km per day
    if slope < -0.01:
        trend_direction = "improving"
    elif slope > 0.01:
        trend_direction = "declining"
    else:
        trend_direction = "stable"

    # Predict next run pace (extrapolate 1 day ahead of the last data point)
    next_x = x_vals[-1] + 1.0
    predicted_next_pace = round(float(slope * next_x + intercept), 2)

    # Clamp to reasonable range
    predicted_next_pace = max(2.0, min(predicted_next_pace, 20.0))

    return {
        "data_points": data_points,
        "trend_direction": trend_direction,
        "avg_pace": avg_pace,
        "predicted_next_pace": predicted_next_pace,
    }


# ── Generic ML Model Manager (singleton) ──────────────────────────────


class ModelManager:
    """
    Singleton model manager for loading and serving scikit-learn models
    from disk.

    Models are expected at ``models/<model_name>.joblib`` relative to the
    project root.  If a model file does not exist, predictions fall back
    to a sensible default.
    """

    _instance: Optional["ModelManager"] = None
    _models: Dict[str, Any]

    def __new__(cls) -> "ModelManager":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._models = {}
        return cls._instance

    # ── Loading ────────────────────────────────────────────────────────

    def load_all(self, model_dir: Optional[str] = None) -> None:
        """
        Scan *model_dir* for ``*.joblib`` files and load them.

        Parameters
        ----------
        model_dir : str | None
            Directory containing serialised models.  Defaults to
            ``<project_root>/models``.
        """
        if model_dir is None:
            # Default: <backend>/models
            model_dir = os.path.join(
                os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
                "models",
            )

        if not os.path.isdir(model_dir):
            logger.info(
                "Model directory '%s' does not exist – no ML models loaded.",
                model_dir,
            )
            return

        try:
            import joblib
        except ImportError:
            logger.warning(
                "joblib not installed – cannot load scikit-learn models."
            )
            return

        for filename in os.listdir(model_dir):
            if filename.endswith(".joblib"):
                model_name = filename.replace(".joblib", "")
                filepath = os.path.join(model_dir, filename)
                try:
                    self._models[model_name] = joblib.load(filepath)
                    logger.info("Loaded ML model '%s' from %s", model_name, filepath)
                except Exception as exc:
                    logger.error(
                        "Failed to load model '%s': %s", model_name, exc
                    )

        logger.info(
            "ModelManager: %d model(s) loaded: %s",
            len(self._models),
            list(self._models.keys()),
        )

    # ── Prediction ─────────────────────────────────────────────────────

    def predict(
        self,
        model_name: str,
        features: List[float],
    ) -> Optional[Any]:
        """
        Run a prediction using a loaded model.

        Parameters
        ----------
        model_name : str
            Name of the model (matching the filename without ``.joblib``).
        features : list[float]
            Input feature vector.

        Returns
        -------
        Any | None
            The model's prediction, or ``None`` if the model is not loaded.
        """
        model = self._models.get(model_name)
        if model is None:
            logger.warning(
                "Model '%s' not loaded – returning None for prediction.",
                model_name,
            )
            return None

        try:
            feature_array = np.array(features).reshape(1, -1)
            prediction = model.predict(feature_array)
            return prediction[0] if len(prediction) == 1 else prediction.tolist()
        except Exception as exc:
            logger.error(
                "Prediction failed for model '%s': %s", model_name, exc
            )
            return None

    # ── Introspection ──────────────────────────────────────────────────

    @property
    def loaded_models(self) -> List[str]:
        """Return names of all currently loaded models."""
        return list(self._models.keys())

    def is_loaded(self, model_name: str) -> bool:
        """Check whether a specific model is loaded."""
        return model_name in self._models
