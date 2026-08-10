import pytest
from app.models.media import MediaRoot, MediaFile, FileStatus
from app.models.job import IdentificationResult
from app.models.review import ReviewItem
from app.services.review_service import ReviewService


@pytest.mark.asyncio
async def test_optimistic_concurrency_conflict_returns_409(client, db_session, tmp_path):
    root = MediaRoot(name="ConflictRoot", path=str(tmp_path))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    video = tmp_path / "Conflict.Movie.mkv"
    video.write_bytes(b"content")

    file_obj = MediaFile(
        media_root_id=root.id,
        file_path=str(video),
        original_path=str(video),
        relative_path="Conflict.Movie.mkv",
        filename="Conflict.Movie.mkv",
        extension=".mkv",
        file_size=1024,
        modified_at=1000.0,
        fingerprint="fp_conf_1",
        scan_status=FileStatus.NEEDS_REVIEW,
    )
    db_session.add(file_obj)
    await db_session.commit()
    await db_session.refresh(file_obj)

    service = ReviewService(db_session)
    rev_item = await service.get_or_create_review_item(file_obj.id)
    assert rev_item.version == 1

    # User A accepts with expected_version=1 -> succeeds, version becomes 2
    res_a = await client.post(
        f"/api/reviews/{rev_item.id}/accept",
        json={"expected_version": 1, "notes": "User A accepted"},
    )
    assert res_a.status_code == 200

    # User B (stale browser tab) tries to override with expected_version=1 -> MUST fail with 409 Conflict
    res_b = await client.post(
        f"/api/reviews/{rev_item.id}/override",
        json={"candidate_id": "nonexistent", "expected_version": 1, "notes": "User B stale edit"},
    )
    assert res_b.status_code == 409
    assert "Concurrency conflict" in res_b.json()["detail"]


@pytest.mark.asyncio
async def test_invalid_candidate_id_rejected(client, db_session, tmp_path):
    root = MediaRoot(name="SecRoot", path=str(tmp_path))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    video = tmp_path / "Sec.Movie.mkv"
    video.write_bytes(b"content")

    file_obj = MediaFile(
        media_root_id=root.id,
        file_path=str(video),
        original_path=str(video),
        relative_path="Sec.Movie.mkv",
        filename="Sec.Movie.mkv",
        extension=".mkv",
        file_size=1024,
        modified_at=1000.0,
        fingerprint="fp_sec_1",
        scan_status=FileStatus.NEEDS_REVIEW,
    )
    db_session.add(file_obj)
    await db_session.commit()
    await db_session.refresh(file_obj)

    service = ReviewService(db_session)
    rev_item = await service.get_or_create_review_item(file_obj.id)

    # Attempt override with an invalid candidate ID that doesn't exist
    res = await client.post(
        f"/api/reviews/{rev_item.id}/override",
        json={"candidate_id": "malicious_fake_candidate_id", "expected_version": 1},
    )
    assert res.status_code == 400
    assert "not found in candidate set" in res.json()["detail"]
