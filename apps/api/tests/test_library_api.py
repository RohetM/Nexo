import asyncio
import pytest
from app.models.media import MediaRoot


@pytest.mark.asyncio
async def test_media_roots_crud(client, tmp_path):
    folder = tmp_path / "MyMovies"
    folder.mkdir()

    # 1. Create root
    res = await client.post("/api/library/roots", json={"name": "My Movies", "path": str(folder)})
    assert res.status_code == 201
    data = res.json()
    root_id = data["id"]
    assert data["name"] == "My Movies"
    assert data["path"] == str(folder.resolve())

    # 2. Duplicate root path rejection
    res_dup = await client.post("/api/library/roots", json={"name": "Duplicate", "path": str(folder)})
    assert res_dup.status_code == 409

    # 3. List roots
    res_list = await client.get("/api/library/roots")
    assert res_list.status_code == 200
    assert len(res_list.json()["roots"]) == 1

    # 4. Get root
    res_get = await client.get(f"/api/library/roots/{root_id}")
    assert res_get.status_code == 200
    assert res_get.json()["id"] == root_id

    # 5. Delete root
    res_del = await client.delete(f"/api/library/roots/{root_id}")
    assert res_del.status_code == 204


@pytest.mark.asyncio
async def test_scan_api_flow(client, tmp_path):
    folder = tmp_path / "Library"
    folder.mkdir()
    f1 = folder / "video1.mp4"
    f1.write_bytes(b"A" * 10000)

    # 1. Create root
    res_root = await client.post("/api/library/roots", json={"name": "Library", "path": str(folder)})
    root_id = res_root.json()["id"]

    # 2. Trigger scan
    res_scan = await client.post("/api/scans", json={"media_root_id": root_id})
    assert res_scan.status_code == 202
    scan_id = res_scan.json()["scan_id"]

    # Wait for async background task execution (poll; fixed sleeps are racy under CPU load)
    deadline = asyncio.get_event_loop().time() + 10
    while True:
        res_get_scan = await client.get(f"/api/scans/{scan_id}")
        assert res_get_scan.status_code == 200
        scan_data = res_get_scan.json()
        if scan_data["status"] in ("COMPLETED", "FAILED", "CANCELLED"):
            break
        if asyncio.get_event_loop().time() > deadline:
            break
        await asyncio.sleep(0.05)

    # 3. Get scan status
    assert scan_data["status"] == "COMPLETED"
    assert scan_data["total_files"] == 1
    assert scan_data["new_files"] == 1

    # 4. List media files
    res_media = await client.get("/api/media")
    assert res_media.status_code == 200
    media_data = res_media.json()
    assert media_data["total"] == 1
    assert media_data["items"][0]["filename"] == "video1.mp4"
    assert media_data["items"][0]["scan_status"] == "NEW"
