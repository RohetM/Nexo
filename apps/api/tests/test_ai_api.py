import pytest
from app.models.media import MediaRoot, MediaFile


@pytest.mark.asyncio
async def test_ai_status_api(client):
    res = await client.get("/api/intelligence/status")
    assert res.status_code == 200
    data = res.json()
    assert "provider" in data
    assert "status" in data
    assert "pipeline_version" in data


@pytest.mark.asyncio
async def test_ai_analysis_single_and_batch_api(client, db_session, tmp_path):
    root = MediaRoot(name="AI Root", path=str(tmp_path))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    video = tmp_path / "Inception.2010.mkv"
    video.write_bytes(b"Inception video")

    file_obj = MediaFile(
        media_root_id=root.id,
        file_path=str(video),
        original_path=str(video),
        relative_path="Inception.2010.mkv",
        filename="Inception.2010.mkv",
        extension=".mkv",
        file_size=2000,
        modified_at=1000.0,
        fingerprint="fp_ai_inception",
        duration=8880.0,
    )
    db_session.add(file_obj)
    await db_session.commit()
    await db_session.refresh(file_obj)

    # 1. Enqueue single file AI analysis
    res_single = await client.post(f"/api/intelligence/{file_obj.id}")
    assert res_single.status_code == 202
    assert "job_id" in res_single.json()

    import asyncio
    await asyncio.sleep(0.1)

    # 2. Get AI Result for file
    res_get = await client.get(f"/api/intelligence/{file_obj.id}")
    assert res_get.status_code == 200
    data = res_get.json()
    assert data["media_file_id"] == file_obj.id
    assert "final_confidence" in data
    assert len(data["evidence"]) > 0

    # 3. Enqueue batch AI analysis
    res_batch = await client.post("/api/intelligence/batch", json={"media_root_id": root.id})
    assert res_batch.status_code == 202, f"Error: {res_batch.json()}"
    assert "job_id" in res_batch.json()
