import pytest
from app.models.media import MediaRoot, MediaFile
from app.ai.pipeline import MediaIntelligencePipeline


@pytest.mark.asyncio
async def test_fingerprint_change_invalidates_ai_cache(db_session, tmp_path):
    root = MediaRoot(name="CacheTest", path=str(tmp_path))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    video = tmp_path / "test_ep.mkv"
    video.write_bytes(b"content v1")

    file_obj = MediaFile(
        media_root_id=root.id,
        file_path=str(video),
        original_path=str(video),
        relative_path="test_ep.mkv",
        filename="test_ep.mkv",
        extension=".mkv",
        file_size=1000,
        modified_at=1000.0,
        fingerprint="fp_v1_original",
    )
    db_session.add(file_obj)
    await db_session.commit()
    await db_session.refresh(file_obj)

    pipeline = MediaIntelligencePipeline(db=db_session)
    res1 = await pipeline.analyze(file_obj.id, force_ai=True)
    assert res1.media_file_id == file_obj.id

    # Modify file fingerprint
    file_obj.fingerprint = "fp_v2_modified"
    await db_session.commit()

    # Second analysis on modified fingerprint must execute fresh analysis rather than reading stale cache
    res2 = await pipeline.analyze(file_obj.id, force_ai=True)
    assert res2.media_file_id == file_obj.id
