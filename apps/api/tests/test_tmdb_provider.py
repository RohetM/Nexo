import pytest
import httpx
from unittest.mock import patch, AsyncMock
from app.providers.tmdb import TMDBProvider
from app.providers.errors import (
    MetadataProviderAuthenticationError,
    MetadataNotFound,
    MetadataProviderTimeout,
    MetadataProviderRateLimited,
    MetadataProviderUnavailable,
)


@pytest.fixture
def tmdb():
    return TMDBProvider(api_key="mock_tmdb_key_12345", timeout=2.0, max_retries=2)


@pytest.mark.asyncio
async def test_tmdb_search_movie_success(tmdb):
    mock_response = httpx.Response(
        status_code=200,
        json={
            "results": [
                {
                    "id": 550,
                    "title": "Fight Club",
                    "original_title": "Fight Club",
                    "release_date": "1999-10-15",
                    "overview": "An insomniac office worker...",
                    "poster_path": "/pB8BM7pdSp6B6Ih7QZ4DrQ3PmJK.jpg",
                    "vote_average": 8.4,
                }
            ]
        },
        request=httpx.Request("GET", "https://api.themoviedb.org/3/search/movie"),
    )

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_response
        results = await tmdb.search_movie("Fight Club")

        assert len(results) == 1
        assert results[0].id == 550
        assert results[0].title == "Fight Club"
        assert results[0].year == 1999
        assert "https://image.tmdb.org/t/p/w500/" in results[0].poster_path


@pytest.mark.asyncio
async def test_tmdb_authentication_error(tmdb):
    mock_response = httpx.Response(
        status_code=401,
        json={"status_message": "Invalid API key"},
        request=httpx.Request("GET", "https://api.themoviedb.org/3/search/movie"),
    )

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_response
        with pytest.raises(MetadataProviderAuthenticationError):
            await tmdb.search_movie("Inception")


@pytest.mark.asyncio
async def test_tmdb_not_found(tmdb):
    mock_response = httpx.Response(
        status_code=404,
        json={"status_message": "Not found"},
        request=httpx.Request("GET", "https://api.themoviedb.org/3/movie/99999999"),
    )

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_response
        movie = await tmdb.get_movie(99999999)
        assert movie is None


@pytest.mark.asyncio
async def test_tmdb_timeout_error(tmdb):
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = httpx.TimeoutException("Read timed out")
        with pytest.raises(MetadataProviderTimeout):
            await tmdb.search_movie("Slow Movie")
