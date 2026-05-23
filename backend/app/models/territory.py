"""
ORM model for the ``territory_cells`` table.
"""

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


class TerritoryCell(Base):
    __tablename__ = "territory_cells"

    id = Column(Integer, primary_key=True, autoincrement=True)
    h3_index = Column(String(15), unique=True, nullable=False, index=True)
    owner_id = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    captured_at = Column(DateTime(timezone=True), server_default=func.now())
    capture_count = Column(Integer, default=1)
    defense_points = Column(Integer, default=10)
    xp_value = Column(Integer, default=10)

    center_lat = Column(Float, nullable=False)
    center_lng = Column(Float, nullable=False)

    # ── Relationships ──────────────────────────────────────────────────
    owner = relationship("User", back_populates="territories")
