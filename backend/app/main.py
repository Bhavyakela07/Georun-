"""
TerraRun – FastAPI application entry point.

Configures middleware, mounts all API routers, sets up the WebSocket
endpoint, and provides health / root endpoints.
"""

import logging
import time
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from jose import JWTError, jwt

from app.core.config import settings
from app.core.database import create_tables
from app.ml.fitness_predictor import ModelManager
from app.websocket.manager import connection_manager

logger = logging.getLogger(__name__)

# ── Startup / shutdown lifespan ────────────────────────────────────────

_start_time: float = 0.0


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Application lifespan context manager.

    * **Startup**: create tables, load ML models, record boot timestamp.
    * **Shutdown**: clean up resources.
    """
    global _start_time
    _start_time = time.time()

    # Create database tables (SQLite auto-creates, PostgreSQL uses migrations)
    await create_tables()
    logger.info("Database tables verified/created.")

    # Load ML models (gracefully skips if model directory is absent)
    model_manager = ModelManager()
    model_manager.load_all()
    logger.info(
        "ML models loaded: %s",
        model_manager.loaded_models or "(none – running without pre-trained models)",
    )

    logger.info(
        "🚀 %s v%s started successfully",
        settings.APP_NAME,
        settings.APP_VERSION,
    )

    yield  # ── application runs here ──

    # Shutdown
    logger.info("Shutting down %s …", settings.APP_NAME)


# ── FastAPI application ───────────────────────────────────────────────

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Gamified fitness territory capture API – run, capture hexagonal "
        "territories, battle other runners, and climb the leaderboard."
    ),
    lifespan=lifespan,
)

# ── CORS ──────────────────────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",   # Vite dev server
        "http://localhost:3000",   # alternative dev server
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Import and mount routers ──────────────────────────────────────────

from app.routers.auth import router as auth_router              # noqa: E402
from app.routers.territories import router as territories_router  # noqa: E402
from app.routers.runs import router as runs_router                # noqa: E402
from app.routers.fitness import router as fitness_router          # noqa: E402
from app.routers.battles import router as battles_router          # noqa: E402
from app.routers.leaderboard import router as leaderboard_router  # noqa: E402
from app.routers.routes import router as routes_router            # noqa: E402

app.include_router(auth_router)
app.include_router(territories_router)
app.include_router(runs_router)
app.include_router(fitness_router)
app.include_router(battles_router)
app.include_router(leaderboard_router)
app.include_router(routes_router)


# ── WebSocket endpoint ────────────────────────────────────────────────


def _resolve_user_id_from_token(token: str | None) -> int | None:
    """
    Attempt to decode a JWT token and extract the user ID.

    Returns ``None`` if the token is absent or invalid.
    """
    if not token:
        return None
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        user_id = payload.get("sub")
        return int(user_id) if user_id is not None else None
    except (JWTError, ValueError, TypeError):
        return None


@app.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: str | None = Query(default=None),
) -> None:
    """
    WebSocket endpoint for real-time event streaming.

    Clients may pass an optional ``token`` query parameter for
    authenticated connections.
    """
    user_id = _resolve_user_id_from_token(token) or 0

    await connection_manager.connect(websocket, user_id)
    try:
        while True:
            data = await websocket.receive_json()
            await websocket.send_json(
                {
                    "type": "ack",
                    "data": {
                        "received": data,
                        "user_id": user_id,
                    },
                }
            )
    except WebSocketDisconnect:
        connection_manager.disconnect(websocket, user_id)
    except Exception:
        connection_manager.disconnect(websocket, user_id)


# ── Health & root endpoints ───────────────────────────────────────────


@app.get("/health", tags=["system"])
async def health_check() -> dict:
    """Lightweight health check for load balancers and monitoring."""
    uptime_seconds = round(time.time() - _start_time, 1) if _start_time else 0.0
    return {
        "status": "healthy",
        "version": settings.APP_VERSION,
        "uptime": uptime_seconds,
    }


@app.get("/", tags=["system"])
async def root() -> dict:
    """Root endpoint returning basic application info."""
    return {
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": "/health",
        "websocket": "/ws",
        "description": (
            "TerraRun – Gamified fitness territory capture. "
            "Run to claim hexagonal territories, battle opponents, "
            "and dominate the leaderboard."
        ),
    }
