from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.media import MediaRoot, MediaFile
from app.schemas.library import MediaRootCreate, MediaRootResponse, MediaRootListResponse
from app.media.security import validate_media_root_path, PathSecurityException

router = APIRouter(prefix="/library/roots", tags=["Media Roots"])


@router.post("", response_model=MediaRootResponse, status_code=status.HTTP_201_CREATED)
async def create_media_root(payload: MediaRootCreate, db: AsyncSession = Depends(get_db)) -> MediaRootResponse:
    """Register a new media folder root."""
    try:
        resolved_path = str(validate_media_root_path(payload.path))
    except PathSecurityException as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    # Check for duplicate path
    existing = await db.execute(select(MediaRoot).where(MediaRoot.path == resolved_path))
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Media root already exists for path: {resolved_path}",
        )

    root = MediaRoot(
        name=payload.name.strip(),
        path=resolved_path,
        is_active=True,
    )
    db.add(root)
    await db.commit()
    await db.refresh(root)

    return MediaRootResponse(
        id=root.id,
        name=root.name,
        path=root.path,
        is_active=root.is_active,
        last_scanned_at=root.last_scanned_at,
        last_scan_id=root.last_scan_id,
        file_count=0,
        total_size_bytes=0,
        created_at=root.created_at,
        updated_at=root.updated_at,
    )


@router.get("", response_model=MediaRootListResponse)
async def list_media_roots(db: AsyncSession = Depends(get_db)) -> MediaRootListResponse:
    """List all registered media folder roots with aggregate statistics."""
    res = await db.execute(select(MediaRoot).order_by(MediaRoot.created_at.desc()))
    roots = res.scalars().all()

    items: List[MediaRootResponse] = []
    for r in roots:
        # Compute aggregate file count and total size
        stats_res = await db.execute(
            select(
                func.count(MediaFile.id).label("count"),
                func.coalesce(func.sum(MediaFile.file_size), 0).label("total_size"),
            ).where(MediaFile.media_root_id == r.id)
        )
        stats = stats_res.one()

        items.append(
            MediaRootResponse(
                id=r.id,
                name=r.name,
                path=r.path,
                is_active=r.is_active,
                last_scanned_at=r.last_scanned_at,
                last_scan_id=r.last_scan_id,
                file_count=stats.count or 0,
                total_size_bytes=stats.total_size or 0,
                created_at=r.created_at,
                updated_at=r.updated_at,
            )
        )

    return MediaRootListResponse(roots=items, total=len(items))


@router.get("/{root_id}", response_model=MediaRootResponse)
async def get_media_root(root_id: int, db: AsyncSession = Depends(get_db)) -> MediaRootResponse:
    """Get details of a single media root."""
    res = await db.execute(select(MediaRoot).where(MediaRoot.id == root_id))
    r = res.scalar_one_or_none()
    if not r:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media root not found")

    stats_res = await db.execute(
        select(
            func.count(MediaFile.id).label("count"),
            func.coalesce(func.sum(MediaFile.file_size), 0).label("total_size"),
        ).where(MediaFile.media_root_id == r.id)
    )
    stats = stats_res.one()

    return MediaRootResponse(
        id=r.id,
        name=r.name,
        path=r.path,
        is_active=r.is_active,
        last_scanned_at=r.last_scanned_at,
        last_scan_id=r.last_scan_id,
        file_count=stats.count or 0,
        total_size_bytes=stats.total_size or 0,
        created_at=r.created_at,
        updated_at=r.updated_at,
    )


@router.delete("/{root_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_media_root(root_id: int, db: AsyncSession = Depends(get_db)):
    """Delete a registered media root and remove its scanned file records."""
    res = await db.execute(select(MediaRoot).where(MediaRoot.id == root_id))
    r = res.scalar_one_or_none()
    if not r:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media root not found")

    await db.delete(r)
    await db.commit()
