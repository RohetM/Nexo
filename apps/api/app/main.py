import os
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.logging import setup_logging, logger
from app.core.database import engine, async_session_maker
from app.models.base import Base
from app.api.v1.router import api_router

setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"Starting {settings.PROJECT_NAME} API v{settings.VERSION} [{settings.ENVIRONMENT}]")

    # Initialize database tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables initialized successfully")

    # Log and validate the configured media root — never silently fall back to demo content
    configured_root = Path(settings.DEFAULT_MEDIA_ROOT)
    root_exists = configured_root.exists()
    logger.info(f"Media root configured: {configured_root}")
    logger.info(f"Media root exists: {root_exists}")

    if not root_exists:
        logger.warning(
            f"Configured media root does not exist: {configured_root}. "
            "The library will be empty until the directory exists and a scan is run. "
            "No demo data will be inserted."
        )
    else:
        logger.info(f"Media root is accessible. Scan via POST /api/scans to index files.")

    # Auto-register DEFAULT_MEDIA_ROOT as a media root if not already registered
    await _ensure_default_media_root()

    yield

    logger.info(f"Shutting down {settings.PROJECT_NAME} API")
    await engine.dispose()


async def _ensure_default_media_root() -> None:
    """Register DEFAULT_MEDIA_ROOT in the database if not already present.

    Uses pathlib.Path for safe Windows path handling (handles spaces, drive letters,
    absolute paths, etc.). Only registers the root if the directory actually exists.
    Never creates fake/demo content.
    """
    from sqlalchemy import select
    from app.models.media import MediaRoot
    from app.media.security import validate_media_root_path, PathSecurityException

    media_root_path = settings.DEFAULT_MEDIA_ROOT
    try:
        resolved = validate_media_root_path(media_root_path)
    except PathSecurityException as e:
        logger.warning(f"DEFAULT_MEDIA_ROOT not accessible, skipping auto-register: {e}")
        return

    # Only register if the directory actually exists on disk
    if not resolved.exists():
        logger.warning(
            f"DEFAULT_MEDIA_ROOT does not exist on disk: {resolved} — skipping registration. "
            "Create or mount the directory then restart the server."
        )
        return

    resolved_str = str(resolved)
    async with async_session_maker() as db:
        existing = await db.execute(
            select(MediaRoot).where(MediaRoot.path == resolved_str)
        )
        root = existing.scalar_one_or_none()
        if not root:
            root = MediaRoot(
                name="My Media Library",
                path=resolved_str,
                is_active=True,
            )
            db.add(root)
            await db.commit()
            logger.info(f"Registered DEFAULT_MEDIA_ROOT as media root: {resolved_str}")
        else:
            logger.info(f"DEFAULT_MEDIA_ROOT already registered (id={root.id}): {resolved_str}")



app = FastAPI(
    title=f"{settings.PROJECT_NAME} — AI Media Intelligence & Library API",
    version=settings.VERSION,
    description="Production-quality local media library backend with deterministic & multimodal AI identification.",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS middleware — allow all origins in dev to support any network IP
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.CORS_ALLOW_ALL_ORIGINS else settings.cors_origins_list,
    allow_credentials=False if settings.CORS_ALLOW_ALL_ORIGINS else True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API routers
app.include_router(api_router, prefix="/api")


@app.get("/")
async def root():
    return {
        "app": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "docs": "/docs",
        "health": "/api/health",
        "system": "/api/system/status",
    }
