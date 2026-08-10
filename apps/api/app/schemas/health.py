from typing import Optional, Dict, Any
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = Field(default="healthy", description="Application health status")
    version: str = Field(..., description="API version")
    environment: str = Field(..., description="Running environment")


class ComponentStatus(BaseModel):
    status: str = Field(..., description="Status of the component: connected, available, not_configured, error, etc.")
    message: Optional[str] = Field(None, description="Detailed status or info message")
    details: Optional[Dict[str, Any]] = Field(None, description="Optional extra metadata")


class SystemStatusResponse(BaseModel):
    status: str = Field(default="operational")
    version: str
    environment: str
    database: ComponentStatus
    redis: ComponentStatus
    ffmpeg: ComponentStatus
    ai_provider: ComponentStatus
    metadata_provider: ComponentStatus
    job_engine: ComponentStatus
    storage: Optional[ComponentStatus] = None
