from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db, get_session_context
from app.models.media import MediaFile
from app.models.job import IdentificationResult
from app.schemas.identification import (
    IdentificationResultResponse,
    CandidateResponse,
    ParsedMediaResponse,
    BatchIdentificationRequest,
    BatchIdentificationResponse,
)
from app.media.parser.filename_parser import MediaFilenameParser
from app.media.identification.engine import IdentificationEngine
from app.workers.engine import get_job_engine, LocalJobEngine
from app.core.logging import logger

router = APIRouter(prefix="/identification", tags=["Media Identification"])


# Batch identification background task handler
async def execute_batch_identification(job_info):
    payload = job_info.payload
    root_id = payload.get("media_root_id")
    file_ids = payload.get("media_file_ids")
    engine = get_job_engine()

    async with get_session_context() as db:
        query = select(MediaFile)
        if root_id is not None:
            query = query.where(MediaFile.media_root_id == root_id)
        if file_ids:
            query = query.where(MediaFile.id.in_(file_ids))

        res = await db.execute(query)
        files = res.scalars().all()
        ident_engine = IdentificationEngine(db=db)

        total = len(files)
        identified_count = 0
        needs_review_count = 0

        for idx, f in enumerate(files):
            result = await ident_engine.identify_file(f)
            if result.is_accepted:
                identified_count += 1
            else:
                needs_review_count += 1

            if isinstance(engine, LocalJobEngine) and (idx % 5 == 0 or idx == total - 1):
                pct = round(((idx + 1) / max(1, total)), 2)
                await engine.update_progress(
                    job_id=job_info.job_id,
                    progress=pct,
                    message=f"Identifying ({idx + 1}/{total}): {f.filename}",
                    details={
                        "identified": identified_count,
                        "needs_review": needs_review_count,
                        "total": total,
                    },
                )

        # Auto-ingest accepted results → creates Movie/Series/Episode DB rows
        try:
            from app.services.ingestion_service import LibraryIngestionService
            ingest_service = LibraryIngestionService(db=db)
            if root_id is not None:
                ingest_summary = await ingest_service.ingest_root(root_id)
            else:
                ingest_summary = await ingest_service.ingest_all()
            logger.info(f"Auto-ingest after batch identification: {ingest_summary.to_dict()}")
        except Exception as ingest_err:
            logger.warning(f"Auto-ingest failed (non-fatal): {ingest_err}")
            ingest_summary = None

        return {
            "total": total,
            "identified": identified_count,
            "needs_review": needs_review_count,
            "ingested": ingest_summary.to_dict() if ingest_summary else None,
        }


# Register batch task with LocalJobEngine
_engine = get_job_engine()
if isinstance(_engine, LocalJobEngine):
    _engine.register_handler("batch_identification", execute_batch_identification)


@router.get("/parse", response_model=ParsedMediaResponse)
async def parse_filename_debug(filename: str) -> ParsedMediaResponse:
    """Preview deterministic parser extraction without persisting to database."""
    parser = MediaFilenameParser()
    parsed = parser.parse(filename)
    return ParsedMediaResponse(
        raw_filename=parsed.raw_filename,
        media_type=parsed.media_type,
        title=parsed.title,
        normalized_title=parsed.normalized_title,
        year=parsed.year,
        season=parsed.season,
        episode=parsed.episode,
        episode_end=parsed.episode_end,
        is_multi_episode=parsed.is_multi_episode,
        part=parsed.part,
        resolution=parsed.resolution,
        quality=parsed.quality,
        video_codec=parsed.video_codec,
        audio_codec=parsed.audio_codec,
        source=parsed.source,
        release_group=parsed.release_group,
        parser_confidence=parsed.parser_confidence,
        parser_flags=parsed.parser_flags,
    )


@router.post("/batch", response_model=BatchIdentificationResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_batch_identification(
    payload: BatchIdentificationRequest,
    db: AsyncSession = Depends(get_db),
) -> BatchIdentificationResponse:
    """Start background batch identification for multiple or all media files."""
    query = select(MediaFile)
    if payload.media_root_id is not None:
        query = query.where(MediaFile.media_root_id == payload.media_root_id)
    if payload.media_file_ids:
        query = query.where(MediaFile.id.in_(payload.media_file_ids))

    res = await db.execute(query)
    files = res.scalars().all()

    engine = get_job_engine()
    job_id = await engine.enqueue(
        job_type="batch_identification",
        payload={
            "media_root_id": payload.media_root_id,
            "media_file_ids": payload.media_file_ids,
        },
    )

    return BatchIdentificationResponse(
        job_id=job_id,
        status="queued",
        total_files=len(files),
    )


@router.post("/{media_file_id}", response_model=IdentificationResultResponse)
async def identify_single_file(
    media_file_id: int,
    db: AsyncSession = Depends(get_db),
) -> IdentificationResultResponse:
    """Run deterministic identification and candidate ranking on a single media file."""
    res = await db.execute(select(MediaFile).where(MediaFile.id == media_file_id))
    media_file = res.scalar_one_or_none()
    if not media_file:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media file not found")

    ident_engine = IdentificationEngine(db=db)
    result = await ident_engine.identify_file(media_file)

    return IdentificationResultResponse(
        id=result.id,
        media_file_id=result.media_file_id,
        media_type=result.media_type,
        title=result.title,
        year=result.year,
        season=result.season,
        episode=result.episode,
        tmdb_id=result.tmdb_id,
        confidence=result.confidence,
        evidence=result.evidence,
        method=result.method,
        is_accepted=result.is_accepted,
        is_reviewed=result.is_reviewed,
        candidates=result.candidates,
        created_at=result.created_at,
    )


@router.get("/{media_file_id}", response_model=IdentificationResultResponse)
async def get_identification_result(
    media_file_id: int,
    db: AsyncSession = Depends(get_db),
) -> IdentificationResultResponse:
    """Get the latest saved identification result for a media file."""
    res = await db.execute(
        select(IdentificationResult)
        .where(IdentificationResult.media_file_id == media_file_id)
        .order_by(IdentificationResult.created_at.desc())
    )
    result = res.scalar_one_or_none()
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No identification result found for this file. Run identification first.",
        )

    return IdentificationResultResponse(
        id=result.id,
        media_file_id=result.media_file_id,
        media_type=result.media_type,
        title=result.title,
        year=result.year,
        season=result.season,
        episode=result.episode,
        tmdb_id=result.tmdb_id,
        confidence=result.confidence,
        evidence=result.evidence,
        method=result.method,
        is_accepted=result.is_accepted,
        is_reviewed=result.is_reviewed,
        candidates=result.candidates,
        created_at=result.created_at,
    )
