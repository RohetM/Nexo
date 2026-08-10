import enum
from typing import List, Optional, Dict, Any
from datetime import datetime
from sqlalchemy import (
    String,
    Integer,
    Float,
    Boolean,
    Text,
    ForeignKey,
    Enum,
    JSON,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin


class ReviewStatus(str, enum.Enum):
    NEEDS_REVIEW = "NEEDS_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    DEFERRED = "DEFERRED"


class ReviewPriority(str, enum.Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class DecisionType(str, enum.Enum):
    ACCEPT = "ACCEPT"
    OVERRIDE = "OVERRIDE"
    REJECT = "REJECT"
    DEFER = "DEFER"


class ReviewItem(Base, TimestampMixin):
    __tablename__ = "review_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    media_file_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("media_files.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    identification_result_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("identification_results.id", ondelete="SET NULL"), nullable=True, index=True
    )

    status: Mapped[ReviewStatus] = mapped_column(
        Enum(ReviewStatus), default=ReviewStatus.NEEDS_REVIEW, nullable=False, index=True
    )
    priority: Mapped[ReviewPriority] = mapped_column(
        Enum(ReviewPriority), default=ReviewPriority.MEDIUM, nullable=False, index=True
    )
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False, index=True)

    has_conflicts: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    conflict_details: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)

    suggested_candidate: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    candidates_snapshot: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    evidence_snapshot: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)

    defer_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_deferred_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    
    # Optimistic locking concurrency control
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    # Relationships
    media_file: Mapped["MediaFile"] = relationship("MediaFile")
    identification_result: Mapped[Optional["IdentificationResult"]] = relationship("IdentificationResult")
    decisions: Mapped[List["ReviewDecision"]] = relationship(
        "ReviewDecision", back_populates="review_item", cascade="all, delete-orphan", order_by="ReviewDecision.id.desc()"
    )


class ReviewDecision(Base, TimestampMixin):
    __tablename__ = "review_decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    review_item_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("review_items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    media_file_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("media_files.id", ondelete="CASCADE"), nullable=False, index=True
    )

    previous_status: Mapped[str] = mapped_column(String(32), nullable=False)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    decision: Mapped[DecisionType] = mapped_column(Enum(DecisionType), nullable=False, index=True)

    previous_candidate: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    selected_candidate: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)

    reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[str] = mapped_column(String(128), default="user", nullable=False)
    pipeline_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    # Relationships
    review_item: Mapped["ReviewItem"] = relationship("ReviewItem", back_populates="decisions")
    media_file: Mapped["MediaFile"] = relationship("MediaFile")
