"""
Organization REST API Endpoints
---------------------------------
Provides the full Plan → Validate → Confirm → Execute → Rollback workflow.

Endpoints:
  POST   /api/organization/plans                     Generate a new plan
  GET    /api/organization/plans                     List all plans
  GET    /api/organization/plans/{id}                Get plan (summary)
  GET    /api/organization/plans/{id}/detail         Get plan detail with all items
  GET    /api/organization/plans/{id}/items          Get paginated plan items
  POST   /api/organization/plans/{id}/execute        Execute plan (dry_run or live)
  POST   /api/organization/plans/{id}/cancel         Cancel in-progress plan
  POST   /api/organization/plans/{id}/rollback       Rollback entire plan
  GET    /api/organization/plans/{id}/events         SSE progress stream
  GET    /api/organization/operations                List all operations
  GET    /api/organization/operations/{id}           Get single operation
  POST   /api/organization/operations/{id}/rollback  Rollback single operation
  GET    /api/organization/templates/preview         Preview templates
  DELETE /api/organization/plans/{id}                Delete a non-executing plan
"""
import asyncio
import json
from datetime import datetime, timezone
from typing import Any, AsyncGenerator, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.logging import logger
from app.models.organization import (
    OrgOperation,
    OrgOperationStatus,
    OrganizationPlan,
    OrganizationPlanItem,
    OrganizationPlanStatus,
    PlanItemStatus,
)
from app.organization.executor import ExecutorError, OrganizationExecutor
from app.organization.planner import OrganizationPlanner, PlannerError
from app.organization.rollback import OrganizationRollbackEngine, RollbackError, RollbackBlockedError
from app.organization.templates import OrganizationTemplateEngine
from app.schemas.organization import (
    CreateOrganizationPlanRequest,
    ExecutePlanRequest,
    ExecutionSummaryResponse,
    OrgOperationResponse,
    OrganizationPlanDetailResponse,
    OrganizationPlanItemResponse,
    OrganizationPlanResponse,
    PlanListResponse,
    RollbackSummaryResponse,
    SingleRollbackResponse,
    TemplatePreviewRequest,
    TemplatePreviewResponse,
)

router = APIRouter(prefix="/organization", tags=["organization"])

# In-memory SSE queues (plan_id → list of subscriber queues)
_sse_queues: Dict[int, List[asyncio.Queue]] = {}


# ------------------------------------------------------------------
# Template preview (declare before parameterized routes)
# ------------------------------------------------------------------

@router.post("/templates/preview", response_model=TemplatePreviewResponse)
async def preview_templates(req: TemplatePreviewRequest) -> TemplatePreviewResponse:
    """Preview rendered organization paths with given templates."""
    from app.organization.templates import OrganizationTemplateEngine

    movie_valid, movie_err = OrganizationTemplateEngine.validate_movie_template(req.movie_template)
    tv_valid, tv_err = OrganizationTemplateEngine.validate_tv_template(req.tv_template)

    engine = OrganizationTemplateEngine(
        movie_template=req.movie_template,
        tv_template=req.tv_template,
    )
    movie_preview = engine.preview_movie(req.movie_title, req.movie_year, req.ext)
    tv_preview = engine.preview_tv(
        req.tv_show, req.tv_season, req.tv_episode, req.tv_episode_title, req.ext
    )
    return TemplatePreviewResponse(
        movie_preview=movie_preview,
        tv_preview=tv_preview,
        movie_template_valid=movie_valid,
        tv_template_valid=tv_valid,
        movie_template_error=movie_err or None,
        tv_template_error=tv_err or None,
    )


# ------------------------------------------------------------------
# Crash Recovery Inspection & Safe Resolution
# ------------------------------------------------------------------

@router.get("/recovery")
async def get_recovery_status(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    """Inspect interrupted RUNNING operations resulting from unexpected process crashes."""
    from app.organization.recovery import OrganizationRecoveryService
    service = OrganizationRecoveryService(db)
    return await service.get_recovery_summary()


@router.post("/recovery/resolve")
async def resolve_interrupted_operations(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    """Safely mark interrupted operations as FAILED without touching the filesystem."""
    from app.organization.recovery import OrganizationRecoveryService
    service = OrganizationRecoveryService(db)
    return await service.mark_interrupted_operations_failed()



# ------------------------------------------------------------------
# Plan CRUD
# ------------------------------------------------------------------

@router.post("/plans", response_model=OrganizationPlanResponse, status_code=status.HTTP_201_CREATED)
async def create_plan(
    req: CreateOrganizationPlanRequest,
    db: AsyncSession = Depends(get_db),
) -> OrganizationPlanResponse:
    """Generate a new OrganizationPlan. Does NOT touch the filesystem."""
    planner = OrganizationPlanner(db)
    try:
        plan = await planner.generate_plan(
            media_root_id=req.media_root_id,
            organization_root=req.organization_root,
            movie_template=req.movie_template,
            tv_template=req.tv_template,
            collision_policy=req.collision_policy,
        )
    except PlannerError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    return OrganizationPlanResponse.model_validate(plan)


@router.get("/plans", response_model=PlanListResponse)
async def list_plans(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> PlanListResponse:
    """List all organization plans, newest first."""
    count_q = select(func.count()).select_from(OrganizationPlan)
    total = (await db.execute(count_q)).scalar_one()

    plans_q = (
        select(OrganizationPlan)
        .order_by(OrganizationPlan.id.desc())
        .offset(skip)
        .limit(limit)
    )
    result = await db.execute(plans_q)
    plans = result.scalars().all()
    return PlanListResponse(
        plans=[OrganizationPlanResponse.model_validate(p) for p in plans],
        total=total,
    )


@router.get("/plans/{plan_id}", response_model=OrganizationPlanResponse)
async def get_plan(plan_id: int, db: AsyncSession = Depends(get_db)) -> OrganizationPlanResponse:
    """Get plan summary."""
    plan = await _get_plan_or_404(plan_id, db)
    return OrganizationPlanResponse.model_validate(plan)


@router.get("/plans/{plan_id}/detail", response_model=OrganizationPlanDetailResponse)
async def get_plan_detail(
    plan_id: int, db: AsyncSession = Depends(get_db)
) -> OrganizationPlanDetailResponse:
    """Get plan with all items."""
    from sqlalchemy.orm import selectinload
    result = await db.execute(
        select(OrganizationPlan)
        .options(selectinload(OrganizationPlan.items))
        .where(OrganizationPlan.id == plan_id)
    )
    plan = result.scalar_one_or_none()
    if not plan:
        raise HTTPException(status_code=404, detail=f"Organization plan {plan_id} not found")

    resp = OrganizationPlanDetailResponse.model_validate(plan)
    resp.items = [OrganizationPlanItemResponse.model_validate(i) for i in plan.items]
    return resp


@router.get("/plans/{plan_id}/items", response_model=List[OrganizationPlanItemResponse])
async def get_plan_items(
    plan_id: int,
    status_filter: Optional[str] = Query(None, alias="status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> List[OrganizationPlanItemResponse]:
    """Get paginated plan items, optionally filtered by status."""
    await _get_plan_or_404(plan_id, db)  # validate plan exists
    q = select(OrganizationPlanItem).where(OrganizationPlanItem.plan_id == plan_id)
    if status_filter:
        try:
            s = PlanItemStatus(status_filter.upper())
            q = q.where(OrganizationPlanItem.status == s)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid status filter: {status_filter}")
    q = q.order_by(OrganizationPlanItem.id).offset(skip).limit(limit)
    result = await db.execute(q)
    items = result.scalars().all()
    return [OrganizationPlanItemResponse.model_validate(i) for i in items]


@router.delete("/plans/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_plan(plan_id: int, db: AsyncSession = Depends(get_db)) -> None:
    """Delete a plan that is not currently executing."""
    plan = await _get_plan_or_404(plan_id, db)
    if plan.status == OrganizationPlanStatus.EXECUTING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete a plan that is currently executing. Cancel it first.",
        )
    await db.delete(plan)
    await db.commit()


# ------------------------------------------------------------------
# Plan Execution
# ------------------------------------------------------------------

@router.post("/plans/{plan_id}/execute", response_model=ExecutionSummaryResponse)
async def execute_plan(
    plan_id: int,
    req: ExecutePlanRequest,
    db: AsyncSession = Depends(get_db),
) -> ExecutionSummaryResponse:
    """
    Execute an organization plan.
    
    - dry_run=True: validate all items, no filesystem changes.
    - dry_run=False, confirmed=True: execute the plan (moves files).
    """
    plan = await _get_plan_or_404(plan_id, db)

    if not req.dry_run and not req.confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You must set confirmed=true to execute a live organization run.",
        )

    executor = OrganizationExecutor(db)

    async def progress_cb(data: Dict[str, Any]) -> None:
        """Broadcast SSE events to all subscribers for this plan."""
        queues = _sse_queues.get(plan_id, [])
        for q in queues:
            await q.put(data)

    try:
        summary = await executor.execute_plan(
            plan_id=plan_id,
            dry_run=req.dry_run,
            progress_callback=progress_cb,
        )
    except ExecutorError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    return ExecutionSummaryResponse(**summary)


@router.post("/plans/{plan_id}/cancel")
async def cancel_plan(
    plan_id: int, db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Request cancellation of an in-progress plan execution."""
    executor = OrganizationExecutor(db)
    cancelled = await executor.cancel_plan(plan_id)
    if not cancelled:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Plan is not currently executing and cannot be cancelled.",
        )
    return {"plan_id": plan_id, "cancel_requested": True}


# ------------------------------------------------------------------
# Plan Rollback
# ------------------------------------------------------------------

@router.post("/plans/{plan_id}/rollback", response_model=RollbackSummaryResponse)
async def rollback_plan(
    plan_id: int, db: AsyncSession = Depends(get_db)
) -> RollbackSummaryResponse:
    """Roll back all completed operations for a plan."""
    await _get_plan_or_404(plan_id, db)
    engine = OrganizationRollbackEngine(db)
    try:
        result = await engine.rollback_plan(plan_id)
    except RollbackError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    return RollbackSummaryResponse(**result)


# ------------------------------------------------------------------
# SSE Progress Stream
# ------------------------------------------------------------------

@router.get("/plans/{plan_id}/events")
async def plan_events(plan_id: int, db: AsyncSession = Depends(get_db)) -> StreamingResponse:
    """SSE stream for real-time organization progress."""
    await _get_plan_or_404(plan_id, db)

    queue: asyncio.Queue = asyncio.Queue(maxsize=256)
    _sse_queues.setdefault(plan_id, []).append(queue)

    async def event_generator() -> AsyncGenerator[str, None]:
        try:
            yield f"data: {json.dumps({'type': 'connected', 'plan_id': plan_id})}\n\n"
            while True:
                try:
                    data = await asyncio.wait_for(queue.get(), timeout=25.0)
                    yield f"data: {json.dumps(data, default=str)}\n\n"
                    if data.get("type") in ("complete", "cancelled", "error"):
                        break
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            queues = _sse_queues.get(plan_id, [])
            if queue in queues:
                queues.remove(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ------------------------------------------------------------------
# Operations
# ------------------------------------------------------------------

@router.get("/operations", response_model=List[OrgOperationResponse])
async def list_operations(
    plan_id: Optional[int] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> List[OrgOperationResponse]:
    """List organization operations, optionally filtered by plan."""
    q = select(OrgOperation).order_by(OrgOperation.id.desc()).offset(skip).limit(limit)
    if plan_id is not None:
        q = q.where(OrgOperation.plan_id == plan_id)
    result = await db.execute(q)
    ops = result.scalars().all()
    return [OrgOperationResponse.model_validate(op) for op in ops]


@router.get("/operations/{operation_id}", response_model=OrgOperationResponse)
async def get_operation(
    operation_id: int, db: AsyncSession = Depends(get_db)
) -> OrgOperationResponse:
    """Get a single operation by ID."""
    result = await db.execute(select(OrgOperation).where(OrgOperation.id == operation_id))
    op = result.scalar_one_or_none()
    if not op:
        raise HTTPException(status_code=404, detail=f"Operation {operation_id} not found")
    return OrgOperationResponse.model_validate(op)


@router.post("/operations/{operation_id}/rollback", response_model=SingleRollbackResponse)
async def rollback_operation(
    operation_id: int, db: AsyncSession = Depends(get_db)
) -> SingleRollbackResponse:
    """Roll back a single organization operation."""
    engine = OrganizationRollbackEngine(db)
    try:
        result = await engine.rollback_operation(operation_id)
    except RollbackError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    return SingleRollbackResponse(**result)


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

async def _get_plan_or_404(plan_id: int, db: AsyncSession) -> OrganizationPlan:
    result = await db.execute(select(OrganizationPlan).where(OrganizationPlan.id == plan_id))
    plan = result.scalar_one_or_none()
    if not plan:
        raise HTTPException(status_code=404, detail=f"Organization plan {plan_id} not found")
    return plan
