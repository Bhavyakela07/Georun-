"""
ORM model for the ``users`` table.
"""

from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)

    # Profile fields
    weight_kg = Column(Float, default=70.0)
    height_cm = Column(Float, default=170.0)
    age = Column(Integer, default=25)
    gender = Column(String(10), default="other")
    avatar_color = Column(String(7), default="#00ff88")

    # Aggregate stats
    total_distance_km = Column(Float, default=0.0)
    total_runs = Column(Integer, default=0)
    total_calories = Column(Float, default=0.0)
    territories_held = Column(Integer, default=0)
    battles_won = Column(Integer, default=0)
    battles_lost = Column(Integer, default=0)
    xp_points = Column(Integer, default=0)

    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # ── Relationships ──────────────────────────────────────────────────
    territories = relationship(
        "TerritoryCell", back_populates="owner", lazy="selectin"
    )
    runs = relationship("Run", back_populates="user", lazy="selectin")
    challenges_sent = relationship(
        "Battle",
        foreign_keys="Battle.challenger_id",
        back_populates="challenger",
        lazy="selectin",
    )
    challenges_received = relationship(
        "Battle",
        foreign_keys="Battle.defender_id",
        back_populates="defender",
        lazy="selectin",
    )
