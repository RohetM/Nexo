import pytest
from app.models.media import MediaRoot, MediaFile, FileStatus
from app.models.job import IdentificationResult
from app.models.review import ReviewItem, ReviewStatus, DecisionType
from app.services.review_service import ReviewService


@pytest.mark.asyncio
async def test_accept_review_flow(client, db_session, tmp_path):
    root = MediaRoot(name="AcceptRoot", path=str(tmp_path))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    video = tmp_path / "Breaking.Bad.S03E04.mkv"
    video.write_bytes(b"content")

    file_obj = MediaFile(
        media_root_id=root.id,
        file_path=str(video),
        original_path=str(video),
        relative_path="Breaking.Bad.S03E04.mkv",
        filename="Breaking.Bad.S03E04.mkv",
        extension=".mkv",
        file_size=1024,
        modified_at=1000.0,
        fingerprint="fp_accept_1",
        scan_status=FileStatus.NEEDS_REVIEW,
    )
    db_session.add(file_obj)
    await db_session.commit()
    await db_session.refresh(file_obj)

    ident = IdentificationResult(
        media_file_id=file_obj.id,
        media_type="EPISODE",
        title="Breaking Bad",
        season=3,
        episode=4,
        confidence=0.74,
        evidence=["filename token"],
        method="deterministic",
        candidates=[{"title": "Breaking Bad", "season": 3, "episode": 4, "score": 0.74, "id": "bb_304"}],
    )
    db_session.add(ident)
    await db_session.commit()

    service = ReviewService(db_session)
    rev_item = await service.get_or_create_review_item(file_obj.id)

    # 1. Accept decision via API
    res = await client.post(
        f"/api/reviews/{rev_item.id}/accept",
        json={"expected_version": 1, "notes": "Approved by reviewer"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "APPROVED"
    assert data["version"] == 2

    # Verify MediaFile status updated in database
    await db_session.refresh(file_obj)
    assert file_obj.scan_status == FileStatus.APPROVED

    # Verify IdentificationResult marked accepted
    await db_session.refresh(ident)
    assert ident.is_accepted is True
    assert ident.is_reviewed is True

    # 2. Check Decision Audit History
    hist_res = await client.get(f"/api/reviews/{rev_item.id}/history")
    assert hist_res.status_code == 200
    hist = hist_res.json()["history"]
    assert len(hist) == 1
    assert hist[0]["decision"] == "ACCEPT"
    assert hist[0]["new_status"] == "APPROVED"
    assert hist[0]["notes"] == "Approved by reviewer"


@pytest.mark.asyncio
async def test_override_review_flow(client, db_session, tmp_path):
    root = MediaRoot(name="OverrideRoot", path=str(tmp_path))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    video = tmp_path / "Ambiguous.S01E03.mkv"
    video.write_bytes(b"content")

    file_obj = MediaFile(
        media_root_id=root.id,
        file_path=str(video),
        original_path=str(video),
        relative_path="Ambiguous.S01E03.mkv",
        filename="Ambiguous.S01E03.mkv",
        extension=".mkv",
        file_size=1024,
        modified_at=1000.0,
        fingerprint="fp_override_1",
        scan_status=FileStatus.NEEDS_REVIEW,
    )
    db_session.add(file_obj)
    await db_session.commit()
    await db_session.refresh(file_obj)

    ident = IdentificationResult(
        media_file_id=file_obj.id,
        media_type="EPISODE",
        title="Incorrect Title",
        season=1,
        episode=3,
        confidence=0.55,
        evidence=["weak token"],
        method="deterministic",
        candidates=[
            {"title": "Incorrect Title", "season": 1, "episode": 3, "score": 0.55, "id": "cand_inc"},
            {"title": "Correct Show", "season": 1, "episode": 3, "score": 0.50, "id": "cand_corr", "media_type": "EPISODE", "year": 2022},
        ],
    )
    db_session.add(ident)
    await db_session.commit()

    service = ReviewService(db_session)
    rev_item = await service.get_or_create_review_item(file_obj.id)

    # 1. Override with candidate cand_corr
    res = await client.post(
        f"/api/reviews/{rev_item.id}/override",
        json={
            "candidate_id": "cand_corr",
            "expected_version": 1,
            "reason": "Subtitle dialogue matched Correct Show",
            "notes": "Manual override verified",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "APPROVED"
    assert data["suggested_candidate"]["title"] == "Correct Show"
    assert data["confidence"] == 1.0

    # 2. Check Decision Audit History
    hist_res = await client.get(f"/api/reviews/{rev_item.id}/history")
    assert hist_res.status_code == 200
    hist = hist_res.json()["history"]
    assert len(hist) == 1
    assert hist[0]["decision"] == "OVERRIDE"
    assert hist[0]["previous_candidate"]["title"] == "Incorrect Title"
    assert hist[0]["selected_candidate"]["title"] == "Correct Show"
    assert hist[0]["reason"] == "Subtitle dialogue matched Correct Show"


@pytest.mark.asyncio
async def test_reject_and_defer_flows(client, db_session, tmp_path):
    root = MediaRoot(name="RejectRoot", path=str(tmp_path))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    video = tmp_path / "random_clip_019.mp4"
    video.write_bytes(b"content")

    file_obj = MediaFile(
        media_root_id=root.id,
        file_path=str(video),
        original_path=str(video),
        relative_path="random_clip_019.mp4",
        filename="random_clip_019.mp4",
        extension=".mp4",
        file_size=1024,
        modified_at=1000.0,
        fingerprint="fp_rej_1",
        scan_status=FileStatus.NEEDS_REVIEW,
    )
    db_session.add(file_obj)
    await db_session.commit()
    await db_session.refresh(file_obj)

    service = ReviewService(db_session)
    rev_item = await service.get_or_create_review_item(file_obj.id)

    # 1. Defer flow
    res_def = await client.post(f"/api/reviews/{rev_item.id}/defer", json={"expected_version": 1})
    assert res_def.status_code == 200
    assert res_def.json()["status"] == "DEFERRED"
    assert res_def.json()["defer_count"] == 1
    assert res_def.json()["version"] == 2

    # 2. Reject flow
    res_rej = await client.post(
        f"/api/reviews/{rev_item.id}/reject",
        json={"expected_version": 2, "reason": "Home recording, not a movie/show"},
    )
    assert res_rej.status_code == 200
    assert res_rej.json()["status"] == "REJECTED"
    assert res_rej.json()["version"] == 3

    await db_session.refresh(file_obj)
    assert file_obj.scan_status == FileStatus.REJECTED
