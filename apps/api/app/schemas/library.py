from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class MediaRootCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255, description="Human readable folder name")
    path: str = Field(..., min_length=1, max_length=1024, description="Absolute local filesystem directory path")


class MediaRootResponse(BaseModel):
    id: int
    name: str
    path: str
    is_active: bool
    last_scanned_at: Optional[datetime] = None
    last_scan_id: Optional[str] = None
    file_count: int = 0
    total_size_bytes: int = 0
    created_at: datetime
    updated_at: datetime


class MediaRootListResponse(BaseModel):
    roots: List[MediaRootResponse]
    total: int


class ScanCreateRequest(BaseModel):
    media_root_id: int = Field(..., description="ID of the MediaRoot to scan")


class ScanResponse(BaseModel):
    scan_id: str
    media_root_id: int
    status: str
    total_files: int = 0
    processed_files: int = 0
    new_files: int = 0
    unchanged_files: int = 0
    modified_files: int = 0
    missing_files: int = 0
    failed_files: int = 0
    current_file: Optional[str] = None
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime


class ScanListResponse(BaseModel):
    scans: List[ScanResponse]
    total: int


class MediaFileResponse(BaseModel):
    id: int
    media_root_id: int
    filename: str
    file_path: str
    relative_path: str
    extension: str
    file_size: int
    modified_at: float
    fingerprint: str
    scan_status: str
    probe_status: str
    probe_error: Optional[str] = None
    
    duration: Optional[float] = None
    width: Optional[int] = None
    height: Optional[int] = None
    video_codec: Optional[str] = None
    audio_codec: Optional[str] = None
    container: Optional[str] = None
    bitrate: Optional[int] = None
    frame_rate: Optional[float] = None
    audio_channels: Optional[int] = None
    audio_language: Optional[str] = None
    has_subtitles: bool = False
    subtitle_languages: Optional[List[str]] = None
    is_duplicate: bool = False
    duplicate_of_id: Optional[int] = None
    created_at: datetime


class MediaFileListResponse(BaseModel):
    items: List[MediaFileResponse]
    total: int
    page: int
    limit: int
    total_pages: int
