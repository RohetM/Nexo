"""
Organization Executor
----------------------
Executes an OrganizationPlan by safely moving/renaming media files.

Design invariants:
  - Re-validates source existence, fingerprint, and destination safety BEFORE every file move.
  - Same-filesystem: uses shutil.move() which leverages atomic rename on POSIX.
  - Cross-filesystem: copy2() → verify destination fingerprint → delete source (only on verified success).
  - NEVER deletes source before destination is verified.
  - Writes OrgOperation record BEFORE touching the filesystem (crash recovery marker).
  - Updates operation record to COMPLETED or FAILED AFTER filesystem operation completes.
  - Emits SSE progress events via callback.
  - Supports cancellation via plan.cancel_requested flag (checked between files).
  - Dry-run mode: simulates all validation but performs zero filesystem operations.
"""
import os
import shutil
import asyncio
from pathlib import Path
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import logger
from app.media.fingerprint import FileFingerprinter
from app.models.media import MediaFile, FileStatus
from app.models.organization import (
    CollisionPolicy,
    ConflictType,
    OrgOperation,
    OrgOperationStatus,
    OrganizationPlan,
    OrganizationPlanItem,
    OrganizationPlanStatus,
    PlanItemAction,
    PlanItemStatus,
)
from app.organization.security import (
    OrganizationSecurityError,
    validate_destination_path,
    validate_organization_root,
)


ProgressCallback = Optional[Callable[[Dict[str, Any]], Awaitable[None]]]


class ExecutorError(Exception):
    """Raised when execution cannot proceed."""


class OrganizationExecutor:
    """
    Executes an OrganizationPlan that has been confirmed by the user.
    
    Call execute_plan(plan_id, dry_run=False) to start execution.
    Call execute_plan(plan_id, dry_run=True) to validate without touching the filesystem.
    """

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def execute_plan(
        self,
        plan_id: int,
        dry_run: bool = True,
        progress_callback: ProgressCallback = None,
    ) -> Dict[str, Any]:
        """
        Execute a plan. Returns a summary dict.
        
        Raises ExecutorError if the plan is in an invalid state for execution.
        """
        executable_statuses = [
            OrganizationPlanStatus.AWAITING_CONFIRMATION,
            OrganizationPlanStatus.PLAN_GENERATED,
            OrganizationPlanStatus.PARTIALLY_COMPLETED,
            OrganizationPlanStatus.NOT_READY,
        ]

        if not dry_run:
            now = datetime.now(timezone.utc)
            stmt = (
                update(OrganizationPlan)
                .where(
                    OrganizationPlan.id == plan_id,
                    OrganizationPlan.status.in_(executable_statuses),
                )
                .values(status=OrganizationPlanStatus.EXECUTING, started_at=now)
            )
            res = await self.db.execute(stmt)
            await self.db.commit()
            if res.rowcount == 0:
                plan = await self._load_plan(plan_id)
                raise ExecutorError(
                    f"Plan {plan.id} is not in an executable state (status={plan.status.value})"
                )
            plan = await self._load_plan(plan_id)
        else:
            plan = await self._load_plan(plan_id)
            self._assert_executable(plan)

        org_root = validate_organization_root(plan.organization_root)

        # Load READY and WARNING items
        items_q = select(OrganizationPlanItem).where(
            OrganizationPlanItem.plan_id == plan_id,
            OrganizationPlanItem.status.in_([
                PlanItemStatus.READY,
                PlanItemStatus.WARNING,
            ]),
        )
        items_result = await self.db.execute(items_q)
        items: List[OrganizationPlanItem] = items_result.scalars().all()

        completed = 0
        failed = 0
        skipped = 0
        total = len(items)

        logger.info(
            f"OrganizationExecutor: {'DRY-RUN ' if dry_run else ''}executing plan {plan_id} "
            f"— {total} items"
        )

        for idx, item in enumerate(items):
            # 1. Cancellation check (re-read from DB)
            await self.db.refresh(plan)
            if plan.cancel_requested:
                logger.info(f"Plan {plan_id} cancelled at item {idx}/{total}")
                break

            await self._emit(progress_callback, {
                "type": "progress",
                "plan_id": plan_id,
                "current": idx + 1,
                "total": total,
                "file": item.source_path,
                "dry_run": dry_run,
            })

            result = await self._execute_item(item, org_root, dry_run, plan)

            if result == "completed":
                completed += 1
            elif result == "failed":
                failed += 1
            else:
                skipped += 1

            # Small yield so event loop stays responsive
            await asyncio.sleep(0)

        # Final status
        if not dry_run:
            if failed == 0 and not plan.cancel_requested:
                plan.status = OrganizationPlanStatus.ORGANIZED
            elif failed > 0 and completed > 0:
                plan.status = OrganizationPlanStatus.PARTIALLY_COMPLETED
            elif plan.cancel_requested:
                plan.status = OrganizationPlanStatus.CANCELLED
                plan.cancelled_at = datetime.now(timezone.utc)
            else:
                plan.status = OrganizationPlanStatus.FAILED
            plan.completed_count = completed
            plan.failed_count = failed
            plan.completed_at = datetime.now(timezone.utc)
            await self.db.commit()

        summary = {
            "plan_id": plan_id,
            "dry_run": dry_run,
            "total": total,
            "completed": completed,
            "failed": failed,
            "skipped": skipped,
            "cancelled": plan.cancel_requested,
            "status": plan.status.value if not dry_run else "DRY_RUN",
        }

        await self._emit(progress_callback, {"type": "complete", **summary})
        logger.info(f"OrganizationExecutor: plan {plan_id} finished — {summary}")
        return summary

    # ------------------------------------------------------------------
    # Item-level execution
    # ------------------------------------------------------------------

    async def _execute_item(
        self,
        item: OrganizationPlanItem,
        org_root: Path,
        dry_run: bool,
        plan: OrganizationPlan,
    ) -> str:
        """
        Execute a single plan item. Returns 'completed', 'failed', or 'skipped'.
        """
        source = Path(item.source_path)
        dest_str = item.destination_path

        # ---- SKIP items ----
        if item.action == PlanItemAction.SKIP or not dest_str:
            if not dry_run:
                item.status = PlanItemStatus.SKIPPED
                await self.db.commit()
            return "skipped"

        # ---- Pre-execution re-validation (dry-run and live) ----
        if not source.exists():
            await self._mark_failed(item, "Source file no longer exists", dry_run)
            return "failed"

        # Re-fingerprint source to detect changes since plan generation
        try:
            current_fp = await FileFingerprinter.fingerprint(source)
        except Exception as exc:
            await self._mark_failed(item, f"Cannot fingerprint source: {exc}", dry_run)
            return "failed"

        if item.source_fingerprint and current_fp != item.source_fingerprint:
            await self._mark_failed(
                item,
                f"Source file changed since plan generation "
                f"(expected={item.source_fingerprint[:8]}... got={current_fp[:8]}...)",
                dry_run,
            )
            return "failed"

        # Validate destination (re-validate even if plan already validated it)
        try:
            dest = validate_destination_path(dest_str, org_root)
        except OrganizationSecurityError as exc:
            await self._mark_failed(item, f"Destination security violation: {exc}", dry_run)
            return "failed"

        if dest.exists() and plan.collision_policy == CollisionPolicy.FAIL:
            await self._mark_failed(
                item,
                f"Destination already exists and collision_policy=FAIL: {dest}",
                dry_run,
            )
            return "failed"

        # ---- DRY RUN — no filesystem changes ----
        if dry_run:
            logger.debug(f"[DRY-RUN] Would move: {source} → {dest}")
            return "completed"

        # ---- LIVE EXECUTION ----
        is_cross_fs = _is_cross_filesystem(source, dest)

        # Write the pre-execution operation record (crash recovery marker)
        op = OrgOperation(
            plan_id=plan.id,
            plan_item_id=item.id,
            media_file_id=item.media_file_id,
            source_path=str(source),
            destination_path=str(dest),
            action=item.action.value if hasattr(item.action, 'value') else str(item.action),
            status=OrgOperationStatus.RUNNING,
            source_fingerprint=current_fp,
            is_cross_filesystem=is_cross_fs,
            started_at=datetime.now(timezone.utc),
        )
        self.db.add(op)
        await self.db.commit()
        await self.db.refresh(op)

        # Create destination parent directories
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            await self._finalize_op(op, item, success=False, error=str(exc))
            return "failed"

        # Move or cross-filesystem copy+verify+delete
        try:
            if is_cross_fs:
                success, error = await _cross_filesystem_move(source, dest)
                if success:
                    dest_fp = await FileFingerprinter.fingerprint(dest)
                    op.copy_verified = True
                    op.destination_fingerprint = dest_fp
            else:
                shutil.move(str(source), str(dest))
                dest_fp = await FileFingerprinter.fingerprint(dest)
                op.destination_fingerprint = dest_fp
                success = True
                error = None
        except Exception as exc:
            success = False
            error = str(exc)

        await self._finalize_op(op, item, success=success, error=error)

        if success:
            # Update MediaFile path in DB
            await self._update_media_file_path(item.media_file_id, str(dest))
            return "completed"
        else:
            return "failed"

    async def _finalize_op(
        self,
        op: OrgOperation,
        item: OrganizationPlanItem,
        success: bool,
        error: Optional[str] = None,
    ) -> None:
        """Update operation and item records after filesystem operation."""
        op.status = OrgOperationStatus.COMPLETED if success else OrgOperationStatus.FAILED
        op.completed_at = datetime.now(timezone.utc)
        op.error_message = error
        item.status = PlanItemStatus.COMPLETED if success else PlanItemStatus.FAILED
        item.conflict_message = error if not success else None
        await self.db.commit()

    async def _mark_failed(
        self, item: OrganizationPlanItem, reason: str, dry_run: bool
    ) -> None:
        """Mark a plan item as failed (skipping in dry-run mode)."""
        if not dry_run:
            item.status = PlanItemStatus.FAILED
            item.conflict_message = reason
            await self.db.commit()
        logger.warning(f"Plan item {item.id} failed: {reason}")

    async def _update_media_file_path(self, file_id: int, new_path: str) -> None:
        """Update MediaFile.file_path to the new organized path."""
        result = await self.db.execute(select(MediaFile).where(MediaFile.id == file_id))
        mf = result.scalar_one_or_none()
        if mf:
            mf.file_path = new_path
            mf.scan_status = FileStatus.ORGANIZED
            await self.db.commit()

    async def _load_plan(self, plan_id: int) -> OrganizationPlan:
        result = await self.db.execute(
            select(OrganizationPlan).where(OrganizationPlan.id == plan_id)
        )
        plan = result.scalar_one_or_none()
        if not plan:
            raise ExecutorError(f"Plan {plan_id} not found")
        return plan

    def _assert_executable(self, plan: OrganizationPlan) -> None:
        """Raise ExecutorError if the plan cannot be executed."""
        executable_statuses = {
            OrganizationPlanStatus.AWAITING_CONFIRMATION,
            OrganizationPlanStatus.PLAN_GENERATED,
            OrganizationPlanStatus.PARTIALLY_COMPLETED,  # retry partial failures
            OrganizationPlanStatus.NOT_READY,  # allow dry-run on empty plans
        }
        if plan.status not in executable_statuses:
            raise ExecutorError(
                f"Plan {plan.id} is not in an executable state (status={plan.status.value})"
            )

    async def cancel_plan(self, plan_id: int) -> bool:
        """Request cancellation of an executing plan."""
        plan = await self._load_plan(plan_id)
        if plan.status != OrganizationPlanStatus.EXECUTING:
            return False
        plan.cancel_requested = True
        plan.cancelled_at = datetime.now(timezone.utc)
        await self.db.commit()
        return True

    @staticmethod
    async def _emit(callback: ProgressCallback, data: Dict[str, Any]) -> None:
        if callback:
            try:
                await callback(data)
            except Exception as exc:
                logger.warning(f"Progress callback error: {exc}")


# ------------------------------------------------------------------
# Filesystem utility helpers
# ------------------------------------------------------------------

def _is_cross_filesystem(source: Path, dest: Path) -> bool:
    """Return True if source and destination are on different filesystems."""
    try:
        source_dev = os.stat(str(source)).st_dev
        # Use dest.parent if dest doesn't exist yet
        dest_check = dest.parent if not dest.exists() else dest
        dest_dev = os.stat(str(dest_check)).st_dev
        return source_dev != dest_dev
    except OSError:
        # Conservative: assume cross-filesystem if we can't determine
        return True


async def _cross_filesystem_move(source: Path, dest: Path) -> tuple[bool, Optional[str]]:
    """
    Safely move a file across filesystems:
      1. Copy source → dest (with metadata preservation)
      2. Verify destination fingerprint matches source fingerprint
      3. Delete source ONLY IF copy is verified
    Returns (success, error_message).
    """
    try:
        src_fp = await FileFingerprinter.fingerprint(source)
        shutil.copy2(str(source), str(dest))

        # Verify copy
        if not dest.exists():
            return False, "Destination file does not exist after copy"

        dest_fp = await FileFingerprinter.fingerprint(dest)
        if src_fp != dest_fp:
            # Copy verification failed — remove partial dest and abort
            try:
                dest.unlink(missing_ok=True)
            except Exception:
                pass
            return False, (
                f"Copy verification failed: fingerprint mismatch "
                f"(src={src_fp[:8]}... dst={dest_fp[:8]}...)"
            )

        # Verified — safe to delete source
        source.unlink()
        return True, None

    except Exception as exc:
        # Best-effort cleanup of partial copy
        try:
            if dest.exists():
                dest.unlink(missing_ok=True)
        except Exception:
            pass
        return False, str(exc)
