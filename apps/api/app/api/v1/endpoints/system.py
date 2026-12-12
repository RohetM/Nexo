from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.schemas.health import SystemStatusResponse
from app.services.system_service import SystemService
from app.services.security import SecretScannerService
from app.services.public_apis import PublicAPIsService

router = APIRouter()


@router.get("/system/status", response_model=SystemStatusResponse, tags=["System"])
async def get_system_status(db: AsyncSession = Depends(get_db)) -> SystemStatusResponse:
    """Check comprehensive system component health and configuration."""
    return await SystemService.get_system_status(db)


@router.get("/system/security/secrets", tags=["System"])
async def get_security_secrets():
    """Scan configured media root and project environment for exposed API secrets."""
    return await SecretScannerService.scan()


@router.get("/system/public-apis", tags=["System"])
async def get_public_apis():
    """Retrieve directory list of alternative media metadata and parsing API providers."""
    return await PublicAPIsService.get_providers()
