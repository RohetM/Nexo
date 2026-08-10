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
