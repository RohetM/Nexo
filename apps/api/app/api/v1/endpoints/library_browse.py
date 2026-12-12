"""
Library Browse Endpoints
------------------------
Provides rich discovery, browsing, searching, and watch-state management for the Netflix-style experience.
"""
from typing import List, Optional, Dict, Any, Iterator
from datetime import datetime, timezone
import mimetypes
import os
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select, func, or_, desc, asc
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db, get_session_context
from app.models.media import Movie, Series, Season, Episode, Genre, MediaFile, FileStatus, MediaRoot
from app.models.job import IdentificationResult
from app.models.review import ReviewItem, ReviewStatus
from app.models.watch_history import WatchHistory
from app.services.metadata_service import MetadataService
from app.services.ingestion_service import LibraryIngestionService
from app.core.logging import logger
from app.schemas.browse import (
    GenreBadge,
    MediaTechnicalInfo,
    NexoIntelligenceInfo,
    MovieBrowseItem,
    MovieDetail,
    SeriesBrowseItem,
    SeriesDetail,
    SeasonDetail,
    EpisodeItem,
    PaginatedMovies,
    PaginatedSeries,
    SearchResponse,
    ContinueWatchingItem,
    RecentlyWatchedItem,
    HomeResponse,
    WatchStateUpdate,
    WatchStateResponse,
)

router = APIRouter(prefix="/library", tags=["Library Browse"])


def _is_under_root(resolved_file: Path, root_path: str) -> bool:
    try:
        root = Path(root_path).resolve()
        resolved_file.relative_to(root)
        return True
    except Exception:
        return False


async def _authorize_media_file_path(file_path: str, db: AsyncSession) -> Path:
    """Resolve a media file path and ensure it is under a registered MediaRoot."""
    resolved = Path(file_path).resolve()
    if not resolved.exists() or not resolved.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media file not found on disk")
    res = await db.execute(select(MediaRoot.path))
    roots = [r[0] for r in res.all()]
    if not any(_is_under_root(resolved, rp) for rp in roots):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="File path is outside registered library roots")
    return resolved


def _parse_range_header(range_header: str, file_size: int) -> tuple[int, int]:
    if not range_header or not range_header.startswith("bytes="):
        return 0, file_size - 1
    spec = range_header.replace("bytes=", "", 1).strip()
    # Single range only
    if "," in spec:
        spec = spec.split(",")[0].strip()
    if "-" not in spec:
        raise HTTPException(status_code=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE, detail="Invalid Range header")
    start_s, end_s = spec.split("-", 1)
    if start_s == "":
        # suffix bytes
        try:
            length = int(end_s)
        except ValueError:
            raise HTTPException(status_code=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE, detail="Invalid Range header")
        if length <= 0:
            raise HTTPException(status_code=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE, detail="Invalid Range header")
        start = max(file_size - length, 0)
        end = file_size - 1
    else:
        try:
            start = int(start_s)
        except ValueError:
            raise HTTPException(status_code=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE, detail="Invalid Range header")
        if end_s:
            try:
                end = int(end_s)
            except ValueError:
                raise HTTPException(status_code=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE, detail="Invalid Range header")
        else:
            end = file_size - 1
    if start >= file_size or start < 0 or end < start:
        raise HTTPException(
            status_code=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE,
            detail="Requested Range Not Satisfiable",
            headers={"Content-Range": f"bytes */{file_size}"},
        )
    end = min(end, file_size - 1)
    return start, end


def _iter_file_range(path: Path, start: int, end: int, chunk_size: int = 1024 * 1024) -> Iterator[bytes]:
    with path.open("rb") as f:
        f.seek(start)
        remaining = end - start + 1
        while remaining > 0:
            chunk = f.read(min(chunk_size, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk


def _compute_resolution_label(width: Optional[int], height: Optional[int]) -> Optional[str]:
    if not height and not width:
        return None
    h = height or 0
    w = width or 0
    if h >= 2160 or w >= 3840:
        return "4K UHD"
    if h >= 1080 or w >= 1920:
        return "1080p FHD"
    if h >= 720 or w >= 1280:
        return "720p HD"
    if h > 0:
        return f"{h}p"
    return None


def _format_tech_info(mf: Optional[MediaFile]) -> Optional[MediaTechnicalInfo]:
    if not mf:
        return None
    return MediaTechnicalInfo(
        duration=mf.duration,
        width=mf.width,
        height=mf.height,
        resolution_label=_compute_resolution_label(mf.width, mf.height),
        video_codec=mf.video_codec,
        audio_codec=mf.audio_codec,
        container=mf.container,
        bitrate=mf.bitrate,
        frame_rate=mf.frame_rate,
        audio_channels=mf.audio_channels,
        audio_language=mf.audio_language,
        has_subtitles=mf.has_subtitles,
        subtitle_languages=mf.subtitle_languages,
        file_size=mf.file_size,
        file_path=mf.file_path,
    )


def _movie_to_browse_item(m: Movie) -> MovieBrowseItem:
    duration_sec = (m.runtime_minutes * 60) if m.runtime_minutes else (m.media_file.duration if m.media_file and m.media_file.duration else 0.0)
    progress_pct = 0.0
    if duration_sec > 0 and m.last_position_seconds > 0:
        progress_pct = min(100.0, round((m.last_position_seconds / duration_sec) * 100.0, 1))

    res_label = None
    if m.media_file:
        res_label = _compute_resolution_label(m.media_file.width, m.media_file.height)

    return MovieBrowseItem(
        id=m.id,
        media_file_id=m.media_file_id,
        title=m.title,
        original_title=m.original_title,
        year=m.year,
        poster_path=m.poster_path,
        backdrop_path=m.backdrop_path,
        vote_average=m.vote_average,
        runtime_minutes=m.runtime_minutes,
        is_watched=m.is_watched,
        last_position_seconds=m.last_position_seconds,
        progress_percent=progress_pct,
        resolution=res_label,
        genres=[GenreBadge(id=g.id, name=g.name) for g in m.genres] if m.genres else [],
        created_at=m.created_at,
    )


def _series_to_browse_item(s: Series) -> SeriesBrowseItem:
    total_eps = sum(len(season.episodes) for season in s.seasons) if s.seasons else 0
    watched_eps = sum(sum(1 for ep in season.episodes if ep.is_watched) for season in s.seasons) if s.seasons else 0
    is_all_watched = (total_eps > 0 and watched_eps == total_eps)

    return SeriesBrowseItem(
        id=s.id,
        title=s.title,
        original_title=s.original_title,
        year=s.year,
        poster_path=s.poster_path,
        backdrop_path=s.backdrop_path,
        vote_average=s.vote_average,
        season_count=len(s.seasons) if s.seasons else 0,
        total_episodes=total_eps,
        is_watched=is_all_watched,
        watched_episode_count=watched_eps,
        genres=[GenreBadge(id=g.id, name=g.name) for g in s.genres] if s.genres else [],
        created_at=s.created_at,
    )


def _episode_to_item(ep: Episode) -> EpisodeItem:
    duration_sec = (ep.runtime_minutes * 60) if ep.runtime_minutes else (ep.media_file.duration if ep.media_file and ep.media_file.duration else 0.0)
    progress_pct = 0.0
    if duration_sec > 0 and ep.last_position_seconds > 0:
        progress_pct = min(100.0, round((ep.last_position_seconds / duration_sec) * 100.0, 1))

    return EpisodeItem(
        id=ep.id,
        season_id=ep.season_id,
        season_number=ep.season.season_number if ep.season else 1,
        episode_number=ep.episode_number,
        title=ep.title,
        overview=ep.overview,
        still_path=ep.still_path,
        air_date=ep.air_date,
        runtime_minutes=ep.runtime_minutes,
        vote_average=ep.vote_average,
        is_watched=ep.is_watched,
        last_position_seconds=ep.last_position_seconds,
        progress_percent=progress_pct,
        last_watched_at=ep.last_watched_at,
        media_file_id=ep.media_file_id,
        technical_info=_format_tech_info(ep.media_file),
    )


# ------------------------------------------------------------------
# Movies API
# ------------------------------------------------------------------

@router.get("/movies", response_model=PaginatedMovies)
async def list_movies(
    page: int = Query(1, ge=1),
    limit: int = Query(24, ge=1, le=100),
    genre_id: Optional[int] = Query(None),
    year: Optional[int] = Query(None),
    watched: Optional[bool] = Query(None),
    sort_by: str = Query("recently_added", pattern="^(recently_added|title|year|rating|runtime)$"),
    q: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
) -> PaginatedMovies:
    """Browse movies with filtering, sorting, and pagination."""
    query = select(Movie).options(selectinload(Movie.genres), selectinload(Movie.media_file))
    count_query = select(func.count(Movie.id))

    if genre_id is not None:
        query = query.filter(Movie.genres.any(Genre.id == genre_id))
        count_query = count_query.filter(Movie.genres.any(Genre.id == genre_id))

    if year is not None:
        query = query.where(Movie.year == year)
        count_query = count_query.where(Movie.year == year)

    if watched is not None:
        query = query.where(Movie.is_watched == watched)
        count_query = count_query.where(Movie.is_watched == watched)

    if q:
        search_pattern = f"%{q.strip()}%"
        query = query.where(or_(Movie.title.ilike(search_pattern), Movie.original_title.ilike(search_pattern)))
        count_query = count_query.where(or_(Movie.title.ilike(search_pattern), Movie.original_title.ilike(search_pattern)))

    if sort_by == "title":
        query = query.order_by(Movie.title.asc())
    elif sort_by == "year":
        query = query.order_by(desc(Movie.year).nulls_last())
    elif sort_by == "rating":
        query = query.order_by(desc(Movie.vote_average).nulls_last())
    elif sort_by == "runtime":
        query = query.order_by(desc(Movie.runtime_minutes).nulls_last())
    else:  # recently_added
        query = query.order_by(Movie.id.desc())

    total = (await db.execute(count_query)).scalar_one()
    offset = (page - 1) * limit
    result = await db.execute(query.offset(offset).limit(limit))
    movies = result.scalars().all()

    items = [_movie_to_browse_item(m) for m in movies]
    total_pages = max(1, (total + limit - 1) // limit) if total > 0 else 1

    return PaginatedMovies(
        items=items,
        total=total,
        page=page,
        limit=limit,
        total_pages=total_pages,
    )


@router.get("/movies/{movie_id}", response_model=MovieDetail)
async def get_movie_detail(movie_id: int, db: AsyncSession = Depends(get_db)) -> MovieDetail:
    """Retrieve full movie detail with technical specs, cast, and intelligence info."""
    stmt = (
        select(Movie)
        .options(selectinload(Movie.genres), selectinload(Movie.media_file))
        .where(Movie.id == movie_id)
    )
    result = await db.execute(stmt)
    movie = result.scalar_one_or_none()
    if not movie:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Movie not found")

    # Fetch cached metadata for cast & directors if available
    cast_list: List[str] = []
    directors_list: List[str] = []
    if movie.tmdb_id:
        try:
            meta_service = MetadataService(db=db)
            meta = await meta_service.get_movie(movie.tmdb_id)
            if meta:
                cast_list = meta.cast
                directors_list = meta.directors
        except Exception:
            pass

    # Fetch intelligence evidence if media_file exists
    intel_info: Optional[NexoIntelligenceInfo] = None
    if movie.media_file_id:
        id_stmt = (
            select(IdentificationResult)
            .where(IdentificationResult.media_file_id == movie.media_file_id)
            .order_by(IdentificationResult.id.desc())
        )
        id_res = await db.execute(id_stmt)
        id_obj = id_res.scalars().first()
        if id_obj:
            conf_label = f"High ({int(id_obj.confidence * 100)}%)" if id_obj.confidence >= 0.85 else f"Review Needed ({int(id_obj.confidence * 100)}%)"
            intel_info = NexoIntelligenceInfo(
                confidence=id_obj.confidence,
                method=id_obj.method,
                is_accepted=id_obj.is_accepted,
                is_reviewed=id_obj.is_reviewed,
                evidence=id_obj.evidence or [],
                confidence_label=conf_label,
            )

    duration_sec = (movie.runtime_minutes * 60) if movie.runtime_minutes else (movie.media_file.duration if movie.media_file and movie.media_file.duration else 0.0)
    progress_pct = 0.0
    if duration_sec > 0 and movie.last_position_seconds > 0:
        progress_pct = min(100.0, round((movie.last_position_seconds / duration_sec) * 100.0, 1))

    return MovieDetail(
        id=movie.id,
        media_file_id=movie.media_file_id,
        tmdb_id=movie.tmdb_id,
        title=movie.title,
        original_title=movie.original_title,
        year=movie.year,
        overview=movie.overview,
        poster_path=movie.poster_path,
        backdrop_path=movie.backdrop_path,
        vote_average=movie.vote_average,
        runtime_minutes=movie.runtime_minutes,
        release_date=movie.release_date,
        is_watched=movie.is_watched,
        last_position_seconds=movie.last_position_seconds,
        progress_percent=progress_pct,
        last_watched_at=movie.last_watched_at,
        genres=[GenreBadge(id=g.id, name=g.name) for g in movie.genres] if movie.genres else [],
        cast=cast_list,
        directors=directors_list,
        technical_info=_format_tech_info(movie.media_file),
        intelligence=intel_info,
        created_at=movie.created_at,
    )


# ------------------------------------------------------------------
# TV Series API
# ------------------------------------------------------------------

@router.get("/series", response_model=PaginatedSeries)
async def list_series(
    page: int = Query(1, ge=1),
    limit: int = Query(24, ge=1, le=100),
    genre_id: Optional[int] = Query(None),
    year: Optional[int] = Query(None),
    watched: Optional[bool] = Query(None),
    sort_by: str = Query("recently_added", pattern="^(recently_added|title|year|rating)$"),
    q: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
) -> PaginatedSeries:
    """Browse TV Series with filtering, sorting, and pagination."""
    query = select(Series).options(
        selectinload(Series.genres),
        selectinload(Series.seasons).selectinload(Season.episodes),
    )
    count_query = select(func.count(Series.id))

    if genre_id is not None:
        query = query.filter(Series.genres.any(Genre.id == genre_id))
        count_query = count_query.filter(Series.genres.any(Genre.id == genre_id))

    if year is not None:
        query = query.where(Series.year == year)
        count_query = count_query.where(Series.year == year)

    if q:
        search_pattern = f"%{q.strip()}%"
        query = query.where(or_(Series.title.ilike(search_pattern), Series.original_title.ilike(search_pattern)))
        count_query = count_query.where(or_(Series.title.ilike(search_pattern), Series.original_title.ilike(search_pattern)))

    if sort_by == "title":
        query = query.order_by(Series.title.asc())
    elif sort_by == "year":
        query = query.order_by(desc(Series.year).nulls_last())
    elif sort_by == "rating":
        query = query.order_by(desc(Series.vote_average).nulls_last())
    else:  # recently_added
        query = query.order_by(Series.id.desc())

    total = (await db.execute(count_query)).scalar_one()
    offset = (page - 1) * limit
    result = await db.execute(query.offset(offset).limit(limit))
    series_list = result.scalars().all()

    items = [_series_to_browse_item(s) for s in series_list]

    if watched is not None:
        items = [s for s in items if s.is_watched == watched]
        total = len(items)

    total_pages = max(1, (total + limit - 1) // limit) if total > 0 else 1

    return PaginatedSeries(
        items=items,
        total=total,
        page=page,
        limit=limit,
        total_pages=total_pages,
    )


@router.get("/series/{series_id}", response_model=SeriesDetail)
async def get_series_detail(series_id: int, db: AsyncSession = Depends(get_db)) -> SeriesDetail:
    """Retrieve full TV Series details with seasons and episodes."""
    stmt = (
        select(Series)
        .options(
            selectinload(Series.genres),
            selectinload(Series.seasons).selectinload(Season.episodes).selectinload(Episode.media_file),
            selectinload(Series.seasons).selectinload(Season.episodes).selectinload(Episode.season),
        )
        .where(Series.id == series_id)
    )
    result = await db.execute(stmt)
    series = result.scalar_one_or_none()
    if not series:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Series not found")

    cast_list: List[str] = []
    if series.tmdb_id:
        try:
            meta_service = MetadataService(db=db)
            meta = await meta_service.get_series(series.tmdb_id)
            if meta:
                cast_list = meta.cast
        except Exception:
            pass

    seasons_data: List[SeasonDetail] = []
    total_eps = 0
    watched_eps = 0

    sorted_seasons = sorted(series.seasons, key=lambda s: s.season_number) if series.seasons else []
    for s in sorted_seasons:
        sorted_episodes = sorted(s.episodes, key=lambda e: e.episode_number) if s.episodes else []
        ep_items = [_episode_to_item(e) for e in sorted_episodes]
        total_eps += len(ep_items)
        watched_eps += sum(1 for e in ep_items if e.is_watched)
        seasons_data.append(
            SeasonDetail(
                id=s.id,
                series_id=s.series_id,
                season_number=s.season_number,
                title=s.title,
                overview=s.overview,
                poster_path=s.poster_path,
                air_date=s.air_date,
                episode_count=len(ep_items),
                episodes=ep_items,
            )
        )

    return SeriesDetail(
        id=series.id,
        tmdb_id=series.tmdb_id,
        title=series.title,
        original_title=series.original_title,
        year=series.year,
        overview=series.overview,
        poster_path=series.poster_path,
        backdrop_path=series.backdrop_path,
        vote_average=series.vote_average,
        first_air_date=series.first_air_date,
        genres=[GenreBadge(id=g.id, name=g.name) for g in series.genres] if series.genres else [],
        cast=cast_list,
        season_count=len(seasons_data),
        total_episodes=total_eps,
        watched_episodes=watched_eps,
        seasons=seasons_data,
        created_at=series.created_at,
    )


@router.get("/series/{series_id}/seasons/{season_number}/episodes", response_model=List[EpisodeItem])
async def get_season_episodes(
    series_id: int,
    season_number: int,
    db: AsyncSession = Depends(get_db),
) -> List[EpisodeItem]:
    """Retrieve ordered episodes for a specific season."""
    stmt = (
        select(Episode)
        .join(Season, Episode.season_id == Season.id)
        .options(selectinload(Episode.media_file), selectinload(Episode.season))
        .where(Season.series_id == series_id, Season.season_number == season_number)
        .order_by(Episode.episode_number.asc())
    )
    result = await db.execute(stmt)
    episodes = result.scalars().all()
    if not episodes:
        # Check if series exists
        series_res = await db.execute(select(Series).where(Series.id == series_id))
        if not series_res.scalar_one_or_none():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Series not found")
        return []

    return [_episode_to_item(ep) for ep in episodes]


# ------------------------------------------------------------------
# Global Search API
# ------------------------------------------------------------------

@router.get("/search", response_model=SearchResponse)
async def search_library(
    q: str = Query(..., min_length=1),
    db: AsyncSession = Depends(get_db),
) -> SearchResponse:
    """Fast database search across Movies, TV Series, and Episodes."""
    pattern = f"%{q.strip()}%"

    # Search movies
    m_stmt = (
        select(Movie)
        .options(selectinload(Movie.genres), selectinload(Movie.media_file))
        .where(or_(Movie.title.ilike(pattern), Movie.original_title.ilike(pattern), Movie.genres.any(Genre.name.ilike(pattern))))
        .order_by(Movie.title.asc())
        .limit(24)
    )
    m_res = await db.execute(m_stmt)
    movies = [_movie_to_browse_item(m) for m in m_res.scalars().all()]

    # Search series
    s_stmt = (
        select(Series)
        .options(selectinload(Series.genres), selectinload(Series.seasons).selectinload(Season.episodes))
        .where(or_(Series.title.ilike(pattern), Series.original_title.ilike(pattern), Series.genres.any(Genre.name.ilike(pattern))))
        .order_by(Series.title.asc())
        .limit(24)
    )
    s_res = await db.execute(s_stmt)
    series = [_series_to_browse_item(s) for s in s_res.scalars().all()]

    # Search episodes
    e_stmt = (
        select(Episode)
        .options(selectinload(Episode.media_file), selectinload(Episode.season))
        .where(Episode.title.ilike(pattern))
        .order_by(Episode.title.asc())
        .limit(24)
    )
    e_res = await db.execute(e_stmt)
    episodes = [_episode_to_item(e) for e in e_res.scalars().all()]

    total = len(movies) + len(series) + len(episodes)
    return SearchResponse(
        query=q,
        movies=movies,
        series=series,
        episodes=episodes,
        total_results=total,
    )


# ------------------------------------------------------------------
# Watch State & History APIs
# ------------------------------------------------------------------

@router.get("/watch-state/{entity_type}/{entity_id}", response_model=WatchStateResponse)
async def get_watch_state(
    entity_type: str,
    entity_id: int,
    db: AsyncSession = Depends(get_db),
) -> WatchStateResponse:
    """Retrieve watch status and position for a Movie or Episode."""
    etype = entity_type.upper()
    if etype == "MOVIE":
        m = (await db.execute(select(Movie).where(Movie.id == entity_id))).scalar_one_or_none()
        if not m:
            raise HTTPException(status_code=404, detail="Movie not found")
        return WatchStateResponse(
            entity_type="MOVIE",
            entity_id=m.id,
            is_watched=m.is_watched,
            last_position_seconds=m.last_position_seconds,
            last_watched_at=m.last_watched_at,
            completed=m.is_watched,
        )
    elif etype == "EPISODE":
        e = (await db.execute(select(Episode).where(Episode.id == entity_id))).scalar_one_or_none()
        if not e:
            raise HTTPException(status_code=404, detail="Episode not found")
        return WatchStateResponse(
            entity_type="EPISODE",
            entity_id=e.id,
            is_watched=e.is_watched,
            last_position_seconds=e.last_position_seconds,
            last_watched_at=e.last_watched_at,
            completed=e.is_watched,
        )
    else:
        raise HTTPException(status_code=400, detail="Invalid entity_type. Must be MOVIE or EPISODE.")


@router.post("/watch-state/{entity_type}/{entity_id}", response_model=WatchStateResponse)
async def update_watch_state(
    entity_type: str,
    entity_id: int,
    req: WatchStateUpdate,
    db: AsyncSession = Depends(get_db),
) -> WatchStateResponse:
    """Update watch status and position for a Movie or Episode."""
    etype = entity_type.upper()
    now = datetime.now(timezone.utc)

    if etype == "MOVIE":
        m = (await db.execute(select(Movie).where(Movie.id == entity_id))).scalar_one_or_none()
        if not m:
            raise HTTPException(status_code=404, detail="Movie not found")

        if req.is_watched is not None:
            m.is_watched = req.is_watched
        if req.position_seconds is not None:
            m.last_position_seconds = max(0.0, req.position_seconds)
        if req.completed is not None:
            m.is_watched = req.completed
            if req.completed:
                m.last_position_seconds = (m.runtime_minutes * 60) if m.runtime_minutes else m.last_position_seconds

        m.last_watched_at = now
        await db.commit()
        await db.refresh(m)

        # Log history record
        hist = WatchHistory(
            entity_type="MOVIE",
            entity_id=m.id,
            position_seconds=m.last_position_seconds,
            duration_seconds=(m.runtime_minutes * 60) if m.runtime_minutes else None,
            completed=m.is_watched,
            watched_at=now,
        )
        db.add(hist)
        await db.commit()

        return WatchStateResponse(
            entity_type="MOVIE",
            entity_id=m.id,
            is_watched=m.is_watched,
            last_position_seconds=m.last_position_seconds,
            last_watched_at=m.last_watched_at,
            completed=m.is_watched,
        )

    elif etype == "EPISODE":
        e = (await db.execute(select(Episode).where(Episode.id == entity_id))).scalar_one_or_none()
        if not e:
            raise HTTPException(status_code=404, detail="Episode not found")

        if req.is_watched is not None:
            e.is_watched = req.is_watched
        if req.position_seconds is not None:
            e.last_position_seconds = max(0.0, req.position_seconds)
        if req.completed is not None:
            e.is_watched = req.completed
            if req.completed:
                e.last_position_seconds = (e.runtime_minutes * 60) if e.runtime_minutes else e.last_position_seconds

        e.last_watched_at = now
        await db.commit()
        await db.refresh(e)

        hist = WatchHistory(
            entity_type="EPISODE",
            entity_id=e.id,
            position_seconds=e.last_position_seconds,
            duration_seconds=(e.runtime_minutes * 60) if e.runtime_minutes else None,
            completed=e.is_watched,
            watched_at=now,
        )
        db.add(hist)
        await db.commit()

        return WatchStateResponse(
            entity_type="EPISODE",
            entity_id=e.id,
            is_watched=e.is_watched,
            last_position_seconds=e.last_position_seconds,
            last_watched_at=e.last_watched_at,
            completed=e.is_watched,
        )
    else:
        raise HTTPException(status_code=400, detail="Invalid entity_type. Must be MOVIE or EPISODE.")


@router.get("/continue-watching", response_model=List[ContinueWatchingItem])
async def get_continue_watching(db: AsyncSession = Depends(get_db)) -> List[ContinueWatchingItem]:
    """Retrieve in-progress movies and episodes sorted by most recently watched."""
    items: List[ContinueWatchingItem] = []

    # In-progress movies
    m_stmt = (
        select(Movie)
        .options(selectinload(Movie.media_file))
        .where(Movie.last_position_seconds > 0, Movie.is_watched == False)
        .order_by(desc(Movie.last_watched_at).nulls_last())
        .limit(10)
    )
    movies = (await db.execute(m_stmt)).scalars().all()
    for m in movies:
        duration = (m.runtime_minutes * 60) if m.runtime_minutes else (m.media_file.duration if m.media_file and m.media_file.duration else 3600.0)
        pct = min(100.0, round((m.last_position_seconds / duration) * 100.0, 1)) if duration > 0 else 0.0
        items.append(
            ContinueWatchingItem(
                id=m.id,
                entity_type="MOVIE",
                title=m.title,
                subtitle=f"{m.year} • Movie" if m.year else "Movie",
                poster_path=m.poster_path,
                backdrop_path=m.backdrop_path,
                position_seconds=m.last_position_seconds,
                duration_seconds=duration,
                progress_percent=pct,
                last_watched_at=m.last_watched_at,
                movie_id=m.id,
            )
        )

    # In-progress episodes
    e_stmt = (
        select(Episode)
        .options(
            selectinload(Episode.season).selectinload(Season.series),
            selectinload(Episode.media_file),
        )
        .where(Episode.last_position_seconds > 0, Episode.is_watched == False)
        .order_by(desc(Episode.last_watched_at).nulls_last())
        .limit(10)
    )
    episodes = (await db.execute(e_stmt)).scalars().all()
    for ep in episodes:
        series_title = ep.season.series.title if ep.season and ep.season.series else "TV Show"
        s_num = ep.season.season_number if ep.season else 1
        sub = f"S{s_num:02d}E{ep.episode_number:02d} • {ep.title}"
        duration = (ep.runtime_minutes * 60) if ep.runtime_minutes else (ep.media_file.duration if ep.media_file and ep.media_file.duration else 2700.0)
        pct = min(100.0, round((ep.last_position_seconds / duration) * 100.0, 1)) if duration > 0 else 0.0
        poster = ep.still_path or (ep.season.series.poster_path if ep.season and ep.season.series else None)
        backdrop = ep.season.series.backdrop_path if ep.season and ep.season.series else None

        items.append(
            ContinueWatchingItem(
                id=ep.id,
                entity_type="EPISODE",
                title=series_title,
                subtitle=sub,
                poster_path=poster,
                backdrop_path=backdrop,
                position_seconds=ep.last_position_seconds,
                duration_seconds=duration,
                progress_percent=pct,
                last_watched_at=ep.last_watched_at,
                series_id=ep.season.series.id if ep.season and ep.season.series else None,
                season_number=s_num,
                episode_number=ep.episode_number,
            )
        )

    # Sort combined by last_watched_at desc
    items.sort(key=lambda x: x.last_watched_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    return items[:15]


@router.get("/recently-watched", response_model=List[RecentlyWatchedItem])
async def get_recently_watched(db: AsyncSession = Depends(get_db)) -> List[RecentlyWatchedItem]:
    """Retrieve recently watched items feed from WatchHistory."""
    stmt = (
        select(WatchHistory)
        .order_by(WatchHistory.id.desc())
        .limit(30)
    )
    records = (await db.execute(stmt)).scalars().all()

    seen_entities = set()
    items: List[RecentlyWatchedItem] = []

    for r in records:
        key = (r.entity_type, r.entity_id)
        if key in seen_entities:
            continue
        seen_entities.add(key)

        if r.entity_type == "MOVIE":
            m = (await db.execute(select(Movie).where(Movie.id == r.entity_id))).scalar_one_or_none()
            if m:
                items.append(
                    RecentlyWatchedItem(
                        id=m.id,
                        entity_type="MOVIE",
                        title=m.title,
                        subtitle=f"{m.year}" if m.year else "Movie",
                        poster_path=m.poster_path,
                        backdrop_path=m.backdrop_path,
                        watched_at=r.watched_at,
                        completed=r.completed,
                        movie_id=m.id,
                    )
                )
        elif r.entity_type == "EPISODE":
            e_stmt = (
                select(Episode)
                .options(selectinload(Episode.season).selectinload(Season.series))
                .where(Episode.id == r.entity_id)
            )
            ep = (await db.execute(e_stmt)).scalar_one_or_none()
            if ep and ep.season and ep.season.series:
                s_title = ep.season.series.title
                sub = f"S{ep.season.season_number:02d}E{ep.episode_number:02d} • {ep.title}"
                items.append(
                    RecentlyWatchedItem(
                        id=ep.id,
                        entity_type="EPISODE",
                        title=s_title,
                        subtitle=sub,
                        poster_path=ep.still_path or ep.season.series.poster_path,
                        backdrop_path=ep.season.series.backdrop_path,
                        watched_at=r.watched_at,
                        completed=r.completed,
                        series_id=ep.season.series.id,
                        season_number=ep.season.season_number,
                        episode_number=ep.episode_number,
                    )
                )

        if len(items) >= 12:
            break

    return items


# ------------------------------------------------------------------
# Home Discovery Dashboard API
# ------------------------------------------------------------------

@router.get("/home", response_model=HomeResponse)
async def get_home_dashboard(db: AsyncSession = Depends(get_db)) -> HomeResponse:
    """Fetch complete aggregated discovery data for the Netflix-style Home dashboard."""
    # 1. Recently Added Movies
    m_stmt = (
        select(Movie)
        .options(selectinload(Movie.genres), selectinload(Movie.media_file))
        .order_by(Movie.id.desc())
        .limit(12)
    )
    rec_movies = [_movie_to_browse_item(m) for m in (await db.execute(m_stmt)).scalars().all()]

    # 2. Recently Added TV Series
    s_stmt = (
        select(Series)
        .options(selectinload(Series.genres), selectinload(Series.seasons).selectinload(Season.episodes))
        .order_by(Series.id.desc())
        .limit(12)
    )
    rec_series = [_series_to_browse_item(s) for s in (await db.execute(s_stmt)).scalars().all()]

    # 3. Popular / Top Rated Movies
    pop_m_stmt = (
        select(Movie)
        .options(selectinload(Movie.genres), selectinload(Movie.media_file))
        .order_by(desc(Movie.vote_average).nulls_last(), Movie.id.desc())
        .limit(12)
    )
    pop_movies = [_movie_to_browse_item(m) for m in (await db.execute(pop_m_stmt)).scalars().all()]

    # 4. Popular / Top Rated Series
    pop_s_stmt = (
        select(Series)
        .options(selectinload(Series.genres), selectinload(Series.seasons).selectinload(Season.episodes))
        .order_by(desc(Series.vote_average).nulls_last(), Series.id.desc())
        .limit(12)
    )
    pop_series = [_series_to_browse_item(s) for s in (await db.execute(pop_s_stmt)).scalars().all()]

    # 5. Continue Watching
    continue_watching = await get_continue_watching(db)

    # 6. Recently Watched
    recently_watched = await get_recently_watched(db)

    # 7. Needs Review Count
    rev_count_stmt = select(func.count(ReviewItem.id)).where(ReviewItem.status == ReviewStatus.NEEDS_REVIEW)
    needs_review = (await db.execute(rev_count_stmt)).scalar_one()

    # 8. Hero Item: pick the best item with a backdrop
    hero: Optional[Dict[str, Any]] = None
    all_candidates = pop_movies + pop_series + rec_movies + rec_series
    with_backdrop = [c for c in all_candidates if c.backdrop_path]
    chosen = with_backdrop[0] if with_backdrop else (all_candidates[0] if all_candidates else None)

    if chosen:
        is_movie = isinstance(chosen, MovieBrowseItem)
        hero = {
            "id": chosen.id,
            "entity_type": "MOVIE" if is_movie else "SERIES",
            "title": chosen.title,
            "original_title": chosen.original_title,
            "year": chosen.year,
            "backdrop_path": chosen.backdrop_path,
            "poster_path": chosen.poster_path,
            "vote_average": chosen.vote_average,
            "runtime_minutes": getattr(chosen, "runtime_minutes", None),
            "season_count": getattr(chosen, "season_count", None),
            "genres": [g.name for g in chosen.genres],
            "is_watched": chosen.is_watched,
            "progress_percent": getattr(chosen, "progress_percent", 0.0),
        }
        # Fetch overview for hero
        if is_movie:
            mov_res = await db.execute(select(Movie.overview).where(Movie.id == chosen.id))
            hero["overview"] = mov_res.scalar_one_or_none()
        else:
            ser_res = await db.execute(select(Series.overview).where(Series.id == chosen.id))
            hero["overview"] = ser_res.scalar_one_or_none()

    return HomeResponse(
        hero=hero,
        continue_watching=continue_watching,
        recently_watched=recently_watched,
        recently_added_movies=rec_movies,
        recently_added_series=rec_series,
        popular_movies=pop_movies,
        popular_series=pop_series,
        needs_review_count=needs_review,
    )


# ------------------------------------------------------------------
# Video Streaming (HTTP Range) — real local file playback
# ------------------------------------------------------------------

_STREAM_MEDIA_TYPES = {
    ".mp4": "video/mp4",
    ".m4v": "video/mp4",
    ".webm": "video/webm",
    ".mov": "video/quicktime",
    ".mkv": "video/x-matroska",
    ".avi": "video/x-msvideo",
    ".wmv": "video/x-ms-wmv",
    ".ts": "video/mp2t",
    ".mpeg": "video/mpeg",
    ".mpg": "video/mpeg",
    ".flv": "video/x-flv",
}


def _media_type_for(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in _STREAM_MEDIA_TYPES:
        return _STREAM_MEDIA_TYPES[ext]
    guessed, _ = mimetypes.guess_type(str(path))
    return guessed or "application/octet-stream"


@router.get("/stream/media/{media_file_id}")
async def stream_media_file(
    media_file_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Stream a media file with HTTP Range support for in-browser playback."""
    res = await db.execute(select(MediaFile).where(MediaFile.id == media_file_id))
    mf = res.scalar_one_or_none()
    if not mf:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media file record not found")
    path = await _authorize_media_file_path(mf.file_path, db)
    file_size = path.stat().st_size
    media_type = _media_type_for(path)
    range_header = request.headers.get("range")

    headers = {
        "Accept-Ranges": "bytes",
        "Content-Disposition": f'inline; filename="{path.name}"',
    }

    if range_header:
        start, end = _parse_range_header(range_header, file_size)
        length = end - start + 1
        headers.update({
            "Content-Range": f"bytes {start}-{end}/{file_size}",
            "Content-Length": str(length),
        })
        return StreamingResponse(
            _iter_file_range(path, start, end),
            status_code=status.HTTP_206_PARTIAL_CONTENT,
            media_type=media_type,
            headers=headers,
        )

    headers["Content-Length"] = str(file_size)
    return StreamingResponse(
        _iter_file_range(path, 0, file_size - 1),
        status_code=status.HTTP_200_OK,
        media_type=media_type,
        headers=headers,
    )


@router.get("/stream/movie/{movie_id}")
async def stream_movie(
    movie_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Stream the video file associated with a movie."""
    res = await db.execute(select(Movie).where(Movie.id == movie_id))
    movie = res.scalar_one_or_none()
    if not movie or not movie.media_file_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Movie or media file not found")
    return await stream_media_file(movie.media_file_id, request, db)


@router.get("/stream/episode/{episode_id}")
async def stream_episode(
    episode_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Stream the video file associated with an episode."""
    res = await db.execute(select(Episode).where(Episode.id == episode_id))
    ep = res.scalar_one_or_none()
    if not ep or not ep.media_file_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Episode or media file not found")
    return await stream_media_file(ep.media_file_id, request, db)


def _find_sidecar_subtitles(media_path: Path, media_file_id: int) -> list[dict]:
    """Find sidecar subtitle files (.vtt/.srt) sharing the media's base name."""
    candidates = []
    stem = media_path.stem
    for ext in (".vtt", ".srt"):
        for p in sorted(media_path.parent.glob(f"{stem}*{ext}")):
            if p.is_file():
                candidates.append({
                    "kind": ext.lstrip("."),
                    "filename": p.name,
                    "url": f"/api/library/stream/media/{media_file_id}/subtitle/{p.name}",
                })
    return candidates


@router.get("/stream/media/{media_file_id}/subtitles")
async def get_media_subtitles(
    media_file_id: int,
    db: AsyncSession = Depends(get_db),
):
    """List available sidecar subtitle files (.vtt/.srt) for a media file."""
    res = await db.execute(select(MediaFile).where(MediaFile.id == media_file_id))
    mf = res.scalar_one_or_none()
    if not mf:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media file record not found")
    path = await _authorize_media_file_path(mf.file_path, db)
    return {"media_file_id": media_file_id, "subtitles": _find_sidecar_subtitles(path, media_file_id)}


@router.get("/stream/media/{media_file_id}/subtitle/{filename}")
async def get_media_subtitle_file(
    media_file_id: int,
    filename: str,
    db: AsyncSession = Depends(get_db),
):
    """Serve a sidecar subtitle file (VTT served as-is; SRT converted to WebVTT)."""
    res = await db.execute(select(MediaFile).where(MediaFile.id == media_file_id))
    mf = res.scalar_one_or_none()
    if not mf:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media file record not found")
    media_path = await _authorize_media_file_path(mf.file_path, db)
    # Only allow subtitle files next to the media file with matching base name intent; prevent traversal
    safe_name = Path(filename).name
    sub_path = (media_path.parent / safe_name).resolve()
    try:
        sub_path.relative_to(media_path.parent.resolve())
    except Exception:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid subtitle path")
    if not sub_path.exists() or not sub_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subtitle file not found")
    if sub_path.suffix.lower() not in (".vtt", ".srt"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported subtitle format")
    # Basic same-base check
    if sub_path.stem != media_path.stem and not sub_path.stem.startswith(media_path.stem):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Subtitle file does not belong to this media")

    if sub_path.suffix.lower() == ".vtt":
        return Response(content=sub_path.read_text(encoding="utf-8", errors="replace"), media_type="text/vtt; charset=utf-8")
    # SRT -> WebVTT (simple conversion)
    text = sub_path.read_text(encoding="utf-8", errors="replace")
    if not text.lstrip().startswith("WEBVTT"):
        text = "WEBVTT\n\n" + text.replace(",", ".")
    return Response(content=text, media_type="text/vtt; charset=utf-8")


# ------------------------------------------------------------------
# Library Ingestion — Promote identified files to library records
# ------------------------------------------------------------------

@router.post("/ingest", tags=["Library Browse"])
async def ingest_library(
    media_root_id: Optional[int] = Query(None, description="Ingest only files from this media root"),
    db: AsyncSession = Depends(get_db),
):
    """
    Promote all accepted IdentificationResult records into Movie / Series / Season / Episode rows.

    Call this after running a scan + batch identification to populate the browsable library.
    Idempotent — re-running updates existing records without creating duplicates.
    """
    service = LibraryIngestionService(db=db)
    if media_root_id is not None:
        summary = await service.ingest_root(media_root_id)
    else:
        summary = await service.ingest_all()

    return {
        "status": "completed",
        "summary": summary.to_dict(),
    }


@router.post("/scan-and-ingest", tags=["Library Browse"])
async def scan_identify_and_ingest(
    media_root_id: Optional[int] = Query(None, description="Target media root ID. Uses DEFAULT_MEDIA_ROOT if omitted."),
    db: AsyncSession = Depends(get_db),
):
    """
    One-shot convenience endpoint: scan → identify → ingest for a media root.

    Steps performed synchronously (may be slow for large libraries):
      1. Scan the media root (discover files, probe technical metadata)
      2. Run batch identification (filename parsing + TMDB lookup)
      3. Ingest accepted results into Movie / Series / Episode records
    """
    import uuid
    from app.media.scanner import MediaScanner
    from app.media.identification.engine import IdentificationEngine
    from app.core.config import settings
    from app.media.security import validate_media_root_path, PathSecurityException

    # Resolve media root
    if media_root_id is None:
        # Look up by DEFAULT_MEDIA_ROOT path
        try:
            resolved = str(validate_media_root_path(settings.DEFAULT_MEDIA_ROOT))
        except PathSecurityException as e:
            raise HTTPException(status_code=400, detail=f"DEFAULT_MEDIA_ROOT not accessible: {e}")
        root_res = await db.execute(select(MediaRoot).where(MediaRoot.path == resolved))
        root = root_res.scalar_one_or_none()
        if not root:
            raise HTTPException(status_code=404, detail="Default media root not registered. Restart the API server to auto-register it.")
        media_root_id = root.id

    # 1. Scan
    from app.models.job import ScanJob, JobStatus
    scan_id = str(uuid.uuid4())
    scan_job = ScanJob(id=scan_id, media_root_id=media_root_id, status=JobStatus.PENDING)
    db.add(scan_job)
    await db.commit()

    scanner = MediaScanner(db=db)
    scan_summary = await scanner.scan_root(media_root_id=media_root_id, scan_id=scan_id)

    # 2. Identify all NEW/MODIFIED/SCANNED files
    id_engine = IdentificationEngine(db=db)
    files_res = await db.execute(
        select(MediaFile).where(
            MediaFile.media_root_id == media_root_id,
            MediaFile.scan_status.in_([FileStatus.NEW, FileStatus.MODIFIED, FileStatus.SCANNED]),
        )
    )
    files_to_identify = files_res.scalars().all()
    identified = 0
    needs_review = 0
    for f in files_to_identify:
        try:
            result = await id_engine.identify_file(f)
            if result.is_accepted:
                identified += 1
            else:
                needs_review += 1
        except Exception as e:
            logger.warning(f"Identification error for {f.filename}: {e}")

    # 3. Ingest
    ingest_service = LibraryIngestionService(db=db)
    ingest_summary = await ingest_service.ingest_root(media_root_id)

    return {
        "status": "completed",
        "scan": scan_summary.to_dict(),
        "identification": {
            "processed": len(files_to_identify),
            "auto_accepted": identified,
            "needs_review": needs_review,
        },
        "ingestion": ingest_summary.to_dict(),
    }
