"""
Phase 7 Tests: Organization Rollback Engine
"""
import pytest
import pytest_asyncio
from pathlib import Path
from datetime import datetime, timezone

from app.models.media import MediaFile, FileStatus
from app.models.organization import (
    CollisionPolicy,
    OrgOperation,
    OrgOperationStatus,
    OrganizationPlan,
    OrganizationPlanItem,
    OrganizationPlanStatus,
    PlanItemAction,
    PlanItemStatus,
)
from app.organization.rollback import (
    OrganizationRollbackEngine,
    RollbackBlockedError,
    RollbackError,
)


@pytest_asyncio.fixture
async def basics(db_session, tmp_path):
    from app.models.media import MediaRoot

    td = tmp_path / "media"
    td.mkdir()
    org = tmp_path / "Organized"
    org.mkdir()

    root = MediaRoot(name="RB Root", path=str(td), is_active=True)
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    plan = OrganizationPlan(
        media_root_id=root.id,
        organization_root=str(org),
        movie_template="Movies/{title} ({year}){ext}",
        tv_template="TV/{show}{ext}",
        collision_policy=CollisionPolicy.FAIL,
        status=OrganizationPlanStatus.ORGANIZED,
    )
    db_session.add(plan)
    await db_session.commit()
    await db_session.refresh(plan)
    return root, org, plan


async def _make_op(
    db_session,
    plan,
    src: Path,
    dest: Path,
    mf_id: int = 1,
    item_id: int = 1,
    src_fp: str = "fp_src",
    dest_fp: str = "fp_dest",
    status: OrgOperationStatus = OrgOperationStatus.COMPLETED,
):
    op = OrgOperation(
        plan_id=plan.id,
        plan_item_id=item_id,
        media_file_id=mf_id,
        source_path=str(src),
        destination_path=str(dest),
        action="MOVE",
        status=status,
        source_fingerprint=src_fp,
        destination_fingerprint=dest_fp,
        started_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc),
    )
    db_session.add(op)
    await db_session.commit()
    await db_session.refresh(op)
    return op


# ---- Successful rollback ----

@pytest.mark.asyncio
async def test_successful_rollback(db_session, basics, tmp_path):
    root, org, plan = basics

    src = tmp_path / "media" / "original.mkv"
    src.parent.mkdir(parents=True, exist_ok=True)

    # Simulate: file was moved to dest
    dest_dir = org / "Movies" / "Test (2020)"
    dest_dir.mkdir(parents=True)
    dest = dest_dir / "Test (2020).mkv"
    dest.write_bytes(b"CONTENT" * 100)

    from app.media.fingerprint import FileFingerprinter
    dest_fp = await FileFingerprinter.fingerprint(dest)

    op = await _make_op(db_session, plan, src, dest, dest_fp=dest_fp)

    engine = OrganizationRollbackEngine(db_session)
    result = await engine.rollback_operation(op.id)

    assert result["success"] is True
    assert result["blocked"] is False

    # File should now be back at source
    assert src.exists()
    assert not dest.exists()

    await db_session.refresh(op)
    assert op.status == OrgOperationStatus.ROLLED_BACK


# ---- Rollback blocked: destination no longer exists ----

@pytest.mark.asyncio
async def test_rollback_blocked_destination_missing(db_session, basics, tmp_path):
    root, org, plan = basics

    src = tmp_path / "media" / "missing_dest.mkv"
    dest = org / "Movies" / "Missing (2020)" / "Missing (2020).mkv"
    # Dest does NOT exist

    op = await _make_op(db_session, plan, src, dest, dest_fp="some_fp")

    engine = OrganizationRollbackEngine(db_session)
    result = await engine.rollback_operation(op.id)

    assert result["success"] is False
    assert result["blocked"] is True
    assert "no longer exists" in result["reason"].lower()


# ---- Rollback blocked: destination fingerprint changed ----

@pytest.mark.asyncio
async def test_rollback_blocked_destination_changed(db_session, basics, tmp_path):
    """If destination file was modified after organization, rollback must be blocked."""
    root, org, plan = basics

    src = tmp_path / "media" / "changed.mkv"
    dest_dir = org / "Movies" / "Changed (2021)"
    dest_dir.mkdir(parents=True)
    dest = dest_dir / "Changed (2021).mkv"

    # Original content at organize time
    dest.write_bytes(b"ORIGINAL" * 100)
    from app.media.fingerprint import FileFingerprinter
    original_fp = await FileFingerprinter.fingerprint(dest)

    op = await _make_op(db_session, plan, src, dest, dest_fp=original_fp)

    # Now modify the destination file to simulate change
    dest.write_bytes(b"MODIFIED_CONTENT" * 200)

    engine = OrganizationRollbackEngine(db_session)
    result = await engine.rollback_operation(op.id)

    assert result["success"] is False
    assert result["blocked"] is True
    assert "changed" in result["reason"].lower() or "mismatch" in result["reason"].lower()


# ---- Rollback blocked: source path occupied ----

@pytest.mark.asyncio
async def test_rollback_blocked_source_occupied(db_session, basics, tmp_path):
    """If a different file exists at the original source path, rollback must be blocked."""
    root, org, plan = basics

    # A different file exists where the original would be restored
    src = tmp_path / "media" / "occupied.mkv"
    src.write_bytes(b"DIFFERENT_FILE_OCCUPYING_ORIGINAL_PATH" * 10)

    dest_dir = org / "Movies" / "Occupied (2022)"
    dest_dir.mkdir(parents=True)
    dest = dest_dir / "Occupied (2022).mkv"
    dest.write_bytes(b"ORGANIZED_CONTENT" * 50)

    from app.media.fingerprint import FileFingerprinter
    dest_fp = await FileFingerprinter.fingerprint(dest)
    src_fp = "ORIGINAL_FP_THAT_DOESNT_MATCH_CURRENT_OCCUPANT"

    op = await _make_op(db_session, plan, src, dest, src_fp=src_fp, dest_fp=dest_fp)

    engine = OrganizationRollbackEngine(db_session)
    result = await engine.rollback_operation(op.id)

    assert result["success"] is False
    assert result["blocked"] is True


# ---- Cannot rollback non-COMPLETED operation ----

@pytest.mark.asyncio
async def test_rollback_non_completed_op_raises(db_session, basics, tmp_path):
    root, org, plan = basics

    op = await _make_op(
        db_session, plan,
        tmp_path / "s.mkv",
        org / "d.mkv",
        status=OrgOperationStatus.FAILED,
    )

    engine = OrganizationRollbackEngine(db_session)
    with pytest.raises(RollbackError, match="only COMPLETED operations"):
        await engine.rollback_operation(op.id)


# ---- Plan rollback: wrong plan status ----

@pytest.mark.asyncio
async def test_plan_rollback_wrong_status_raises(db_session, basics):
    root, org, plan = basics
    plan.status = OrganizationPlanStatus.EXECUTING
    await db_session.commit()

    engine = OrganizationRollbackEngine(db_session)
    with pytest.raises(RollbackError, match="cannot be rolled back"):
        await engine.rollback_plan(plan.id)


# ---- Plan rollback: no operations returns 0 succeeded ----

@pytest.mark.asyncio
async def test_plan_rollback_no_ops_returns_zero(db_session, basics):
    root, org, plan = basics

    engine = OrganizationRollbackEngine(db_session)
    result = await engine.rollback_plan(plan.id)
    assert result["total_operations"] == 0
    assert result["succeeded"] == 0
    assert result["blocked"] == 0


# ---- Rollback self healing test ----

@pytest.mark.asyncio
async def test_rollback_self_healing_already_at_source(db_session, basics, tmp_path):
    """If the file is already back at the source path, rollback should succeed (self-heal)."""
    root, org, plan = basics

    src = tmp_path / "media" / "self_heal.mkv"
    src.parent.mkdir(parents=True, exist_ok=True)
    src.write_bytes(b"CONTENT" * 100)

    from app.media.fingerprint import FileFingerprinter
    src_fp = await FileFingerprinter.fingerprint(src)

    # Organized destination path does NOT exist (simulating it was already moved/deleted)
    dest = org / "Movies" / "SelfHeal (2020)" / "SelfHeal (2020).mkv"

    op = await _make_op(db_session, plan, src, dest, src_fp=src_fp, dest_fp="dest_fp")

    engine = OrganizationRollbackEngine(db_session)
    result = await engine.rollback_operation(op.id)

    # Rollback should succeed because the correct file is already back at source
    assert result["success"] is True
    assert result["blocked"] is False

    await db_session.refresh(op)
    assert op.status == OrgOperationStatus.ROLLED_BACK
