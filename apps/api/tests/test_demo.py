"""
Phase 9 Tests: Demo Environment & Fixture Generator
"""
import pytest
from pathlib import Path
from sqlalchemy import select

from app.demo import create_demo_media_fixtures, seed_demo_database, reset_demo_database
from app.models.media import MediaRoot, MediaFile, Movie, Series, Episode
from app.models.review import ReviewItem, ReviewStatus
from app.models.watch_history import WatchHistory


@pytest.mark.asyncio
async def test_demo_fixture_creation(tmp_path):
    """Verify demo media fixture generator creates expected movie and TV video files on disk."""
    fixtures_dir = tmp_path / "demo_test_fixtures"
    fixtures = create_demo_media_fixtures(fixtures_dir)

    assert (fixtures_dir / "Movies" / "Inception.2010.2160p.WEB-DL.mkv").exists()
    assert (fixtures_dir / "Movies" / "The.Dark.Knight.2008.1080p.mkv").exists()
    assert (fixtures_dir / "TV" / "Breaking.Bad" / "Season.01" / "Breaking.Bad.S01E01.1080p.mkv").exists()
    assert len(fixtures) >= 8


@pytest.mark.asyncio
async def test_demo_seed_and_idempotency(db_session, tmp_path):
    """Verify seed_demo_database creates all required demo entities and is safe when called multiple times."""
    fixtures_dir = tmp_path / "demo_idemp_fixtures"

    # First Seed
    res1 = await seed_demo_database(db_session, fixtures_dir)
    assert res1["status"] == "success"

    movies = (await db_session.execute(select(Movie))).scalars().all()
    series = (await db_session.execute(select(Series))).scalars().all()
    reviews = (await db_session.execute(select(ReviewItem))).scalars().all()
    history = (await db_session.execute(select(WatchHistory))).scalars().all()

    assert len(movies) >= 3
    assert len(series) >= 1
    assert any(r.status == ReviewStatus.NEEDS_REVIEW for r in reviews)
    assert len(history) >= 2

    # Second Seed (Idempotency check)
    res2 = await seed_demo_database(db_session, fixtures_dir)
    assert res2["status"] == "success"

    movies_after = (await db_session.execute(select(Movie))).scalars().all()
    assert len(movies_after) == len(movies), "Seed must be idempotent and not create duplicate records"


@pytest.mark.asyncio
async def test_demo_reset_cleans_database(db_session, tmp_path):
    """Verify reset_demo_database safely clears all media, reviews, and history records."""
    fixtures_dir = tmp_path / "demo_reset_fixtures"
    await seed_demo_database(db_session, fixtures_dir)

    # Reset
    reset_res = await reset_demo_database(db_session, fixtures_dir)
    assert reset_res["status"] == "success"

    movies = (await db_session.execute(select(Movie))).scalars().all()
    series = (await db_session.execute(select(Series))).scalars().all()
    reviews = (await db_session.execute(select(ReviewItem))).scalars().all()

    assert len(movies) == 0
    assert len(series) == 0
    assert len(reviews) == 0
