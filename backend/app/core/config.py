"""
TerraRun application configuration.

Uses pydantic-settings to load from environment variables with sensible
local-dev defaults.
"""

import os
from pydantic_settings import BaseSettings, SettingsConfigDict


# Default SQLite path next to the backend directory
_DEFAULT_DB_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_DEFAULT_DB_PATH = os.path.join(_DEFAULT_DB_DIR, "terrarun.db")


class Settings(BaseSettings):
    """Application settings loaded from environment / .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ── Database ────────────────────────────────────────────────────────
    DATABASE_URL: str = f"sqlite+aiosqlite:///{_DEFAULT_DB_PATH}"

    # ── JWT / Auth ──────────────────────────────────────────────────────
    SECRET_KEY: str = "terrarun-super-secret-dev-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24 hours

    # ── OSRM routing service ────────────────────────────────────────────
    OSRM_BASE_URL: str = "http://router.project-osrm.org"

    # ── H3 resolution (resolution 9 ≈ 0.1 km² hexagons) ───────────────
    H3_RESOLUTION: int = 9

    # ── App metadata ───────────────────────────────────────────────────
    APP_NAME: str = "TerraRun"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = True


settings = Settings()
