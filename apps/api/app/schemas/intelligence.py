from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from app.ai.models import EvidenceItem, IntelligenceResult


class AIJobResponse(BaseModel):
    job_id: str
    media_file_id: Optional[int] = None
    status: str
    total_files: Optional[int] = None
    message: Optional[str] = None


class BatchAIRequest(BaseModel):
    media_root_id: Optional[int] = None
    media_file_ids: Optional[List[int]] = None
    force_all: bool = False


class AIStatusSummary(BaseModel):
    provider: str
    status: str
    total_analyses: int
    successful_count: int
    failed_count: int
    estimated_cost_usd: float
    cache_hit_rate_pct: float
    active_jobs: int
    pipeline_version: int
