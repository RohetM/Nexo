"""
Organization Pydantic Schemas
"""
from typing import Any, Dict, List, Optional
from datetime import datetime
from pydantic import BaseModel, Field, field_validator

from app.models.organization import (
    CollisionPolicy,
    ConflictType,
    OrgOperationStatus,
    OrganizationPlanStatus,
    PlanItemAction,
    PlanItemStatus,
)
from app.organization.templates import DEFAULT_MOVIE_TEMPLATE, DEFAULT_TV_TEMPLATE


# ---- Request Schemas ----

class CreateOrganizationPlanRequest(BaseModel):
    media_root_id: int = Field(..., description="ID of the media root to organize")
    organization_root: str = Field(..., min_length=1, max_length=1024, description="Absolute path of the output organization directory")
    movie_template: str = Field(
        default=DEFAULT_MOVIE_TEMPLATE,
        max_length=512,
        description="Template for movie paths. Vars: {title}, {year}, {ext}",
    )
    tv_template: str = Field(
        default=DEFAULT_TV_TEMPLATE,
        max_length=512,
        description="Template for TV episode paths. Vars: {show}, {season}, {episode}, {episode_title}, {ext}",
    )
    collision_policy: CollisionPolicy = Field(
        default=CollisionPolicy.FAIL,
        description="What to do when destination file already exists",
    )


class ExecutePlanRequest(BaseModel):
    dry_run: bool = Field(default=True, description="If true, validate but do not move any files")
    confirmed: bool = Field(default=False, description="Must be true to execute a live run")


class TemplatePreviewRequest(BaseModel):
    movie_template: str = Field(default=DEFAULT_MOVIE_TEMPLATE, max_length=512)
    tv_template: str = Field(default=DEFAULT_TV_TEMPLATE, max_length=512)
    movie_title: str = Field(default="Inception")
    movie_year: int = Field(default=2010)
    tv_show: str = Field(default="Breaking Bad")
    tv_season: int = Field(default=3)
    tv_episode: int = Field(default=4)
    tv_episode_title: str = Field(default="Green Light")
    ext: str = Field(default=".mkv")


# ---- Response Schemas ----

class OrganizationPlanItemResponse(BaseModel):
    id: int
    plan_id: int
    media_file_id: int
    source_path: str
    destination_path: str
    action: PlanItemAction
    status: PlanItemStatus
    conflict_type: Optional[ConflictType] = None
    conflict_message: Optional[str] = None
    warning_message: Optional[str] = None
    source_fingerprint: Optional[str] = None
    source_size_bytes: Optional[int] = None
    media_title: Optional[str] = None
    media_type: Optional[str] = None
    media_year: Optional[int] = None
    media_season: Optional[int] = None
    media_episode: Optional[int] = None
    media_episode_title: Optional[str] = None
    validation_checks: Optional[Dict[str, Any]] = None
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class OrganizationPlanResponse(BaseModel):
    id: int
    media_root_id: Optional[int] = None
    organization_root: str
    movie_template: str
    tv_template: str
    collision_policy: CollisionPolicy
    status: OrganizationPlanStatus
    total_files: int
    total_size_bytes: int
    ready_count: int
    conflict_count: int
    warning_count: int
    skipped_count: int
    completed_count: int
    failed_count: int
    created_by: str
    cancel_requested: bool
    created_at: Optional[datetime] = None
    confirmed_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class OrganizationPlanDetailResponse(OrganizationPlanResponse):
    items: List[OrganizationPlanItemResponse] = []


class OrgOperationResponse(BaseModel):
    id: int
    plan_id: int
    plan_item_id: int
    media_file_id: int
    source_path: str
    destination_path: str
    action: str
    status: OrgOperationStatus
    source_fingerprint: Optional[str] = None
    destination_fingerprint: Optional[str] = None
    copy_verified: bool
    is_cross_filesystem: bool
    error_message: Optional[str] = None
    rollback_blocked_reason: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    rolled_back_at: Optional[datetime] = None
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class ExecutionSummaryResponse(BaseModel):
    plan_id: int
    dry_run: bool
    total: int
    completed: int
    failed: int
    skipped: int
    cancelled: bool
    status: str


class RollbackSummaryResponse(BaseModel):
    plan_id: int
    total_operations: int
    succeeded: int
    failed: int
    blocked: int
    blocked_reasons: List[str] = []
    new_plan_status: str


class SingleRollbackResponse(BaseModel):
    operation_id: int
    success: bool
    blocked: bool
    reason: Optional[str] = None


class TemplatePreviewResponse(BaseModel):
    movie_preview: str
    tv_preview: str
    movie_template_valid: bool
    tv_template_valid: bool
    movie_template_error: Optional[str] = None
    tv_template_error: Optional[str] = None


class PlanListResponse(BaseModel):
    plans: List[OrganizationPlanResponse]
    total: int
