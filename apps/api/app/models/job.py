import enum
from typing import List, Optional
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
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin


class JobStatus(str, enum.Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class OperationType(str, enum.Enum):
    MOVE = "MOVE"
    RENAME = "RENAME"


class OperationStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPLIED = "APPLIED"
    REVERTED = "REVERTED"
    FAILED = "FAILED"


class ScanJob(Base, TimestampMixin):
    __tablename__ = "scan_jobs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    media_root_id: Mapped[int] = mapped_column(Integer, ForeignKey("media_roots.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[JobStatus] = mapped_column(Enum(JobStatus), default=JobStatus.PENDING, nullable=False, index=True)
    
    total_files: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    processed_files: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    new_files: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unchanged_files: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    modified_files: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    missing_files: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_files: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    movies_detected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    episodes_detected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unknown_detected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    
    current_file: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)

    root: Mapped["MediaRoot"] = relationship("MediaRoot", back_populates="scan_jobs")


class IdentificationResult(Base, TimestampMixin):
    __tablename__ = "identification_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    media_file_id: Mapped[int] = mapped_column(Integer, ForeignKey("media_files.id", ondelete="CASCADE"), nullable=False)
    
    media_type: Mapped[str] = mapped_column(String(32), nullable=False) # MOVIE or EPISODE
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    season: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    episode: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    tmdb_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    evidence: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    method: Mapped[str] = mapped_column(String(64), default="deterministic", nullable=False) # deterministic, subtitle, vision, llm
    
    is_accepted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_reviewed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    
    candidates: Mapped[List[dict]] = mapped_column(JSON, default=list, nullable=False)

    media_file: Mapped["MediaFile"] = relationship("MediaFile", back_populates="identification_results")


class OrganizationOperation(Base, TimestampMixin):
    __tablename__ = "organization_operations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    batch_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    media_file_id: Mapped[int] = mapped_column(Integer, ForeignKey("media_files.id", ondelete="CASCADE"), nullable=False)
    
    operation: Mapped[OperationType] = mapped_column(Enum(OperationType), default=OperationType.MOVE, nullable=False)
    source_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    destination_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    
    status: Mapped[OperationStatus] = mapped_column(Enum(OperationStatus), default=OperationStatus.PENDING, nullable=False)
    applied_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    reverted_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
