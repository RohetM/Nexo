from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class CandidateResponse(BaseModel):
    tmdb_id: Optional[int] = None
    title: str
    media_type: str
    season: Optional[int] = None
    episode: Optional[int] = None
    year: Optional[int] = None
    overview: Optional[str] = None
    poster_path: Optional[str] = None
    score: float
    evidence: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class ParsedMediaResponse(BaseModel):
    raw_filename: str
    media_type: str
    title: str
    normalized_title: str
    year: Optional[int] = None
    season: Optional[int] = None
    episode: Optional[int] = None
    episode_end: Optional[int] = None
    is_multi_episode: bool = False
    part: Optional[int] = None
    resolution: Optional[str] = None
    quality: Optional[str] = None
    video_codec: Optional[str] = None
    audio_codec: Optional[str] = None
    source: Optional[str] = None
    release_group: Optional[str] = None
    parser_confidence: float
    parser_flags: List[str] = Field(default_factory=list)


class IdentificationResultResponse(BaseModel):
    id: int
    media_file_id: int
    media_type: str
    title: str
    year: Optional[int] = None
    season: Optional[int] = None
    episode: Optional[int] = None
    tmdb_id: Optional[int] = None
    confidence: float
    evidence: List[str] = Field(default_factory=list)
    method: str
    is_accepted: bool
    is_reviewed: bool
    candidates: List[Dict[str, Any]] = Field(default_factory=list)
    created_at: datetime


class BatchIdentificationRequest(BaseModel):
    media_root_id: Optional[int] = None
    media_file_ids: Optional[List[int]] = None


class BatchIdentificationResponse(BaseModel):
    job_id: str
    status: str
    total_files: int
