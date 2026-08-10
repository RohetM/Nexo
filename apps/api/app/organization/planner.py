"""
Organization Planner
---------------------
READ-ONLY service that generates an OrganizationPlan from approved media files.

Design invariants:
  - NEVER modifies the filesystem during planning.
  - Only processes files with status APPROVED and an accepted IdentificationResult.
  - Detects all conflicts BEFORE the plan is shown to the user.
  - Validates each destination path against security rules.
  - Records source fingerprint at planning time for change detection at execution time.
"""
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import logger
from app.media.fingerprint import FileFingerprinter
from app.models.media import MediaFile, FileStatus
from app.models.job import IdentificationResult
from app.models.review import ReviewItem, ReviewStatus
from app.models.organization import (
    CollisionPolicy,
    ConflictType,
    OrganizationPlan,
    OrganizationPlanItem,
    PlanItemAction,
    PlanItemStatus,
    OrganizationPlanStatus,
)
from app.organization.security import (
    OrganizationSecurityError,
    validate_destination_path,
    validate_organization_root,
)
from app.organization.templates import OrganizationTemplateEngine


class PlannerError(Exception):
    """Raised when planning cannot proceed."""


class OrganizationPlanner:
    """
    Generates an OrganizationPlan by:
      1. Querying APPROVED files with accepted IdentificationResults.
      2. Rendering destination paths via templates.
      3. Validating each destination path.
      4. Detecting conflicts and duplicates within the plan.
      5. Fingerprinting each source file for change detection.
      6. Persisting the plan to the database.
    """

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def generate_plan(
        self,
        media_root_id: int,
        organization_root: str,
        movie_template: str,
        tv_template: str,
        collision_policy: CollisionPolicy,
    ) -> OrganizationPlan:
        """
        Generate and persist a new OrganizationPlan.
        Returns the persisted plan (with items) — filesystem is NOT touched.
        """
        # 1. Validate organization root
        try:
            org_root = validate_organization_root(organization_root)
        except OrganizationSecurityError as exc:
            raise PlannerError(f"Invalid organization root: {exc}") from exc

        # 2. Create template engine (validates templates)
        try:
            engine = OrganizationTemplateEngine(
                movie_template=movie_template,
                tv_template=tv_template,
            )
        except Exception as exc:
            raise PlannerError(f"Invalid templates: {exc}") from exc

        # 3. Query APPROVED files with accepted identification results
        candidates = await self._query_approved_files(media_root_id)
        logger.info(
            f"OrganizationPlanner: found {len(candidates)} APPROVED files for root {media_root_id}"
        )

        if not candidates:
            # Create an empty NOT_READY plan
            plan = OrganizationPlan(
                media_root_id=media_root_id,
                organization_root=str(org_root),
                movie_template=movie_template,
                tv_template=tv_template,
                collision_policy=collision_policy,
                status=OrganizationPlanStatus.NOT_READY,
                total_files=0,
            )
            self.db.add(plan)
            await self.db.commit()
            await self.db.refresh(plan)
            return plan

        # 4. Build plan items — collect destinations to detect duplicates within this plan
        destination_to_item_idx: Dict[str, int] = {}  # normalized_dest -> index in items list
        raw_items: List[dict] = []

        for file, id_result in candidates:
            item = await self._build_plan_item(
                file=file,
                id_result=id_result,
                engine=engine,
                org_root=org_root,
                collision_policy=collision_policy,
            )
            raw_items.append(item)

        # 5. Second pass — detect duplicate destinations WITHIN the plan
        dest_counts: Dict[str, List[int]] = {}  # dest -> list of indices
        for idx, item_dict in enumerate(raw_items):
            dest = item_dict.get("destination_path", "")
            if dest and item_dict.get("status") != PlanItemStatus.CONFLICT.value:
                dest_counts.setdefault(dest, []).append(idx)

        for dest, indices in dest_counts.items():
            if len(indices) > 1:
                for idx in indices:
                    raw_items[idx]["status"] = PlanItemStatus.CONFLICT.value
                    raw_items[idx]["conflict_type"] = ConflictType.DUPLICATE_DESTINATION.value
                    raw_items[idx]["conflict_message"] = (
                        f"Duplicate destination within this plan ({len(indices)} files → same path)"
                    )

        # 6. Also detect duplicate fingerprints (same file identified twice under different names)
        fingerprint_counts: Dict[str, List[int]] = {}
        for idx, item_dict in enumerate(raw_items):
            fp = item_dict.get("source_fingerprint", "")
            if fp:
                fingerprint_counts.setdefault(fp, []).append(idx)

        for fp, indices in fingerprint_counts.items():
            if len(indices) > 1:
                # Only warn (not conflict) — user may have legitimately copied a file
                for idx in indices[1:]:  # keep first, warn the rest
                    if raw_items[idx]["status"] not in (
                        PlanItemStatus.CONFLICT.value,
                        PlanItemStatus.SKIPPED.value,
                    ):
                        raw_items[idx]["status"] = PlanItemStatus.WARNING.value
                        raw_items[idx]["warning_message"] = (
                            "Duplicate fingerprint detected — another file in this plan has the same content"
                        )
                        raw_items[idx]["conflict_type"] = ConflictType.DUPLICATE_FINGERPRINT.value

        # 7. Persist plan
        plan = OrganizationPlan(
            media_root_id=media_root_id,
            organization_root=str(org_root),
            movie_template=movie_template,
            tv_template=tv_template,
            collision_policy=collision_policy,
            status=OrganizationPlanStatus.PLAN_GENERATED,
            total_files=len(raw_items),
        )
        self.db.add(plan)
        await self.db.flush()  # get plan.id

        # 8. Count item statuses
        ready = conflict = warning = skipped = 0
        for item_dict in raw_items:
            s = item_dict["status"]
            if s == PlanItemStatus.READY.value:
                ready += 1
            elif s == PlanItemStatus.CONFLICT.value:
                conflict += 1
            elif s == PlanItemStatus.WARNING.value:
                warning += 1
            elif s == PlanItemStatus.SKIPPED.value:
                skipped += 1

            item_obj = OrganizationPlanItem(
                plan_id=plan.id,
                **{k: v for k, v in item_dict.items()},
            )
            self.db.add(item_obj)

        plan.ready_count = ready
        plan.conflict_count = conflict
        plan.warning_count = warning
        plan.skipped_count = skipped

        # A plan with any READY items can proceed
        if ready > 0 and conflict == 0:
            plan.status = OrganizationPlanStatus.AWAITING_CONFIRMATION
        elif ready > 0:
            plan.status = OrganizationPlanStatus.PLAN_GENERATED  # conflicts must be resolved
        else:
            plan.status = OrganizationPlanStatus.NOT_READY

        await self.db.commit()
        # Eagerly load items to avoid lazy-load issues after session
        from sqlalchemy.orm import selectinload
        plan_query = select(OrganizationPlan).options(
            selectinload(OrganizationPlan.items)
        ).where(OrganizationPlan.id == plan.id)
        result = await self.db.execute(plan_query)
        plan = result.scalar_one()
        logger.info(
            f"OrganizationPlanner: plan {plan.id} generated — "
            f"ready={ready} conflict={conflict} warning={warning} skipped={skipped}"
        )
        return plan

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _query_approved_files(
        self, media_root_id: int
    ) -> List[Tuple[MediaFile, IdentificationResult]]:
        """
        Return (MediaFile, IdentificationResult) pairs for all APPROVED files
        in the given media root that have an accepted identification result.
        """
        # Get APPROVED review items
        review_query = select(ReviewItem).where(
            ReviewItem.status == ReviewStatus.APPROVED
        )
        result = await self.db.execute(review_query)
        approved_review_items = result.scalars().all()

        approved_file_ids = {ri.media_file_id for ri in approved_review_items}
        if not approved_file_ids:
            return []

        # Get corresponding media files in this root
        file_query = select(MediaFile).where(
            MediaFile.id.in_(approved_file_ids),
            MediaFile.media_root_id == media_root_id,
            MediaFile.scan_status == FileStatus.APPROVED,
        )
        file_result = await self.db.execute(file_query)
        files = file_result.scalars().all()
        if not files:
            return []

        # Get accepted identification results for each file
        file_id_map: Dict[int, MediaFile] = {f.id: f for f in files}
        id_query = select(IdentificationResult).where(
            IdentificationResult.media_file_id.in_(list(file_id_map.keys())),
            IdentificationResult.is_accepted == True,
        )
        id_result = await self.db.execute(id_query)
        id_results = id_result.scalars().all()

        # Build pairs (last accepted result wins per file)
        pairs: Dict[int, Tuple[MediaFile, IdentificationResult]] = {}
        for ir in id_results:
            if ir.media_file_id in file_id_map:
                pairs[ir.media_file_id] = (file_id_map[ir.media_file_id], ir)

        return list(pairs.values())

    async def _build_plan_item(
        self,
        file: MediaFile,
        id_result: IdentificationResult,
        engine: OrganizationTemplateEngine,
        org_root: Path,
        collision_policy: CollisionPolicy,
    ) -> dict:
        """Build a raw plan item dict for a single (file, id_result) pair."""
        source_path = file.file_path
        ext = file.extension.lstrip(".") if file.extension else ""
        media_type = id_result.media_type.upper() if id_result.media_type else "UNKNOWN"

        # ---- Fingerprint source at planning time ----
        source_fingerprint: Optional[str] = None
        source_size: Optional[int] = None
        source_path_obj = Path(source_path)

        if not source_path_obj.exists():
            return {
                "media_file_id": file.id,
                "source_path": source_path,
                "destination_path": "",
                "action": PlanItemAction.SKIP.value,
                "status": PlanItemStatus.CONFLICT.value,
                "conflict_type": ConflictType.SOURCE_MISSING.value,
                "conflict_message": f"Source file no longer exists: {source_path}",
                "source_fingerprint": None,
                "source_size_bytes": None,
                "media_title": id_result.title,
                "media_type": media_type,
                "media_year": id_result.year,
                "media_season": id_result.season,
                "media_episode": id_result.episode,
                "media_episode_title": None,
                "validation_checks": {"source_exists": False},
            }

        try:
            source_fingerprint = await FileFingerprinter.fingerprint(source_path_obj)
            source_size = source_path_obj.stat().st_size
        except Exception as exc:
            logger.warning(f"Could not fingerprint source {source_path}: {exc}")

        # ---- Compare stored fingerprint (change detection) ----
        stored_fingerprint = file.fingerprint
        fingerprint_changed = (
            source_fingerprint is not None
            and stored_fingerprint is not None
            and source_fingerprint != stored_fingerprint
        )

        if fingerprint_changed:
            return {
                "media_file_id": file.id,
                "source_path": source_path,
                "destination_path": "",
                "action": PlanItemAction.SKIP.value,
                "status": PlanItemStatus.CONFLICT.value,
                "conflict_type": ConflictType.SOURCE_CHANGED.value,
                "conflict_message": (
                    f"Source file fingerprint changed since identification. "
                    f"File may have been modified (stored={stored_fingerprint[:8]}... "
                    f"current={source_fingerprint[:8]}...)"
                ),
                "source_fingerprint": source_fingerprint,
                "source_size_bytes": source_size,
                "media_title": id_result.title,
                "media_type": media_type,
                "media_year": id_result.year,
                "media_season": id_result.season,
                "media_episode": id_result.episode,
                "media_episode_title": None,
                "validation_checks": {
                    "source_exists": True,
                    "fingerprint_match": False,
                },
            }

        # ---- Render destination path ----
        episode_title: Optional[str] = None
        try:
            if media_type in ("MOVIE",):
                rendered_relative = engine.render_movie(
                    title=id_result.title,
                    year=id_result.year,
                    ext=ext,
                )
            elif media_type in ("EPISODE", "SERIES"):
                rendered_relative = engine.render_tv(
                    show=id_result.title,
                    season=id_result.season or 1,
                    episode=id_result.episode or 1,
                    episode_title=episode_title,
                    ext=ext,
                )
            else:
                # UNKNOWN — skip
                return {
                    "media_file_id": file.id,
                    "source_path": source_path,
                    "destination_path": "",
                    "action": PlanItemAction.SKIP.value,
                    "status": PlanItemStatus.SKIPPED.value,
                    "conflict_type": None,
                    "conflict_message": None,
                    "warning_message": f"Skipped: unrecognized media type '{media_type}'",
                    "source_fingerprint": source_fingerprint,
                    "source_size_bytes": source_size,
                    "media_title": id_result.title,
                    "media_type": media_type,
                    "media_year": id_result.year,
                    "media_season": id_result.season,
                    "media_episode": id_result.episode,
                    "media_episode_title": episode_title,
                    "validation_checks": {"source_exists": True, "fingerprint_match": True},
                }
        except Exception as exc:
            return {
                "media_file_id": file.id,
                "source_path": source_path,
                "destination_path": "",
                "action": PlanItemAction.SKIP.value,
                "status": PlanItemStatus.CONFLICT.value,
                "conflict_type": ConflictType.TEMPLATE_RENDER_ERROR.value,
                "conflict_message": f"Template rendering failed: {exc}",
                "source_fingerprint": source_fingerprint,
                "source_size_bytes": source_size,
                "media_title": id_result.title,
                "media_type": media_type,
                "media_year": id_result.year,
                "media_season": id_result.season,
                "media_episode": id_result.episode,
                "media_episode_title": episode_title,
                "validation_checks": {"source_exists": True, "template_ok": False},
            }

        # ---- Validate destination security ----
        try:
            abs_dest = validate_destination_path(rendered_relative, org_root)
            destination_path = str(abs_dest)
        except OrganizationSecurityError as exc:
            return {
                "media_file_id": file.id,
                "source_path": source_path,
                "destination_path": rendered_relative,
                "action": PlanItemAction.SKIP.value,
                "status": PlanItemStatus.CONFLICT.value,
                "conflict_type": ConflictType.SECURITY_VIOLATION.value,
                "conflict_message": f"Security violation in destination: {exc}",
                "source_fingerprint": source_fingerprint,
                "source_size_bytes": source_size,
                "media_title": id_result.title,
                "media_type": media_type,
                "media_year": id_result.year,
                "media_season": id_result.season,
                "media_episode": id_result.episode,
                "media_episode_title": episode_title,
                "validation_checks": {"source_exists": True, "destination_safe": False},
            }

        # ---- Collision detection ----
        dest_obj = Path(destination_path)
        destination_exists = dest_obj.exists()
        collision_status = PlanItemStatus.READY
        collision_conflict_type = None
        collision_message = None
        action = PlanItemAction.MOVE

        if destination_exists:
            if collision_policy == CollisionPolicy.FAIL:
                collision_status = PlanItemStatus.CONFLICT
                collision_conflict_type = ConflictType.DESTINATION_EXISTS
                collision_message = f"Destination already exists (policy=FAIL): {destination_path}"
            elif collision_policy == CollisionPolicy.SKIP:
                collision_status = PlanItemStatus.SKIPPED
                action = PlanItemAction.SKIP
                collision_message = f"Destination already exists — will skip (policy=SKIP)"
            elif collision_policy == CollisionPolicy.RENAME:
                # Find a non-conflicting name
                destination_path = _find_unique_destination(dest_obj)
                # Re-validate renamed destination
                try:
                    abs_dest = validate_destination_path(destination_path, org_root)
                    destination_path = str(abs_dest)
                except OrganizationSecurityError:
                    collision_status = PlanItemStatus.CONFLICT
                    collision_conflict_type = ConflictType.SECURITY_VIOLATION
                    collision_message = "Renamed destination failed security validation"

        return {
            "media_file_id": file.id,
            "source_path": source_path,
            "destination_path": destination_path,
            "action": action.value,
            "status": collision_status.value,
            "conflict_type": collision_conflict_type.value if collision_conflict_type else None,
            "conflict_message": collision_message,
            "warning_message": None,
            "source_fingerprint": source_fingerprint,
            "source_size_bytes": source_size,
            "media_title": id_result.title,
            "media_type": media_type,
            "media_year": id_result.year,
            "media_season": id_result.season,
            "media_episode": id_result.episode,
            "media_episode_title": episode_title,
            "validation_checks": {
                "source_exists": True,
                "fingerprint_match": True,
                "destination_safe": True,
                "destination_exists": destination_exists,
            },
        }


def _find_unique_destination(dest: Path) -> str:
    """Find a non-conflicting destination path by appending (2), (3), etc."""
    stem = dest.stem
    suffix = dest.suffix
    parent = dest.parent
    counter = 2
    while counter < 100:
        candidate = parent / f"{stem} ({counter}){suffix}"
        if not candidate.exists():
            return str(candidate)
        counter += 1
    # Fallback — use timestamp suffix
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return str(parent / f"{stem} ({ts}){suffix}")
