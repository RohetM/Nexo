from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class EvidenceType(str, Enum):
    FILENAME = "FILENAME"
    METADATA = "METADATA"
    SUBTITLE = "SUBTITLE"
    TRANSCRIPT = "TRANSCRIPT"
    VISION = "VISION"
    LLM = "LLM"
    RUNTIME = "RUNTIME"
    TECHNICAL = "TECHNICAL"


class EvidenceItem(BaseModel):
    type: EvidenceType
    source: str
    value: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    timestamp: Optional[float] = None
    candidate_id: Optional[str] = None
    details: Dict[str, Any] = Field(default_factory=dict)


class Frame(BaseModel):
    timestamp_sec: float
    path: str
    width: Optional[int] = None
    height: Optional[int] = None


class VisionContext(BaseModel):
    filename: str
    candidate_titles: List[str] = Field(default_factory=list)


class VisionResult(BaseModel):
    descriptions: List[str] = Field(default_factory=list)
    confidence: float = 0.5
    raw_response: Optional[str] = None


class TranscriptResult(BaseModel):
    text: str
    language: Optional[str] = "en"
    duration_sec: Optional[float] = None
    segments: List[Dict[str, Any]] = Field(default_factory=list)


class LLMRequest(BaseModel):
    filename: str
    duration_sec: Optional[float] = None
    candidates: List[Dict[str, Any]]
    subtitle_evidence: Optional[str] = None
    transcript_evidence: Optional[str] = None
    vision_evidence: Optional[List[str]] = None
    technical_info: Optional[Dict[str, Any]] = None


class LLMResponse(BaseModel):
    selected_candidate_id: Optional[str] = None
    confidence: float = Field(..., ge=0.0, le=1.0)
    reasoning: List[str] = Field(default_factory=list)
    supporting_evidence: List[str] = Field(default_factory=list)
    contradicting_evidence: List[str] = Field(default_factory=list)
    needs_review: bool = False


class ScoredCandidate(BaseModel):
    candidate_id: str
    title: str
    media_type: str
    season: Optional[int] = None
    episode: Optional[int] = None
    year: Optional[int] = None
    tmdb_id: Optional[int] = None
    score: float
    evidence: List[EvidenceItem] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class IntelligenceResult(BaseModel):
    media_file_id: int
    pipeline_version: int = 1
    provider: str
    model: str
    status: str # IDENTIFIED or NEEDS_REVIEW
    deterministic_confidence: float
    ai_confidence: Optional[float] = None
    final_confidence: float
    selected_candidate: Optional[Dict[str, Any]] = None
    evidence: List[EvidenceItem] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    stages_executed: List[str] = Field(default_factory=list)
    skipped_ai: bool = False
    estimated_cost_usd: float = 0.0
    duration_ms: float = 0.0
