"""
Phase 7 Tests: Concurrent Organization Plan Execution Protection
"""
import asyncio
import pytest
import pytest_asyncio
from pathlib import Path
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

import app.models
from app.models.base import Base
from app.models.media import MediaRoot, MediaFile, FileStatus
from app.models.organization import (
    CollisionPolicy,
    OrganizationPlan,
    OrganizationPlanItem,
    OrganizationPlanStatus,
    PlanItemAction,
    PlanItemStatus,
)
from app.organization.executor import OrganizationExecutor, ExecutorError


@pytest_asyncio.fixture
async def concurrent_env(tmp_path):
    db_file = tmp_path / "concurrent.db"
    db_url = f"sqlite+aiosqlite:///{db_file}"
    engine = create_async_engine(db_url, connect_args={"check_same_thread": False})

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    media_dir = tmp_path / "media_concurrent"
    media_dir.mkdir()
    org_dir = tmp_path / "org_concurrent"
    org_dir.mkdir()

    src = media_dir / "conc_movie.mkv"
    src.write_bytes(b"CONCURRENT_TEST_CONTENT" * 100)

    from app.media.fingerprint import FileFingerprinter
    fp = await FileFingerprinter.fingerprint(src)

    async with session_maker() as session:
        root = MediaRoot(name="Concurrent Root", path=str(media_dir), is_active=True)
        session.add(root)
        await session.flush()

        mf = MediaFile(
            media_root_id=root.id,
            file_path=str(src),
            original_path=str(src),
            relative_path="conc_movie.mkv",
            filename="conc_movie.mkv",
            extension=".mkv",
            file_size=len(src.read_bytes()),
            modified_at=0.0,
            fingerprint=fp,
            scan_status=FileStatus.APPROVED,
        )
        session.add(mf)
        await session.flush()

        plan = OrganizationPlan(
            media_root_id=root.id,
            organization_root=str(org_dir),
            movie_template="Movies/{title} ({year})/{title} ({year}){ext}",
            tv_template="TV/{show}{ext}",
            collision_policy=CollisionPolicy.FAIL,
            status=OrganizationPlanStatus.AWAITING_CONFIRMATION,
        )
        session.add(plan)
        await session.flush()

        item = OrganizationPlanItem(
            plan_id=plan.id,
            media_file_id=mf.id,
            source_path=str(src),
            destination_path=str(org_dir / "Movies" / "Conc Movie (2024)" / "Conc Movie (2024).mkv"),
            action=PlanItemAction.MOVE,
            status=PlanItemStatus.READY,
            source_fingerprint=fp,
            source_size_bytes=len(src.read_bytes()),
            media_title="Conc Movie",
            media_type="MOVIE",
            media_year=2024,
        )
        session.add(item)
        await session.commit()
        plan_id = plan.id

    yield session_maker, plan_id, src, org_dir

    await engine.dispose()


@pytest.mark.asyncio
async def test_concurrent_plan_execution_atomic_rejection(concurrent_env):
    """
    Two simultaneous calls to execute_plan on the same plan:
    Exactly one must acquire the plan and succeed, and the second must be rejected with ExecutorError.
    """
    session_maker, plan_id, src, org_dir = concurrent_env

    results = []
    errors = []

    async def worker():
        async with session_maker() as session:
            executor = OrganizationExecutor(session)
            try:
                res = await executor.execute_plan(plan_id, dry_run=False)
                results.append(res)
            except ExecutorError as e:
                errors.append(e)

    # Launch both workers concurrently
    await asyncio.gather(worker(), worker(), return_exceptions=False)

    assert len(results) == 1, f"Exactly one execution must succeed, got {len(results)}"
    assert len(errors) == 1, f"The competing execution must be rejected, got {len(errors)}"
    assert "not in an executable state" in str(errors[0]) or "status=" in str(errors[0])
