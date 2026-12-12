"""
Phase 7 Tests: Organization Crash Recovery Service
"""
import pytest
import pytest_asyncio
from pathlib import Path
from datetime import datetime, timezone
from httpx import AsyncClient

from app.models.media import MediaRoot, MediaFile, FileStatus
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
from app.organization.recovery import OrganizationRecoveryService


@pytest_asyncio.fixture
async def recovery_setup(db_session, tmp_path):
    media_dir = tmp_path / "media_rec"
    media_dir.mkdir()
    org_dir = tmp_path / "org_rec"
    org_dir.mkdir()

    root = MediaRoot(name="Rec Root", path=str(media_dir), is_active=True)
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    src = media_dir / "interrupted.mkv"
    src.write_bytes(b"RECOVERY_SOURCE_PAYLOAD" * 200)

    dest = org_dir / "Movies" / "Interrupted (2024)" / "Interrupted (2024).mkv"

    mf = MediaFile(
        media_root_id=root.id,
        file_path=str(src),
        original_path=str(src),
        relative_path="interrupted.mkv",
        filename="interrupted.mkv",
        extension=".mkv",
        file_size=len(src.read_bytes()),
        modified_at=0.0,
        fingerprint="fp_rec_123",
        scan_status=FileStatus.APPROVED,
    )
    db_session.add(mf)
    await db_session.flush()

    plan = OrganizationPlan(
        media_root_id=root.id,
        organization_root=str(org_dir),
        movie_template="Movies/{title} ({year})/{title} ({year}){ext}",
        tv_template="TV/{show}{ext}",
        collision_policy=CollisionPolicy.FAIL,
        status=OrganizationPlanStatus.EXECUTING,
    )
    db_session.add(plan)
    await db_session.flush()

    item = OrganizationPlanItem(
        plan_id=plan.id,
        media_file_id=mf.id,
        source_path=str(src),
        destination_path=str(dest),
        action=PlanItemAction.MOVE,
        status=PlanItemStatus.PENDING,
    )
    db_session.add(item)
    await db_session.flush()

    # Simulate an operation left in RUNNING status when process crashed
    op = OrgOperation(
        plan_id=plan.id,
        plan_item_id=item.id,
        media_file_id=mf.id,
        source_path=str(src),
        destination_path=str(dest),
        action="MOVE",
        status=OrgOperationStatus.RUNNING,
        source_fingerprint="fp_rec_123",
        started_at=datetime.now(timezone.utc),
    )
    db_session.add(op)
    await db_session.commit()
    await db_session.refresh(op)

    return root, plan, item, op, src, dest


@pytest.mark.asyncio
async def test_detect_interrupted_operations(db_session, recovery_setup):
    """Verify that interrupted RUNNING operations are accurately identified."""
    _, plan, _, op, _, _ = recovery_setup

    service = OrganizationRecoveryService(db_session)
    ops = await service.detect_interrupted_operations()

    assert len(ops) == 1
    assert ops[0].id == op.id
    assert ops[0].status == OrgOperationStatus.RUNNING

    summary = await service.get_recovery_summary()
    assert summary["interrupted_count"] == 1
    assert plan.id in summary["affected_plans"]
    assert summary["recovery_status"] == "PENDING_ACTION"


@pytest.mark.asyncio
async def test_recovery_does_not_move_files(db_session, recovery_setup):
    """
    Recovery MUST NOT touch or delete files.
    It marks operations as FAILED with 'Process crash detected'.
    """
    _, plan, item, op, src, dest = recovery_setup

    assert src.exists()
    assert not dest.exists()

    service = OrganizationRecoveryService(db_session)
    result = await service.mark_interrupted_operations_failed()

    assert result["recovered_count"] == 1
    assert plan.id in result["affected_plans"]

    # Filesystem MUST remain completely unchanged
    assert src.exists()
    assert not dest.exists()

    # Operation must be marked FAILED with explanation
    await db_session.refresh(op)
    assert op.status == OrgOperationStatus.FAILED
    assert "Process crash detected" in op.error_message

    # Plan should be transitioned from EXECUTING to FAILED (since 0 items completed)
    await db_session.refresh(plan)
    assert plan.status == OrganizationPlanStatus.FAILED


@pytest.mark.asyncio
async def test_recovery_no_interrupted_ops(db_session):
    """Clean database should return 0 interrupted operations."""
    service = OrganizationRecoveryService(db_session)
    ops = await service.detect_interrupted_operations()
    assert len(ops) == 0

    summary = await service.get_recovery_summary()
    assert summary["interrupted_count"] == 0
    assert summary["recovery_status"] == "CLEAN"


@pytest.mark.asyncio
async def test_recovery_api_endpoints(client: AsyncClient, recovery_setup):
    """Test GET /api/organization/recovery and POST /api/organization/recovery/resolve."""
    resp = await client.get("/api/organization/recovery")
    assert resp.status_code == 200
    data = resp.json()
    assert data["interrupted_count"] == 1
    assert data["recovery_status"] == "PENDING_ACTION"

    resolve_resp = await client.post("/api/organization/recovery/resolve")
    assert resolve_resp.status_code == 200
    resolve_data = resolve_resp.json()
    assert resolve_data["recovered_count"] == 1

    # Second check should now be clean
    resp2 = await client.get("/api/organization/recovery")
    assert resp2.status_code == 200
    assert resp2.json()["interrupted_count"] == 0
    assert resp2.json()["recovery_status"] == "CLEAN"


@pytest.mark.asyncio
async def test_recovery_transitions_warning_items_to_failed(db_session, recovery_setup):
    """Verify that items in WARNING status are transitioned to FAILED by recovery."""
    _, plan, item, op, _, _ = recovery_setup

    # Transition item status to WARNING to simulate a warning item being executed
    item.status = PlanItemStatus.WARNING
    await db_session.commit()

    service = OrganizationRecoveryService(db_session)
    result = await service.mark_interrupted_operations_failed()

    assert result["recovered_count"] == 1

    # Verify item status transitioned to FAILED
    await db_session.refresh(item)
    assert item.status == PlanItemStatus.FAILED
    assert "Process crash detected" in item.conflict_message
