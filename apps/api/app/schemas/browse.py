from datetime import datetime
from typing import List, Optional, Dict, Any, Union
from pydantic import BaseModel, Field, ConfigDict


class GenreBadge(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class MediaTechnicalInfo(BaseModel):
    duration: Optional[float] = None
    width: Optional[int] = None
    height: Optional[int] = None
    resolution_label: Optional[str] = None  # e.g., "4K", "1080p", "720p"
    video_codec: Optional[str] = None
    audio_codec: Optional[str] = None
    container: Optional[str] = None
    bitrate: Optional[int] = None
    frame_rate: Optional[float] = None
    audio_channels: Optional[int] = None
    audio_language: Optional[str] = None
    has_subtitles: bool = False
    subtitle_languages: Optional[List[str]] = None
    file_size: Optional[int] = None
    file_path: Optional[str] = None


class NexoIntelligenceInfo(BaseModel):
    confidence: float
    method: str
    is_accepted: bool
    is_reviewed: bool
    evidence: List[str] = []
    confidence_label: str  # "High (96%)", "Review Needed"


class MovieBrowseItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    media_file_id: Optional[int] = None
    title: str
    original_title: Optional[str] = None
    year: Optional[int] = None
    poster_path: Optional[str] = None
    backdrop_path: Optional[str] = None
    vote_average: Optional[float] = None
    runtime_minutes: Optional[int] = None
    is_watched: bool = False
    last_position_seconds: float = 0.0
    progress_percent: float = 0.0
    resolution: Optional[str] = None
    genres: List[GenreBadge] = []
    created_at: datetime


class MovieDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    media_file_id: Optional[int] = None
    tmdb_id: Optional[int] = None
    title: str
    original_title: Optional[str] = None
    year: Optional[int] = None
    overview: Optional[str] = None
    poster_path: Optional[str] = None
    backdrop_path: Optional[str] = None
    vote_average: Optional[float] = None
    runtime_minutes: Optional[int] = None
    release_date: Optional[datetime] = None
    is_watched: bool = False
    last_position_seconds: float = 0.0
    progress_percent: float = 0.0
    last_watched_at: Optional[datetime] = None
    genres: List[GenreBadge] = []
    cast: List[str] = []
    directors: List[str] = []
    technical_info: Optional[MediaTechnicalInfo] = None
    intelligence: Optional[NexoIntelligenceInfo] = None
    created_at: datetime


class SeriesBrowseItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    original_title: Optional[str] = None
    year: Optional[int] = None
    poster_path: Optional[str] = None
    backdrop_path: Optional[str] = None
    vote_average: Optional[float] = None
    season_count: int = 0
    total_episodes: int = 0
    is_watched: bool = False
    watched_episode_count: int = 0
    genres: List[GenreBadge] = []
    created_at: datetime


class EpisodeItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    season_id: int
    season_number: int
    episode_number: int
    title: str
    overview: Optional[str] = None
    still_path: Optional[str] = None
    air_date: Optional[datetime] = None
    runtime_minutes: Optional[int] = None
    vote_average: Optional[float] = None
    is_watched: bool = False
    last_position_seconds: float = 0.0
    progress_percent: float = 0.0
    last_watched_at: Optional[datetime] = None
    media_file_id: Optional[int] = None
    technical_info: Optional[MediaTechnicalInfo] = None


class SeasonDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    series_id: int
    season_number: int
    title: Optional[str] = None
    overview: Optional[str] = None
    poster_path: Optional[str] = None
    air_date: Optional[datetime] = None
    episode_count: int = 0
    episodes: List[EpisodeItem] = []


class SeriesDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tmdb_id: Optional[int] = None
    title: str
    original_title: Optional[str] = None
    year: Optional[int] = None
    overview: Optional[str] = None
    poster_path: Optional[str] = None
    backdrop_path: Optional[str] = None
    vote_average: Optional[float] = None
    first_air_date: Optional[datetime] = None
    genres: List[GenreBadge] = []
    cast: List[str] = []
    season_count: int = 0
    total_episodes: int = 0
    watched_episodes: int = 0
    seasons: List[SeasonDetail] = []
    intelligence: Optional[NexoIntelligenceInfo] = None
    created_at: datetime


class PaginatedMovies(BaseModel):
    items: List[MovieBrowseItem]
    total: int
    page: int
    limit: int
    total_pages: int


class PaginatedSeries(BaseModel):
    items: List[SeriesBrowseItem]
    total: int
    page: int
    limit: int
    total_pages: int


class ContinueWatchingItem(BaseModel):
    id: int
    entity_type: str  # "MOVIE" or "EPISODE"
    title: str
    subtitle: Optional[str] = None  # e.g., "S03E04 - Green Light"
    poster_path: Optional[str] = None
    backdrop_path: Optional[str] = None
    position_seconds: float
    duration_seconds: float
    progress_percent: float
    last_watched_at: Optional[datetime] = None
    movie_id: Optional[int] = None
    series_id: Optional[int] = None
    season_number: Optional[int] = None
    episode_number: Optional[int] = None


class RecentlyWatchedItem(BaseModel):
    id: int
    entity_type: str  # "MOVIE" or "EPISODE"
    title: str
    subtitle: Optional[str] = None
    poster_path: Optional[str] = None
    backdrop_path: Optional[str] = None
    watched_at: datetime
    completed: bool
    movie_id: Optional[int] = None
    series_id: Optional[int] = None
    season_number: Optional[int] = None
    episode_number: Optional[int] = None


class SearchResponse(BaseModel):
    query: str
    movies: List[MovieBrowseItem]
    series: List[SeriesBrowseItem]
    episodes: List[EpisodeItem]
    total_results: int


class HomeResponse(BaseModel):
    hero: Optional[Dict[str, Any]] = None
    continue_watching: List[ContinueWatchingItem] = []
    recently_watched: List[RecentlyWatchedItem] = []
    recently_added_movies: List[MovieBrowseItem] = []
    recently_added_series: List[SeriesBrowseItem] = []
    popular_movies: List[MovieBrowseItem] = []
    popular_series: List[SeriesBrowseItem] = []
    needs_review_count: int = 0


class WatchStateUpdate(BaseModel):
    is_watched: Optional[bool] = None
    position_seconds: Optional[float] = None
    duration_seconds: Optional[float] = None
    completed: Optional[bool] = None


class WatchStateResponse(BaseModel):
    entity_type: str
    entity_id: int
    is_watched: bool
    last_position_seconds: float
    last_watched_at: Optional[datetime] = None
    completed: bool
