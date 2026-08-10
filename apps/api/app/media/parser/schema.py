from typing import Optional, List
from pydantic import BaseModel, Field
from app.models.media import MediaType


class ParsedMedia(BaseModel):
    raw_filename: str
    media_type: str = "UNKNOWN" # MOVIE, EPISODE, UNKNOWN
    
    title: str
    normalized_title: str
    year: Optional[int] = None
    
    # TV metadata
    season: Optional[int] = None
    episode: Optional[int] = None
    episode_end: Optional[int] = None
    is_multi_episode: bool = False
    
    # Multi-part movie / CD
    part: Optional[int] = None
    
    # Technical release info
    resolution: Optional[str] = None
    quality: Optional[str] = None
    video_codec: Optional[str] = None
    audio_codec: Optional[str] = None
    source: Optional[str] = None
    release_group: Optional[str] = None
    
    # Parser heuristics
    parser_confidence: float = Field(0.0, ge=0.0, le=1.0)
    parser_flags: List[str] = Field(default_factory=list)
