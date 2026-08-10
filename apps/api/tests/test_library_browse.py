"""
Phase 8 Tests: Netflix-Style Media Library Browse & Discovery APIs
"""
import pytest
import pytest_asyncio
from datetime import datetime, timezone
from httpx import AsyncClient

from app.models.media import MediaRoot, MediaFile, FileStatus, Genre, Movie, Series, Season, Episode
from app.models.job import IdentificationResult
from app.models.review import ReviewItem, ReviewStatus


@pytest_asyncio.fixture
async def populated_library(db_session, tmp_path):
    """Seed the database with sample genres, movies, series, seasons, and episodes."""
    media_dir = tmp_path / "media_browse"
    media_dir.mkdir()

    root = MediaRoot(name="Browse Root", path=str(media_dir), is_active=True)
    db_session.add(root)
    await db_session.flush()

    # Genres
    g_action = Genre(name="Action", tmdb_id=28)
    g_drama = Genre(name="Drama", tmdb_id=18)
    g_scifi = Genre(name="Sci-Fi", tmdb_id=878)
    db_session.add_all([g_action, g_drama, g_scifi])
    await db_session.flush()

    # 1. Movie: Inception (2010) - 1080p, In-progress
    mf_inc = MediaFile(
        media_root_id=root.id,
        file_path=str(media_dir / "Inception.mkv"),
        original_path=str(media_dir / "Inception.mkv"),
        relative_path="Inception.mkv",
        filename="Inception.mkv",
        extension=".mkv",
        file_size=4 * 1024 * 1024 * 1024,
        modified_at=0.0,
        fingerprint="fp_inception",
        scan_status=FileStatus.ORGANIZED,
        duration=8880.0,  # 148 min
        width=1920,
        height=1080,
        video_codec="h264",
        audio_codec="aac",
        has_subtitles=True,
        subtitle_languages=["eng"],
    )
    db_session.add(mf_inc)
    await db_session.flush()

    m_inc = Movie(
        media_file_id=mf_inc.id,
        tmdb_id=27205,
        title="Inception",
        original_title="Inception",
        year=2010,
        overview="A thief who steals corporate secrets through dream-sharing technology.",
        runtime_minutes=148,
        vote_average=8.4,
        poster_path="/inception_poster.jpg",
        backdrop_path="/inception_backdrop.jpg",
        is_watched=False,
        last_position_seconds=3600.0,  # 1 hour in
        last_watched_at=datetime(2026, 1, 15, 12, 0, 0, tzinfo=timezone.utc),
    )
    m_inc.genres = [g_action, g_scifi]
    db_session.add(m_inc)

    # Identification result for Inception
    id_inc = IdentificationResult(
        media_file_id=mf_inc.id,
        media_type="MOVIE",
        title="Inception",
        year=2010,
        tmdb_id=27205,
        confidence=0.98,
        evidence=["filename_match", "tmdb_exact"],
        method="deterministic",
        is_accepted=True,
        is_reviewed=True,
    )
    db_session.add(id_inc)

    # 2. Movie: The Dark Knight (2008) - Watched
    mf_dk = MediaFile(
        media_root_id=root.id,
        file_path=str(media_dir / "The.Dark.Knight.2008.mkv"),
        original_path=str(media_dir / "The.Dark.Knight.2008.mkv"),
        relative_path="The.Dark.Knight.2008.mkv",
        filename="The.Dark.Knight.2008.mkv",
        extension=".mkv",
        file_size=6 * 1024 * 1024 * 1024,
        modified_at=0.0,
        fingerprint="fp_dark_knight",
        scan_status=FileStatus.ORGANIZED,
        duration=9120.0,
        width=3840,
        height=2160,
        video_codec="hevc",
    )
    db_session.add(mf_dk)
    await db_session.flush()

    m_dk = Movie(
        media_file_id=mf_dk.id,
        tmdb_id=155,
        title="The Dark Knight",
        original_title="The Dark Knight",
        year=2008,
        overview="Batman raises the stakes in his war on crime.",
        runtime_minutes=152,
        vote_average=9.0,
        poster_path="/dark_knight_poster.jpg",
        backdrop_path="/dark_knight_backdrop.jpg",
        is_watched=True,
        last_position_seconds=9120.0,
        last_watched_at=datetime(2026, 1, 10, 20, 0, 0, tzinfo=timezone.utc),
    )
    m_dk.genres = [g_action, g_drama]
    db_session.add(m_dk)

    # 3. TV Series: Breaking Bad
    s_bb = Series(
        tmdb_id=1396,
        title="Breaking Bad",
        original_title="Breaking Bad",
        year=2008,
        overview="A high school chemistry teacher diagnosed with terminal lung cancer.",
        vote_average=9.5,
        poster_path="/breaking_bad_poster.jpg",
        backdrop_path="/breaking_bad_backdrop.jpg",
    )
    s_bb.genres = [g_drama]
    db_session.add(s_bb)
    await db_session.flush()

    # Season 1
    season_1 = Season(
        series_id=s_bb.id,
        season_number=1,
        title="Season 1",
        overview="The first season of Breaking Bad.",
        poster_path="/bb_s1_poster.jpg",
    )
    db_session.add(season_1)
    await db_session.flush()

    # Episode 1 - Watched
    ep1 = Episode(
        season_id=season_1.id,
        episode_number=1,
        title="Pilot",
        overview="Walter White turns to manufacturing methamphetamine.",
        runtime_minutes=58,
        vote_average=8.7,
        still_path="/bb_s1e1_still.jpg",
        is_watched=True,
        last_position_seconds=3480.0,
        last_watched_at=datetime(2026, 1, 12, 18, 0, 0, tzinfo=timezone.utc),
    )
    # Episode 2 - In progress
    ep2 = Episode(
        season_id=season_1.id,
        episode_number=2,
        title="Cat's in the Bag...",
        overview="Walt and Jesse attempt to dispose of two bodies.",
        runtime_minutes=48,
        vote_average=8.3,
        still_path="/bb_s1e2_still.jpg",
        is_watched=False,
        last_position_seconds=1200.0,  # 20 min in
        last_watched_at=datetime(2026, 1, 14, 19, 0, 0, tzinfo=timezone.utc),
    )
    db_session.add_all([ep1, ep2])

    await db_session.commit()
    return {
        "movie_inception_id": m_inc.id,
        "movie_dark_knight_id": m_dk.id,
        "series_bb_id": s_bb.id,
        "ep1_id": ep1.id,
        "ep2_id": ep2.id,
        "genre_action_id": g_action.id,
        "genre_drama_id": g_drama.id,
    }


# ------------------------------------------------------------------
# Test Movies APIs
# ------------------------------------------------------------------

@pytest.mark.asyncio
async def test_list_movies_pagination_and_sorting(client: AsyncClient, populated_library):
    """Test GET /api/library/movies returns paginated and sorted movies."""
    resp = await client.get("/api/library/movies?page=1&limit=10&sort_by=rating")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 2
    assert len(data["items"]) == 2
    # Highest rating first: The Dark Knight (9.0) before Inception (8.4)
    assert data["items"][0]["title"] == "The Dark Knight"
    assert data["items"][0]["resolution"] == "4K UHD"
    assert data["items"][1]["title"] == "Inception"
    assert data["items"][1]["resolution"] == "1080p FHD"


@pytest.mark.asyncio
async def test_list_movies_filtering(client: AsyncClient, populated_library):
    """Test filtering movies by genre, watched status, and year."""
    data_ids = populated_library

    # Filter watched=true
    resp_w = await client.get("/api/library/movies?watched=true")
    assert resp_w.status_code == 200
    assert resp_w.json()["total"] == 1
    assert resp_w.json()["items"][0]["title"] == "The Dark Knight"

    # Filter year=2010
    resp_y = await client.get("/api/library/movies?year=2010")
    assert resp_y.status_code == 200
    assert resp_y.json()["total"] == 1
    assert resp_y.json()["items"][0]["title"] == "Inception"

    # Filter genre=Drama
    resp_g = await client.get(f"/api/library/movies?genre_id={data_ids['genre_drama_id']}")
    assert resp_g.status_code == 200
    assert resp_g.json()["total"] == 1
    assert resp_g.json()["items"][0]["title"] == "The Dark Knight"


@pytest.mark.asyncio
async def test_get_movie_detail_and_intelligence(client: AsyncClient, populated_library):
    """Test GET /api/library/movies/{id} returns full details with technical info and intelligence."""
    mid = populated_library["movie_inception_id"]
    resp = await client.get(f"/api/library/movies/{mid}")
    assert resp.status_code == 200
    data = resp.json()

    assert data["title"] == "Inception"
    assert data["year"] == 2010
    assert len(data["genres"]) == 2
    assert data["technical_info"]["resolution_label"] == "1080p FHD"
    assert data["technical_info"]["has_subtitles"] is True
    assert data["intelligence"]["confidence"] == 0.98
    assert "High" in data["intelligence"]["confidence_label"]


@pytest.mark.asyncio
async def test_get_movie_detail_not_found(client: AsyncClient):
    """Test invalid movie ID returns 404."""
    resp = await client.get("/api/library/movies/99999")
    assert resp.status_code == 404


# ------------------------------------------------------------------
# Test TV Series APIs
# ------------------------------------------------------------------

@pytest.mark.asyncio
async def test_list_series_and_detail(client: AsyncClient, populated_library):
    """Test GET /api/library/series and /series/{id}."""
    resp = await client.get("/api/library/series")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["items"][0]["title"] == "Breaking Bad"
    assert data["items"][0]["season_count"] == 1
    assert data["items"][0]["total_episodes"] == 2

    # Series detail
    sid = populated_library["series_bb_id"]
    detail_resp = await client.get(f"/api/library/series/{sid}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["title"] == "Breaking Bad"
    assert len(detail["seasons"]) == 1
    assert len(detail["seasons"][0]["episodes"]) == 2
    assert detail["seasons"][0]["episodes"][0]["title"] == "Pilot"


@pytest.mark.asyncio
async def test_get_season_episodes_ordering(client: AsyncClient, populated_library):
    """Test episodes are returned in episode_number ASC order."""
    sid = populated_library["series_bb_id"]
    resp = await client.get(f"/api/library/series/{sid}/seasons/1/episodes")
    assert resp.status_code == 200
    episodes = resp.json()
    assert len(episodes) == 2
    assert episodes[0]["episode_number"] == 1
    assert episodes[1]["episode_number"] == 2


# ------------------------------------------------------------------
# Test Search API
# ------------------------------------------------------------------

@pytest.mark.asyncio
async def test_library_search(client: AsyncClient, populated_library):
    """Test cross-entity search returns grouped results."""
    # Search for 'Inception'
    resp_inc = await client.get("/api/library/search?q=Inception")
    assert resp_inc.status_code == 200
    data_inc = resp_inc.json()
    assert len(data_inc["movies"]) == 1
    assert data_inc["movies"][0]["title"] == "Inception"

    # Search for 'Breaking'
    resp_bb = await client.get("/api/library/search?q=Breaking")
    assert resp_bb.status_code == 200
    data_bb = resp_bb.json()
    assert len(data_bb["series"]) == 1
    assert data_bb["series"][0]["title"] == "Breaking Bad"

    # Search for episode 'Pilot'
    resp_ep = await client.get("/api/library/search?q=Pilot")
    assert resp_ep.status_code == 200
    data_ep = resp_ep.json()
    assert len(data_ep["episodes"]) == 1
    assert data_ep["episodes"][0]["title"] == "Pilot"


# ------------------------------------------------------------------
# Test Watch State & History APIs
# ------------------------------------------------------------------

@pytest.mark.asyncio
async def test_watch_state_lifecycle(client: AsyncClient, populated_library):
    """Test get, update progress, and mark watched for movie and episode."""
    mid = populated_library["movie_inception_id"]

    # 1. Get initial state
    resp = await client.get(f"/api/library/watch-state/movie/{mid}")
    assert resp.status_code == 200
    assert resp.json()["last_position_seconds"] == 3600.0
    assert resp.json()["is_watched"] is False

    # 2. Update progress
    update_resp = await client.post(
        f"/api/library/watch-state/movie/{mid}",
        json={"position_seconds": 5400.0, "is_watched": False},
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["last_position_seconds"] == 5400.0

    # 3. Mark completed
    comp_resp = await client.post(
        f"/api/library/watch-state/movie/{mid}",
        json={"completed": True},
    )
    assert comp_resp.status_code == 200
    assert comp_resp.json()["is_watched"] is True


@pytest.mark.asyncio
async def test_continue_watching_feed(client: AsyncClient, populated_library):
    """Test continue-watching returns items with partial progress."""
    resp = await client.get("/api/library/continue-watching")
    assert resp.status_code == 200
    items = resp.json()
    # Both Inception (partially watched) and Breaking Bad S1E2 (partially watched) should appear
    assert len(items) >= 2
    titles = [i["title"] for i in items]
    assert "Inception" in titles
    assert "Breaking Bad" in titles


@pytest.mark.asyncio
async def test_recently_watched_feed(client: AsyncClient, populated_library):
    """Test recently-watched returns history entries after watch updates."""
    mid = populated_library["movie_dark_knight_id"]
    await client.post(
        f"/api/library/watch-state/movie/{mid}",
        json={"completed": True},
    )

    resp = await client.get("/api/library/recently-watched")
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) >= 1
    assert items[0]["title"] == "The Dark Knight"


# ------------------------------------------------------------------
# Test Home Dashboard API
# ------------------------------------------------------------------

@pytest.mark.asyncio
async def test_home_dashboard_populated(client: AsyncClient, populated_library):
    """Test /api/library/home returns hero and carousels with populated data."""
    resp = await client.get("/api/library/home")
    assert resp.status_code == 200
    data = resp.json()

    assert data["hero"] is not None
    assert "title" in data["hero"]
    assert len(data["recently_added_movies"]) == 2
    assert len(data["recently_added_series"]) == 1
    assert len(data["popular_movies"]) == 2
    assert len(data["continue_watching"]) >= 2


@pytest.mark.asyncio
async def test_home_dashboard_empty_library(client: AsyncClient):
    """Test /api/library/home on an empty database returns safe empty structure without 500 error."""
    resp = await client.get("/api/library/home")
    assert resp.status_code == 200
    data = resp.json()

    assert data["hero"] is None
    assert data["continue_watching"] == []
    assert data["recently_watched"] == []
    assert data["recently_added_movies"] == []
    assert data["recently_added_series"] == []
    assert data["popular_movies"] == []
    assert data["popular_series"] == []
    assert data["needs_review_count"] == 0
