import pytest
from app.models.media import MediaRoot, MediaFile, FileStatus
from app.media.identification.engine import IdentificationEngine


@pytest.mark.asyncio
async def test_identification_engine_tv_episode(db_session, tmp_path):
    root = MediaRoot(name="TV", path=str(tmp_path))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    file_obj = MediaFile(
        media_root_id=root.id,
        file_path=str(tmp_path / "Breaking.Bad.S03E04.1080p.mkv"),
        original_path=str(tmp_path / "Breaking.Bad.S03E04.1080p.mkv"),
        relative_path="Breaking.Bad.S03E04.1080p.mkv",
        filename="Breaking.Bad.S03E04.1080p.mkv",
        extension=".mkv",
        file_size=2000000,
        modified_at=1000.0,
        fingerprint="dummy_fingerprint",
        duration=2820.0,
    )
    db_session.add(file_obj)
    await db_session.commit()
    await db_session.refresh(file_obj)

    engine = IdentificationEngine(db=db_session)
    result = await engine.identify_file(file_obj)

    assert result.media_type == "EPISODE"
    assert result.title == "Breaking Bad"
    assert result.season == 3
    assert result.episode == 4
    assert result.confidence >= 0.88
    assert result.is_accepted is True
    assert file_obj.scan_status == FileStatus.IDENTIFIED
    assert len(result.candidates) > 0


@pytest.mark.asyncio
async def test_identification_engine_movie(db_session, tmp_path):
    root = MediaRoot(name="Movies", path=str(tmp_path))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    file_obj = MediaFile(
        media_root_id=root.id,
        file_path=str(tmp_path / "The.Dark.Knight.2008.1080p.mkv"),
        original_path=str(tmp_path / "The.Dark.Knight.2008.1080p.mkv"),
        relative_path="The.Dark.Knight.2008.1080p.mkv",
        filename="The.Dark.Knight.2008.1080p.mkv",
        extension=".mkv",
        file_size=5000000,
        modified_at=1000.0,
        fingerprint="dummy_fp_movie",
        duration=9120.0,
    )
    db_session.add(file_obj)
    await db_session.commit()
    await db_session.refresh(file_obj)

    engine = IdentificationEngine(db=db_session)
    result = await engine.identify_file(file_obj)

    assert result.media_type == "MOVIE"
    assert result.title == "The Dark Knight"
    assert result.year == 2008
    assert result.confidence >= 0.88
    assert result.is_accepted is True
    assert file_obj.scan_status == FileStatus.IDENTIFIED


@pytest.mark.asyncio
async def test_identification_engine_ambiguous_file(db_session, tmp_path):
    root = MediaRoot(name="Ambiguous", path=str(tmp_path))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    file_obj = MediaFile(
        media_root_id=root.id,
        file_path=str(tmp_path / "random_video_final.mkv"),
        original_path=str(tmp_path / "random_video_final.mkv"),
        relative_path="random_video_final.mkv",
        filename="random_video_final.mkv",
        extension=".mkv",
        file_size=1000000,
        modified_at=1000.0,
        fingerprint="dummy_fp_random",
    )
    db_session.add(file_obj)
    await db_session.commit()
    await db_session.refresh(file_obj)

    engine = IdentificationEngine(db=db_session)
    result = await engine.identify_file(file_obj)

    assert result.confidence < 0.88
    assert result.is_accepted is False
    assert file_obj.scan_status == FileStatus.NEEDS_REVIEW
