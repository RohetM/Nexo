from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.review import ReviewItem, ReviewStatus, ReviewPriority
from app.services.review_service import ReviewService
from app.services.review_state_machine import (
    InvalidStateTransitionError,
    ConcurrencyConflictError,
    CandidateValidationError,
)
from app.schemas.review import (
    ReviewItemDetailResponse,
    ReviewQueueListResponse,
    ReviewStatsResponse,
    ReviewDecisionResponse,
    ReviewHistoryResponse,
    AcceptReviewRequest,
    OverrideReviewRequest,
    RejectReviewRequest,
    DeferReviewRequest,
    BulkAcceptReviewRequest,
    BulkDeferReviewRequest,
    BulkReviewResponse,
)

router = APIRouter(prefix="/reviews", tags=["Human Review Subsystem"])


@router.get("", response_model=ReviewQueueListResponse)
async def list_reviews(
    status: Optional[ReviewStatus] = None,
    priority: Optional[ReviewPriority] = None,
    min_confidence: Optional[float] = Query(None, ge=0.0, le=1.0),
    max_confidence: Optional[float] = Query(None, ge=0.0, le=1.0),
    has_conflicts: Optional[bool] = None,
    media_root_id: Optional[int] = None,
    search: Optional[str] = None,
    sort_by: str = Query("priority", pattern="^(priority|confidence_asc|confidence_desc|newest|oldest|filename)$"),
    page: int = Query(1, ge=1),
    limit: int = Query(25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> ReviewQueueListResponse:
    """
    Get paginated, filtered, and sorted review items in the human-in-the-loop queue.
    """
    service = ReviewService(db)
    # Auto-sync any unsynced unreviewed media files
    await service.sync_all_unreviewed_items(media_root_id=media_root_id)

    items, total, total_pages = await service.list_review_queue(
        status=status,
        priority=priority,
        min_confidence=min_confidence,
        max_confidence=max_confidence,
        has_conflicts=has_conflicts,
        media_root_id=media_root_id,
        search=search,
        sort_by=sort_by,
        page=page,
        limit=limit,
    )

    return ReviewQueueListResponse(
        items=items,
        total=total,
        page=page,
        limit=limit,
        total_pages=total_pages,
    )


@router.get("/stats", response_model=ReviewStatsResponse)
async def get_review_stats(
    db: AsyncSession = Depends(get_db),
) -> ReviewStatsResponse:
    """Get system-wide review queue statistics and AI agreement rates."""
    service = ReviewService(db)
    stats = await service.get_review_stats()
    return ReviewStatsResponse(**stats)


@router.post("/bulk/accept", response_model=BulkReviewResponse)
async def bulk_accept_reviews(
    payload: BulkAcceptReviewRequest,
    db: AsyncSession = Depends(get_db),
) -> BulkReviewResponse:
    """
    Safely bulk approve multiple review items.
    Rejects if any item has confidence < 0.85 or active contradictory evidence.
    """
    service = ReviewService(db)
    try:
        res = await service.bulk_accept(
            review_ids=payload.review_ids,
            notes=payload.notes,
            reviewed_by=payload.reviewed_by,
        )
        return BulkReviewResponse(**res)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/bulk/defer", response_model=BulkReviewResponse)
async def bulk_defer_reviews(
    payload: BulkDeferReviewRequest,
    db: AsyncSession = Depends(get_db),
) -> BulkReviewResponse:
    """Bulk defer multiple review items."""
    service = ReviewService(db)
    res = await service.bulk_defer(
        review_ids=payload.review_ids,
        reviewed_by=payload.reviewed_by,
    )
    return BulkReviewResponse(**res)


@router.get("/{review_id}", response_model=ReviewItemDetailResponse)
async def get_review_item(
    review_id: int,
    db: AsyncSession = Depends(get_db),
) -> ReviewItemDetailResponse:
    """Get detailed evidence and candidate breakdown for a single review item."""
    service = ReviewService(db)
    try:
        item = await service.get_review_detail(review_id)
        return ReviewItemDetailResponse(**item)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/{review_id}/accept", response_model=ReviewItemDetailResponse)
async def accept_review_decision(
    review_id: int,
    payload: AcceptReviewRequest = AcceptReviewRequest(),
    db: AsyncSession = Depends(get_db),
) -> ReviewItemDetailResponse:
    """
    Accept and approve the suggested match.
    Creates an immutable audit record and marks the file APPROVED.
    """
    service = ReviewService(db)
    try:
        await service.accept_review(
            review_id=review_id,
            expected_version=payload.expected_version,
            notes=payload.notes,
            reviewed_by=payload.reviewed_by,
        )
        detail = await service.get_review_detail(review_id)
        return ReviewItemDetailResponse(**detail)
    except ConcurrencyConflictError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except InvalidStateTransitionError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/{review_id}/override", response_model=ReviewItemDetailResponse)
async def override_review_decision(
    review_id: int,
    payload: OverrideReviewRequest,
    db: AsyncSession = Depends(get_db),
) -> ReviewItemDetailResponse:
    """
    Override the candidate selection with another candidate or manual metadata.
    Creates an immutable audit record and marks the file APPROVED.
    """
    service = ReviewService(db)
    try:
        await service.override_review(
            review_id=review_id,
            candidate_id=payload.candidate_id,
            candidate_data=payload.candidate_data,
            expected_version=payload.expected_version,
            reason=payload.reason,
            notes=payload.notes,
            reviewed_by=payload.reviewed_by,
        )
        detail = await service.get_review_detail(review_id)
        return ReviewItemDetailResponse(**detail)
    except ConcurrencyConflictError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except (InvalidStateTransitionError, CandidateValidationError) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/{review_id}/reject", response_model=ReviewItemDetailResponse)
async def reject_review_decision(
    review_id: int,
    payload: RejectReviewRequest = RejectReviewRequest(),
    db: AsyncSession = Depends(get_db),
) -> ReviewItemDetailResponse:
    """
    Reject match without forcing a false metadata association.
    Creates an immutable audit record and marks the file REJECTED.
    """
    service = ReviewService(db)
    try:
        await service.reject_review(
            review_id=review_id,
            expected_version=payload.expected_version,
            reason=payload.reason,
            notes=payload.notes,
            reviewed_by=payload.reviewed_by,
        )
        detail = await service.get_review_detail(review_id)
        return ReviewItemDetailResponse(**detail)
    except ConcurrencyConflictError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except InvalidStateTransitionError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/{review_id}/defer", response_model=ReviewItemDetailResponse)
async def defer_review_decision(
    review_id: int,
    payload: DeferReviewRequest = DeferReviewRequest(),
    db: AsyncSession = Depends(get_db),
) -> ReviewItemDetailResponse:
    """
    Postpone review decision for later attention.
    """
    service = ReviewService(db)
    try:
        await service.defer_review(
            review_id=review_id,
            expected_version=payload.expected_version,
            notes=payload.notes,
            reviewed_by=payload.reviewed_by,
        )
        detail = await service.get_review_detail(review_id)
        return ReviewItemDetailResponse(**detail)
    except ConcurrencyConflictError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except InvalidStateTransitionError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/{review_id}/history", response_model=ReviewHistoryResponse)
async def get_review_history(
    review_id: int,
    db: AsyncSession = Depends(get_db),
) -> ReviewHistoryResponse:
    """
    Get append-only audit trail of historical human and automated decisions.
    """
    service = ReviewService(db)
    # Check exists
    review_item = await db.get(ReviewItem, review_id)
    if not review_item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Review item {review_id} not found")

    history = await service.get_history(review_id)
    return ReviewHistoryResponse(
        review_item_id=review_id,
        history=[
            ReviewDecisionResponse(
                id=h.id,
                review_item_id=h.review_item_id,
                media_file_id=h.media_file_id,
                previous_status=h.previous_status,
                new_status=h.new_status,
                decision=h.decision,
                previous_candidate=h.previous_candidate,
                selected_candidate=h.selected_candidate,
                reason=h.reason,
                notes=h.notes,
                reviewed_by=h.reviewed_by,
                pipeline_version=h.pipeline_version,
                created_at=h.created_at,
            )
            for h in history
        ],
    )
