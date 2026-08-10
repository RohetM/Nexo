import pytest
from app.models.media import MediaRoot, MediaFile, FileStatus
from app.services.review_service import ReviewService


@pytest.mark.asyncio
async def test_manual_metadata_search_and_override(client, db_session, tmp_path):
    root = MediaRoot(name="ManualRoot", path=str(tmp_path))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    video = tmp_path / "mystery_show.mkv"
    video.write_bytes(b"content")

    file_obj = MediaFile(
        media_root_id=root.id,
        file_path=str(video),
        original_path=str(video),
        relative_path="mystery_show.mkv",
        filename="mystery_show.mkv",
        extension=".mkv",
        file_size=1024,
        modified_at=1000.0,
        fingerprint="fp_manual_1",
        scan_status=FileStatus.NEEDS_REVIEW,
    )
    db_session.add(file_obj)
    await db_session.commit()

    service = ReviewService(db_session)
    rev_item = await service.get_or_create_review_item(file_obj.id)

    # 1. User performs manual metadata search via existing search API
    search_res = await client.get("/api/metadata/search?q=Inception&type=movie")
    assert search_res.status_code == 200
    search_data = search_res.json()
    assert len(search_data["results"]) >= 1
    selected_movie = search_data["results"][0]

    # 2. User overrides with newly searched candidate data
    override_res = await client.post(
        f"/api/reviews/{rev_item.id}/override",
        json={
            "candidate_data": {
                "title": selected_movie["title"],
                "media_type": "MOVIE",
                "year": selected_movie.get("year", 2010),
                "tmdb_id": selected_movie.get("tmdb_id"),
                "poster_path": selected_movie.get("poster_path"),
                "score": 1.0,
            },
            "expected_version": 1,
            "reason": "Manual search matched Inception movie",
            "notes": "Human searched and confirmed",
        },
    )
    assert override_res.status_code == 200
    res_data = override_res.json()
    assert res_data["status"] == "APPROVED"
    assert res_data["suggested_candidate"]["title"] == selected_movie["title"]
    assert res_data["confidence"] == 1.0
