"""
Phase 7 Tests: Organization Planner
"""
import pytest
import pytest_asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.media import FileStatus
from app.models.organization import (
    CollisionPolicy,
    ConflictType,
    OrganizationPlan,
    OrganizationPlanItem,
    OrganizationPlanStatus,
    PlanItemStatus,
)
from app.organization.planner import OrganizationPlanner, PlannerError


async def _load_items(db_session, plan_id: int):
    """Load plan items from DB (avoid lazy load issues)."""
    result = await db_session.execute(
        select(OrganizationPlanItem).where(OrganizationPlanItem.plan_id == plan_id)
    )
    return result.scalars().all()


@pytest_asyncio.fixture
async def planner(db_session: AsyncSession):
    return OrganizationPlanner(db_session)


@pytest_asyncio.fixture
async def media_root(db_session):
    """Create a MediaRoot in the DB."""
    from app.models.media import MediaRoot
    import tempfile, os
    td = tempfile.mkdtemp()
    root = MediaRoot(name="Test Root", path=td, is_active=True)
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)
    return root, td


@pytest_asyncio.fixture
async def org_root_dir(tmp_path):
    org = tmp_path / "Organized"
    org.mkdir()
    return org


# ---- Empty root returns NOT_READY plan ----

@pytest.mark.asyncio
async def test_planner_empty_root_returns_not_ready_plan(
    planner, media_root, org_root_dir
):
    root, td = media_root
    plan = await planner.generate_plan(
        media_root_id=root.id,
        organization_root=str(org_root_dir),
        movie_template="Movies/{title} ({year})/{title} ({year}){ext}",
        tv_template="TV Shows/{show}/Season {season:02d}/{show} - S{season:02d}E{episode:02d}{ext}",
        collision_policy=CollisionPolicy.FAIL,
    )
    assert plan is not None
    assert plan.status == OrganizationPlanStatus.NOT_READY
    assert plan.total_files == 0


# ---- Invalid organization root raises PlannerError ----

@pytest.mark.asyncio
async def test_planner_invalid_org_root_raises(planner, media_root):
    root, _ = media_root
    with pytest.raises(PlannerError, match="Invalid organization root"):
        await planner.generate_plan(
            media_root_id=root.id,
            organization_root="/nonexistent_very_unlikely_path/org/sub",
            movie_template="Movies/{title} ({year}){ext}",
            tv_template="TV Shows/{show}{ext}",
            collision_policy=CollisionPolicy.FAIL,
        )


# ---- Only APPROVED files are included ----

@pytest.mark.asyncio
async def test_planner_only_processes_approved_files(
    planner, db_session, media_root, org_root_dir, tmp_path
):
    """Files that are not APPROVED should not appear in the plan."""
    from app.models.media import MediaFile, FileStatus
    from app.models.job import IdentificationResult
    from app.models.review import ReviewItem, ReviewStatus

    root, td = media_root

    # Create a SCANNED (not approved) file
    import os
    fake_file = tmp_path / "unapproved.mkv"
    fake_file.write_bytes(b"X" * 1024)

    mf = MediaFile(
        media_root_id=root.id,
        file_path=str(fake_file),
        original_path=str(fake_file),
        relative_path="unapproved.mkv",
        filename="unapproved.mkv",
        extension=".mkv",
        file_size=1024,
        modified_at=0.0,
        fingerprint="abc123",
        scan_status=FileStatus.SCANNED,  # Not APPROVED
    )
    db_session.add(mf)
    await db_session.commit()

    plan = await planner.generate_plan(
        media_root_id=root.id,
        organization_root=str(org_root_dir),
        movie_template="Movies/{title} ({year}){ext}",
        tv_template="TV Shows/{show}{ext}",
        collision_policy=CollisionPolicy.FAIL,
    )
    assert plan.total_files == 0
    assert plan.status == OrganizationPlanStatus.NOT_READY


# ---- Source missing conflict detection ----

@pytest.mark.asyncio
async def test_planner_detects_source_missing(
    planner, db_session, media_root, org_root_dir
):
    """Files whose source path no longer exists should become CONFLICT items."""
    from app.models.media import MediaFile, FileStatus
    from app.models.job import IdentificationResult
    from app.models.review import ReviewItem, ReviewStatus

    root, td = media_root

    # Non-existent source file
    ghost_path = "/nonexistent_ghost_file_12345.mkv"

    mf = MediaFile(
        media_root_id=root.id,
        file_path=ghost_path,
        original_path=ghost_path,
        relative_path="ghost.mkv",
        filename="ghost.mkv",
        extension=".mkv",
        file_size=0,
        modified_at=0.0,
        fingerprint="abc",
        scan_status=FileStatus.APPROVED,
    )
    db_session.add(mf)
    await db_session.flush()

    ir = IdentificationResult(
        media_file_id=mf.id,
        media_type="MOVIE",
        title="Ghost Movie",
        year=2020,
        confidence=0.95,
        evidence=[],
        method="deterministic",
        is_accepted=True,
        is_reviewed=True,
        candidates=[],
    )
    db_session.add(ir)
    await db_session.flush()

    ri = ReviewItem(
        media_file_id=mf.id,
        identification_result_id=ir.id,
        status=ReviewStatus.APPROVED,
        confidence=0.95,
    )
    db_session.add(ri)
    await db_session.commit()

    plan = await planner.generate_plan(
        media_root_id=root.id,
        organization_root=str(org_root_dir),
        movie_template="Movies/{title} ({year}){ext}",
        tv_template="TV Shows/{show}{ext}",
        collision_policy=CollisionPolicy.FAIL,
    )
    # The ghost file should generate a conflict item
    assert plan.total_files == 1
    items = await _load_items(db_session, plan.id)
    conflict_items = [i for i in items if i.status == PlanItemStatus.CONFLICT]
    assert len(conflict_items) == 1
    assert conflict_items[0].conflict_type == ConflictType.SOURCE_MISSING


# ---- Collision detection (destination exists) ----

@pytest.mark.asyncio
async def test_planner_detects_destination_exists_conflict(
    planner, db_session, media_root, org_root_dir, tmp_path
):
    """When destination file exists and policy=FAIL, item should be CONFLICT."""
    from app.models.media import MediaFile, FileStatus
    from app.models.job import IdentificationResult
    from app.models.review import ReviewItem, ReviewStatus

    root, td = media_root

    # Create actual source file
    src = tmp_path / "movie.mkv"
    src.write_bytes(b"X" * 2048)

    # Compute actual fingerprint so planner doesn't flag as SOURCE_CHANGED
    from app.media.fingerprint import FileFingerprinter
    real_fp = await FileFingerprinter.fingerprint(src)

    # Pre-create destination to simulate conflict
    movie_dir = org_root_dir / "Movies" / "Test Movie (2020)"
    movie_dir.mkdir(parents=True)
    existing_dest = movie_dir / "Test Movie (2020).mkv"
    existing_dest.write_bytes(b"Y" * 512)

    mf = MediaFile(
        media_root_id=root.id,
        file_path=str(src),
        original_path=str(src),
        relative_path="movie.mkv",
        filename="movie.mkv",
        extension=".mkv",
        file_size=2048,
        modified_at=0.0,
        fingerprint=real_fp,
        scan_status=FileStatus.APPROVED,
    )
    db_session.add(mf)
    await db_session.flush()

    ir = IdentificationResult(
        media_file_id=mf.id,
        media_type="MOVIE",
        title="Test Movie",
        year=2020,
        confidence=0.95,
        evidence=[],
        method="deterministic",
        is_accepted=True,
        is_reviewed=True,
        candidates=[],
    )
    db_session.add(ir)
    await db_session.flush()

    ri = ReviewItem(
        media_file_id=mf.id,
        identification_result_id=ir.id,
        status=ReviewStatus.APPROVED,
        confidence=0.95,
    )
    db_session.add(ri)
    await db_session.commit()

    plan = await planner.generate_plan(
        media_root_id=root.id,
        organization_root=str(org_root_dir),
        movie_template="Movies/{title} ({year})/{title} ({year}){ext}",
        tv_template="TV Shows/{show}{ext}",
        collision_policy=CollisionPolicy.FAIL,
    )
    assert plan.conflict_count >= 1
    items = await _load_items(db_session, plan.id)
    conflict_items = [i for i in items if i.conflict_type == ConflictType.DESTINATION_EXISTS]
    assert len(conflict_items) >= 1


# ---- Collision policy SKIP ----

@pytest.mark.asyncio
async def test_planner_skip_policy_creates_skipped_item(
    planner, db_session, media_root, org_root_dir, tmp_path
):
    """SKIP policy should mark item as SKIPPED (not CONFLICT) when dest exists."""
    from app.models.media import MediaFile, FileStatus
    from app.models.job import IdentificationResult
    from app.models.review import ReviewItem, ReviewStatus

    root, td = media_root
    src = tmp_path / "movie2.mkv"
    src.write_bytes(b"X" * 1024)

    # Compute actual fingerprint
    from app.media.fingerprint import FileFingerprinter
    real_fp = await FileFingerprinter.fingerprint(src)

    movie_dir = org_root_dir / "Movies" / "Skip Movie (2021)"
    movie_dir.mkdir(parents=True)
    (movie_dir / "Skip Movie (2021).mkv").write_bytes(b"Y" * 512)

    mf = MediaFile(
        media_root_id=root.id,
        file_path=str(src),
        original_path=str(src),
        relative_path="movie2.mkv",
        filename="movie2.mkv",
        extension=".mkv",
        file_size=1024,
        modified_at=0.0,
        fingerprint=real_fp,
        scan_status=FileStatus.APPROVED,
    )
    db_session.add(mf)
    await db_session.flush()

    ir = IdentificationResult(
        media_file_id=mf.id,
        media_type="MOVIE",
        title="Skip Movie",
        year=2021,
        confidence=0.95,
        evidence=[],
        method="deterministic",
        is_accepted=True,
        is_reviewed=True,
        candidates=[],
    )
    db_session.add(ir)
    await db_session.flush()

    ri = ReviewItem(
        media_file_id=mf.id,
        identification_result_id=ir.id,
        status=ReviewStatus.APPROVED,
        confidence=0.95,
    )
    db_session.add(ri)
    await db_session.commit()

    plan = await planner.generate_plan(
        media_root_id=root.id,
        organization_root=str(org_root_dir),
        movie_template="Movies/{title} ({year})/{title} ({year}){ext}",
        tv_template="TV Shows/{show}{ext}",
        collision_policy=CollisionPolicy.SKIP,
    )
    items = await _load_items(db_session, plan.id)
    skipped_items = [i for i in items if i.status == PlanItemStatus.SKIPPED]
    assert len(skipped_items) >= 1


# ---- Plan counts are accurate ----

@pytest.mark.asyncio
async def test_planner_counts_match_items(
    planner, db_session, media_root, org_root_dir, tmp_path
):
    """Plan-level counts (ready_count, conflict_count, etc.) must match actual item statuses."""
    from app.models.media import MediaFile, FileStatus
    from app.models.job import IdentificationResult
    from app.models.review import ReviewItem, ReviewStatus

    root, td = media_root
    src = tmp_path / "good_movie.mkv"
    src.write_bytes(b"X" * 4096)

    mf = MediaFile(
        media_root_id=root.id,
        file_path=str(src),
        original_path=str(src),
        relative_path="good_movie.mkv",
        filename="good_movie.mkv",
        extension=".mkv",
        file_size=4096,
        modified_at=0.0,
        fingerprint="ghi",
        scan_status=FileStatus.APPROVED,
    )
    db_session.add(mf)
    await db_session.flush()

    ir = IdentificationResult(
        media_file_id=mf.id,
        media_type="MOVIE",
        title="Good Movie",
        year=2022,
        confidence=0.95,
        evidence=[],
        method="deterministic",
        is_accepted=True,
        is_reviewed=True,
        candidates=[],
    )
    db_session.add(ir)
    await db_session.flush()

    ri = ReviewItem(
        media_file_id=mf.id,
        identification_result_id=ir.id,
        status=ReviewStatus.APPROVED,
        confidence=0.95,
    )
    db_session.add(ri)
    await db_session.commit()

    plan = await planner.generate_plan(
        media_root_id=root.id,
        organization_root=str(org_root_dir),
        movie_template="Movies/{title} ({year})/{title} ({year}){ext}",
        tv_template="TV Shows/{show}{ext}",
        collision_policy=CollisionPolicy.FAIL,
    )

    items = await _load_items(db_session, plan.id)
    actual_ready = sum(1 for i in items if i.status == PlanItemStatus.READY)
    actual_conflict = sum(1 for i in items if i.status == PlanItemStatus.CONFLICT)
    actual_warning = sum(1 for i in items if i.status == PlanItemStatus.WARNING)
    actual_skipped = sum(1 for i in items if i.status == PlanItemStatus.SKIPPED)

    assert plan.ready_count == actual_ready
    assert plan.conflict_count == actual_conflict
    assert plan.warning_count == actual_warning
    assert plan.skipped_count == actual_skipped
