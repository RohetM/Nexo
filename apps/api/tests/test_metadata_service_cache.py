import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock
from typing import List, Optional, Any
from app.providers.base import MetadataProvider, MetadataSearchResult, MovieMetadata
from app.services.metadata_service import MetadataService, metrics
from app.models.media import MediaMetadataCache


class StubMetadataProvider(MetadataProvider):
    async def is_available(self) -> bool:
        return True

    async def search_movie(self, query: str, year: Optional[int] = None) -> List[MetadataSearchResult]:
        return [
            MetadataSearchResult(
                id=155,
                title="The Dark Knight",
                media_type="movie",
                year=2008,
            )
        ]

    async def search_series(self, query: str, year: Optional[int] = None) -> List[MetadataSearchResult]:
        return []

    async def get_movie(self, movie_id: int) -> Optional[MovieMetadata]:
        return MovieMetadata(
            id=155,
            title="The Dark Knight",
            year=2008,
            runtime_minutes=152,
        )

    async def get_series(self, series_id: int) -> Optional[Any]:
        return None

    async def get_season(self, series_id: int, season_number: int) -> Optional[Any]:
        return None

    async def get_episode(self, series_id: int, season_number: int, episode_number: int) -> Optional[Any]:
        return None


@pytest.mark.asyncio
async def test_metadata_service_cache_miss_and_hit(db_session):
    mock_provider = StubMetadataProvider()
    service = MetadataService(db=db_session, provider=mock_provider)

    initial_hits = metrics.cache_hits
    initial_misses = metrics.cache_misses

    # 1. First search -> Cache Miss
    res1 = await service.search_movies("The Dark Knight")
    assert len(res1) >= 1
    assert res1[0].title == "The Dark Knight"
    assert metrics.cache_misses == initial_misses + 1

    # 2. Second search with same params -> Cache Hit
    res2 = await service.search_movies("The Dark Knight")
    assert len(res2) >= 1
    assert res2[0].title == "The Dark Knight"
    assert metrics.cache_hits == initial_hits + 1


@pytest.mark.asyncio
async def test_metadata_service_movie_caching(db_session):
    mock_provider = StubMetadataProvider()
    service = MetadataService(db=db_session, provider=mock_provider)

    # 1. Fetch movie details -> populates cache
    movie1 = await service.get_movie(155)
    assert movie1 is not None
    assert movie1.title == "The Dark Knight"

    # 2. Subsequent get_movie reads directly from cache
    movie2 = await service.get_movie(155)
    assert movie2 is not None
    assert movie2.title == "The Dark Knight"
    assert movie2.runtime_minutes == 152


@pytest.mark.asyncio
async def test_metadata_service_stale_cache_fallback(db_session):
    # Pre-populate expired cache entry
    expired_time = datetime.now(timezone.utc) - timedelta(days=2)
    cache_entry = MediaMetadataCache(
        cache_key="movie:9999",
        data={
            "id": 9999,
            "title": "Stale Movie",
            "year": 2020,
            "overview": "Stale overview",
            "genres": ["Sci-Fi"],
            "cast": ["Actor A"],
            "directors": ["Director B"],
        },
        expires_at=expired_time,
    )
    db_session.add(cache_entry)
    await db_session.commit()

    # Create provider that fails
    failing_provider = StubMetadataProvider()
    failing_provider.get_movie = AsyncMock(side_effect=Exception("Provider API down"))

    service = MetadataService(db=db_session, provider=failing_provider)
    movie = await service.get_movie(9999)

    # Stale cache is returned gracefully
    assert movie is not None
    assert movie.title == "Stale Movie"
    assert movie.year == 2020
