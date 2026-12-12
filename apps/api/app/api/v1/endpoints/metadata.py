from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings, ConfigurationError
from app.core.database import get_db
from app.providers.base import (
    MetadataSearchResult,
    MovieMetadata,
    SeriesMetadata,
    SeasonMetadata,
    EpisodeMetadata,
)
from app.providers.errors import MetadataNotFound, MetadataProviderError
from app.providers.factory import get_metadata_provider
from app.services.metadata_service import MetadataService, metrics
from app.schemas.metadata import MetadataSearchResponse, MetadataStatusResponse

router = APIRouter(prefix="/metadata", tags=["Metadata"])


@router.get("/status", response_model=MetadataStatusResponse)
async def get_metadata_status(
    db: AsyncSession = Depends(get_db),
) -> MetadataStatusResponse:
    """Get metadata provider health and caching performance metrics.

    This endpoint must never fail because the provider is unconfigured: it is the
    diagnostic check callers use to discover that. Report the configured provider
    and an honest availability/status label instead of raising.
    """
    provider_name = settings.METADATA_PROVIDER
    is_avail = False
    if provider_name == "tmdb" and settings.TMDB_API_KEY:
        try:
            provider = get_metadata_provider()
            is_avail = await provider.is_available()
            status_label = "Healthy" if is_avail else "Degraded"
        except ConfigurationError:
            status_label = "Misconfigured"
        except MetadataProviderError:
            status_label = "Degraded"
    elif provider_name in ("tmdb", "mock"):
        status_label = "NotConfigured"
    else:
        status_label = "Unsupported"

    stats = metrics.to_dict()

    return MetadataStatusResponse(
        provider=provider_name,
        is_available=is_avail,
        status=status_label,
        cache_hit_rate_pct=stats["cache_hit_rate_pct"],
        total_requests=stats["total_requests"],
        cache_hits=stats["cache_hits"],
        cache_misses=stats["cache_misses"],
        provider_errors=stats["provider_errors"],
        rate_limited_count=stats["rate_limited_count"],
        last_request_at=stats["last_request_at"],
    )


def _service_or_503(db: AsyncSession) -> MetadataService:
    """Build the service, translating "provider not configured" into HTTP 503."""
    try:
        return MetadataService(db=db)
    except ConfigurationError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Metadata provider is not configured: {e}",
        )


@router.get("/search", response_model=MetadataSearchResponse)
async def search_metadata(
    q: str = Query(..., min_length=1, description="Title search query"),
    type: str = Query("all", pattern="^(movie|series|all)$", description="Media type filter"),
    year: Optional[int] = Query(None, description="Release year filter"),
    db: AsyncSession = Depends(get_db),
) -> MetadataSearchResponse:
    """Search for movies and/or TV series across cached metadata or provider."""
    service = _service_or_503(db)
    results: List[MetadataSearchResult] = []

    try:
        if type in ("movie", "all"):
            m_res = await service.search_movies(q, year)
            results.extend(m_res)

        if type in ("series", "all"):
            s_res = await service.search_series(q, year)
            results.extend(s_res)

    except MetadataProviderError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Metadata provider error: {e.message}",
        )

    return MetadataSearchResponse(
        query=q,
        media_type=type,
        results=results,
        total=len(results),
    )


@router.get("/movies/{movie_id}", response_model=MovieMetadata)
async def get_movie_metadata(
    movie_id: int,
    db: AsyncSession = Depends(get_db),
) -> MovieMetadata:
    """Retrieve detailed movie metadata with poster, backdrop, genres, cast, and runtime."""
    service = _service_or_503(db)
    try:
        movie = await service.get_movie(movie_id)
        if not movie:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Movie not found")
        return movie
    except MetadataNotFound:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Movie not found")
    except MetadataProviderError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Provider error: {e.message}")


@router.get("/series/{series_id}", response_model=SeriesMetadata)
async def get_series_metadata(
    series_id: int,
    db: AsyncSession = Depends(get_db),
) -> SeriesMetadata:
    """Retrieve detailed TV series metadata with seasons list, overview, and cast."""
    service = _service_or_503(db)
    try:
        series = await service.get_series(series_id)
        if not series:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Series not found")
        return series
    except MetadataNotFound:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Series not found")
    except MetadataProviderError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Provider error: {e.message}")


@router.get("/series/{series_id}/seasons/{season_number}", response_model=SeasonMetadata)
async def get_season_metadata(
    series_id: int,
    season_number: int,
    db: AsyncSession = Depends(get_db),
) -> SeasonMetadata:
    """Retrieve season details and episode catalog."""
    service = _service_or_503(db)
    try:
        season = await service.get_season(series_id, season_number)
        if not season:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Season not found")
        return season
    except MetadataNotFound:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Season not found")
    except MetadataProviderError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Provider error: {e.message}")


@router.get(
    "/series/{series_id}/seasons/{season_number}/episodes/{episode_number}",
    response_model=EpisodeMetadata,
)
async def get_episode_metadata(
    series_id: int,
    season_number: int,
    episode_number: int,
    db: AsyncSession = Depends(get_db),
) -> EpisodeMetadata:
    """Retrieve single episode metadata with runtime, air date, and overview."""
    service = _service_or_503(db)
    try:
        episode = await service.get_episode(series_id, season_number, episode_number)
        if not episode:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Episode not found")
        return episode
    except MetadataNotFound:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Episode not found")
    except MetadataProviderError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Provider error: {e.message}")
