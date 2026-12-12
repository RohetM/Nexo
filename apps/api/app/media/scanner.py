import os
import asyncio
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable, Awaitable
from datetime import datetime, timezone
from collections import defaultdict
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import logger
from app.models.media import MediaRoot, MediaFile, FileStatus, ProbeStatus
from app.models.job import ScanJob, JobStatus
from app.media.fingerprint import FileFingerprinter
from app.media.probe import MediaProbe, MediaProbeResult
from app.media.security import normalize_and_resolve_path, validate_media_root_path, is_safe_subpath

CHECKPOINT_INTERVAL = 10  # files between scan-job progress commits


class ScanResultSummary:
    def __init__(self):
        self.total: int = 0
        self.processed: int = 0
        self.new_count: int = 0
        self.unchanged_count: int = 0
        self.modified_count: int = 0
        self.missing_count: int = 0
        self.failed_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total": self.total,
            "processed": self.processed,
            "new": self.new_count,
            "unchanged": self.unchanged_count,
            "modified": self.modified_count,
            "missing": self.missing_count,
            "failed": self.failed_count,
        }


class MediaScanner:
    """Recursive media folder scanner with incremental change detection and probing."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.allowed_extensions = set(settings.allowed_extensions_list)

    async def scan_root(
        self,
        media_root_id: int,
        scan_id: str,
        progress_callback: Optional[Callable[[Dict[str, Any]], Awaitable[None]]] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
    ) -> ScanResultSummary:
        summary = ScanResultSummary()

        # 1. Fetch Media Root
        res = await self.db.execute(select(MediaRoot).where(MediaRoot.id == media_root_id))
        root = res.scalar_one_or_none()
        if not root:
            raise ValueError(f"MediaRoot with ID {media_root_id} not found")

        # 2. Fetch or update ScanJob
        job_res = await self.db.execute(select(ScanJob).where(ScanJob.id == scan_id))
        scan_job = job_res.scalar_one_or_none()
        if scan_job:
            scan_job.status = JobStatus.RUNNING
            scan_job.started_at = datetime.now(timezone.utc)
            await self.db.commit()

        root_path = validate_media_root_path(root.path)
        logger.info(f"Starting recursive scan of root [{root.name}] at: {root_path}")

        # 3. Discover all physical media files
        discovered_paths: List[Path] = []
        try:
            for dirpath, _, filenames in os.walk(root_path, followlinks=False):
                current_dir = Path(dirpath)
                for filename in filenames:
                    ext = Path(filename).suffix.lower()
                    if ext in self.allowed_extensions:
                        full_p = current_dir / filename
                        # Verify security boundary
                        if is_safe_subpath(root_path, full_p):
                            discovered_paths.append(full_p)
        except Exception as e:
            logger.error(f"Error traversing directory {root_path}: {e}")
            if scan_job:
                scan_job.status = JobStatus.FAILED
                scan_job.error_message = str(e)
                await self.db.commit()
            raise

        summary.total = len(discovered_paths)
        if scan_job:
            scan_job.total_files = summary.total
            await self.db.commit()

        if progress_callback:
            await progress_callback({
                "type": "scan.started",
                "total": summary.total,
                "processed": 0,
                "message": f"Discovered {summary.total} media files in {root.name}",
            })

        # 4. Fetch existing database records for this root
        existing_files_res = await self.db.execute(
            select(MediaFile).where(MediaFile.media_root_id == media_root_id)
        )
        existing_files_by_path: Dict[str, MediaFile] = {
            f.file_path: f for f in existing_files_res.scalars().all()
        }

        discovered_path_strings = set()

        # 5. Process discovered files incrementally
        for idx, file_path in enumerate(discovered_paths):
            # Cooperative cancellation: checked between every file
            if cancel_check and cancel_check():
                if scan_job:
                    scan_job.status = JobStatus.CANCELLED
                    scan_job.processed_files = summary.processed
                    scan_job.new_files = summary.new_count
                    scan_job.unchanged_files = summary.unchanged_count
                    scan_job.modified_files = summary.modified_count
                    scan_job.missing_files = 0  # missing pass not reached
                    scan_job.failed_files = summary.failed_count
                    scan_job.error_message = "Scan cancelled by user"
                    scan_job.completed_at = datetime.now(timezone.utc)
                await self.db.commit()
                if progress_callback:
                    await progress_callback({
                        "type": "scan.cancelled",
                        "summary": summary.to_dict(),
                        "message": f"Scan cancelled after {summary.processed}/{summary.total} files.",
                    })
                logger.info(f"Scan of root id {media_root_id} cancelled at {summary.processed}/{summary.total}")
                return summary

            path_str = str(file_path.resolve())
            discovered_path_strings.add(path_str)
            summary.processed += 1

            try:
                stat = file_path.stat()
                file_size = stat.st_size
                mtime = stat.st_mtime
                ext = file_path.suffix.lower()
                rel_path = str(file_path.relative_to(root_path))
                filename = file_path.name

                existing = existing_files_by_path.get(path_str)

                if existing:
                    # Check if file changed
                    size_changed = existing.file_size != file_size
                    mtime_changed = abs(existing.modified_at - mtime) > 1.0

                    if not size_changed and not mtime_changed:
                        # Unchanged file - fast skip media probing
                        existing.scan_status = FileStatus.UNCHANGED
                        summary.unchanged_count += 1
                    else:
                        # Modified file - fingerprint and probe
                        fingerprint = await FileFingerprinter.fingerprint(file_path)
                        existing.file_size = file_size
                        existing.modified_at = mtime
                        existing.fingerprint = fingerprint
                        existing.scan_status = FileStatus.MODIFIED
                        try:
                            existing.content_fingerprint = await FileFingerprinter.content_fingerprint(file_path)
                        except (OSError, FileNotFoundError):
                            existing.content_fingerprint = None

                        probe_res = await MediaProbe.probe(file_path)
                        self._apply_probe_result(existing, probe_res)
                        summary.modified_count += 1
                else:
                    # New file - fingerprint and probe
                    fingerprint = await FileFingerprinter.fingerprint(file_path)
                    content_fingerprint = None
                    try:
                        content_fingerprint = await FileFingerprinter.content_fingerprint(file_path)
                    except (OSError, FileNotFoundError):
                        content_fingerprint = None
                    new_file = MediaFile(
                        media_root_id=media_root_id,
                        file_path=path_str,
                        original_path=path_str,
                        relative_path=rel_path,
                        filename=filename,
                        extension=ext,
                        file_size=file_size,
                        modified_at=mtime,
                        fingerprint=fingerprint,
                        content_fingerprint=content_fingerprint,
                        scan_status=FileStatus.NEW,
                    )
                    probe_res = await MediaProbe.probe(file_path)
                    self._apply_probe_result(new_file, probe_res)
                    self.db.add(new_file)
                    summary.new_count += 1

            except Exception as e:
                logger.error(f"Failed processing file {file_path}: {e}", exc_info=True)
                summary.failed_count += 1

            # Broadcast progress event periodically or on each file for small batches
            if progress_callback and (idx % 10 == 0 or idx == len(discovered_paths) - 1):
                pct = round((summary.processed / max(1, summary.total)) * 100, 2)
                await progress_callback({
                    "type": "scan.progress",
                    "processed": summary.processed,
                    "total": summary.total,
                    "percentage": pct,
                    "current_file": file_path.name,
                    "new": summary.new_count,
                    "unchanged": summary.unchanged_count,
                    "modified": summary.modified_count,
                    "missing": summary.missing_count,
                    "failed": summary.failed_count,
                })

            # Persist scan-job checkpoint so an interrupted run leaves real progress on record
            if scan_job and (idx % CHECKPOINT_INTERVAL == 0 or idx == len(discovered_paths) - 1):
                scan_job.processed_files = summary.processed
                scan_job.new_files = summary.new_count
                scan_job.unchanged_files = summary.unchanged_count
                scan_job.modified_files = summary.modified_count
                scan_job.failed_files = summary.failed_count
                scan_job.current_file = file_path.name
                await self.db.commit()

        # 6. Detect missing files (in DB but no longer on disk)
        for existing_path_str, existing_file in existing_files_by_path.items():
            if existing_path_str not in discovered_path_strings:
                existing_file.scan_status = FileStatus.MISSING
                summary.missing_count += 1

        # 6b. Duplicate detection across the whole library (cross-root included)
        duplicates_found = await self.mark_duplicates(self.db)
        if duplicates_found:
            logger.info(f"Duplicate detection: {duplicates_found} files flagged as duplicates")

        # 7. Update ScanJob & MediaRoot metadata
        if scan_job:
            scan_job.status = JobStatus.COMPLETED
            scan_job.processed_files = summary.processed
            scan_job.new_files = summary.new_count
            scan_job.unchanged_files = summary.unchanged_count
            scan_job.modified_files = summary.modified_count
            scan_job.missing_files = summary.missing_count
            scan_job.failed_files = summary.failed_count
            scan_job.completed_at = datetime.now(timezone.utc)

        root.last_scanned_at = datetime.now(timezone.utc)
        root.last_scan_id = scan_id

        await self.db.commit()

        if progress_callback:
            await progress_callback({
                "type": "scan.completed",
                "summary": summary.to_dict(),
                "message": f"Scan completed: {summary.total} files examined.",
            })

        logger.info(f"Completed scan of {root.name}. Results: {summary.to_dict()}")
        return summary

    @staticmethod
    async def mark_duplicates(db: AsyncSession) -> int:
        """Flag duplicate media files by content fingerprint groups across all roots.

        Grouping uses the mtime-independent content fingerprint, so identical copies
        written at different times are still matched. Within each group the
        lowest-id file is kept as canonical; every other member is marked
        is_duplicate=True with duplicate_of_id pointing at it. Rows without a
        content fingerprint (added before this column existed and not yet rescanned)
        are excluded from grouping. Flags are recomputed from scratch each call.
        """
        rows_res = await db.execute(
            select(MediaFile.id, MediaFile.content_fingerprint, MediaFile.file_path)
            .where(MediaFile.content_fingerprint.isnot(None))
            .order_by(MediaFile.id)
        )
        rows = rows_res.all()

        groups: Dict[str, List[int]] = defaultdict(list)
        for file_id, content_fp, file_path in rows:
            # Only group files that still exist on disk (a MISSING row must not
            # consume the canonical-copy slot).
            try:
                if not Path(file_path).exists():
                    continue
            except OSError:
                continue
            groups[content_fp].append(file_id)

        duplicate_ids: List[int] = []
        duplicate_map: List[Dict[str, int]] = []  # per-row {id, duplicate_of_id}
        for _content_fp, ids in groups.items():
            if len(ids) > 1:
                canonical = ids[0]
                duplicate_ids.extend(ids[1:])
                duplicate_map.extend({"d_id": d_id, "c_id": canonical} for d_id in ids[1:])

        # Reset all flags, then reapply current duplicate groups.
        # synchronize_session="fetch" keeps the ORM identity map in sync so
        # subsequent reads observe the new flags without lazy refresh.
        await db.execute(
            update(MediaFile)
            .values(is_duplicate=False, duplicate_of_id=None)
            .execution_options(synchronize_session="fetch")
        )
        if duplicate_ids:
            await db.execute(
                update(MediaFile)
                .where(MediaFile.id.in_(duplicate_ids))
                .values(is_duplicate=True)
                .execution_options(synchronize_session="fetch")
            )
            for entry in duplicate_map:
                await db.execute(
                    update(MediaFile)
                    .where(MediaFile.id == entry["d_id"])
                    .values(duplicate_of_id=entry["c_id"])
                    .execution_options(synchronize_session="fetch")
                )
        await db.commit()
        return len(duplicate_ids)

    @staticmethod
    def _apply_probe_result(media_file: MediaFile, probe: MediaProbeResult):
        media_file.probe_status = probe.status
        media_file.probe_error = probe.error
        if probe.status == ProbeStatus.SUCCESS:
            media_file.container = probe.container
            media_file.duration = probe.duration
            media_file.bitrate = probe.bitrate
            media_file.width = probe.width
            media_file.height = probe.height
            media_file.video_codec = probe.video_codec
            media_file.frame_rate = probe.frame_rate
            media_file.pixel_format = probe.pixel_format
            media_file.audio_codec = probe.audio_codec
            media_file.audio_channels = probe.audio_channels
            media_file.audio_sample_rate = probe.audio_sample_rate
            media_file.audio_language = probe.audio_language
            media_file.has_subtitles = probe.has_subtitles
            media_file.subtitle_languages = probe.subtitle_languages
            media_file.raw_probe_data = probe.raw_data
