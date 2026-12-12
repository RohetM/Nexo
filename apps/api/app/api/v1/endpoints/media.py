from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.media import MediaFile, FileStatus, ProbeStatus
from app.schemas.library import MediaFileResponse, MediaFileListResponse

router = APIRouter(prefix="/media", tags=["Media Files"])


@router.get("", response_model=MediaFileListResponse)
async def list_media_files(
    media_root_id: Optional[int] = Query(None, description="Filter by MediaRoot ID"),
    status: Optional[str] = Query(None, description="Filter by scan status (NEW, UNCHANGED, MODIFIED, MISSING, etc.)"),
    probe_status: Optional[str] = Query(None, description="Filter by probe status (SUCCESS, PENDING, UNAVAILABLE, FAILED)"),
    duplicates: Optional[bool] = Query(None, description="Filter by duplicate flag (true = only duplicates, false = only unique)"),
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    limit: int = Query(50, ge=1, le=200, description="Items per page"),
    db: AsyncSession = Depends(get_db),
) -> MediaFileListResponse:
    """List discovered media files with pagination and filtering."""
    query = select(MediaFile)
    count_query = select(func.count(MediaFile.id))

    if media_root_id is not None:
        query = query.where(MediaFile.media_root_id == media_root_id)
        count_query = count_query.where(MediaFile.media_root_id == media_root_id)

    if duplicates is not None:
        query = query.where(MediaFile.is_duplicate == duplicates)
        count_query = count_query.where(MediaFile.is_duplicate == duplicates)

    if status:
        st_upper = status.upper()
        if st_upper in FileStatus.__members__:
            query = query.where(MediaFile.scan_status == FileStatus[st_upper])
            count_query = count_query.where(MediaFile.scan_status == FileStatus[st_upper])

    if probe_status:
        pr_upper = probe_status.upper()
        if pr_upper in ProbeStatus.__members__:
            query = query.where(MediaFile.probe_status == ProbeStatus[pr_upper])
            count_query = count_query.where(MediaFile.probe_status == ProbeStatus[pr_upper])

    total_res = await db.execute(count_query)
    total = total_res.scalar_one()

    offset = (page - 1) * limit
    res = await db.execute(query.order_by(MediaFile.filename.asc()).offset(offset).limit(limit))
    files = res.scalars().all()

    items = [
        MediaFileResponse(
            id=f.id,
            media_root_id=f.media_root_id,
            filename=f.filename,
            file_path=f.file_path,
            relative_path=f.relative_path,
            extension=f.extension,
            file_size=f.file_size,
            modified_at=f.modified_at,
            fingerprint=f.fingerprint,
            scan_status=f.scan_status.value,
            probe_status=f.probe_status.value,
            probe_error=f.probe_error,
            duration=f.duration,
            width=f.width,
            height=f.height,
            video_codec=f.video_codec,
            audio_codec=f.audio_codec,
            container=f.container,
            bitrate=f.bitrate,
            frame_rate=f.frame_rate,
            audio_channels=f.audio_channels,
            audio_language=f.audio_language,
            has_subtitles=f.has_subtitles,
            subtitle_languages=f.subtitle_languages,
            is_duplicate=f.is_duplicate,
            duplicate_of_id=f.duplicate_of_id,
            created_at=f.created_at,
        )
        for f in files
    ]

    total_pages = max(1, (total + limit - 1) // limit)
    return MediaFileListResponse(
        items=items,
        total=total,
        page=page,
        limit=limit,
        total_pages=total_pages,
    )


@router.get("/{media_file_id}", response_model=MediaFileResponse)
async def get_media_file(media_file_id: int, db: AsyncSession = Depends(get_db)) -> MediaFileResponse:
    """Get technical metadata and probe status of a single media file."""
    res = await db.execute(select(MediaFile).where(MediaFile.id == media_file_id))
    f = res.scalar_one_or_none()
    if not f:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media file not found")

    return MediaFileResponse(
        id=f.id,
        media_root_id=f.media_root_id,
        filename=f.filename,
        file_path=f.file_path,
        relative_path=f.relative_path,
        extension=f.extension,
        file_size=f.file_size,
        modified_at=f.modified_at,
        fingerprint=f.fingerprint,
        scan_status=f.scan_status.value,
        probe_status=f.probe_status.value,
        probe_error=f.probe_error,
        duration=f.duration,
        width=f.width,
        height=f.height,
        video_codec=f.video_codec,
        audio_codec=f.audio_codec,
        container=f.container,
        bitrate=f.bitrate,
        frame_rate=f.frame_rate,
        audio_channels=f.audio_channels,
        audio_language=f.audio_language,
        has_subtitles=f.has_subtitles,
        subtitle_languages=f.subtitle_languages,
        is_duplicate=f.is_duplicate,
        duplicate_of_id=f.duplicate_of_id,
        created_at=f.created_at,
    )
