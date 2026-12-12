import asyncio
import uuid
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, AsyncGenerator, Callable, Coroutine
from datetime import datetime, timezone
from app.core.config import settings
from app.core.logging import logger


class JobInfo:
    def __init__(self, job_id: str, job_type: str, payload: Dict[str, Any]):
        self.job_id = job_id
        self.job_type = job_type
        self.payload = payload
        self.status = "PENDING" # PENDING, RUNNING, COMPLETED, FAILED, CANCELLED
        self.progress = 0.0 # 0.0 to 1.0
        self.message = "Job queued"
        self.result: Optional[Dict[str, Any]] = None
        self.error: Optional[str] = None
        self.created_at = datetime.now(timezone.utc)
        self.started_at: Optional[datetime] = None
        self.completed_at: Optional[datetime] = None
        self.event_queue: asyncio.Queue = asyncio.Queue()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "job_id": self.job_id,
            "job_type": self.job_type,
            "status": self.status,
            "progress": self.progress,
            "message": self.message,
            "result": self.result,
            "error": self.error,
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


class JobEngine(ABC):
    @abstractmethod
    async def enqueue(self, job_type: str, payload: Dict[str, Any], job_id: Optional[str] = None) -> str:
        """Enqueue a new background task and return its job_id.

        A caller-provided job_id (e.g. a persisted ScanJob id) is used as the
        engine job identifier when supported, so SSE/cancel/status correlate.
        """
        pass

    @abstractmethod
    async def has_active(self, job_id: str) -> bool:
        """True if the job id has an active (pending/running) process in this engine."""
        pass

    @abstractmethod
    async def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get the current status of a background job."""
        pass

    @abstractmethod
    async def cancel_job(self, job_id: str) -> bool:
        """Cancel a running or pending job."""
        pass

    @abstractmethod
    async def stream_events(self, job_id: str) -> AsyncGenerator[Dict[str, Any], None]:
        """Stream real-time SSE progress events for a job."""
        pass


class LocalJobEngine(JobEngine):
    """In-memory asyncio job engine for instant zero-setup development."""

    def __init__(self):
        self._jobs: Dict[str, JobInfo] = {}
        self._handlers: Dict[str, Callable[[JobInfo], Coroutine[Any, Any, Any]]] = {}

    def register_handler(self, job_type: str, handler: Callable[[JobInfo], Coroutine[Any, Any, Any]]):
        self._handlers[job_type] = handler

    async def enqueue(self, job_type: str, payload: Dict[str, Any], job_id: Optional[str] = None) -> str:
        """Enqueue a background task. A caller-provided job_id (e.g. a persisted ScanJob id)
        is used as the engine's job identifier so SSE/cancel/status correlate correctly."""
        job_id = job_id or str(uuid.uuid4())
        job_info = JobInfo(job_id=job_id, job_type=job_type, payload=payload)
        self._jobs[job_id] = job_info

        # Schedule execution in asyncio loop
        asyncio.create_task(self._run_job(job_info))
        return job_id

    async def has_active(self, job_id: str) -> bool:
        """True if this process currently has the job queued or running under the given id."""
        job_info = self._jobs.get(job_id)
        return bool(job_info and job_info.status in ("PENDING", "RUNNING"))

    def is_cancelled(self, job_id: str) -> bool:
        job_info = self._jobs.get(job_id)
        return bool(job_info and job_info.status == "CANCELLED")

    async def _run_job(self, job_info: JobInfo):
        job_info.status = "RUNNING"
        job_info.started_at = datetime.now(timezone.utc)
        job_info.message = f"Starting {job_info.job_type}"
        await self._broadcast_event(job_info)

        handler = self._handlers.get(job_info.job_type)
        if not handler:
            # Default placeholder runner for Phase 1
            await asyncio.sleep(0.5)
            job_info.status = "COMPLETED"
            job_info.progress = 1.0
            job_info.completed_at = datetime.now(timezone.utc)
            job_info.message = "Job finished successfully"
            await self._broadcast_event(job_info)
            return

        try:
            res = await handler(job_info)
            # If a cooperative cancel already marked the job, do not overwrite it.
            if job_info.status != "CANCELLED":
                job_info.status = "COMPLETED"
                job_info.progress = 1.0
                job_info.result = res if isinstance(res, dict) else {"result": res}
                job_info.completed_at = datetime.now(timezone.utc)
                job_info.message = "Completed"
        except Exception as e:
            logger.error(f"Error executing job {job_info.job_id}: {e}", exc_info=True)
            job_info.status = "FAILED"
            job_info.error = str(e)
            job_info.completed_at = datetime.now(timezone.utc)
            job_info.message = f"Failed: {e}"
        finally:
            await self._broadcast_event(job_info)

    async def update_progress(self, job_id: str, progress: float, message: str, details: Optional[Dict[str, Any]] = None):
        job_info = self._jobs.get(job_id)
        if job_info:
            job_info.progress = max(0.0, min(1.0, progress))
            job_info.message = message
            if details and job_info.result is None:
                job_info.result = details
            elif details:
                job_info.result.update(details)
            await self._broadcast_event(job_info)

    async def _broadcast_event(self, job_info: JobInfo):
        await job_info.event_queue.put(job_info.to_dict())

    async def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        job_info = self._jobs.get(job_id)
        return job_info.to_dict() if job_info else None

    async def cancel_job(self, job_id: str) -> bool:
        job_info = self._jobs.get(job_id)
        if job_info and job_info.status in ("PENDING", "RUNNING"):
            job_info.status = "CANCELLED"
            job_info.completed_at = datetime.now(timezone.utc)
            job_info.message = "Job cancelled by user"
            await self._broadcast_event(job_info)
            return True
        return False

    async def stream_events(self, job_id: str) -> AsyncGenerator[Dict[str, Any], None]:
        job_info = self._jobs.get(job_id)
        if not job_info:
            return

        # Send initial snapshot
        yield job_info.to_dict()

        while True:
            try:
                event = await asyncio.wait_for(job_info.event_queue.get(), timeout=20.0)
                yield event
                if event["status"] in ("COMPLETED", "FAILED", "CANCELLED"):
                    break
            except asyncio.TimeoutError:
                # Keep-alive heartbeat
                yield {"type": "ping", "job_id": job_id}


class CeleryJobEngine(JobEngine):
    """Production Celery + Redis job engine."""
    
    async def enqueue(self, job_type: str, payload: Dict[str, Any], job_id: Optional[str] = None) -> str:
        # Phase 1 stub connecting to Celery dispatch.
        # Note: Celery assigns its own task id; a caller-supplied job_id cannot
        # replace it, so correlation relies on the payload's correlation key.
        from app.workers.celery_app import celery_app
        task = celery_app.send_task(f"tasks.{job_type}", kwargs=payload)
        return task.id

    async def has_active(self, job_id: str) -> bool:
        """Check Celery for an active (non-terminal) task."""
        from app.workers.celery_app import celery_app
        res = celery_app.AsyncResult(job_id)
        return res.status in ("PENDING", "STARTED", "RETRY")

    async def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        from app.workers.celery_app import celery_app
        res = celery_app.AsyncResult(job_id)
        return {
            "job_id": job_id,
            "status": res.status,
            "result": res.result if res.ready() else None,
        }

    async def cancel_job(self, job_id: str) -> bool:
        from app.workers.celery_app import celery_app
        celery_app.control.revoke(job_id, terminate=True)
        return True

    async def stream_events(self, job_id: str) -> AsyncGenerator[Dict[str, Any], None]:
        # Fallback polling for Celery status
        while True:
            status = await self.get_job_status(job_id)
            if status:
                yield status
                if status["status"] in ("SUCCESS", "FAILURE", "REVOKED"):
                    break
            await asyncio.sleep(1.0)


# Global singleton instance
_local_engine = LocalJobEngine()
_celery_engine = CeleryJobEngine()


def get_job_engine() -> JobEngine:
    if settings.JOB_ENGINE == "celery":
        return _celery_engine
    return _local_engine
