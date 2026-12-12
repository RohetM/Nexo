import pytest
from app.models.media import MediaRoot, MediaFile


@pytest.mark.asyncio
async def test_parse_debug_api(client):
    res = await client.get("/api/identification/parse?filename=Breaking.Bad.S03E04.1080p.mkv")
    assert res.status_code == 200
    data = res.json()
    assert data["media_type"] == "EPISODE"
    assert data["title"] == "Breaking Bad"
    assert data["season"] == 3
    assert data["episode"] == 4
    assert data["resolution"] == "1080p"


@pytest.mark.asyncio
async def test_batch_identification_route_not_shadowed(client, db_session, tmp_path):
    """POST /identification/batch must not be captured by /identification/{media_file_id}."""
    root = MediaRoot(name="Batch", path=str(tmp_path))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    res = await client.post("/api/identification/batch", json={"media_root_id": root.id})
    assert res.status_code == 202
    data = res.json()
    assert data["status"] == "queued"
    assert "job_id" in data


@pytest.mark.asyncio
async def test_identify_single_file_api(client, db_session, tmp_path):
    root = MediaRoot(name="Test", path=str(tmp_path))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    file_obj = MediaFile(
        media_root_id=root.id,
        file_path=str(tmp_path / "Inception.2010.2160p.mkv"),
        original_path=str(tmp_path / "Inception.2010.2160p.mkv"),
        relative_path="Inception.2010.2160p.mkv",
        filename="Inception.2010.2160p.mkv",
        extension=".mkv",
        file_size=4000000,
        modified_at=1000.0,
        fingerprint="fp_inception",
        duration=8880.0,
    )
    db_session.add(file_obj)
    await db_session.commit()
    await db_session.refresh(file_obj)

    # Trigger single identification
    res = await client.post(f"/api/identification/{file_obj.id}")
    assert res.status_code == 200
    data = res.json()
    assert data["media_type"] == "MOVIE"
    assert data["title"] == "Inception"
    assert data["year"] == 2010
    assert data["confidence"] >= 0.88
    assert data["is_accepted"] is True
    assert len(data["evidence"]) > 0

    # Query saved identification result
    res_get = await client.get(f"/api/identification/{file_obj.id}")
    assert res_get.status_code == 200
    assert res_get.json()["id"] == data["id"]
