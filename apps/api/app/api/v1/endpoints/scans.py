import json
import uuid
from typing import List
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db, get_session_context
from app.models.media import MediaRoot
from app.models.job import ScanJob, JobStatus
from app.schemas.library import ScanCreateRequest, ScanResponse, ScanListResponse
from app.workers.engine import get_job_engine, LocalJobEngine
from app.media.scanner import MediaScanner
from app.core.logging import logger

router = APIRouter(prefix="/scans", tags=["Library Scans"])


# Define the scan background task handler
async def execute_scan_task(job_info):
    scan_id = job_info.payload["scan_id"]
    media_root_id = job_info.payload["media_root_id"]
    engine = get_job_engine()

    # The scanner checks the authoritative self.cancel_requested flag between files
    def cancel_check() -> bool:
        return getattr(engine, "is_cancelled", lambda _id: False)(job_info.job_id)

    async with get_session_context() as db:
        scanner = MediaScanner(db=db)

        async def on_progress(event_dict):
            # Forward event to the job engine's event queue
            if isinstance(engine, LocalJobEngine):
                await engine.update_progress(
                    job_id=job_info.job_id,
                    progress=event_dict.get("percentage", 0.0) / 100.0,
                    message=event_dict.get("message", f"Scanning: {event_dict.get('current_file', '')}"),
                    details=event_dict,
                )

        summary = await scanner.scan_root(
            media_root_id=media_root_id,
            scan_id=scan_id,
            progress_callback=on_progress,
            cancel_check=cancel_check,
        )
        return summary.to_dict()


# Register handler with LocalJobEngine
_engine = get_job_engine()
if isinstance(_engine, LocalJobEngine):
    _engine.register_handler("scan_library", execute_scan_task)


@router.post("", response_model=ScanResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_scan(payload: ScanCreateRequest, db: AsyncSession = Depends(get_db)) -> ScanResponse:
    """Start an asynchronous recursive scan of a registered media root."""
    # Verify root exists
    res = await db.execute(select(MediaRoot).where(MediaRoot.id == payload.media_root_id))
    root = res.scalar_one_or_none()
    if not root:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media root not found")

    # Check if a scan is already running for this root
    running_scans = (await db.execute(
        select(ScanJob).where(
            ScanJob.media_root_id == payload.media_root_id,
            ScanJob.status.in_([JobStatus.PENDING, JobStatus.RUNNING]),
        )
    )).scalars().all()

    engine = get_job_engine()
    still_active: List[str] = []
    for job in running_scans:
        # A persisted PENDING/RUNNING job whose engine has no live process is a stale
        # leftover from an interrupted run (crash/restart) — supersede it so the
        # root isn't deadlocked and the incremental design resumes cleanly.
        if not await engine.has_active(job.id):
            job.status = JobStatus.FAILED
            job.error_message = "Interrupted: previous scan did not finish (crash/restart). Superseded by this scan."
            job.completed_at = datetime.now(timezone.utc)
        else:
            still_active.append(job.id)
    await db.commit()

    if still_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A scan is already active for this media folder.",
        )

    scan_id = str(uuid.uuid4())
    scan_job = ScanJob(
        id=scan_id,
        media_root_id=payload.media_root_id,
        status=JobStatus.PENDING,
    )
    db.add(scan_job)
    await db.commit()
    await db.refresh(scan_job)

    # Enqueue background task, keyed on the persisted scan_id so SSE streams,
    # status lookups and cancellations all correlate to the same job id.
    await engine.enqueue(
        job_type="scan_library",
        payload={"scan_id": scan_id, "media_root_id": payload.media_root_id},
        job_id=scan_id,
    )

    return ScanResponse(
        scan_id=scan_job.id,
        media_root_id=scan_job.media_root_id,
        status=scan_job.status.value,
        total_files=0,
        processed_files=0,
        new_files=0,
        unchanged_files=0,
        modified_files=0,
        missing_files=0,
        failed_files=0,
        created_at=scan_job.created_at,
    )


@router.get("", response_model=ScanListResponse)
async def list_scans(db: AsyncSession = Depends(get_db)) -> ScanListResponse:
    """List recent scan jobs."""
    res = await db.execute(select(ScanJob).order_by(ScanJob.created_at.desc()).limit(50))
    scans = res.scalars().all()

    items = [
        ScanResponse(
            scan_id=s.id,
            media_root_id=s.media_root_id,
            status=s.status.value,
            total_files=s.total_files,
            processed_files=s.processed_files,
            new_files=s.new_files,
            unchanged_files=s.unchanged_files,
            modified_files=s.modified_files,
            missing_files=s.missing_files,
            failed_files=s.failed_files,
            current_file=s.current_file,
            error_message=s.error_message,
            started_at=s.started_at,
            completed_at=s.completed_at,
            created_at=s.created_at,
        )
        for s in scans
    ]
    return ScanListResponse(scans=items, total=len(items))


@router.get("/{scan_id}", response_model=ScanResponse)
async def get_scan(scan_id: str, db: AsyncSession = Depends(get_db)) -> ScanResponse:
    """Get status and metrics of a scan job."""
    res = await db.execute(select(ScanJob).where(ScanJob.id == scan_id))
    s = res.scalar_one_or_none()
    if not s:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scan job not found")

    return ScanResponse(
        scan_id=s.id,
        media_root_id=s.media_root_id,
        status=s.status.value,
        total_files=s.total_files,
        processed_files=s.processed_files,
        new_files=s.new_files,
        unchanged_files=s.unchanged_files,
        modified_files=s.modified_files,
        missing_files=s.missing_files,
        failed_files=s.failed_files,
        current_file=s.current_file,
        error_message=s.error_message,
        started_at=s.started_at,
        completed_at=s.completed_at,
        created_at=s.created_at,
    )


@router.get("/{scan_id}/events")
async def stream_scan_events(scan_id: str, db: AsyncSession = Depends(get_db)):
    """Server-Sent Events (SSE) stream for real-time scan progress."""
    res = await db.execute(select(ScanJob).where(ScanJob.id == scan_id))
    s = res.scalar_one_or_none()
    if not s:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scan job not found")

    engine = get_job_engine()

    async def event_generator():
        async for event in engine.stream_events(scan_id):
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/{scan_id}/cancel", response_model=ScanResponse)
async def cancel_scan(scan_id: str, db: AsyncSession = Depends(get_db)) -> ScanResponse:
    """Cancel an ongoing scan job."""
    res = await db.execute(select(ScanJob).where(ScanJob.id == scan_id))
    s = res.scalar_one_or_none()
    if not s:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scan job not found")

    engine = get_job_engine()
    await engine.cancel_job(scan_id)

    s.status = JobStatus.CANCELLED
    s.completed_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(s)

    return ScanResponse(
        scan_id=s.id,
        media_root_id=s.media_root_id,
        status=s.status.value,
        total_files=s.total_files,
        processed_files=s.processed_files,
        new_files=s.new_files,
        unchanged_files=s.unchanged_files,
        modified_files=s.modified_files,
        missing_files=s.missing_files,
        failed_files=s.failed_files,
        current_file=s.current_file,
        error_message="Scan cancelled by user",
        started_at=s.started_at,
        completed_at=s.completed_at,
        created_at=s.created_at,
    )
