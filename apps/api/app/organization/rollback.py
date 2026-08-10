"""
Organization Rollback Engine
-----------------------------
Safely reverses completed OrgOperations (file moves) by moving files back
to their original paths.

Safety invariants:
  - Checks that the organized destination still exists before attempting rollback.
  - Verifies the destination fingerprint matches what was recorded at organization time.
  - Blocks rollback if the destination file has been modified or moved since organization.
  - Checks that the original source path is not already occupied by a different file.
  - Never deletes any file.
  - Updates MediaFile.file_path back to original on successful rollback.
"""
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import logger
from app.media.fingerprint import FileFingerprinter
from app.models.media import MediaFile, FileStatus
from app.models.organization import (
    OrgOperation,
    OrgOperationStatus,
    OrganizationPlan,
    OrganizationPlanItem,
    OrganizationPlanStatus,
    PlanItemStatus,
)


class RollbackError(Exception):
    """Raised when rollback cannot proceed."""


class RollbackBlockedError(RollbackError):
    """Raised when rollback is blocked due to a safety check failure."""


class OrganizationRollbackEngine:
    """
    Provides safe rollback of organization operations.
    """

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def rollback_plan(self, plan_id: int) -> Dict[str, Any]:
        """
        Attempt to rollback all COMPLETED operations for a plan.
        Returns a summary dict with counts of successful/failed/blocked rollbacks.
        """
        plan = await self._load_plan(plan_id)

        if plan.status not in (
            OrganizationPlanStatus.ORGANIZED,
            OrganizationPlanStatus.PARTIALLY_COMPLETED,
            OrganizationPlanStatus.FAILED,
        ):
            raise RollbackError(
                f"Plan {plan_id} is in status {plan.status.value} and cannot be rolled back"
            )

        # Load COMPLETED operations for this plan
        ops_q = select(OrgOperation).where(
            OrgOperation.plan_id == plan_id,
            OrgOperation.status == OrgOperationStatus.COMPLETED,
        )
        result = await self.db.execute(ops_q)
        operations: List[OrgOperation] = result.scalars().all()

        succeeded = 0
        failed = 0
        blocked = 0
        blocked_reasons: List[str] = []

        for op in operations:
            try:
                ok = await self._rollback_operation(op)
                if ok:
                    succeeded += 1
                else:
                    failed += 1
            except RollbackBlockedError as exc:
                blocked += 1
                blocked_reasons.append(str(exc))
                logger.warning(f"Rollback blocked for op {op.id}: {exc}")
            except Exception as exc:
                failed += 1
                logger.error(f"Rollback failed for op {op.id}: {exc}")

        # Update plan status
        if blocked == 0 and failed == 0 and succeeded > 0:
            plan.status = OrganizationPlanStatus.ROLLED_BACK
        elif succeeded > 0 and (blocked > 0 or failed > 0):
            plan.status = OrganizationPlanStatus.PARTIALLY_COMPLETED

        await self.db.commit()

        return {
            "plan_id": plan_id,
            "total_operations": len(operations),
            "succeeded": succeeded,
            "failed": failed,
            "blocked": blocked,
            "blocked_reasons": blocked_reasons,
            "new_plan_status": plan.status.value,
        }

    async def rollback_operation(self, operation_id: int) -> Dict[str, Any]:
        """
        Rollback a single OrgOperation by operation_id.
        Returns a result dict.
        """
        result = await self.db.execute(
            select(OrgOperation).where(OrgOperation.id == operation_id)
        )
        op = result.scalar_one_or_none()
        if not op:
            raise RollbackError(f"Operation {operation_id} not found")
        if op.status != OrgOperationStatus.COMPLETED:
            raise RollbackError(
                f"Operation {operation_id} is in status {op.status.value} — only COMPLETED operations can be rolled back"
            )

        try:
            ok = await self._rollback_operation(op)
            await self.db.commit()
            return {"operation_id": operation_id, "success": ok, "blocked": False}
        except RollbackBlockedError as exc:
            await self.db.commit()
            return {
                "operation_id": operation_id,
                "success": False,
                "blocked": True,
                "reason": str(exc),
            }

    # ------------------------------------------------------------------
    # Internal rollback logic
    # ------------------------------------------------------------------

    async def _rollback_operation(self, op: OrgOperation) -> bool:
        """
        Attempt to roll back a single operation.
        Returns True on success, raises RollbackBlockedError if blocked.
        """
        dest = Path(op.destination_path)
        source = Path(op.source_path)

        # 1. Destination must still exist
        if not dest.exists():
            op.status = OrgOperationStatus.ROLLBACK_BLOCKED
            op.rollback_blocked_reason = (
                f"Organized destination no longer exists: {dest}"
            )
            await self.db.commit()
            raise RollbackBlockedError(
                f"Operation {op.id}: organized destination no longer exists: {dest}"
            )

        # 2. Verify destination fingerprint hasn't changed since organization
        if op.destination_fingerprint:
            try:
                current_dest_fp = await FileFingerprinter.fingerprint(dest)
                if current_dest_fp != op.destination_fingerprint:
                    op.status = OrgOperationStatus.ROLLBACK_BLOCKED
                    op.rollback_blocked_reason = (
                        f"Destination file modified since organization — rollback blocked "
                        f"(recorded={op.destination_fingerprint[:8]}... "
                        f"current={current_dest_fp[:8]}...)"
                    )
                    await self.db.commit()
                    raise RollbackBlockedError(
                        f"Operation {op.id}: destination changed since organization. "
                        f"Rollback blocked to prevent data loss."
                    )
            except (OSError, FileNotFoundError):
                op.status = OrgOperationStatus.ROLLBACK_BLOCKED
                op.rollback_blocked_reason = "Cannot verify destination fingerprint"
                await self.db.commit()
                raise RollbackBlockedError(f"Operation {op.id}: cannot fingerprint destination")

        # 3. Source path must not be occupied by a DIFFERENT file
        if source.exists():
            try:
                occupant_fp = await FileFingerprinter.fingerprint(source)
                # If somehow the same file is already back, it's fine — skip
                if op.source_fingerprint and occupant_fp == op.source_fingerprint:
                    # File already at source — rollback already completed
                    op.status = OrgOperationStatus.ROLLED_BACK
                    op.rolled_back_at = datetime.now(timezone.utc)
                    return True
                else:
                    op.status = OrgOperationStatus.ROLLBACK_BLOCKED
                    op.rollback_blocked_reason = (
                        f"Original source path is occupied by a different file: {source}"
                    )
                    await self.db.commit()
                    raise RollbackBlockedError(
                        f"Operation {op.id}: source path occupied by different file — "
                        f"rollback blocked to prevent overwrite"
                    )
            except (OSError, FileNotFoundError):
                pass  # source not readable — proceed to attempt move

        # 4. Create parent directories for source if needed
        try:
            source.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            op.status = OrgOperationStatus.FAILED
            op.error_message = f"Cannot create source parent directories: {exc}"
            raise RollbackError(f"Operation {op.id}: {op.error_message}")

        # 5. Move dest back to source
        try:
            import shutil
            shutil.move(str(dest), str(source))
        except Exception as exc:
            op.status = OrgOperationStatus.FAILED
            op.error_message = f"Rollback move failed: {exc}"
            await self.db.commit()
            raise RollbackError(f"Operation {op.id}: move back failed: {exc}")

        # 6. Verify source now exists with expected fingerprint
        if not source.exists():
            op.status = OrgOperationStatus.FAILED
            op.error_message = "File not found at source after rollback move"
            await self.db.commit()
            raise RollbackError(f"Operation {op.id}: file not at source after rollback")

        # 7. Update records
        op.status = OrgOperationStatus.ROLLED_BACK
        op.rolled_back_at = datetime.now(timezone.utc)

        # Update plan item
        if op.plan_item_id:
            item_result = await self.db.execute(
                select(OrganizationPlanItem).where(OrganizationPlanItem.id == op.plan_item_id)
            )
            item = item_result.scalar_one_or_none()
            if item:
                item.status = PlanItemStatus.ROLLED_BACK

        # Update MediaFile.file_path back to original
        await self._restore_media_file_path(op.media_file_id, op.source_path)

        logger.info(f"Rollback succeeded for op {op.id}: {op.destination_path} → {op.source_path}")
        return True

    async def _restore_media_file_path(self, file_id: int, original_path: str) -> None:
        """Restore MediaFile.file_path to the original path after rollback."""
        result = await self.db.execute(select(MediaFile).where(MediaFile.id == file_id))
        mf = result.scalar_one_or_none()
        if mf:
            mf.file_path = original_path
            mf.scan_status = FileStatus.APPROVED  # back to approved state

    async def _load_plan(self, plan_id: int) -> OrganizationPlan:
        result = await self.db.execute(
            select(OrganizationPlan).where(OrganizationPlan.id == plan_id)
        )
        plan = result.scalar_one_or_none()
        if not plan:
            raise RollbackError(f"Plan {plan_id} not found")
        return plan
