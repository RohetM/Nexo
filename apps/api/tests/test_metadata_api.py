import pytest


@pytest.mark.asyncio
async def test_metadata_status_api(client):
    res = await client.get("/api/metadata/status")
    assert res.status_code == 200
    data = res.json()
    assert "provider" in data
    assert "status" in data
    assert "cache_hit_rate_pct" in data
    assert "total_requests" in data


@pytest.mark.asyncio
async def test_metadata_search_api(client):
    res = await client.get("/api/metadata/search?q=Inception&type=movie")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] >= 1
    assert data["results"][0]["title"] == "Inception"


@pytest.mark.asyncio
async def test_metadata_movie_and_series_details_api(client):
    # Movie
    res_m = await client.get("/api/metadata/movies/155") # The Dark Knight
    assert res_m.status_code == 200
    movie = res_m.json()
    assert movie["title"] == "The Dark Knight"
    assert movie["year"] == 2008

    # Series
    res_s = await client.get("/api/metadata/series/1396") # Breaking Bad
    assert res_s.status_code == 200
    series = res_s.json()
    assert series["title"] == "Breaking Bad"
    assert len(series["seasons"]) >= 1

    # Episode
    res_ep = await client.get("/api/metadata/series/1396/seasons/1/episodes/1")
    assert res_ep.status_code == 200
    ep = res_ep.json()
    assert ep["title"] == "Pilot"
    assert ep["season_number"] == 1
    assert ep["episode_number"] == 1


@pytest.mark.asyncio
async def test_metadata_status_with_unconfigured_provider_does_not_500(client, monkeypatch):
    """Regression: /metadata/status must report configuration state, not raise."""
    from app.api.v1.endpoints import metadata as metadata_ep
    from app.core.config import ConfigurationError

    def _raise():
        raise ConfigurationError("METADATA_PROVIDER is configured as 'mock' which is disabled.")

    monkeypatch.setattr(metadata_ep, "get_metadata_provider", _raise)
    monkeypatch.setattr(metadata_ep.settings, "METADATA_PROVIDER", "tmdb")
    monkeypatch.setattr(metadata_ep.settings, "TMDB_API_KEY", "test-key")

    res = await client.get("/api/metadata/status")
    assert res.status_code == 200
    data = res.json()
    assert data["provider"] == "tmdb"
    assert data["is_available"] is False
    assert data["status"] == "Misconfigured"


@pytest.mark.asyncio
async def test_metadata_status_mock_provider_reports_not_configured(client, monkeypatch):
    from app.api.v1.endpoints import metadata as metadata_ep

    monkeypatch.setattr(metadata_ep.settings, "METADATA_PROVIDER", "mock")
    monkeypatch.setattr(metadata_ep.settings, "TMDB_API_KEY", "")

    res = await client.get("/api/metadata/status")
    assert res.status_code == 200
    data = res.json()
    assert data["provider"] == "mock"
    assert data["is_available"] is False
    assert data["status"] == "NotConfigured"


@pytest.mark.asyncio
async def test_metadata_search_returns_503_when_provider_unconfigured(client, monkeypatch):
    from app.services import metadata_service as ms
    from app.core.config import ConfigurationError

    def _raise():
        raise ConfigurationError("METADATA_PROVIDER is configured as 'mock' which is disabled.")

    monkeypatch.setattr(ms, "get_metadata_provider", _raise)

    res = await client.get("/api/metadata/search?q=Inception&type=movie")
    assert res.status_code == 503
