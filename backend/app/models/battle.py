"""
ORM model for the ``battles`` table.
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
from sqlalchemy.orm import relationship

from app.core.database import Base


class Battle(Base):
    __tablename__ = "battles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    challenger_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    defender_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    territory_h3 = Column(String(15), nullable=False, index=True)
    status = Column(
        Enum("pending", "active", "resolved", "expired", name="battle_status"),
        default="pending",
    )
    challenger_distance = Column(Float, default=0.0)
    defender_distance = Column(Float, default=0.0)
    winner_id = Column(
        Integer, ForeignKey("users.id"), nullable=True
    )

    started_at = Column(DateTime(timezone=True), server_default=func.now())
    expires_at = Column(DateTime(timezone=True), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # ── Relationships ──────────────────────────────────────────────────
    challenger = relationship(
        "User", foreign_keys=[challenger_id], back_populates="challenges_sent"
    )
    defender = relationship(
        "User", foreign_keys=[defender_id], back_populates="challenges_received"
    )
    winner = relationship("User", foreign_keys=[winner_id])
