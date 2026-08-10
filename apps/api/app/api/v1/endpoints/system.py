from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.schemas.health import SystemStatusResponse
from app.services.system_service import SystemService

router = APIRouter()


@router.get("/system/status", response_model=SystemStatusResponse, tags=["System"])
async def get_system_status(db: AsyncSession = Depends(get_db)) -> SystemStatusResponse:
    """Check comprehensive system component health and configuration."""
    return await SystemService.get_system_status(db)
