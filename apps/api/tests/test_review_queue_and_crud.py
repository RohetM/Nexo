import pytest
from app.models.media import MediaRoot, MediaFile, FileStatus
from app.models.job import IdentificationResult
from app.models.review import ReviewItem, ReviewStatus, ReviewPriority
from app.services.review_service import ReviewService


@pytest.mark.asyncio
async def test_review_item_auto_creation_and_snapshot(db_session, tmp_path):
    root = MediaRoot(name="ReviewRoot", path=str(tmp_path))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    video = tmp_path / "Ambiguous.Show.S01E01.mkv"
    video.write_bytes(b"content")

    file_obj = MediaFile(
        media_root_id=root.id,
        file_path=str(video),
        original_path=str(video),
        relative_path="Ambiguous.Show.S01E01.mkv",
        filename="Ambiguous.Show.S01E01.mkv",
        extension=".mkv",
        file_size=1024,
        modified_at=1000.0,
        fingerprint="fp_rev_1",
        scan_status=FileStatus.NEEDS_REVIEW,
        duration=2400.0,
    )
    db_session.add(file_obj)
    await db_session.commit()
    await db_session.refresh(file_obj)

    ident = IdentificationResult(
        media_file_id=file_obj.id,
        media_type="EPISODE",
        title="Ambiguous Show",
        season=1,
        episode=1,
        confidence=0.68,
        evidence=["Parsed S01E01 token"],
        method="deterministic",
        candidates=[
            {"title": "Ambiguous Show", "season": 1, "episode": 1, "score": 0.68, "id": "cand_1"},
            {"title": "Alternative Show", "season": 1, "episode": 1, "score": 0.55, "id": "cand_2"},
        ],
    )
    db_session.add(ident)
    await db_session.commit()

    service = ReviewService(db_session)
    item = await service.get_or_create_review_item(file_obj.id)

    assert item.id is not None
    assert item.media_file_id == file_obj.id
    assert item.status == ReviewStatus.NEEDS_REVIEW
    assert item.priority == ReviewPriority.MEDIUM
    assert item.confidence == 0.68
    assert len(item.candidates_snapshot) == 2
    assert item.suggested_candidate["title"] == "Ambiguous Show"
    assert item.version == 1


@pytest.mark.asyncio
async def test_review_queue_filtering_and_sorting(client, db_session, tmp_path):
    root = MediaRoot(name="QueueRoot", path=str(tmp_path))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    # Add 3 files with varying confidences
    files_data = [
        ("HighConf.2020.mkv", 0.94, FileStatus.IDENTIFIED),
        ("LowConf.mkv", 0.42, FileStatus.NEEDS_REVIEW),
        ("MedConf.mkv", 0.73, FileStatus.NEEDS_REVIEW),
    ]

    for fname, conf, st in files_data:
        v = tmp_path / fname
        v.write_bytes(b"content")
        fobj = MediaFile(
            media_root_id=root.id,
            file_path=str(v),
            original_path=str(v),
            relative_path=fname,
            filename=fname,
            extension=".mkv",
            file_size=1024,
            modified_at=1000.0,
            fingerprint=f"fp_{fname}",
            scan_status=st,
        )
        db_session.add(fobj)
        await db_session.commit()
        await db_session.refresh(fobj)

        ident = IdentificationResult(
            media_file_id=fobj.id,
            media_type="MOVIE",
            title=fname.replace(".mkv", ""),
            confidence=conf,
            evidence=["token match"],
            candidates=[{"title": fname, "score": conf}],
        )
        db_session.add(ident)
        await db_session.commit()

        # Create review item
        service = ReviewService(db_session)
        await service.get_or_create_review_item(fobj.id)

    # 1. Query queue via REST API
    res = await client.get("/api/reviews?page=1&limit=10")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 3
    assert len(data["items"]) == 3

    # Default sort puts HIGH priority (LowConf.mkv) first!
    assert data["items"][0]["filename"] == "LowConf.mkv"

    # 2. Filter by priority=HIGH
    res_high = await client.get("/api/reviews?priority=HIGH")
    assert res_high.status_code == 200
    assert res_high.json()["total"] == 1
    assert res_high.json()["items"][0]["filename"] == "LowConf.mkv"

    # 3. Sort by confidence_desc
    res_sort = await client.get("/api/reviews?sort_by=confidence_desc")
    assert res_sort.status_code == 200
    assert res_sort.json()["items"][0]["filename"] == "HighConf.2020.mkv"
