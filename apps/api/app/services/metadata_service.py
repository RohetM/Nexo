import time
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Dict, Any, Union
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import logger
from app.models.media import MediaMetadataCache
from app.providers.base import (
    MetadataProvider,
    MetadataSearchResult,
    MovieMetadata,
    SeriesMetadata,
    SeasonMetadata,
    EpisodeMetadata,
)
from app.providers.factory import get_metadata_provider
from app.providers.errors import (
    MetadataProviderError,
    MetadataNotFound,
    MetadataProviderTimeout,
    MetadataProviderRateLimited,
    MetadataProviderUnavailable,
)


class MetadataServiceMetrics:
    def __init__(self):
        self.total_requests = 0
        self.cache_hits = 0
        self.cache_misses = 0
        self.provider_errors = 0
        self.rate_limited_count = 0
        self.last_request_at: Optional[datetime] = None

    def record_hit(self):
        self.total_requests += 1
        self.cache_hits += 1
        self.last_request_at = datetime.now(timezone.utc)

    def record_miss(self):
        self.total_requests += 1
        self.cache_misses += 1
        self.last_request_at = datetime.now(timezone.utc)

    def record_error(self, is_rate_limit: bool = False):
        self.provider_errors += 1
        if is_rate_limit:
            self.rate_limited_count += 1

    def to_dict(self) -> Dict[str, Any]:
        hit_rate = round((self.cache_hits / max(1, self.total_requests)) * 100, 1)
        return {
            "total_requests": self.total_requests,
            "cache_hits": self.cache_hits,
            "cache_misses": self.cache_misses,
            "cache_hit_rate_pct": hit_rate,
            "provider_errors": self.provider_errors,
            "rate_limited_count": self.rate_limited_count,
            "last_request_at": self.last_request_at.isoformat() if self.last_request_at else None,
        }


# Global in-memory metrics singleton
metrics = MetadataServiceMetrics()


class MetadataService:
    """Production resilient metadata service with two-tier database caching, TTLs, and stale fallback."""

    def __init__(self, db: AsyncSession, provider: Optional[MetadataProvider] = None):
        self.db = db
        self.provider = provider or get_metadata_provider()

    def _get_cache_key(self, entity_type: str, *args) -> str:
        parts = [entity_type] + [str(a).lower().replace(" ", "_") for a in args if a is not None]
        return ":".join(parts)

    async def _get_from_cache(self, cache_key: str) -> Optional[Dict[str, Any]]:
        res = await self.db.execute(
            select(MediaMetadataCache).where(MediaMetadataCache.cache_key == cache_key)
        )
        row = res.scalar_one_or_none()
        if not row:
            return None

        # Check TTL
        now = datetime.now(timezone.utc)
        is_expired = False
        if row.expires_at:
            # Handle naive or timezone-aware
            exp = row.expires_at.replace(tzinfo=timezone.utc) if row.expires_at.tzinfo is None else row.expires_at
            if now > exp:
                is_expired = True

        return {
            "data": row.data,
            "is_expired": is_expired,
        }

    async def _save_to_cache(self, cache_key: str, data: Any, ttl_days: int) -> None:
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(days=ttl_days)

        payload = data if isinstance(data, (dict, list)) else data.model_dump()

        res = await self.db.execute(
            select(MediaMetadataCache).where(MediaMetadataCache.cache_key == cache_key)
        )
        row = res.scalar_one_or_none()
        if row:
            row.data = payload
            row.expires_at = expires_at
        else:
            new_row = MediaMetadataCache(
                cache_key=cache_key,
                data=payload,
                expires_at=expires_at,
            )
            self.db.add(new_row)

        try:
            await self.db.commit()
        except Exception:
            await self.db.rollback()
            # Retry update on conflict
            res_retry = await self.db.execute(
                select(MediaMetadataCache).where(MediaMetadataCache.cache_key == cache_key)
            )
            row_retry = res_retry.scalar_one_or_none()
            if row_retry:
                row_retry.data = payload
                row_retry.expires_at = expires_at
                await self.db.commit()

    async def search_movies(self, title: str, year: Optional[int] = None) -> List[MetadataSearchResult]:
        cache_key = self._get_cache_key("search_movies", title, year)
        cached = await self._get_from_cache(cache_key)

        if cached and not cached["is_expired"]:
            metrics.record_hit()
            return [MetadataSearchResult(**item) for item in cached["data"]]

        try:
            results = await self.provider.search_movie(title, year)
            metrics.record_miss()
            await self._save_to_cache(
                cache_key,
                [r.model_dump() for r in results],
                ttl_days=settings.CACHE_TTL_DAYS_SEARCH,
            )
            return results
        except (MetadataProviderError, Exception) as e:
            metrics.record_error(isinstance(e, MetadataProviderRateLimited))
            if cached:
                logger.warning(f"Provider failed for search_movies({title}), returning stale cached result: {e}")
                metrics.record_hit()
                return [MetadataSearchResult(**item) for item in cached["data"]]
            raise

    async def search_series(self, title: str, year: Optional[int] = None) -> List[MetadataSearchResult]:
        cache_key = self._get_cache_key("search_series", title, year)
        cached = await self._get_from_cache(cache_key)

        if cached and not cached["is_expired"]:
            metrics.record_hit()
            return [MetadataSearchResult(**item) for item in cached["data"]]

        try:
            results = await self.provider.search_series(title, year)
            metrics.record_miss()
            await self._save_to_cache(
                cache_key,
                [r.model_dump() for r in results],
                ttl_days=settings.CACHE_TTL_DAYS_SEARCH,
            )
            return results
        except (MetadataProviderError, Exception) as e:
            metrics.record_error(isinstance(e, MetadataProviderRateLimited))
            if cached:
                logger.warning(f"Provider failed for search_series({title}), returning stale cached result: {e}")
                metrics.record_hit()
                return [MetadataSearchResult(**item) for item in cached["data"]]
            raise

    async def get_movie(self, movie_id: int) -> Optional[MovieMetadata]:
        cache_key = self._get_cache_key("movie", movie_id)
        cached = await self._get_from_cache(cache_key)

        if cached and not cached["is_expired"]:
            metrics.record_hit()
            return MovieMetadata(**cached["data"]) if cached["data"] else None

        try:
            movie = await self.provider.get_movie(movie_id)
            metrics.record_miss()
            if movie:
                await self._save_to_cache(cache_key, movie.model_dump(), ttl_days=settings.CACHE_TTL_DAYS_MOVIE)
            return movie
        except (MetadataProviderError, Exception) as e:
            metrics.record_error(isinstance(e, MetadataProviderRateLimited))
            if cached and cached["data"]:
                logger.warning(f"Provider failed for movie {movie_id}, returning stale cache: {e}")
                metrics.record_hit()
                return MovieMetadata(**cached["data"])
            raise

    async def get_series(self, series_id: int) -> Optional[SeriesMetadata]:
        cache_key = self._get_cache_key("series", series_id)
        cached = await self._get_from_cache(cache_key)

        if cached and not cached["is_expired"]:
            metrics.record_hit()
            return SeriesMetadata(**cached["data"]) if cached["data"] else None

        try:
            series = await self.provider.get_series(series_id)
            metrics.record_miss()
            if series:
                await self._save_to_cache(cache_key, series.model_dump(), ttl_days=settings.CACHE_TTL_DAYS_SERIES)
            return series
        except (MetadataProviderError, Exception) as e:
            metrics.record_error(isinstance(e, MetadataProviderRateLimited))
            if cached and cached["data"]:
                logger.warning(f"Provider failed for series {series_id}, returning stale cache: {e}")
                metrics.record_hit()
                return SeriesMetadata(**cached["data"])
            raise

    async def get_season(self, series_id: int, season_number: int) -> Optional[SeasonMetadata]:
        cache_key = self._get_cache_key("season", series_id, season_number)
        cached = await self._get_from_cache(cache_key)

        if cached and not cached["is_expired"]:
            metrics.record_hit()
            return SeasonMetadata(**cached["data"]) if cached["data"] else None

        try:
            season = await self.provider.get_season(series_id, season_number)
            metrics.record_miss()
            if season:
                await self._save_to_cache(cache_key, season.model_dump(), ttl_days=settings.CACHE_TTL_DAYS_SEASON)
            return season
        except (MetadataProviderError, Exception) as e:
            metrics.record_error(isinstance(e, MetadataProviderRateLimited))
            if cached and cached["data"]:
                logger.warning(f"Provider failed for season {series_id} S{season_number}, returning stale cache: {e}")
                metrics.record_hit()
                return SeasonMetadata(**cached["data"])
            raise

    async def get_episode(
        self,
        series_id: int,
        season_number: int,
        episode_number: int,
    ) -> Optional[EpisodeMetadata]:
        cache_key = self._get_cache_key("episode", series_id, season_number, episode_number)
        cached = await self._get_from_cache(cache_key)

        if cached and not cached["is_expired"]:
            metrics.record_hit()
            return EpisodeMetadata(**cached["data"]) if cached["data"] else None

        try:
            episode = await self.provider.get_episode(series_id, season_number, episode_number)
            metrics.record_miss()
            if episode:
                await self._save_to_cache(cache_key, episode.model_dump(), ttl_days=settings.CACHE_TTL_DAYS_EPISODE)
            return episode
        except (MetadataProviderError, Exception) as e:
            metrics.record_error(isinstance(e, MetadataProviderRateLimited))
            if cached and cached["data"]:
                logger.warning(f"Provider failed for episode {series_id} S{season_number}E{episode_number}, returning stale cache: {e}")
                metrics.record_hit()
                return EpisodeMetadata(**cached["data"])
            raise
