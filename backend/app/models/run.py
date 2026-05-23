"""
ORM models for the ``runs``, ``run_points``, and ``run_territory_captures`` tables.
"""

from sqlalchemy import (
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy.types import JSON
from sqlalchemy.orm import relationship

from app.core.database import Base


class Run(Base):
    __tablename__ = "runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status = Column(
        Enum("active", "paused", "completed", "abandoned", name="run_status"),
        default="active",
    )
    start_time = Column(DateTime(timezone=True), server_default=func.now())
    end_time = Column(DateTime(timezone=True), nullable=True)
    distance_km = Column(Float, default=0.0)
    duration_min = Column(Float, default=0.0)
    avg_pace_min_per_km = Column(Float, nullable=True)
    avg_heart_rate = Column(Integer, nullable=True)
    calories_burned = Column(Float, default=0.0)
    elevation_gain_m = Column(Float, default=0.0)
    territories_captured = Column(Integer, default=0)
    route_geojson = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # ── Relationships ──────────────────────────────────────────────────
    user = relationship("User", back_populates="runs")
    points = relationship(
        "RunPoint", back_populates="run", lazy="selectin", order_by="RunPoint.recorded_at"
    )
    territory_captures = relationship(
        "RunTerritoryCapture", back_populates="run", lazy="selectin"
    )


class RunPoint(Base):
    __tablename__ = "run_points"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(
        Integer, ForeignKey("runs.id", ondelete="CASCADE"), nullable=False
    )
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    h3_index = Column(String(15), nullable=True)
    accuracy = Column(Float, nullable=True)
    speed = Column(Float, nullable=True)
    altitude = Column(Float, nullable=True)
    heart_rate = Column(Integer, nullable=True)
    recorded_at = Column(DateTime(timezone=True), server_default=func.now())

    # ── Relationships ──────────────────────────────────────────────────
    run = relationship("Run", back_populates="points")


class RunTerritoryCapture(Base):
    __tablename__ = "run_territory_captures"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(
        Integer, ForeignKey("runs.id", ondelete="CASCADE"), nullable=False
    )
    territory_h3 = Column(String(15), nullable=False)
    captured_at = Column(DateTime(timezone=True), server_default=func.now())

    # ── Relationships ──────────────────────────────────────────────────
    run = relationship("Run", back_populates="territory_captures")
