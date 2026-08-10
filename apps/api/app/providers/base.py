from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class MetadataSearchResult(BaseModel):
    id: int
    title: str
    original_title: Optional[str] = None
    media_type: str # movie or series
    year: Optional[int] = None
    release_date: Optional[str] = None
    overview: Optional[str] = None
    poster_path: Optional[str] = None
    backdrop_path: Optional[str] = None
    vote_average: Optional[float] = None
    popularity: Optional[float] = None


class MovieMetadata(BaseModel):
    id: int
    title: str
    original_title: Optional[str] = None
    overview: Optional[str] = None
    release_date: Optional[str] = None
    year: Optional[int] = None
    runtime_minutes: Optional[int] = None
    vote_average: Optional[float] = None
    poster_path: Optional[str] = None
    backdrop_path: Optional[str] = None
    genres: List[str] = Field(default_factory=list)
    cast: List[str] = Field(default_factory=list)
    directors: List[str] = Field(default_factory=list)


class EpisodeMetadata(BaseModel):
    id: int
    episode_number: int
    season_number: int
    title: str
    overview: Optional[str] = None
    still_path: Optional[str] = None
    air_date: Optional[str] = None
    vote_average: Optional[float] = None
    runtime_minutes: Optional[int] = None


class SeasonMetadata(BaseModel):
    id: int
    season_number: int
    title: Optional[str] = None
    overview: Optional[str] = None
    poster_path: Optional[str] = None
    episodes: List[EpisodeMetadata] = Field(default_factory=list)


class SeriesMetadata(BaseModel):
    id: int
    title: str
    original_title: Optional[str] = None
    overview: Optional[str] = None
    first_air_date: Optional[str] = None
    year: Optional[int] = None
    vote_average: Optional[float] = None
    poster_path: Optional[str] = None
    backdrop_path: Optional[str] = None
    genres: List[str] = Field(default_factory=list)
    cast: List[str] = Field(default_factory=list)
    seasons: List[SeasonMetadata] = Field(default_factory=list)


class AIIdentificationCandidate(BaseModel):
    title: str
    media_type: str # movie or episode
    season: Optional[int] = None
    episode: Optional[int] = None
    year: Optional[int] = None
    confidence: float
    reasoning: str
    tmdb_id: Optional[int] = None


class AIIdentificationResponse(BaseModel):
    matched_candidate: Optional[AIIdentificationCandidate] = None
    confidence: float
    evidence: List[str] = Field(default_factory=list)
    method_used: str = "llm" # llm, subtitle, vision, transcript
    alternative_candidates: List[AIIdentificationCandidate] = Field(default_factory=list)


class MetadataProvider(ABC):
    @abstractmethod
    async def is_available(self) -> bool:
        pass

    @abstractmethod
    async def search_movie(self, query: str, year: Optional[int] = None) -> List[MetadataSearchResult]:
        pass

    @abstractmethod
    async def search_series(self, query: str, year: Optional[int] = None) -> List[MetadataSearchResult]:
        pass

    @abstractmethod
    async def get_movie(self, movie_id: int) -> Optional[MovieMetadata]:
        pass

    @abstractmethod
    async def get_series(self, series_id: int) -> Optional[SeriesMetadata]:
        pass

    @abstractmethod
    async def get_season(self, series_id: int, season_number: int) -> Optional[SeasonMetadata]:
        pass

    @abstractmethod
    async def get_episode(self, series_id: int, season_number: int, episode_number: int) -> Optional[EpisodeMetadata]:
        pass


class LLMProvider(ABC):
    @abstractmethod
    async def is_available(self) -> bool:
        pass

    @abstractmethod
    async def classify_media(
        self,
        filename: str,
        hints: Optional[Dict[str, Any]] = None,
        subtitles_sample: Optional[str] = None,
    ) -> AIIdentificationResponse:
        pass


class VisionProvider(ABC):
    @abstractmethod
    async def is_available(self) -> bool:
        pass

    @abstractmethod
    async def analyze_frames(
        self,
        frame_paths: List[str],
        candidate_titles: List[str],
    ) -> Dict[str, Any]:
        pass


class TranscriptionProvider(ABC):
    @abstractmethod
    async def is_available(self) -> bool:
        pass

    @abstractmethod
    async def transcribe(self, audio_path: str, max_duration_sec: int = 180) -> str:
        pass


class EmbeddingProvider(ABC):
    @abstractmethod
    async def is_available(self) -> bool:
        pass

    @abstractmethod
    async def embed(self, text: str) -> List[float]:
        pass
