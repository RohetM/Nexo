import pytest
from app.models.media import MediaRoot, MediaFile, FileStatus
from app.models.review import ReviewStatus
from app.services.review_service import ReviewService


@pytest.mark.asyncio
async def test_review_edge_cases_repeated_decisions(client, db_session, tmp_path):
    root = MediaRoot(name="EdgeRoot", path=str(tmp_path))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    video = tmp_path / "edge_case.mkv"
    video.write_bytes(b"content")

    file_obj = MediaFile(
        media_root_id=root.id,
        file_path=str(video),
        original_path=str(video),
        relative_path="edge_case.mkv",
        filename="edge_case.mkv",
        extension=".mkv",
        file_size=1024,
        modified_at=1000.0,
        fingerprint="fp_edge_1",
        scan_status=FileStatus.NEEDS_REVIEW,
    )
    db_session.add(file_obj)
    await db_session.commit()

    service = ReviewService(db_session)
    rev_item = await service.get_or_create_review_item(file_obj.id)

    # 1. Accept first
    res1 = await client.post(f"/api/reviews/{rev_item.id}/accept", json={"expected_version": 1})
    assert res1.status_code == 200
    assert res1.json()["status"] == "APPROVED"
    assert res1.json()["version"] == 2

    # 2. Re-reject already approved item (e.g. user changed mind)
    res2 = await client.post(
        f"/api/reviews/{rev_item.id}/reject",
        json={"expected_version": 2, "reason": "User changed mind after initial approval"},
    )
    assert res2.status_code == 200
    assert res2.json()["status"] == "REJECTED"
    assert res2.json()["version"] == 3

    # 3. Non-existent review ID returns 404
    res_404 = await client.get("/api/reviews/999999")
    assert res_404.status_code == 404
