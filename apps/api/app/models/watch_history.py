from typing import Optional
from datetime import datetime
from sqlalchemy import String, Integer, Float, Boolean, ForeignKey, Enum, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin


class WatchHistory(Base, TimestampMixin):
    """
    Append-only lightweight audit log for watched/progressed media items.
    Used for the 'Recently Watched' feed.
    """
    __tablename__ = "watch_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # "MOVIE" or "EPISODE"
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    
    position_seconds: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    duration_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    watched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
