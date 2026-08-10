import enum
from typing import List, Optional, Dict, Any
from datetime import datetime
from sqlalchemy import (
    String,
    Integer,
    BigInteger,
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


class OrganizationPlanStatus(str, enum.Enum):
    NOT_READY = "NOT_READY"
    READY_TO_ORGANIZE = "READY_TO_ORGANIZE"
    PLAN_GENERATED = "PLAN_GENERATED"
    AWAITING_CONFIRMATION = "AWAITING_CONFIRMATION"
    EXECUTING = "EXECUTING"
    PARTIALLY_COMPLETED = "PARTIALLY_COMPLETED"
    ORGANIZED = "ORGANIZED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    ROLLED_BACK = "ROLLED_BACK"


class PlanItemStatus(str, enum.Enum):
    PENDING = "PENDING"
    READY = "READY"
    CONFLICT = "CONFLICT"
    WARNING = "WARNING"
    SKIPPED = "SKIPPED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    ROLLED_BACK = "ROLLED_BACK"


class PlanItemAction(str, enum.Enum):
    MOVE = "MOVE"
    RENAME = "RENAME"
    SKIP = "SKIP"


class ConflictType(str, enum.Enum):
    DESTINATION_EXISTS = "DESTINATION_EXISTS"
    DUPLICATE_DESTINATION = "DUPLICATE_DESTINATION"
    SOURCE_MISSING = "SOURCE_MISSING"
    SOURCE_CHANGED = "SOURCE_CHANGED"
    FINGERPRINT_MISMATCH = "FINGERPRINT_MISMATCH"
    SECURITY_VIOLATION = "SECURITY_VIOLATION"
    DUPLICATE_FINGERPRINT = "DUPLICATE_FINGERPRINT"
    TEMPLATE_RENDER_ERROR = "TEMPLATE_RENDER_ERROR"


class CollisionPolicy(str, enum.Enum):
    FAIL = "FAIL"
    SKIP = "SKIP"
    RENAME = "RENAME"


class OrgOperationStatus(str, enum.Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    ROLLED_BACK = "ROLLED_BACK"
    SKIPPED = "SKIPPED"
    ROLLBACK_BLOCKED = "ROLLBACK_BLOCKED"


class OrganizationPlan(Base, TimestampMixin):
    __tablename__ = "organization_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    media_root_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("media_roots.id", ondelete="SET NULL"), nullable=True, index=True
    )
    organization_root: Mapped[str] = mapped_column(String(1024), nullable=False)
    movie_template: Mapped[str] = mapped_column(
        String(1024),
        default="Movies/{title} ({year})/{title} ({year}){ext}",
        nullable=False,
    )
    tv_template: Mapped[str] = mapped_column(
        String(1024),
        default="TV Shows/{show}/Season {season:02d}/{show} - S{season:02d}E{episode:02d} - {episode_title}{ext}",
        nullable=False,
    )
    collision_policy: Mapped[CollisionPolicy] = mapped_column(
        Enum(CollisionPolicy), default=CollisionPolicy.FAIL, nullable=False
    )

    status: Mapped[OrganizationPlanStatus] = mapped_column(
        Enum(OrganizationPlanStatus),
        default=OrganizationPlanStatus.PLAN_GENERATED,
        nullable=False,
        index=True,
    )

    total_files: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_size_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    ready_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    conflict_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    warning_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    skipped_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    created_by: Mapped[str] = mapped_column(String(128), default="user", nullable=False)
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)

    # Cancellation token — checked by executor before each file
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    items: Mapped[List["OrganizationPlanItem"]] = relationship(
        "OrganizationPlanItem", back_populates="plan", cascade="all, delete-orphan"
    )
    operations: Mapped[List["OrgOperation"]] = relationship(
        "OrgOperation", back_populates="plan", cascade="all, delete-orphan"
    )


class OrganizationPlanItem(Base, TimestampMixin):
    __tablename__ = "organization_plan_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plan_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("organization_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    media_file_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("media_files.id", ondelete="CASCADE"), nullable=False, index=True
    )

    source_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    destination_path: Mapped[str] = mapped_column(String(1024), nullable=False)

    action: Mapped[PlanItemAction] = mapped_column(
        Enum(PlanItemAction), default=PlanItemAction.MOVE, nullable=False
    )
    status: Mapped[PlanItemStatus] = mapped_column(
        Enum(PlanItemStatus), default=PlanItemStatus.PENDING, nullable=False, index=True
    )

    conflict_type: Mapped[Optional[ConflictType]] = mapped_column(
        Enum(ConflictType), nullable=True
    )
    conflict_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    warning_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Fingerprint captured at plan-generation time for change detection
    source_fingerprint: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    destination_fingerprint: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    source_size_bytes: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)

    # Rich validation check results snapshot
    validation_checks: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)

    # Identified media info (title, year, season, episode) captured at plan time
    media_title: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    media_type: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    media_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    media_season: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    media_episode: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    media_episode_title: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)

    plan: Mapped["OrganizationPlan"] = relationship("OrganizationPlan", back_populates="items")
    media_file: Mapped["MediaFile"] = relationship("MediaFile")


class OrgOperation(Base, TimestampMixin):
    """
    Persistent record of every actual filesystem operation executed.
    Written BEFORE attempting the operation (PENDING), updated after (COMPLETED/FAILED).
    Provides crash recovery — on restart, PENDING/RUNNING operations can be detected.
    """
    __tablename__ = "org_operations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plan_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("organization_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    plan_item_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("organization_plan_items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    media_file_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("media_files.id", ondelete="CASCADE"), nullable=False, index=True
    )

    source_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    destination_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    action: Mapped[str] = mapped_column(String(32), nullable=False)  # MOVE, SKIP

    status: Mapped[OrgOperationStatus] = mapped_column(
        Enum(OrgOperationStatus), default=OrgOperationStatus.PENDING, nullable=False, index=True
    )

    # Fingerprints captured at execution time
    source_fingerprint: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    destination_fingerprint: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    # For cross-filesystem operations: copy_verified before source deletion
    copy_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_cross_filesystem: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rollback_blocked_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    started_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    rolled_back_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)

    plan: Mapped["OrganizationPlan"] = relationship("OrganizationPlan", back_populates="operations")
    plan_item: Mapped["OrganizationPlanItem"] = relationship("OrganizationPlanItem")
    media_file: Mapped["MediaFile"] = relationship("MediaFile")
