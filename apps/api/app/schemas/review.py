from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from app.models.review import ReviewStatus, ReviewPriority, DecisionType


class CandidateSummary(BaseModel):
    id: Optional[str] = None
    title: str
    media_type: str
    year: Optional[int] = None
    season: Optional[int] = None
    episode: Optional[int] = None
    episode_title: Optional[str] = None
    runtime: Optional[int] = None
    overview: Optional[str] = None
    poster_path: Optional[str] = None
    backdrop_path: Optional[str] = None
    tmdb_id: Optional[int] = None
    score: float = 0.0


class ReviewItemSummaryResponse(BaseModel):
    id: int
    media_file_id: int
    filename: str
    relative_path: str
    file_size: int
    duration: Optional[float] = None
    video_codec: Optional[str] = None
    status: ReviewStatus
    priority: ReviewPriority
    confidence: float
    has_conflicts: bool
    suggested_candidate: Optional[Dict[str, Any]] = None
    candidate_count: int
    defer_count: int
    version: int
    created_at: datetime
    updated_at: Optional[datetime] = None


class ReviewItemDetailResponse(BaseModel):
    id: int
    media_file_id: int
    filename: str
    file_path: str
    relative_path: str
    file_size: int
    duration: Optional[float] = None
    width: Optional[int] = None
    height: Optional[int] = None
    video_codec: Optional[str] = None
    audio_codec: Optional[str] = None
    container: Optional[str] = None
    has_subtitles: bool = False
    
    status: ReviewStatus
    priority: ReviewPriority
    confidence: float
    has_conflicts: bool
    conflict_details: Optional[Dict[str, Any]] = None
    
    suggested_candidate: Optional[Dict[str, Any]] = None
    candidates: List[Dict[str, Any]] = Field(default_factory=list)
    evidence: List[Dict[str, Any]] = Field(default_factory=list)
    
    defer_count: int = 0
    last_deferred_at: Optional[datetime] = None
    version: int = 1
    created_at: datetime
    updated_at: Optional[datetime] = None


class ReviewQueueListResponse(BaseModel):
    items: List[ReviewItemSummaryResponse]
    total: int
    page: int
    limit: int
    total_pages: int


class ReviewDecisionResponse(BaseModel):
    id: int
    review_item_id: int
    media_file_id: int
    previous_status: str
    new_status: str
    decision: DecisionType
    previous_candidate: Optional[Dict[str, Any]] = None
    selected_candidate: Optional[Dict[str, Any]] = None
    reason: Optional[str] = None
    notes: Optional[str] = None
    reviewed_by: str
    pipeline_version: int
    created_at: datetime


class ReviewHistoryResponse(BaseModel):
    review_item_id: int
    history: List[ReviewDecisionResponse]


class AcceptReviewRequest(BaseModel):
    expected_version: Optional[int] = None
    notes: Optional[str] = None
    reviewed_by: str = "user"


class OverrideReviewRequest(BaseModel):
    candidate_id: Optional[str] = None
    candidate_data: Optional[Dict[str, Any]] = None
    expected_version: Optional[int] = None
    reason: Optional[str] = "Manual candidate override"
    notes: Optional[str] = None
    reviewed_by: str = "user"


class RejectReviewRequest(BaseModel):
    expected_version: Optional[int] = None
    reason: Optional[str] = "Unknown or unmatched media"
    notes: Optional[str] = None
    reviewed_by: str = "user"


class DeferReviewRequest(BaseModel):
    expected_version: Optional[int] = None
    notes: Optional[str] = None
    reviewed_by: str = "user"


class BulkAcceptReviewRequest(BaseModel):
    review_ids: List[int]
    notes: Optional[str] = None
    reviewed_by: str = "user"


class BulkDeferReviewRequest(BaseModel):
    review_ids: List[int]
    reviewed_by: str = "user"


class BulkReviewResponse(BaseModel):
    success_count: int
    failed_count: int
    results: List[Dict[str, Any]]


class ReviewStatsResponse(BaseModel):
    total_reviewed: int
    needs_review_count: int
    high_risk_count: int
    approved_count: int
    rejected_count: int
    deferred_count: int
    avg_confidence_before: float
    avg_confidence_after: float
    ai_agreement_rate_pct: float
    human_correction_rate_pct: float
