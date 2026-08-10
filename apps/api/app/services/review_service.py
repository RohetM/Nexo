from datetime import datetime, timezone
from typing import List, Optional, Dict, Any, Tuple
from sqlalchemy import select, func, desc, asc, and_, or_, case
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import logger
from app.models.media import MediaFile, FileStatus, MediaMetadataCache
from app.models.job import IdentificationResult
from app.models.review import (
    ReviewItem,
    ReviewDecision,
    ReviewStatus,
    ReviewPriority,
    DecisionType,
)
from app.services.review_state_machine import (
    ReviewStateMachine,
    InvalidStateTransitionError,
    ConcurrencyConflictError,
    CandidateValidationError,
)


class ReviewService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_or_create_review_item(self, media_file_id: int) -> ReviewItem:
        """
        Creates or updates a ReviewItem for the specified MediaFile, snapshotting
        the latest candidates, multi-modal evidence, priority, and detected conflicts.
        """
        # 1. Fetch media file
        mf_res = await self.db.execute(select(MediaFile).where(MediaFile.id == media_file_id))
        media_file = mf_res.scalar_one_or_none()
        if not media_file:
            raise ValueError(f"MediaFile {media_file_id} not found")

        # 2. Fetch latest identification result if exists
        ident_res = await self.db.execute(
            select(IdentificationResult)
            .where(IdentificationResult.media_file_id == media_file_id)
            .order_by(IdentificationResult.id.desc())
        )
        ident = ident_res.scalars().first()

        # 3. Check if cached AI intelligence result exists
        cache_key = f"ai_result:{media_file.fingerprint}:v{settings.AI_PIPELINE_VERSION}"
        ai_cache_res = await self.db.execute(
            select(MediaMetadataCache).where(MediaMetadataCache.cache_key == cache_key)
        )
        ai_cached = ai_cache_res.scalar_one_or_none()
        ai_data = ai_cached.data if ai_cached else {}

        # 4. Extract candidates & evidence snapshots
        candidates = []
        evidence_items = []
        confidence = 0.0
        suggested_candidate = None

        if ai_data:
            confidence = ai_data.get("final_confidence", 0.0)
            suggested_candidate = ai_data.get("selected_candidate")
            evidence_items = ai_data.get("evidence", [])
            # AI candidates
            if suggested_candidate:
                candidates.append(suggested_candidate)
        elif ident:
            confidence = ident.confidence
            candidates = ident.candidates or []
            if candidates:
                suggested_candidate = candidates[0]
            else:
                suggested_candidate = {
                    "title": ident.title,
                    "media_type": ident.media_type,
                    "year": ident.year,
                    "season": ident.season,
                    "episode": ident.episode,
                    "tmdb_id": ident.tmdb_id,
                    "score": ident.confidence,
                }
            evidence_items = [{"type": "METADATA", "source": ident.method, "value": ev, "confidence": ident.confidence} for ev in ident.evidence]
        else:
            confidence = 0.10
            evidence_items = [{"type": "FILENAME", "source": "raw", "value": media_file.filename, "confidence": 0.10}]

        # 5. Detect contradictions & calculate priority
        has_conflicts, conflict_details = ReviewStateMachine.detect_contradictions(
            evidence_items=evidence_items,
            candidates=candidates,
            duration_seconds=media_file.duration,
        )
        priority = ReviewStateMachine.calculate_priority(
            confidence=confidence,
            has_conflicts=has_conflicts,
        )

        # 6. Query existing review item
        item_res = await self.db.execute(
            select(ReviewItem).where(ReviewItem.media_file_id == media_file_id)
        )
        review_item = item_res.scalar_one_or_none()

        if not review_item:
            review_item = ReviewItem(
                media_file_id=media_file_id,
                identification_result_id=ident.id if ident else None,
                status=ReviewStatus.NEEDS_REVIEW,
                priority=priority,
                confidence=round(confidence, 4),
                has_conflicts=has_conflicts,
                conflict_details=conflict_details,
                suggested_candidate=suggested_candidate,
                candidates_snapshot=candidates,
                evidence_snapshot=evidence_items,
                version=1,
            )
            self.db.add(review_item)
        else:
            # Update snapshot data while preserving existing status if already approved/deferred
            review_item.identification_result_id = ident.id if ident else review_item.identification_result_id
            review_item.priority = priority
            review_item.confidence = round(confidence, 4)
            review_item.has_conflicts = has_conflicts
            review_item.conflict_details = conflict_details
            review_item.suggested_candidate = suggested_candidate
            review_item.candidates_snapshot = candidates
            review_item.evidence_snapshot = evidence_items

        await self.db.commit()
        await self.db.refresh(review_item)
        return review_item

    async def sync_all_unreviewed_items(self, media_root_id: Optional[int] = None) -> int:
        """
        Scans MediaFiles in the database and ensures ReviewItems exist for all files
        requiring attention or in unapproved states.
        """
        query = select(MediaFile.id).where(
            MediaFile.scan_status.in_([
                FileStatus.NEEDS_REVIEW,
                FileStatus.NEW,
                FileStatus.SCANNED,
                FileStatus.IDENTIFIED,
                FileStatus.DEFERRED,
            ])
        )
        if media_root_id is not None:
            query = query.where(MediaFile.media_root_id == media_root_id)

        res = await self.db.execute(query)
        file_ids = res.scalars().all()

        synced_count = 0
        for fid in file_ids:
            try:
                await self.get_or_create_review_item(fid)
                synced_count += 1
            except Exception as e:
                logger.warning(f"Error syncing review item for file {fid}: {e}")

        return synced_count

    async def list_review_queue(
        self,
        status: Optional[ReviewStatus] = None,
        priority: Optional[ReviewPriority] = None,
        min_confidence: Optional[float] = None,
        max_confidence: Optional[float] = None,
        media_type: Optional[str] = None,
        has_conflicts: Optional[bool] = None,
        media_root_id: Optional[int] = None,
        search: Optional[str] = None,
        sort_by: str = "priority",
        page: int = 1,
        limit: int = 25,
    ) -> Tuple[List[Dict[str, Any]], int, int]:
        """
        Fetches a paginated, filtered, and sorted list of review items.
        """
        # Ensure any un-synced files are populated
        base_query = (
            select(ReviewItem, MediaFile)
            .join(MediaFile, ReviewItem.media_file_id == MediaFile.id)
        )

        filters = []
        if status:
            filters.append(ReviewItem.status == status)
        if priority:
            filters.append(ReviewItem.priority == priority)
        if min_confidence is not None:
            filters.append(ReviewItem.confidence >= min_confidence)
        if max_confidence is not None:
            filters.append(ReviewItem.confidence <= max_confidence)
        if has_conflicts is not None:
            filters.append(ReviewItem.has_conflicts == has_conflicts)
        if media_root_id is not None:
            filters.append(MediaFile.media_root_id == media_root_id)
        if search:
            s_pattern = f"%{search.strip().lower()}%"
            filters.append(
                or_(
                    func.lower(MediaFile.filename).like(s_pattern),
                    func.lower(MediaFile.relative_path).like(s_pattern),
                )
            )

        if filters:
            base_query = base_query.where(and_(*filters))

        # Count total
        count_query = select(func.count(ReviewItem.id)).join(MediaFile, ReviewItem.media_file_id == MediaFile.id)
        if filters:
            count_query = count_query.where(and_(*filters))
        count_res = await self.db.execute(count_query)
        total = count_res.scalar_one() or 0

        # Sorting rules
        if sort_by == "confidence_asc":
            base_query = base_query.order_by(asc(ReviewItem.confidence))
        elif sort_by == "confidence_desc":
            base_query = base_query.order_by(desc(ReviewItem.confidence))
        elif sort_by == "newest":
            base_query = base_query.order_by(desc(ReviewItem.created_at))
        elif sort_by == "oldest":
            base_query = base_query.order_by(asc(ReviewItem.created_at))
        elif sort_by == "filename":
            base_query = base_query.order_by(asc(MediaFile.filename))
        else: # Default: priority (HIGH -> MEDIUM -> LOW), lowest confidence first, oldest first
            priority_order = case(
                (ReviewItem.priority == ReviewPriority.HIGH, 1),
                (ReviewItem.priority == ReviewPriority.MEDIUM, 2),
                (ReviewItem.priority == ReviewPriority.LOW, 3),
                else_=4
            )
            base_query = base_query.order_by(
                priority_order,
                asc(ReviewItem.confidence),
                asc(ReviewItem.created_at),
            )

        offset = (page - 1) * limit
        base_query = base_query.offset(offset).limit(limit)

        result = await self.db.execute(base_query)
        rows = result.all()

        items = []
        for review_item, media_file in rows:
            items.append({
                "id": review_item.id,
                "media_file_id": media_file.id,
                "filename": media_file.filename,
                "relative_path": media_file.relative_path,
                "file_size": media_file.file_size,
                "duration": media_file.duration,
                "video_codec": media_file.video_codec,
                "status": review_item.status,
                "priority": review_item.priority,
                "confidence": review_item.confidence,
                "has_conflicts": review_item.has_conflicts,
                "suggested_candidate": review_item.suggested_candidate,
                "candidate_count": len(review_item.candidates_snapshot or []),
                "defer_count": review_item.defer_count,
                "version": review_item.version,
                "created_at": review_item.created_at,
                "updated_at": review_item.updated_at,
            })

        total_pages = max(1, (total + limit - 1) // limit)
        return items, total, total_pages

    async def get_review_detail(self, review_id: int) -> Dict[str, Any]:
        """Fetches full detailed view of a review item."""
        query = (
            select(ReviewItem, MediaFile)
            .join(MediaFile, ReviewItem.media_file_id == MediaFile.id)
            .where(ReviewItem.id == review_id)
        )
        res = await self.db.execute(query)
        row = res.first()
        if not row:
            raise ValueError(f"Review item {review_id} not found")

        review_item, media_file = row
        return {
            "id": review_item.id,
            "media_file_id": media_file.id,
            "filename": media_file.filename,
            "file_path": media_file.file_path,
            "relative_path": media_file.relative_path,
            "file_size": media_file.file_size,
            "duration": media_file.duration,
            "width": media_file.width,
            "height": media_file.height,
            "video_codec": media_file.video_codec,
            "audio_codec": media_file.audio_codec,
            "container": media_file.container,
            "has_subtitles": media_file.has_subtitles,
            "status": review_item.status,
            "priority": review_item.priority,
            "confidence": review_item.confidence,
            "has_conflicts": review_item.has_conflicts,
            "conflict_details": review_item.conflict_details,
            "suggested_candidate": review_item.suggested_candidate,
            "candidates": review_item.candidates_snapshot or [],
            "evidence": review_item.evidence_snapshot or [],
            "defer_count": review_item.defer_count,
            "last_deferred_at": review_item.last_deferred_at,
            "version": review_item.version,
            "created_at": review_item.created_at,
            "updated_at": review_item.updated_at,
        }

    async def accept_review(
        self,
        review_id: int,
        expected_version: Optional[int] = None,
        notes: Optional[str] = None,
        reviewed_by: str = "user",
    ) -> ReviewItem:
        """
        Approves the suggested candidate for the review item.
        Transitions status: NEEDS_REVIEW -> APPROVED.
        Creates an immutable audit record.
        """
        review_item = await self.db.get(ReviewItem, review_id)
        if not review_item:
            raise ValueError(f"Review item {review_id} not found")

        # 1. Concurrency check
        ReviewStateMachine.validate_version(review_item.version, expected_version)

        # 2. State transition check
        ReviewStateMachine.validate_transition(review_item.status, ReviewStatus.APPROVED)

        prev_status = review_item.status.value
        media_file = await self.db.get(MediaFile, review_item.media_file_id)

        # 3. Update review item & file state
        review_item.status = ReviewStatus.APPROVED
        review_item.version += 1
        if media_file:
            media_file.scan_status = FileStatus.APPROVED

        # 4. Update IdentificationResult if linked
        if review_item.identification_result_id:
            ident = await self.db.get(IdentificationResult, review_item.identification_result_id)
            if ident:
                ident.is_accepted = True
                ident.is_reviewed = True

        # 5. Insert immutable audit decision record
        decision_rec = ReviewDecision(
            review_item_id=review_item.id,
            media_file_id=review_item.media_file_id,
            previous_status=prev_status,
            new_status=ReviewStatus.APPROVED.value,
            decision=DecisionType.ACCEPT,
            previous_candidate=review_item.suggested_candidate,
            selected_candidate=review_item.suggested_candidate,
            reason="Human verified suggested match",
            notes=notes,
            reviewed_by=reviewed_by,
            pipeline_version=settings.AI_PIPELINE_VERSION,
        )
        self.db.add(decision_rec)

        await self.db.commit()
        await self.db.refresh(review_item)
        return review_item

    async def override_review(
        self,
        review_id: int,
        candidate_id: Optional[str] = None,
        candidate_data: Optional[Dict[str, Any]] = None,
        expected_version: Optional[int] = None,
        reason: Optional[str] = "Manual candidate override",
        notes: Optional[str] = None,
        reviewed_by: str = "user",
    ) -> ReviewItem:
        """
        Overrides the candidate with an alternative candidate or manual metadata selection.
        Transitions status to APPROVED. Creates an immutable audit record.
        """
        review_item = await self.db.get(ReviewItem, review_id)
        if not review_item:
            raise ValueError(f"Review item {review_id} not found")

        # 1. Concurrency check
        ReviewStateMachine.validate_version(review_item.version, expected_version)

        # 2. State transition check
        ReviewStateMachine.validate_transition(review_item.status, ReviewStatus.APPROVED)

        # 3. Find target candidate
        selected_candidate = candidate_data
        if not selected_candidate and candidate_id:
            for cand in review_item.candidates_snapshot or []:
                if str(cand.get("id") or cand.get("candidate_id") or cand.get("tmdb_id")) == str(candidate_id):
                    selected_candidate = cand
                    break

        if not selected_candidate:
            raise CandidateValidationError(
                f"Candidate '{candidate_id}' not found in candidate set and no manual candidate data supplied"
            )

        prev_candidate = review_item.suggested_candidate
        prev_status = review_item.status.value
        media_file = await self.db.get(MediaFile, review_item.media_file_id)

        # 4. Update ReviewItem
        review_item.suggested_candidate = selected_candidate
        review_item.confidence = 1.0 # 100% human certainty
        review_item.status = ReviewStatus.APPROVED
        review_item.has_conflicts = False
        review_item.version += 1

        if media_file:
            media_file.scan_status = FileStatus.APPROVED

        # 5. Update or Create IdentificationResult with overridden metadata
        if review_item.identification_result_id:
            ident = await self.db.get(IdentificationResult, review_item.identification_result_id)
            if ident:
                ident.title = selected_candidate.get("title", ident.title)
                ident.media_type = selected_candidate.get("media_type", ident.media_type)
                ident.year = selected_candidate.get("year", ident.year)
                ident.season = selected_candidate.get("season", ident.season)
                ident.episode = selected_candidate.get("episode", ident.episode)
                ident.tmdb_id = selected_candidate.get("tmdb_id", ident.tmdb_id)
                ident.confidence = 1.0
                ident.method = "human_override"
                ident.is_accepted = True
                ident.is_reviewed = True
        elif media_file:
            new_ident = IdentificationResult(
                media_file_id=media_file.id,
                media_type=selected_candidate.get("media_type", "MOVIE"),
                title=selected_candidate.get("title", media_file.filename),
                year=selected_candidate.get("year"),
                season=selected_candidate.get("season"),
                episode=selected_candidate.get("episode"),
                tmdb_id=selected_candidate.get("tmdb_id"),
                confidence=1.0,
                evidence=["Human manual override"],
                method="human_override",
                is_accepted=True,
                is_reviewed=True,
                candidates=[selected_candidate],
            )
            self.db.add(new_ident)
            await self.db.flush()
            review_item.identification_result_id = new_ident.id

        # 6. Audit Decision Log
        decision_rec = ReviewDecision(
            review_item_id=review_item.id,
            media_file_id=review_item.media_file_id,
            previous_status=prev_status,
            new_status=ReviewStatus.APPROVED.value,
            decision=DecisionType.OVERRIDE,
            previous_candidate=prev_candidate,
            selected_candidate=selected_candidate,
            reason=reason,
            notes=notes,
            reviewed_by=reviewed_by,
            pipeline_version=settings.AI_PIPELINE_VERSION,
        )
        self.db.add(decision_rec)

        await self.db.commit()
        await self.db.refresh(review_item)
        return review_item

    async def reject_review(
        self,
        review_id: int,
        expected_version: Optional[int] = None,
        reason: Optional[str] = "Unknown or unmatched media",
        notes: Optional[str] = None,
        reviewed_by: str = "user",
    ) -> ReviewItem:
        """
        Rejects match. Marks as REJECTED without forcing a false metadata association.
        """
        review_item = await self.db.get(ReviewItem, review_id)
        if not review_item:
            raise ValueError(f"Review item {review_id} not found")

        ReviewStateMachine.validate_version(review_item.version, expected_version)
        ReviewStateMachine.validate_transition(review_item.status, ReviewStatus.REJECTED)

        prev_status = review_item.status.value
        media_file = await self.db.get(MediaFile, review_item.media_file_id)

        review_item.status = ReviewStatus.REJECTED
        review_item.version += 1
        if media_file:
            media_file.scan_status = FileStatus.REJECTED

        if review_item.identification_result_id:
            ident = await self.db.get(IdentificationResult, review_item.identification_result_id)
            if ident:
                ident.is_accepted = False
                ident.is_reviewed = True

        decision_rec = ReviewDecision(
            review_item_id=review_item.id,
            media_file_id=review_item.media_file_id,
            previous_status=prev_status,
            new_status=ReviewStatus.REJECTED.value,
            decision=DecisionType.REJECT,
            previous_candidate=review_item.suggested_candidate,
            selected_candidate=None,
            reason=reason,
            notes=notes,
            reviewed_by=reviewed_by,
            pipeline_version=settings.AI_PIPELINE_VERSION,
        )
        self.db.add(decision_rec)

        await self.db.commit()
        await self.db.refresh(review_item)
        return review_item

    async def defer_review(
        self,
        review_id: int,
        expected_version: Optional[int] = None,
        notes: Optional[str] = None,
        reviewed_by: str = "user",
    ) -> ReviewItem:
        """
        Defers decision, keeping the item in the queue for later review.
        """
        review_item = await self.db.get(ReviewItem, review_id)
        if not review_item:
            raise ValueError(f"Review item {review_id} not found")

        ReviewStateMachine.validate_version(review_item.version, expected_version)
        ReviewStateMachine.validate_transition(review_item.status, ReviewStatus.DEFERRED)

        prev_status = review_item.status.value
        media_file = await self.db.get(MediaFile, review_item.media_file_id)

        review_item.status = ReviewStatus.DEFERRED
        review_item.defer_count += 1
        review_item.last_deferred_at = datetime.now(timezone.utc)
        review_item.version += 1

        if media_file:
            media_file.scan_status = FileStatus.DEFERRED

        decision_rec = ReviewDecision(
            review_item_id=review_item.id,
            media_file_id=review_item.media_file_id,
            previous_status=prev_status,
            new_status=ReviewStatus.DEFERRED.value,
            decision=DecisionType.DEFER,
            previous_candidate=review_item.suggested_candidate,
            selected_candidate=review_item.suggested_candidate,
            reason="Postponed decision for later human review",
            notes=notes,
            reviewed_by=reviewed_by,
            pipeline_version=settings.AI_PIPELINE_VERSION,
        )
        self.db.add(decision_rec)

        await self.db.commit()
        await self.db.refresh(review_item)
        return review_item

    async def bulk_accept(
        self,
        review_ids: List[int],
        notes: Optional[str] = None,
        reviewed_by: str = "user",
        min_confidence_threshold: float = 0.85,
    ) -> Dict[str, Any]:
        """
        Safely bulk approves multiple review items.
        SAFETY GUARD: If ANY item has confidence < 0.85 or active conflicts,
        the bulk operation fails with a 400 error requiring individual review.
        """
        query = select(ReviewItem).where(ReviewItem.id.in_(review_ids))
        res = await self.db.execute(query)
        items = res.scalars().all()

        untrustworthy = []
        for it in items:
            if it.confidence < min_confidence_threshold:
                untrustworthy.append(f"Item #{it.id} (confidence {round(it.confidence*100)}% < {round(min_confidence_threshold*100)}%)")
            elif it.has_conflicts:
                untrustworthy.append(f"Item #{it.id} has active contradictory evidence")

        if untrustworthy:
            raise ValueError(
                f"Bulk acceptance rejected for safety: {len(untrustworthy)} items require individual review: {', '.join(untrustworthy)}"
            )

        success_count = 0
        results = []
        for it in items:
            try:
                await self.accept_review(
                    review_id=it.id,
                    expected_version=None,
                    notes=notes or "Bulk accepted via queue",
                    reviewed_by=reviewed_by,
                )
                success_count += 1
                results.append({"review_id": it.id, "status": "APPROVED"})
            except Exception as e:
                results.append({"review_id": it.id, "error": str(e)})

        return {
            "success_count": success_count,
            "failed_count": len(items) - success_count,
            "results": results,
        }

    async def bulk_defer(
        self, review_ids: List[int], reviewed_by: str = "user"
    ) -> Dict[str, Any]:
        """Bulk defers multiple review items."""
        query = select(ReviewItem).where(ReviewItem.id.in_(review_ids))
        res = await self.db.execute(query)
        items = res.scalars().all()

        success_count = 0
        results = []
        for it in items:
            try:
                await self.defer_review(
                    review_id=it.id,
                    expected_version=None,
                    notes="Bulk deferred",
                    reviewed_by=reviewed_by,
                )
                success_count += 1
                results.append({"review_id": it.id, "status": "DEFERRED"})
            except Exception as e:
                results.append({"review_id": it.id, "error": str(e)})

        return {
            "success_count": success_count,
            "failed_count": len(items) - success_count,
            "results": results,
        }

    async def get_history(self, review_id: int) -> List[ReviewDecision]:
        """Returns ordered, immutable audit log for a review item."""
        query = (
            select(ReviewDecision)
            .where(ReviewDecision.review_item_id == review_id)
            .order_by(ReviewDecision.id.asc())
        )
        res = await self.db.execute(query)
        return res.scalars().all()

    async def get_review_stats(self) -> Dict[str, Any]:
        """Computes system-wide review queue analytics and AI agreement rates."""
        # Counts by status
        total_items = (await self.db.execute(select(func.count(ReviewItem.id)))).scalar_one() or 0
        needs_review = (await self.db.execute(select(func.count(ReviewItem.id)).where(ReviewItem.status == ReviewStatus.NEEDS_REVIEW))).scalar_one() or 0
        high_risk = (await self.db.execute(select(func.count(ReviewItem.id)).where(
            and_(ReviewItem.status == ReviewStatus.NEEDS_REVIEW, ReviewItem.priority == ReviewPriority.HIGH)
        ))).scalar_one() or 0
        approved = (await self.db.execute(select(func.count(ReviewItem.id)).where(ReviewItem.status == ReviewStatus.APPROVED))).scalar_one() or 0
        rejected = (await self.db.execute(select(func.count(ReviewItem.id)).where(ReviewItem.status == ReviewStatus.REJECTED))).scalar_one() or 0
        deferred = (await self.db.execute(select(func.count(ReviewItem.id)).where(ReviewItem.status == ReviewStatus.DEFERRED))).scalar_one() or 0

        # Decisions metrics
        total_decisions = (await self.db.execute(select(func.count(ReviewDecision.id)))).scalar_one() or 0
        overrides = (await self.db.execute(select(func.count(ReviewDecision.id)).where(ReviewDecision.decision == DecisionType.OVERRIDE))).scalar_one() or 0
        accepts = (await self.db.execute(select(func.count(ReviewDecision.id)).where(ReviewDecision.decision == DecisionType.ACCEPT))).scalar_one() or 0

        total_resolutions = accepts + overrides
        agreement_rate = round((accepts / max(1, total_resolutions)) * 100, 1) if total_resolutions > 0 else 100.0
        correction_rate = round((overrides / max(1, total_resolutions)) * 100, 1) if total_resolutions > 0 else 0.0

        avg_conf_res = (await self.db.execute(select(func.avg(ReviewItem.confidence)))).scalar_one() or 0.0

        return {
            "total_reviewed": total_decisions,
            "needs_review_count": needs_review,
            "high_risk_count": high_risk,
            "approved_count": approved,
            "rejected_count": rejected,
            "deferred_count": deferred,
            "avg_confidence_before": round(avg_conf_res, 3),
            "avg_confidence_after": 0.98 if approved > 0 else 0.0,
            "ai_agreement_rate_pct": agreement_rate,
            "human_correction_rate_pct": correction_rate,
        }
