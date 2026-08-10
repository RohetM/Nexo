"""
Nexo Demo Environment & Fixture Generator
-----------------------------------------
Creates a realistic, zero-setup demo environment with representative local media files,
movies, TV series, watch progress, AI intelligence evidence, and review queue items.

Usage:
  python -m app.demo --seed
  python -m app.demo --reset
  python -m app.demo --clean
"""
import os
import sys
import argparse
import asyncio
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, List

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import async_session_maker, engine
from app.models.base import Base
from app.models.media import (
    MediaRoot,
    MediaFile,
    FileStatus,
    Genre,
    Movie,
    Series,
    Season,
    Episode,
)
from app.models.job import IdentificationResult
from app.models.review import (
    ReviewItem,
    ReviewStatus,
    ReviewPriority,
)
from app.models.watch_history import WatchHistory
from app.models.organization import (
    OrganizationPlan,
    OrganizationPlanItem,
    OrganizationPlanStatus,
    PlanItemAction,
    PlanItemStatus,
    CollisionPolicy,
)
from app.media.fingerprint import FileFingerprinter
from app.core.logging import logger

DEFAULT_DEMO_MEDIA_DIR = Path("demo-media")


def create_demo_media_fixtures(base_dir: Path = DEFAULT_DEMO_MEDIA_DIR) -> Dict[str, Path]:
    """Generate realistic lightweight media file fixtures on disk."""
    base_dir.mkdir(parents=True, exist_ok=True)
    movies_dir = base_dir / "Movies"
    tv_dir = base_dir / "TV"
    movies_dir.mkdir(exist_ok=True)
    tv_dir.mkdir(exist_ok=True)

    fixtures = {}

    # Movies
    movie_files = [
        ("The.Dark.Knight.2008.1080p.mkv", b"DEMO_VIDEO_STREAM_DARK_KNIGHT_2008" * 50),
        ("Inception.2010.2160p.WEB-DL.mkv", b"DEMO_VIDEO_STREAM_INCEPTION_2010" * 50),
        ("Interstellar.2014.1080p.mkv", b"DEMO_VIDEO_STREAM_INTERSTELLAR_2014" * 50),
        ("Ambiguous.Movie.Sample.mkv", b"DEMO_VIDEO_AMBIGUOUS_SAMPLE" * 50),
    ]
    for filename, content in movie_files:
        p = movies_dir / filename
        if not p.exists():
            p.write_bytes(content)
        fixtures[filename] = p

    # TV Series: Breaking Bad
    bb_s1 = tv_dir / "Breaking.Bad" / "Season.01"
    bb_s3 = tv_dir / "Breaking.Bad" / "Season.03"
    bb_s1.mkdir(parents=True, exist_ok=True)
    bb_s3.mkdir(parents=True, exist_ok=True)

    tv_files = [
        (bb_s1 / "Breaking.Bad.S01E01.1080p.mkv", b"DEMO_BB_S01E01" * 40),
        (bb_s1 / "Breaking.Bad.S01E02.1080p.mkv", b"DEMO_BB_S01E02" * 40),
        (bb_s3 / "Breaking.Bad.S03E04.1080p.mkv", b"DEMO_BB_S03E04" * 40),
        (bb_s3 / "Breaking.Bad.S03E05.1080p.mkv", b"DEMO_BB_S03E05" * 40),
    ]

    # TV Series: Stranger Things
    st_s1 = tv_dir / "Stranger.Things" / "Season.01"
    st_s1.mkdir(parents=True, exist_ok=True)
    tv_files.extend([
        (st_s1 / "Stranger.Things.S01E01.1080p.mkv", b"DEMO_ST_S01E01" * 40),
        (st_s1 / "Stranger.Things.S01E02.1080p.mkv", b"DEMO_ST_S01E02" * 40),
    ])

    for filepath, content in tv_files:
        if not filepath.exists():
            filepath.write_bytes(content)
        fixtures[filepath.name] = filepath

    return fixtures


async def seed_demo_database(db: AsyncSession, fixtures_dir: Path = DEFAULT_DEMO_MEDIA_DIR) -> Dict[str, Any]:
    """Populate database with complete, representative media records idempotently."""
    fixtures = create_demo_media_fixtures(fixtures_dir)

    # 1. Media Root
    root_res = await db.execute(select(MediaRoot).where(MediaRoot.name == "Demo Media Collection"))
    root = root_res.scalar_one_or_none()
    if not root:
        root = MediaRoot(
            name="Demo Media Collection",
            path=str(fixtures_dir.resolve()),
            is_active=True,
        )
        db.add(root)
        await db.flush()

    # 2. Genres
    genres_data = [
        ("Action", 28),
        ("Drama", 18),
        ("Sci-Fi", 878),
        ("Crime", 80),
        ("Mystery", 9648),
    ]
    genre_map: Dict[str, Genre] = {}
    for name, tmdb_id in genres_data:
        g_res = await db.execute(select(Genre).where(Genre.name == name))
        g = g_res.scalar_one_or_none()
        if not g:
            g = Genre(name=name, tmdb_id=tmdb_id)
            db.add(g)
            await db.flush()
        genre_map[name] = g

    # 3. Movies
    now = datetime.now(timezone.utc)

    # Inception
    inc_file = fixtures.get("Inception.2010.2160p.WEB-DL.mkv")
    if inc_file:
        fp_inc = await FileFingerprinter.fingerprint(inc_file)
        mf_inc_res = await db.execute(select(MediaFile).where(MediaFile.file_path == str(inc_file)))
        mf_inc = mf_inc_res.scalar_one_or_none()
        if not mf_inc:
            mf_inc = MediaFile(
                media_root_id=root.id,
                file_path=str(inc_file),
                original_path=str(inc_file),
                relative_path="Movies/Inception.2010.2160p.WEB-DL.mkv",
                filename="Inception.2010.2160p.WEB-DL.mkv",
                extension=".mkv",
                file_size=inc_file.stat().st_size,
                modified_at=inc_file.stat().st_mtime,
                fingerprint=fp_inc,
                scan_status=FileStatus.ORGANIZED,
                duration=8880.0,
                width=3840,
                height=2160,
                video_codec="hevc",
                audio_codec="eac3",
                audio_channels=6,
                has_subtitles=True,
                subtitle_languages=["eng", "spa"],
            )
            db.add(mf_inc)
            await db.flush()

        m_inc_res = await db.execute(select(Movie).where(Movie.title == "Inception"))
        if not m_inc_res.scalar_one_or_none():
            m_inc = Movie(
                media_file_id=mf_inc.id,
                tmdb_id=27205,
                title="Inception",
                original_title="Inception",
                year=2010,
                overview="A thief who steals corporate secrets through the use of dream-sharing technology is given the inverse task of planting an idea into the mind of a C.E.O.",
                runtime_minutes=148,
                vote_average=8.4,
                poster_path="/oYuLEt3zVCKq57qu2F8dT7NIa6f.jpg",
                backdrop_path="/s3TBrRGB1iav7gFOCNx3H31MoES.jpg",
                is_watched=False,
                last_position_seconds=3600.0,
                last_watched_at=now,
            )
            m_inc.genres = [genre_map["Action"], genre_map["Sci-Fi"]]
            db.add(m_inc)

            # Identification Result
            id_inc = IdentificationResult(
                media_file_id=mf_inc.id,
                media_type="MOVIE",
                title="Inception",
                year=2010,
                tmdb_id=27205,
                confidence=0.98,
                evidence=["filename_title_year", "runtime_probe_match", "tmdb_exact"],
                method="deterministic",
                is_accepted=True,
                is_reviewed=True,
            )
            db.add(id_inc)

    # The Dark Knight
    dk_file = fixtures.get("The.Dark.Knight.2008.1080p.mkv")
    if dk_file:
        fp_dk = await FileFingerprinter.fingerprint(dk_file)
        mf_dk_res = await db.execute(select(MediaFile).where(MediaFile.file_path == str(dk_file)))
        mf_dk = mf_dk_res.scalar_one_or_none()
        if not mf_dk:
            mf_dk = MediaFile(
                media_root_id=root.id,
                file_path=str(dk_file),
                original_path=str(dk_file),
                relative_path="Movies/The.Dark.Knight.2008.1080p.mkv",
                filename="The.Dark.Knight.2008.1080p.mkv",
                extension=".mkv",
                file_size=dk_file.stat().st_size,
                modified_at=dk_file.stat().st_mtime,
                fingerprint=fp_dk,
                scan_status=FileStatus.ORGANIZED,
                duration=9120.0,
                width=1920,
                height=1080,
                video_codec="h264",
                audio_codec="ac3",
                audio_channels=6,
                has_subtitles=True,
                subtitle_languages=["eng"],
            )
            db.add(mf_dk)
            await db.flush()

        m_dk_res = await db.execute(select(Movie).where(Movie.title == "The Dark Knight"))
        if not m_dk_res.scalar_one_or_none():
            m_dk = Movie(
                media_file_id=mf_dk.id,
                tmdb_id=155,
                title="The Dark Knight",
                original_title="The Dark Knight",
                year=2008,
                overview="Batman raises the stakes in his war on crime. With the help of Lt. Jim Gordon and District Attorney Harvey Dent, Batman sets out to dismantle the remaining criminal organizations that plague the streets.",
                runtime_minutes=152,
                vote_average=9.0,
                poster_path="/qJ2tW6WMUDux911r6m7haRef0WH.jpg",
                backdrop_path="/nMKdUUepR0i5zn0y1T4CsSB5chy.jpg",
                is_watched=True,
                last_position_seconds=9120.0,
                last_watched_at=now,
            )
            m_dk.genres = [genre_map["Action"], genre_map["Crime"], genre_map["Drama"]]
            db.add(m_dk)

            id_dk = IdentificationResult(
                media_file_id=mf_dk.id,
                media_type="MOVIE",
                title="The Dark Knight",
                year=2008,
                tmdb_id=155,
                confidence=0.96,
                evidence=["clean_title_match", "year_corroborated", "audio_spec_verified"],
                method="deterministic",
                is_accepted=True,
                is_reviewed=True,
            )
            db.add(id_dk)

    # Interstellar
    ist_file = fixtures.get("Interstellar.2014.1080p.mkv")
    if ist_file:
        fp_ist = await FileFingerprinter.fingerprint(ist_file)
        mf_ist_res = await db.execute(select(MediaFile).where(MediaFile.file_path == str(ist_file)))
        mf_ist = mf_ist_res.scalar_one_or_none()
        if not mf_ist:
            mf_ist = MediaFile(
                media_root_id=root.id,
                file_path=str(ist_file),
                original_path=str(ist_file),
                relative_path="Movies/Interstellar.2014.1080p.mkv",
                filename="Interstellar.2014.1080p.mkv",
                extension=".mkv",
                file_size=ist_file.stat().st_size,
                modified_at=ist_file.stat().st_mtime,
                fingerprint=fp_ist,
                scan_status=FileStatus.ORGANIZED,
                duration=10140.0,
                width=1920,
                height=1080,
                video_codec="h264",
                audio_codec="dts",
                has_subtitles=True,
            )
            db.add(mf_ist)
            await db.flush()

        m_ist_res = await db.execute(select(Movie).where(Movie.title == "Interstellar"))
        if not m_ist_res.scalar_one_or_none():
            m_ist = Movie(
                media_file_id=mf_ist.id,
                tmdb_id=157336,
                title="Interstellar",
                original_title="Interstellar",
                year=2014,
                overview="The adventures of a group of explorers who make use of a newly discovered wormhole to surpass the limitations on human space travel.",
                runtime_minutes=169,
                vote_average=8.7,
                poster_path="/gEU2QniE6E77NI6lCU6MxlNBvIx.jpg",
                backdrop_path="/xJHokMbljvjADYdit5fK5VQsXEG.jpg",
                is_watched=False,
                last_position_seconds=0.0,
            )
            m_ist.genres = [genre_map["Sci-Fi"], genre_map["Drama"]]
            db.add(m_ist)

    # 4. TV Series: Breaking Bad
    bb_res = await db.execute(select(Series).where(Series.title == "Breaking Bad"))
    bb_series = bb_res.scalar_one_or_none()
    if not bb_series:
        bb_series = Series(
            tmdb_id=1396,
            title="Breaking Bad",
            original_title="Breaking Bad",
            year=2008,
            overview="Walter White, a New Mexico chemistry teacher, is diagnosed with Stage III cancer and given a prognosis of two years left to live. He chooses to enter the dangerous world of drugs to secure his family's financial future.",
            vote_average=9.5,
            poster_path="/ztkUQFLlC19CCMYHW9o1zWhJRNq.jpg",
            backdrop_path="/tsRy63Mu5cu8etL1X7ZLyf7UP1M.jpg",
        )
        bb_series.genres = [genre_map["Crime"], genre_map["Drama"]]
        db.add(bb_series)
        await db.flush()

        # Season 1
        s1 = Season(
            series_id=bb_series.id,
            season_number=1,
            title="Season 1",
            overview="High school chemistry teacher Walter White's life is turned upside down.",
            poster_path="/1yeVJox3rjo29ih0sovWPt9ZgaP.jpg",
        )
        db.add(s1)
        await db.flush()

        # Ep 1
        ep1_file = fixtures.get("Breaking.Bad.S01E01.1080p.mkv")
        mf_ep1 = None
        if ep1_file:
            mf_ep1 = MediaFile(
                media_root_id=root.id,
                file_path=str(ep1_file),
                original_path=str(ep1_file),
                relative_path="TV/Breaking.Bad/Season.01/Breaking.Bad.S01E01.1080p.mkv",
                filename="Breaking.Bad.S01E01.1080p.mkv",
                extension=".mkv",
                file_size=ep1_file.stat().st_size,
                modified_at=ep1_file.stat().st_mtime,
                fingerprint="fp_bb_s01e01",
                scan_status=FileStatus.ORGANIZED,
                duration=3480.0,
                width=1920,
                height=1080,
                video_codec="h264",
            )
            db.add(mf_ep1)
            await db.flush()

        ep1 = Episode(
            season_id=s1.id,
            media_file_id=mf_ep1.id if mf_ep1 else None,
            episode_number=1,
            title="Pilot",
            overview="When an unassuming chemistry teacher discovers he has terminal lung cancer, he decides to secure his family's future.",
            runtime_minutes=58,
            vote_average=8.8,
            still_path="/ydlY3iPfeOAvFnIqqqAtNgRqFi5.jpg",
            is_watched=True,
            last_position_seconds=3480.0,
            last_watched_at=now,
        )
        # Ep 2
        ep2 = Episode(
            season_id=s1.id,
            episode_number=2,
            title="Cat's in the Bag...",
            overview="Walt and Jesse attempt to tie up loose ends.",
            runtime_minutes=48,
            vote_average=8.4,
            still_path="/9U9hZ4hU3y2xY41Qe9Pz9c6bB1l.jpg",
            is_watched=False,
            last_position_seconds=1200.0,
            last_watched_at=now,
        )
        db.add_all([ep1, ep2])

    # 5. Ambiguous File & Review Queue
    amb_file = fixtures.get("Ambiguous.Movie.Sample.mkv")
    if amb_file:
        mf_amb_res = await db.execute(select(MediaFile).where(MediaFile.file_path == str(amb_file)))
        mf_amb = mf_amb_res.scalar_one_or_none()
        if not mf_amb:
            mf_amb = MediaFile(
                media_root_id=root.id,
                file_path=str(amb_file),
                original_path=str(amb_file),
                relative_path="Movies/Ambiguous.Movie.Sample.mkv",
                filename="Ambiguous.Movie.Sample.mkv",
                extension=".mkv",
                file_size=amb_file.stat().st_size,
                modified_at=amb_file.stat().st_mtime,
                fingerprint="fp_ambiguous",
                scan_status=FileStatus.SCANNED,
                duration=5400.0,
                width=1280,
                height=720,
            )
            db.add(mf_amb)
            await db.flush()

        rev_res = await db.execute(select(ReviewItem).where(ReviewItem.media_file_id == mf_amb.id))
        if not rev_res.scalar_one_or_none():
            rev = ReviewItem(
                media_file_id=mf_amb.id,
                status=ReviewStatus.NEEDS_REVIEW,
                priority=ReviewPriority.HIGH,
                confidence=0.68,
                has_conflicts=True,
                conflict_details={"reason": "Multiple plausible title candidates with similar acoustic signatures"},
                suggested_candidate={"title": "The Matrix", "year": 1999, "confidence": 0.68, "id": 603},
                candidates_snapshot=[
                    {"title": "The Matrix", "year": 1999, "confidence": 0.68, "id": 603},
                    {"title": "The Matrix Reloaded", "year": 2003, "confidence": 0.52, "id": 604},
                ],
                evidence_snapshot=[{"source": "audio", "signal": "speech_similarity", "weight": 0.68}],
            )
            db.add(rev)

    # 6. Watch History Records
    m_inc_obj = (await db.execute(select(Movie).where(Movie.title == "Inception"))).scalar_one_or_none()
    if m_inc_obj:
        hist_inc = WatchHistory(
            entity_type="MOVIE",
            entity_id=m_inc_obj.id,
            position_seconds=3600.0,
            duration_seconds=8880.0,
            completed=False,
            watched_at=now,
        )
        db.add(hist_inc)

    m_dk_obj = (await db.execute(select(Movie).where(Movie.title == "The Dark Knight"))).scalar_one_or_none()
    if m_dk_obj:
        hist_dk = WatchHistory(
            entity_type="MOVIE",
            entity_id=m_dk_obj.id,
            position_seconds=9120.0,
            duration_seconds=9120.0,
            completed=True,
            watched_at=now,
        )
        db.add(hist_dk)

    await db.commit()
    logger.info("Demo database seeded successfully with realistic media and review items.")
    return {
        "status": "success",
        "message": "Demo data seeded successfully.",
        "media_root": str(fixtures_dir),
    }


async def reset_demo_database(db: AsyncSession, fixtures_dir: Path = DEFAULT_DEMO_MEDIA_DIR) -> Dict[str, Any]:
    """Safely reset and remove demo entities and fixtures."""
    from app.models.media import movie_genres, series_genres
    # Delete association tables and child records first
    await db.execute(delete(movie_genres))
    await db.execute(delete(series_genres))
    await db.execute(delete(WatchHistory))
    await db.execute(delete(Episode))
    await db.execute(delete(Season))
    await db.execute(delete(Series))
    await db.execute(delete(Movie))
    await db.execute(delete(Genre))
    await db.execute(delete(ReviewItem))
    await db.execute(delete(IdentificationResult))
    await db.execute(delete(MediaFile))
    await db.execute(delete(MediaRoot))
    await db.commit()

    logger.info("Demo database reset successfully.")
    return {"status": "success", "message": "Demo database cleared."}


def main():
    parser = argparse.ArgumentParser(description="Nexo Demo Environment Management CLI")
    parser.add_argument("--seed", action="store_true", help="Seed representative demo library data")
    parser.add_argument("--reset", action="store_true", help="Reset all demo data from the database")
    parser.add_argument("--clean", action="store_true", help="Reset database and remove demo media files")
    parser.add_argument("--fixtures-dir", type=str, default="demo-media", help="Directory for demo media files")
    args = parser.parse_args()

    fixtures_path = Path(args.fixtures_dir)

    async def run():
        # Ensure database tables exist
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        async with async_session_maker() as session:
            if args.clean or args.reset:
                await reset_demo_database(session, fixtures_path)
                if args.clean and fixtures_path.exists():
                    import shutil
                    shutil.rmtree(fixtures_path)
                    print(f"Removed demo fixtures directory: {fixtures_path}")
                print("Demo environment reset complete.")

            if args.seed or (not args.reset and not args.clean):
                await seed_demo_database(session, fixtures_path)
                print("Demo library seeded successfully!")

    asyncio.run(run())


if __name__ == "__main__":
    main()
