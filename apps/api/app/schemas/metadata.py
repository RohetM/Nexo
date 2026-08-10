from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from app.providers.base import (
    MetadataSearchResult,
    MovieMetadata,
    SeriesMetadata,
    SeasonMetadata,
    EpisodeMetadata,
)


class MetadataSearchResponse(BaseModel):
    query: str
    media_type: str
    results: List[MetadataSearchResult]
    total: int


class MetadataStatusResponse(BaseModel):
    provider: str
    is_available: bool
    status: str
    cache_hit_rate_pct: float
    total_requests: int
    cache_hits: int
    cache_misses: int
    provider_errors: int
    rate_limited_count: int
    last_request_at: Optional[str] = None
