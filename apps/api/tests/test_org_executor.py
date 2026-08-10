"""
Phase 7 Tests: Organization Executor
"""
import shutil
import pytest
import pytest_asyncio
from pathlib import Path
from datetime import datetime, timezone

from app.models.media import MediaFile, FileStatus
from app.models.job import IdentificationResult
from app.models.review import ReviewItem, ReviewStatus
from app.models.organization import (
    CollisionPolicy,
    OrgOperationStatus,
    OrganizationPlan,
    OrganizationPlanItem,
    OrganizationPlanStatus,
    PlanItemAction,
    PlanItemStatus,
)
from app.organization.executor import OrganizationExecutor, ExecutorError


async def _create_approved_file_with_plan_item(
    db_session,
    root,
    src_path: Path,
    org_root: Path,
    plan: OrganizationPlan,
    title: str = "Test Movie",
    year: int = 2020,
    fingerprint: str = "fp_test",
):
    """Helper: create an APPROVED MediaFile and a READY OrganizationPlanItem."""
    mf = MediaFile(
        media_root_id=root.id,
        file_path=str(src_path),
        original_path=str(src_path),
        relative_path=src_path.name,
        filename=src_path.name,
        extension=".mkv",
        file_size=src_path.stat().st_size if src_path.exists() else 0,
        modified_at=0.0,
        fingerprint=fingerprint,
        scan_status=FileStatus.APPROVED,
    )
    db_session.add(mf)
    await db_session.flush()

    dest = org_root / "Movies" / f"{title} ({year})" / f"{title} ({year}).mkv"

    item = OrganizationPlanItem(
        plan_id=plan.id,
        media_file_id=mf.id,
        source_path=str(src_path),
        destination_path=str(dest),
        action=PlanItemAction.MOVE,
        status=PlanItemStatus.READY,
        source_fingerprint=fingerprint,
        source_size_bytes=src_path.stat().st_size if src_path.exists() else 0,
        media_title=title,
        media_type="MOVIE",
        media_year=year,
    )
    db_session.add(item)
    await db_session.commit()
    await db_session.refresh(mf)
    await db_session.refresh(item)
    return mf, item


@pytest_asyncio.fixture
async def setup_basics(db_session, tmp_path):
    from app.models.media import MediaRoot

    td = tmp_path / "media"
    td.mkdir()
    org = tmp_path / "Organized"
    org.mkdir()

    root = MediaRoot(name="Test Root", path=str(td), is_active=True)
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    plan = OrganizationPlan(
        media_root_id=root.id,
        organization_root=str(org),
        movie_template="Movies/{title} ({year})/{title} ({year}){ext}",
        tv_template="TV Shows/{show}{ext}",
        collision_policy=CollisionPolicy.FAIL,
        status=OrganizationPlanStatus.AWAITING_CONFIRMATION,
    )
    db_session.add(plan)
    await db_session.commit()
    await db_session.refresh(plan)
    return root, org, plan


# ---- Dry-run: zero filesystem changes ----

@pytest.mark.asyncio
async def test_dry_run_does_not_move_files(db_session, setup_basics, tmp_path):
    root, org, plan = setup_basics

    src = tmp_path / "media" / "dry_movie.mkv"
    src.write_bytes(b"A" * 4096)

    from app.media.fingerprint import FileFingerprinter
    fp = await FileFingerprinter.fingerprint(src)

    mf, item = await _create_approved_file_with_plan_item(
        db_session, root, src, org, plan, fingerprint=fp
    )

    executor = OrganizationExecutor(db_session)
    summary = await executor.execute_plan(plan.id, dry_run=True)

    assert summary["dry_run"] is True
    assert summary["completed"] > 0
    # Source file must still be at original location
    assert src.exists()
    # Destination must NOT have been created
    dest = Path(item.destination_path)
    assert not dest.exists()


# ---- Successful live move (same-filesystem) ----

@pytest.mark.asyncio
async def test_successful_same_filesystem_move(db_session, setup_basics, tmp_path):
    root, org, plan = setup_basics

    src = tmp_path / "media" / "move_me.mkv"
    src.write_bytes(b"B" * 8192)

    from app.media.fingerprint import FileFingerprinter
    fp = await FileFingerprinter.fingerprint(src)

    mf, item = await _create_approved_file_with_plan_item(
        db_session, root, src, org, plan, fingerprint=fp, title="Moved Movie", year=2023
    )

    executor = OrganizationExecutor(db_session)
    summary = await executor.execute_plan(plan.id, dry_run=False)

    assert summary["completed"] == 1
    assert summary["failed"] == 0

    # Source should be gone, dest should exist
    assert not src.exists()
    dest = Path(item.destination_path)
    assert dest.exists()

    # MediaFile path should be updated in DB
    await db_session.refresh(mf)
    assert mf.file_path == str(dest)
    assert mf.scan_status == FileStatus.ORGANIZED


# ---- Pre-flight: source missing before execution ----

@pytest.mark.asyncio
async def test_source_missing_before_execution(db_session, setup_basics, tmp_path):
    root, org, plan = setup_basics

    ghost_path = tmp_path / "media" / "ghost.mkv"
    # Don't create the file

    item = OrganizationPlanItem(
        plan_id=plan.id,
        media_file_id=1,  # Dummy — won't be used
        source_path=str(ghost_path),
        destination_path=str(org / "Movies" / "Ghost (2020)" / "Ghost (2020).mkv"),
        action=PlanItemAction.MOVE,
        status=PlanItemStatus.READY,
        source_fingerprint=None,
    )
    db_session.add(item)
    await db_session.commit()

    executor = OrganizationExecutor(db_session)
    summary = await executor.execute_plan(plan.id, dry_run=False)

    # Should fail gracefully — not crash
    assert summary["failed"] >= 1


# ---- Plan not executable in wrong state ----

@pytest.mark.asyncio
async def test_plan_not_executable_in_organized_state(db_session, setup_basics):
    root, org, plan = setup_basics
    plan.status = OrganizationPlanStatus.ORGANIZED
    await db_session.commit()

    executor = OrganizationExecutor(db_session)
    with pytest.raises(ExecutorError, match="not in an executable state"):
        await executor.execute_plan(plan.id, dry_run=False)


# ---- Cancellation ----

@pytest.mark.asyncio
async def test_cancel_plan(db_session, setup_basics):
    root, org, plan = setup_basics
    plan.status = OrganizationPlanStatus.EXECUTING
    await db_session.commit()

    executor = OrganizationExecutor(db_session)
    result = await executor.cancel_plan(plan.id)
    assert result is True

    await db_session.refresh(plan)
    assert plan.cancel_requested is True


# ---- Fingerprint mismatch prevents execution ----

@pytest.mark.asyncio
async def test_fingerprint_mismatch_causes_failure(db_session, setup_basics, tmp_path):
    """If source fingerprint doesn't match recorded fingerprint, item must fail."""
    root, org, plan = setup_basics

    src = tmp_path / "media" / "tampered.mkv"
    src.write_bytes(b"C" * 1024)

    item = OrganizationPlanItem(
        plan_id=plan.id,
        media_file_id=1,
        source_path=str(src),
        destination_path=str(org / "Movies" / "Tampered (2020)" / "Tampered (2020).mkv"),
        action=PlanItemAction.MOVE,
        status=PlanItemStatus.READY,
        source_fingerprint="STALE_FINGERPRINT_THAT_WONT_MATCH",  # Wrong fingerprint
    )
    db_session.add(item)
    await db_session.commit()

    executor = OrganizationExecutor(db_session)
    summary = await executor.execute_plan(plan.id, dry_run=False)

    # Should fail because fingerprint changed
    assert summary["failed"] >= 1
    # Source must NOT have been moved
    assert src.exists()


# ---- Skip items are not moved ----

@pytest.mark.asyncio
async def test_skip_items_are_not_moved(db_session, setup_basics, tmp_path):
    root, org, plan = setup_basics

    src = tmp_path / "media" / "skip_me.mkv"
    src.write_bytes(b"D" * 512)

    item = OrganizationPlanItem(
        plan_id=plan.id,
        media_file_id=1,
        source_path=str(src),
        destination_path=str(org / "Movies" / "Skip (2020)" / "Skip (2020).mkv"),
        action=PlanItemAction.SKIP,
        status=PlanItemStatus.READY,
    )
    db_session.add(item)
    await db_session.commit()

    executor = OrganizationExecutor(db_session)
    summary = await executor.execute_plan(plan.id, dry_run=False)

    assert summary["skipped"] >= 1
    assert src.exists()  # Source untouched


# ---- Cross-Filesystem Safety Invariant Tests ----

@pytest.mark.asyncio
async def test_cross_filesystem_move_success(db_session, setup_basics, tmp_path, monkeypatch):
    """Verify successful cross-filesystem copy -> verify -> source deletion."""
    root, org, plan = setup_basics
    src = tmp_path / "media" / "cross_fs_movie.mkv"
    src.write_bytes(b"CROSS_FS_CONTENT" * 500)

    from app.media.fingerprint import FileFingerprinter
    fp = await FileFingerprinter.fingerprint(src)

    mf, item = await _create_approved_file_with_plan_item(
        db_session, root, src, org, plan, fingerprint=fp, title="Cross FS Movie", year=2024
    )

    # Force cross-filesystem branch
    import app.organization.executor as executor_mod
    monkeypatch.setattr(executor_mod, "_is_cross_filesystem", lambda s, d: True)

    executor = OrganizationExecutor(db_session)
    summary = await executor.execute_plan(plan.id, dry_run=False)

    assert summary["completed"] == 1
    assert summary["failed"] == 0

    dest = Path(item.destination_path)
    assert dest.exists()
    assert not src.exists()

    # Destination fingerprint must match
    dest_fp = await FileFingerprinter.fingerprint(dest)
    assert dest_fp == fp

    # Verify operation audit record
    from sqlalchemy import select
    from app.models.organization import OrgOperation
    res = await db_session.execute(select(OrgOperation).where(OrgOperation.plan_item_id == item.id))
    op = res.scalar_one()
    assert op.is_cross_filesystem is True
    assert op.copy_verified is True
    assert op.status == OrgOperationStatus.COMPLETED


@pytest.mark.asyncio
async def test_cross_filesystem_move_dest_fp_mismatch(db_session, setup_basics, tmp_path, monkeypatch):
    """If destination fingerprint mismatches, source must NEVER be deleted and partial dest cleaned."""
    root, org, plan = setup_basics
    src = tmp_path / "media" / "mismatch_movie.mkv"
    src.write_bytes(b"ORIGINAL_PAYLOAD" * 300)

    from app.media.fingerprint import FileFingerprinter
    fp = await FileFingerprinter.fingerprint(src)

    mf, item = await _create_approved_file_with_plan_item(
        db_session, root, src, org, plan, fingerprint=fp, title="Mismatch Movie", year=2024
    )

    import app.organization.executor as executor_mod
    monkeypatch.setattr(executor_mod, "_is_cross_filesystem", lambda s, d: True)

    # Simulate corruption by corrupting the dest file during copy
    orig_copy2 = shutil.copy2
    def corrupting_copy2(s, d):
        orig_copy2(s, d)
        with open(d, "wb") as f:
            f.write(b"CORRUPTED_DIFFERENT_CONTENT" * 100)

    monkeypatch.setattr(shutil, "copy2", corrupting_copy2)

    executor = OrganizationExecutor(db_session)
    summary = await executor.execute_plan(plan.id, dry_run=False)

    assert summary["failed"] == 1
    # CRITICAL INVARIANT: Source must remain untouched!
    assert src.exists()
    # Corrupted destination must be cleaned up / unlinked
    dest = Path(item.destination_path)
    assert not dest.exists()


@pytest.mark.asyncio
async def test_cross_filesystem_copy_failure(db_session, setup_basics, tmp_path, monkeypatch):
    """If copy2 raises an exception, source must survive untouched."""
    root, org, plan = setup_basics
    src = tmp_path / "media" / "copy_fail_movie.mkv"
    src.write_bytes(b"SAFE_CONTENT" * 200)

    from app.media.fingerprint import FileFingerprinter
    fp = await FileFingerprinter.fingerprint(src)

    mf, item = await _create_approved_file_with_plan_item(
        db_session, root, src, org, plan, fingerprint=fp, title="Copy Fail Movie", year=2024
    )

    import app.organization.executor as executor_mod
    monkeypatch.setattr(executor_mod, "_is_cross_filesystem", lambda s, d: True)

    def failing_copy2(s, d):
        raise PermissionError("Permission denied during cross-device copy")

    monkeypatch.setattr(shutil, "copy2", failing_copy2)

    executor = OrganizationExecutor(db_session)
    summary = await executor.execute_plan(plan.id, dry_run=False)

    assert summary["failed"] == 1
    # Source MUST still exist
    assert src.exists()


@pytest.mark.asyncio
async def test_cross_filesystem_dest_missing_after_copy(db_session, setup_basics, tmp_path, monkeypatch):
    """If destination does not exist after copy returns, source must not be deleted."""
    root, org, plan = setup_basics
    src = tmp_path / "media" / "dest_missing.mkv"
    src.write_bytes(b"SAFE_CONTENT_2" * 200)

    from app.media.fingerprint import FileFingerprinter
    fp = await FileFingerprinter.fingerprint(src)

    mf, item = await _create_approved_file_with_plan_item(
        db_session, root, src, org, plan, fingerprint=fp, title="Dest Missing Movie", year=2024
    )

    import app.organization.executor as executor_mod
    monkeypatch.setattr(executor_mod, "_is_cross_filesystem", lambda s, d: True)

    # No-op copy so dest doesn't exist
    monkeypatch.setattr(shutil, "copy2", lambda s, d: None)

    executor = OrganizationExecutor(db_session)
    summary = await executor.execute_plan(plan.id, dry_run=False)

    assert summary["failed"] == 1
    assert src.exists()


@pytest.mark.asyncio
async def test_cross_filesystem_source_never_deleted_before_verified(db_session, setup_basics, tmp_path, monkeypatch):
    """Prove that source deletion cannot happen unless destination exists AND fingerprints match."""
    root, org, plan = setup_basics
    src = tmp_path / "media" / "atomic_check.mkv"
    src.write_bytes(b"ATOMIC_VERIFIED_DATA" * 400)

    from app.media.fingerprint import FileFingerprinter
    fp = await FileFingerprinter.fingerprint(src)

    mf, item = await _create_approved_file_with_plan_item(
        db_session, root, src, org, plan, fingerprint=fp, title="Atomic Movie", year=2024
    )

    import app.organization.executor as executor_mod
    monkeypatch.setattr(executor_mod, "_is_cross_filesystem", lambda s, d: True)

    dest = Path(item.destination_path)
    unlink_called = False
    verified_state_at_unlink = False

    orig_unlink = Path.unlink

    def monitored_unlink(self, *args, **kwargs):
        nonlocal unlink_called, verified_state_at_unlink
        if str(self) == str(src):
            unlink_called = True
            # Destination must exist and have content matching source
            if dest.exists():
                with open(dest, "rb") as df, open(src, "rb") as sf:
                    verified_state_at_unlink = (df.read() == sf.read())
        orig_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", monitored_unlink)

    executor = OrganizationExecutor(db_session)
    summary = await executor.execute_plan(plan.id, dry_run=False)

    assert summary["completed"] == 1
    assert unlink_called is True
    assert verified_state_at_unlink is True
    assert not src.exists()
    assert dest.exists()

