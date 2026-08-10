import pytest
from app.models.media import MediaRoot, MediaFile, FileStatus
from app.ai.pipeline import MediaIntelligencePipeline


@pytest.mark.asyncio
async def test_pipeline_deterministic_gate_skips_ai(db_session, tmp_path):
    root = MediaRoot(name="TV", path=str(tmp_path))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    # Standard clean scene release filename -> deterministic confidence 0.95+
    file_obj = MediaFile(
        media_root_id=root.id,
        file_path=str(tmp_path / "Breaking.Bad.S03E04.1080p.mkv"),
        original_path=str(tmp_path / "Breaking.Bad.S03E04.1080p.mkv"),
        relative_path="Breaking.Bad.S03E04.1080p.mkv",
        filename="Breaking.Bad.S03E04.1080p.mkv",
        extension=".mkv",
        file_size=5000000,
        modified_at=1000.0,
        fingerprint="fp_clean_bb",
        duration=2820.0,
    )
    db_session.add(file_obj)
    await db_session.commit()
    await db_session.refresh(file_obj)

    pipeline = MediaIntelligencePipeline(db=db_session)
    result = await pipeline.analyze(file_obj.id, force_ai=False)

    # Deterministic gate must skip AI analysis
    assert result.skipped_ai is True
    assert result.status == "IDENTIFIED"
    assert result.final_confidence >= 0.88
    assert "deterministic_parse" in result.stages_executed
    assert "llm_reasoning" not in result.stages_executed


@pytest.mark.asyncio
async def test_pipeline_ambiguous_escalates_to_ai(db_session, tmp_path):
    root = MediaRoot(name="Ambiguous", path=str(tmp_path))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    # Ambiguous filename e.g. "episode.mkv" with adjacent subtitle containing Breaking Bad dialogue
    video = tmp_path / "episode.mkv"
    video.write_bytes(b"dummy video content")

    srt = tmp_path / "episode.srt"
    srt.write_text("""1
00:01:00,000 --> 00:01:05,000
Walter White and Jesse Pinkman chemistry lab.
""", encoding="utf-8")

    file_obj = MediaFile(
        media_root_id=root.id,
        file_path=str(video),
        original_path=str(video),
        relative_path="episode.mkv",
        filename="episode.mkv",
        extension=".mkv",
        file_size=1000,
        modified_at=1000.0,
        fingerprint="fp_ambiguous_ep",
    )
    db_session.add(file_obj)
    await db_session.commit()
    await db_session.refresh(file_obj)

    pipeline = MediaIntelligencePipeline(db=db_session)
    result = await pipeline.analyze(file_obj.id, force_ai=True)

    # AI Escalation occurred
    assert result.skipped_ai is False
    assert "subtitle_analysis" in result.stages_executed
    assert "llm_reasoning" in result.stages_executed
    assert result.final_confidence >= 0.88
    assert result.status == "IDENTIFIED"
    assert file_obj.scan_status == FileStatus.IDENTIFIED


@pytest.mark.asyncio
async def test_pipeline_unknown_remains_needs_review(db_session, tmp_path):
    root = MediaRoot(name="Unknown", path=str(tmp_path))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    video = tmp_path / "random_video_final.mkv"
    video.write_bytes(b"random video")

    file_obj = MediaFile(
        media_root_id=root.id,
        file_path=str(video),
        original_path=str(video),
        relative_path="random_video_final.mkv",
        filename="random_video_final.mkv",
        extension=".mkv",
        file_size=1000,
        modified_at=1000.0,
        fingerprint="fp_random_unidentifiable",
    )
    db_session.add(file_obj)
    await db_session.commit()
    await db_session.refresh(file_obj)

    pipeline = MediaIntelligencePipeline(db=db_session)
    result = await pipeline.analyze(file_obj.id, force_ai=True)

    # Unknown file must NOT be magically identified
    assert result.status == "NEEDS_REVIEW"
    assert result.final_confidence < 0.88
    assert file_obj.scan_status == FileStatus.NEEDS_REVIEW
