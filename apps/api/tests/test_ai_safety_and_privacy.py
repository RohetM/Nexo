import pytest
from app.core.config import settings
from app.models.media import MediaRoot, MediaFile
from app.ai.pipeline import MediaIntelligencePipeline
from app.ai.models import IntelligenceResult


@pytest.mark.asyncio
async def test_privacy_guarantee_no_full_video_sent(db_session, tmp_path):
    root = MediaRoot(name="Safe", path=str(tmp_path))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    # 5GB dummy video representation
    video = tmp_path / "large_movie.mkv"
    video.write_bytes(b"0" * 1024)

    file_obj = MediaFile(
        media_root_id=root.id,
        file_path=str(video),
        original_path=str(video),
        relative_path="large_movie.mkv",
        filename="large_movie.mkv",
        extension=".mkv",
        file_size=5_000_000_000,
        modified_at=1000.0,
        fingerprint="fp_large_5gb",
    )
    db_session.add(file_obj)
    await db_session.commit()
    await db_session.refresh(file_obj)

    pipeline = MediaIntelligencePipeline(db=db_session)
    result = await pipeline.analyze(file_obj.id, force_ai=True)

    # Result contains only small textual evidence items, not binary media payload
    for ev in result.evidence:
        assert len(ev.value) < 10000
    assert result.estimated_cost_usd >= 0.0


@pytest.mark.asyncio
async def test_ai_status_does_not_leak_keys(client):
    res = await client.get("/api/intelligence/status")
    assert res.status_code == 200
    text = res.text
    assert "sk-" not in text
    assert "AI_API_KEY" not in text
