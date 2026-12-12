"""
Organization Recovery Service
-----------------------------
Detects and safely resolves operations interrupted by unexpected process termination / crashes.

Safety invariant:
  - Never automatically move or delete files during recovery.
  - Interrupted RUNNING operations are identified and safely marked as FAILED with an audit error.
  - Associated plans left in EXECUTING are transitioned to FAILED/PARTIALLY_COMPLETED.
"""
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import logger
from app.models.organization import (
    OrgOperation,
    OrgOperationStatus,
    OrganizationPlan,
    OrganizationPlanItem,
    OrganizationPlanStatus,
    PlanItemStatus,
)


class OrganizationRecoveryService:
    """Service for inspecting and safely resolving interrupted organization operations."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def detect_interrupted_operations(self) -> List[OrgOperation]:
        """Find all operations left in RUNNING status."""
        stmt = (
            select(OrgOperation)
            .where(OrgOperation.status == OrgOperationStatus.RUNNING)
            .order_by(OrgOperation.id.asc())
        )
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def get_recovery_summary(self) -> Dict[str, Any]:
        """Return details of all interrupted operations across all plans."""
        ops = await self.detect_interrupted_operations()
        affected_plan_ids = list({op.plan_id for op in ops})

        return {
            "interrupted_count": len(ops),
            "affected_plans": affected_plan_ids,
            "operations": [
                {
                    "id": op.id,
                    "plan_id": op.plan_id,
                    "plan_item_id": op.plan_item_id,
                    "media_file_id": op.media_file_id,
                    "source_path": op.source_path,
                    "destination_path": op.destination_path,
                    "action": op.action,
                    "started_at": op.started_at,
                    "status": op.status.value,
                }
                for op in ops
            ],
            "recovery_status": "PENDING_ACTION" if ops else "CLEAN",
        }

    async def mark_interrupted_operations_failed(self) -> Dict[str, Any]:
        """
        Safely transition interrupted RUNNING operations to FAILED without altering the filesystem.
        """
        ops = await self.detect_interrupted_operations()
        if not ops:
            return {"recovered_count": 0, "affected_plans": []}

        now = datetime.now(timezone.utc)
        affected_plan_ids = set()

        for op in ops:
            affected_plan_ids.add(op.plan_id)
            op.status = OrgOperationStatus.FAILED
            op.error_message = "Process crash detected"
            op.completed_at = now

            # Also update plan item if exists
            item_res = await self.db.execute(
                select(OrganizationPlanItem).where(OrganizationPlanItem.id == op.plan_item_id)
            )
            item = item_res.scalar_one_or_none()
            if item and item.status in (PlanItemStatus.PENDING, PlanItemStatus.READY, PlanItemStatus.WARNING):
                item.status = PlanItemStatus.FAILED
                item.conflict_message = "Process crash detected during execution"

        # Update affected plans if they were stuck in EXECUTING
        for plan_id in affected_plan_ids:
            plan_res = await self.db.execute(
                select(OrganizationPlan).where(OrganizationPlan.id == plan_id)
            )
            plan = plan_res.scalar_one_or_none()
            if plan:
                # Recalculate completed and failed counts from database
                comp_stmt = select(OrganizationPlanItem).where(
                    OrganizationPlanItem.plan_id == plan_id,
                    OrganizationPlanItem.status == PlanItemStatus.COMPLETED
                )
                fail_stmt = select(OrganizationPlanItem).where(
                    OrganizationPlanItem.plan_id == plan_id,
                    OrganizationPlanItem.status == PlanItemStatus.FAILED
                )
                comp_res = await self.db.execute(comp_stmt)
                fail_res = await self.db.execute(fail_stmt)

                completed_count = len(comp_res.scalars().all())
                failed_count = len(fail_res.scalars().all())

                plan.completed_count = completed_count
                plan.failed_count = failed_count

                if plan.status == OrganizationPlanStatus.EXECUTING:
                    plan.status = (
                        OrganizationPlanStatus.PARTIALLY_COMPLETED
                        if completed_count > 0
                        else OrganizationPlanStatus.FAILED
                    )
                    plan.completed_at = now

        await self.db.commit()
        logger.warning(
            f"OrganizationRecovery: Marked {len(ops)} interrupted operations as FAILED across plans {affected_plan_ids}"
        )

        return {
            "recovered_count": len(ops),
            "affected_plans": list(affected_plan_ids),
        }
