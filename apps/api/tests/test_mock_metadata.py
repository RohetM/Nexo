import pytest
from app.providers.mock_metadata import MockMetadataProvider


@pytest.fixture
def provider():
    return MockMetadataProvider()


@pytest.mark.asyncio
async def test_mock_search_movie_and_series(provider):
    assert await provider.is_available() is True

    # Search movie
    movies = await provider.search_movie("Dark Knight")
    assert len(movies) >= 1
    assert movies[0].title == "The Dark Knight"
    assert movies[0].year == 2008

    # Search series
    series = await provider.search_series("Breaking Bad")
    assert len(series) >= 1
    assert series[0].title == "Breaking Bad"
    assert series[0].year == 2008


@pytest.mark.asyncio
async def test_mock_get_movie_details(provider):
    movie = await provider.get_movie(155) # The Dark Knight
    assert movie is not None
    assert movie.title == "The Dark Knight"
    assert movie.runtime_minutes == 152
    assert "Christian Bale" in movie.cast
    assert "Christopher Nolan" in movie.directors
    assert len(movie.genres) > 0


@pytest.mark.asyncio
async def test_mock_get_series_season_and_episode(provider):
    series = await provider.get_series(1396) # Breaking Bad
    assert series is not None
    assert series.title == "Breaking Bad"
    assert len(series.seasons) >= 3

    season = await provider.get_season(1396, 3)
    assert season is not None
    assert season.season_number == 3
    assert len(season.episodes) >= 1

    episode = await provider.get_episode(1396, 1, 1)
    assert episode is not None
    assert episode.episode_number == 1
    assert episode.season_number == 1
    assert episode.title == "Pilot"
    assert episode.runtime_minutes == 58
