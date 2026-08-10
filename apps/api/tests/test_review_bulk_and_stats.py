import pytest
from app.models.media import MediaRoot, MediaFile, FileStatus
from app.models.job import IdentificationResult
from app.models.review import ReviewItem
from app.services.review_service import ReviewService


@pytest.mark.asyncio
async def test_bulk_accept_safety_guard(client, db_session, tmp_path):
    root = MediaRoot(name="BulkRoot", path=str(tmp_path))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    # 1 high confidence file, 1 low confidence file
    v1 = tmp_path / "High1.mkv"
    v1.write_bytes(b"content")
    f1 = MediaFile(
        media_root_id=root.id,
        file_path=str(v1),
        original_path=str(v1),
        relative_path="High1.mkv",
        filename="High1.mkv",
        extension=".mkv",
        file_size=1000,
        modified_at=1000.0,
        fingerprint="fp_b_1",
        scan_status=FileStatus.NEEDS_REVIEW,
    )
    db_session.add(f1)

    v2 = tmp_path / "Low1.mkv"
    v2.write_bytes(b"content")
    f2 = MediaFile(
        media_root_id=root.id,
        file_path=str(v2),
        original_path=str(v2),
        relative_path="Low1.mkv",
        filename="Low1.mkv",
        extension=".mkv",
        file_size=1000,
        modified_at=1000.0,
        fingerprint="fp_b_2",
        scan_status=FileStatus.NEEDS_REVIEW,
    )
    db_session.add(f2)
    await db_session.commit()

    id1 = IdentificationResult(media_file_id=f1.id, media_type="MOVIE", title="High1", confidence=0.92)
    id2 = IdentificationResult(media_file_id=f2.id, media_type="MOVIE", title="Low1", confidence=0.45)
    db_session.add_all([id1, id2])
    await db_session.commit()

    service = ReviewService(db_session)
    r1 = await service.get_or_create_review_item(f1.id)
    r2 = await service.get_or_create_review_item(f2.id)

    # 1. Bulk accept including low confidence item (0.45 < 0.85) -> MUST be rejected with 400
    res_unsafe = await client.post(
        "/api/reviews/bulk/accept",
        json={"review_ids": [r1.id, r2.id]},
    )
    assert res_unsafe.status_code == 400
    assert "require individual review" in res_unsafe.json()["detail"]

    # 2. Bulk accept containing ONLY safe items (confidence >= 0.85) -> MUST succeed
    res_safe = await client.post(
        "/api/reviews/bulk/accept",
        json={"review_ids": [r1.id]},
    )
    assert res_safe.status_code == 200
    assert res_safe.json()["success_count"] == 1


@pytest.mark.asyncio
async def test_review_stats_endpoint(client, db_session, tmp_path):
    root = MediaRoot(name="StatsRoot", path=str(tmp_path))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    video = tmp_path / "Sample.mkv"
    video.write_bytes(b"content")

    file_obj = MediaFile(
        media_root_id=root.id,
        file_path=str(video),
        original_path=str(video),
        relative_path="Sample.mkv",
        filename="Sample.mkv",
        extension=".mkv",
        file_size=1000,
        modified_at=1000.0,
        fingerprint="fp_stats_1",
        scan_status=FileStatus.NEEDS_REVIEW,
    )
    db_session.add(file_obj)
    await db_session.commit()

    service = ReviewService(db_session)
    r = await service.get_or_create_review_item(file_obj.id)
    await service.accept_review(r.id, notes="Accept for stats test")

    res = await client.get("/api/reviews/stats")
    assert res.status_code == 200
    stats = res.json()
    assert "total_reviewed" in stats
    assert "needs_review_count" in stats
    assert "high_risk_count" in stats
    assert "approved_count" in stats
    assert "ai_agreement_rate_pct" in stats
    assert "human_correction_rate_pct" in stats
    assert stats["approved_count"] >= 1
