import os
import shutil
import subprocess
from typing import Dict, Any
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.logging import logger
from app.schemas.health import ComponentStatus, SystemStatusResponse


class SystemService:
    @staticmethod
    async def check_database(db: AsyncSession) -> ComponentStatus:
        try:
            result = await db.execute(text("SELECT 1"))
            val = result.scalar()
            if val == 1:
                dialect = "sqlite" if "sqlite" in settings.DATABASE_URL else "postgresql"
                return ComponentStatus(
                    status="connected",
                    message=f"Connected to {dialect.upper()} database",
                    details={"dialect": dialect},
                )
            return ComponentStatus(status="error", message="Unexpected query response")
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return ComponentStatus(status="error", message=str(e))

    @staticmethod
    async def check_redis() -> ComponentStatus:
        if settings.JOB_ENGINE == "local":
            return ComponentStatus(
                status="not_configured",
                message="Local Job Engine active (Redis not required)",
            )
        try:
            import redis.asyncio as aioredis
            r = aioredis.from_url(settings.REDIS_URL, socket_timeout=2)
            pong = await r.ping()
            await r.aclose()
            if pong:
                return ComponentStatus(status="connected", message="Redis broker connected")
            return ComponentStatus(status="error", message="Redis ping failed")
        except Exception as e:
            return ComponentStatus(status="unavailable", message=str(e))

    @staticmethod
    def check_ffmpeg() -> ComponentStatus:
        ffmpeg_path = shutil.which("ffmpeg")
        ffprobe_path = shutil.which("ffprobe")
        if ffmpeg_path and ffprobe_path:
            try:
                out = subprocess.check_output([ffmpeg_path, "-version"], stderr=subprocess.STDOUT, timeout=2)
                first_line = out.decode("utf-8", errors="ignore").split("\n")[0]
                return ComponentStatus(
                    status="available",
                    message="FFmpeg & ffprobe ready",
                    details={"path": ffmpeg_path, "version": first_line},
                )
            except Exception:
                return ComponentStatus(status="available", message="FFmpeg binary found")
        return ComponentStatus(
            status="not_installed",
            message="FFmpeg not found in PATH. Basic file analysis active.",
        )

    @staticmethod
    def check_ai_provider() -> ComponentStatus:
        if settings.AI_PROVIDER == "mock":
            return ComponentStatus(
                status="mock",
                message="Mock AI provider active (zero-setup offline mode)",
                details={"model": "heuristic-rule-engine"},
            )
        has_key = bool(settings.AI_API_KEY)
        return ComponentStatus(
            status="configured" if has_key else "missing_key",
            message=f"{settings.AI_PROVIDER.capitalize()} AI provider ({settings.AI_MODEL})",
            details={"provider": settings.AI_PROVIDER, "model": settings.AI_MODEL, "has_key": has_key},
        )

    @staticmethod
    def check_metadata_provider() -> ComponentStatus:
        if settings.METADATA_PROVIDER == "mock":
            return ComponentStatus(
                status="mock",
                message="Mock TMDB metadata provider active (zero-setup offline mode)",
            )
        has_key = bool(settings.TMDB_API_KEY)
        return ComponentStatus(
            status="configured" if has_key else "missing_key",
            message="The Movie Database (TMDB) API provider",
            details={"has_key": has_key},
        )

    @staticmethod
    def check_job_engine() -> ComponentStatus:
        return ComponentStatus(
            status=settings.JOB_ENGINE,
            message=f"{settings.JOB_ENGINE.capitalize()} job engine active",
            details={"engine": settings.JOB_ENGINE},
        )

    @staticmethod
    def check_storage() -> ComponentStatus:
        path = os.path.abspath(settings.DEFAULT_MEDIA_ROOT)
        exists = os.path.exists(path)
        return ComponentStatus(
            status="available" if exists else "not_created",
            message=f"Media root: {path}",
            details={"path": path, "exists": exists},
        )

    @classmethod
    async def get_system_status(cls, db: AsyncSession) -> SystemStatusResponse:
        db_status = await cls.check_database(db)
        redis_status = await cls.check_redis()
        ffmpeg_status = cls.check_ffmpeg()
        ai_status = cls.check_ai_provider()
        meta_status = cls.check_metadata_provider()
        job_status = cls.check_job_engine()
        storage_status = cls.check_storage()

        overall = "operational"
        if db_status.status == "error" or storage_status.status != "available":
            overall = "degraded"

        return SystemStatusResponse(
            status=overall,
            version=settings.VERSION,
            environment=settings.ENVIRONMENT,
            database=db_status,
            redis=redis_status,
            ffmpeg=ffmpeg_status,
            ai_provider=ai_status,
            metadata_provider=meta_status,
            job_engine=job_status,
            storage=storage_status,
        )
