import pytest
from app.providers.mock_metadata import MockMetadataProvider
from app.providers.mock_ai import MockAIProvider


@pytest.mark.asyncio
async def test_mock_metadata_search():
    provider = MockMetadataProvider()
    assert await provider.is_available() is True

    movies = await provider.search_movie("Dark Knight")
    assert len(movies) > 0
    assert movies[0].title == "The Dark Knight"
    assert movies[0].year == 2008

    series = await provider.search_series("Breaking Bad")
    assert len(series) > 0
    assert series[0].title == "Breaking Bad"

    ep = await provider.get_episode(1396, 1, 1)
    assert ep is not None
    assert ep.title == "Pilot"


@pytest.mark.asyncio
async def test_mock_ai_classification():
    ai = MockAIProvider()
    assert await ai.is_available() is True

    res = await ai.classify_media("bb_ep07_final.mkv")
    assert res.matched_candidate is not None
    assert res.matched_candidate.title == "Breaking Bad"
    assert res.matched_candidate.season == 2
    assert res.matched_candidate.episode == 7
    assert res.confidence >= 0.8
    assert len(res.evidence) > 0
    assert len(res.alternative_candidates) > 0
