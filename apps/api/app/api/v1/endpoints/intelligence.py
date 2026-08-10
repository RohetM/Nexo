import json
import asyncio
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Body
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db, get_session_context
from app.core.logging import logger
from app.models.media import MediaFile, FileStatus, MediaMetadataCache
from app.ai.models import IntelligenceResult
from app.ai.pipeline import MediaIntelligencePipeline
from app.workers.engine import get_job_engine, LocalJobEngine
from app.schemas.intelligence import AIJobResponse, BatchAIRequest, AIStatusSummary

router = APIRouter(prefix="/intelligence", tags=["AI Media Intelligence"])

# In-memory AI metrics
_ai_metrics = {
    "total": 0,
    "success": 0,
    "failed": 0,
    "cost": 0.0,
    "cache_hits": 0,
}


# Background task handler for single file AI analysis
async def execute_ai_analysis_job(job_info):
    payload = job_info.payload
    file_id = payload.get("media_file_id")
    force_ai = payload.get("force_ai", False)
    engine = get_job_engine()

    async with get_session_context() as db:
        pipeline = MediaIntelligencePipeline(db=db)

        async def sse_progress(stage: str, progress: float, extra: dict):
            if isinstance(engine, LocalJobEngine):
                await engine.update_progress(
                    job_id=job_info.job_id,
                    progress=progress,
                    message=f"AI Stage: {stage}",
                    details={"stage": stage, **extra},
                )

        try:
            _ai_metrics["total"] += 1
            result = await pipeline.analyze(
                media_file_id=file_id,
                force_ai=force_ai,
                progress_callback=sse_progress,
            )
            _ai_metrics["success"] += 1
            return result.model_dump()
        except Exception as e:
            _ai_metrics["failed"] += 1
            logger.error(f"AI analysis job {job_info.job_id} failed: {e}")
            raise


# Background task handler for batch AI analysis
async def execute_batch_ai_job(job_info):
    payload = job_info.payload
    root_id = payload.get("media_root_id")
    file_ids = payload.get("media_file_ids")
    force_all = payload.get("force_all", False)
    engine = get_job_engine()

    async with get_session_context() as db:
        query = select(MediaFile)
        if root_id is not None:
            query = query.where(MediaFile.media_root_id == root_id)
        if file_ids:
            query = query.where(MediaFile.id.in_(file_ids))
        if not force_all and not file_ids:
            # By default only process uncertain / NEEDS_REVIEW files
            query = query.where(MediaFile.scan_status.in_([FileStatus.NEEDS_REVIEW, FileStatus.NEW]))

        res = await db.execute(query)
        files = res.scalars().all()
        pipeline = MediaIntelligencePipeline(db=db)

        total = len(files)
        identified_count = 0
        needs_review_count = 0

        for idx, f in enumerate(files):
            try:
                result = await pipeline.analyze(media_file_id=f.id, force_ai=force_all)
                if result.status == "IDENTIFIED":
                    identified_count += 1
                else:
                    needs_review_count += 1
            except Exception as e:
                logger.warning(f"Batch AI failed for file {f.filename}: {e}")

            if isinstance(engine, LocalJobEngine) and (idx % 2 == 0 or idx == total - 1):
                pct = round((idx + 1) / max(1, total), 2)
                await engine.update_progress(
                    job_id=job_info.job_id,
                    progress=pct,
                    message=f"AI Analyzing ({idx + 1}/{total}): {f.filename}",
                    details={"identified": identified_count, "needs_review": needs_review_count, "total": total},
                )

        return {
            "total": total,
            "identified": identified_count,
            "needs_review": needs_review_count,
        }


# Register job handlers
_engine = get_job_engine()
if isinstance(_engine, LocalJobEngine):
    _engine.register_handler("ai_analysis", execute_ai_analysis_job)
    _engine.register_handler("batch_ai_analysis", execute_batch_ai_job)


@router.get("/status", response_model=AIStatusSummary)
async def get_ai_status() -> AIStatusSummary:
    """Get system-wide AI provider status and telemetry metrics."""
    engine = get_job_engine()
    active_jobs = 0
    if isinstance(engine, LocalJobEngine):
        active_jobs = len([
            j for j in engine._jobs.values() 
            if getattr(j.status, "value", str(j.status)) in ("pending", "running")
        ])

    hit_rate = round((_ai_metrics["cache_hits"] / max(1, _ai_metrics["total"])) * 100, 1)

    return AIStatusSummary(
        provider=settings.AI_PROVIDER,
        status="Healthy",
        total_analyses=_ai_metrics["total"],
        successful_count=_ai_metrics["success"],
        failed_count=_ai_metrics["failed"],
        estimated_cost_usd=_ai_metrics["cost"],
        cache_hit_rate_pct=hit_rate,
        active_jobs=active_jobs,
        pipeline_version=settings.AI_PIPELINE_VERSION,
    )


@router.post("/batch", response_model=AIJobResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_batch_ai(
    payload: BatchAIRequest = Body(default_factory=BatchAIRequest),
    db: AsyncSession = Depends(get_db),
) -> AIJobResponse:
    """Enqueue background batch AI analysis for all uncertain/NEEDS_REVIEW files."""
    req = payload
    query = select(MediaFile)
    if req.media_root_id is not None:
        query = query.where(MediaFile.media_root_id == req.media_root_id)
    if req.media_file_ids:
        query = query.where(MediaFile.id.in_(req.media_file_ids))
    if not req.force_all and not req.media_file_ids:
        query = query.where(MediaFile.scan_status.in_([FileStatus.NEEDS_REVIEW, FileStatus.NEW]))

    res = await db.execute(query)
    files = res.scalars().all()

    engine = get_job_engine()
    job_id = await engine.enqueue(
        job_type="batch_ai_analysis",
        payload={
            "media_root_id": req.media_root_id,
            "media_file_ids": req.media_file_ids,
            "force_all": req.force_all,
        },
    )

    return AIJobResponse(
        job_id=job_id,
        status="queued",
        total_files=len(files),
        message=f"Queued batch AI analysis for {len(files)} files",
    )


@router.post("/{media_file_id}", response_model=AIJobResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_ai_analysis(
    media_file_id: int,
    force_ai: bool = False,
    db: AsyncSession = Depends(get_db),
) -> AIJobResponse:
    """Enqueue background progressive AI intelligence analysis for a single media file."""
    res = await db.execute(select(MediaFile).where(MediaFile.id == media_file_id))
    media_file = res.scalar_one_or_none()
    if not media_file:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media file not found")

    engine = get_job_engine()
    job_id = await engine.enqueue(
        job_type="ai_analysis",
        payload={"media_file_id": media_file_id, "force_ai": force_ai},
    )

    return AIJobResponse(
        job_id=job_id,
        media_file_id=media_file_id,
        status="queued",
        message="AI intelligence analysis queued",
    )


@router.get("/{media_file_id}", response_model=IntelligenceResult)
async def get_ai_result(
    media_file_id: int,
    db: AsyncSession = Depends(get_db),
) -> IntelligenceResult:
    """Get the latest saved AI analysis result for a media file."""
    res = await db.execute(select(MediaFile).where(MediaFile.id == media_file_id))
    media_file = res.scalar_one_or_none()
    if not media_file:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media file not found")

    cache_key = f"ai_result:{media_file.fingerprint}:v{settings.AI_PIPELINE_VERSION}"
    cache_res = await db.execute(
        select(MediaMetadataCache).where(MediaMetadataCache.cache_key == cache_key)
    )
    cached_row = cache_res.scalar_one_or_none()
    if not cached_row:
        # Run synchronous analysis if not yet cached
        pipeline = MediaIntelligencePipeline(db=db)
        return await pipeline.analyze(media_file_id=media_file_id, force_ai=False)

    return IntelligenceResult(**cached_row.data)


@router.get("/jobs/{job_id}/events")
async def stream_ai_job_events(job_id: str):
    """SSE live progress event stream for background AI intelligence jobs."""
    engine = get_job_engine()
    if not isinstance(engine, LocalJobEngine):
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="SSE event streaming is only supported on LocalJobEngine",
        )

    job_info = engine._jobs.get(job_id)
    if not job_info:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI job not found")

    async def event_generator():
        yield f"data: {json.dumps({'type': 'intelligence.started', 'job_id': job_id})}\n\n"
        while True:
            try:
                event = await asyncio.wait_for(job_info.events_queue.get(), timeout=20.0)
                yield f"data: {json.dumps(event)}\n\n"
                if event.get("type") in ("completed", "failed", "cancelled"):
                    break
            except asyncio.TimeoutError:
                yield f"data: {json.dumps({'type': 'ping'})}\n\n"
                current_job = engine._jobs.get(job_id)
                if current_job and current_job.status.value in ("completed", "failed", "cancelled"):
                    yield f"data: {json.dumps({'type': current_job.status.value, 'result': current_job.result})}\n\n"
                    break

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
