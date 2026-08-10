import pytest
from sqlalchemy import select
from app.models.media import MediaRoot, MediaFile, FileStatus
from app.models.review import ReviewDecision, DecisionType
from app.services.review_service import ReviewService


@pytest.mark.asyncio
async def test_review_decision_preserves_learning_dataset_fields(client, db_session, tmp_path):
    root = MediaRoot(name="DatasetRoot", path=str(tmp_path))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    video = tmp_path / "obscure_show_s01e02.mkv"
    video.write_bytes(b"content")

    file_obj = MediaFile(
        media_root_id=root.id,
        file_path=str(video),
        original_path=str(video),
        relative_path="obscure_show_s01e02.mkv",
        filename="obscure_show_s01e02.mkv",
        extension=".mkv",
        file_size=1024,
        modified_at=1000.0,
        fingerprint="fp_dataset_1",
        scan_status=FileStatus.NEEDS_REVIEW,
    )
    db_session.add(file_obj)
    await db_session.commit()

    service = ReviewService(db_session)
    rev_item = await service.get_or_create_review_item(file_obj.id)

    # Perform override
    custom_candidate = {
        "title": "Obscure Masterpiece",
        "media_type": "EPISODE",
        "season": 1,
        "episode": 2,
        "year": 2024,
        "score": 1.0,
    }
    await service.override_review(
        review_id=rev_item.id,
        candidate_data=custom_candidate,
        expected_version=1,
        reason="Human ground truth verification",
        notes="Labeled for model evaluation set",
        reviewed_by="evaluator_1",
    )

    # Verify structured dataset fields in ReviewDecision
    dec_res = await db_session.execute(
        select(ReviewDecision).where(ReviewDecision.review_item_id == rev_item.id)
    )
    decision = dec_res.scalar_one()

    assert decision.decision == DecisionType.OVERRIDE
    assert decision.selected_candidate["title"] == "Obscure Masterpiece"
    assert decision.reason == "Human ground truth verification"
    assert decision.notes == "Labeled for model evaluation set"
    assert decision.reviewed_by == "evaluator_1"
    assert decision.pipeline_version >= 1
    assert decision.created_at is not None
