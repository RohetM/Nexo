import enum
from typing import List, Optional
from datetime import datetime
from sqlalchemy import (
    String,
    Integer,
    BigInteger,
    Float,
    Boolean,
    Text,
    ForeignKey,
    Enum,
    Table,
    Column,
    Index,
    JSON,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin


class FileStatus(str, enum.Enum):
    UNSCANNED = "UNSCANNED"
    SCANNED = "SCANNED"
    NEW = "NEW"
    UNCHANGED = "UNCHANGED"
    MODIFIED = "MODIFIED"
    MISSING = "MISSING"
    ANALYZING = "ANALYZING"
    IDENTIFIED = "IDENTIFIED"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    DEFERRED = "DEFERRED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    ORGANIZED = "ORGANIZED"
    FAILED = "FAILED"


class ProbeStatus(str, enum.Enum):
    PENDING = "PENDING"
    SUCCESS = "SUCCESS"
    UNAVAILABLE = "UNAVAILABLE"
    FAILED = "FAILED"


class MediaType(str, enum.Enum):
    MOVIE = "MOVIE"
    SERIES = "SERIES"
    EPISODE = "EPISODE"
    UNKNOWN = "UNKNOWN"


# Many-to-many relationship tables
movie_genres = Table(
    "movie_genres",
    Base.metadata,
    Column("movie_id", Integer, ForeignKey("movies.id", ondelete="CASCADE"), primary_key=True),
    Column("genre_id", Integer, ForeignKey("genres.id", ondelete="CASCADE"), primary_key=True),
)

series_genres = Table(
    "series_genres",
    Base.metadata,
    Column("series_id", Integer, ForeignKey("series.id", ondelete="CASCADE"), primary_key=True),
    Column("genre_id", Integer, ForeignKey("genres.id", ondelete="CASCADE"), primary_key=True),
)


class MediaRoot(Base, TimestampMixin):
    __tablename__ = "media_roots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    path: Mapped[str] = mapped_column(String(1024), unique=True, nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_scanned_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    last_scan_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    files: Mapped[List["MediaFile"]] = relationship("MediaFile", back_populates="root", cascade="all, delete-orphan")
    scan_jobs: Mapped[List["ScanJob"]] = relationship("ScanJob", back_populates="root", cascade="all, delete-orphan")


class MediaFile(Base, TimestampMixin):
    __tablename__ = "media_files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    media_root_id: Mapped[int] = mapped_column(Integer, ForeignKey("media_roots.id", ondelete="CASCADE"), nullable=False, index=True)
    
    file_path: Mapped[str] = mapped_column(String(1024), unique=True, nullable=False, index=True)
    original_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    relative_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    filename: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    extension: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False) # in bytes
    modified_at: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    fingerprint: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    
    scan_status: Mapped[FileStatus] = mapped_column(
        Enum(FileStatus), default=FileStatus.NEW, nullable=False, index=True
    )
    probe_status: Mapped[ProbeStatus] = mapped_column(
        Enum(ProbeStatus), default=ProbeStatus.PENDING, nullable=False, index=True
    )
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    duplicate_of_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("media_files.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Content-only fingerprint used for duplicate detection (mtime-independent)
    content_fingerprint: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    probe_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Extracted technical metadata
    duration: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    height: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    video_codec: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    audio_codec: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    container: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    bitrate: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    frame_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pixel_format: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    audio_channels: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    audio_sample_rate: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    audio_language: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    has_subtitles: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    subtitle_languages: Mapped[Optional[List[str]]] = mapped_column(JSON, default=list, nullable=True)
    raw_probe_data: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    root: Mapped["MediaRoot"] = relationship("MediaRoot", back_populates="files")
    movie: Mapped[Optional["Movie"]] = relationship("Movie", back_populates="media_file", uselist=False)
    episode: Mapped[Optional["Episode"]] = relationship("Episode", back_populates="media_file", uselist=False)
    identification_results: Mapped[List["IdentificationResult"]] = relationship("IdentificationResult", back_populates="media_file", cascade="all, delete-orphan")


class Genre(Base, TimestampMixin):
    __tablename__ = "genres"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tmdb_id: Mapped[Optional[int]] = mapped_column(Integer, unique=True, nullable=True)
    name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)


class Movie(Base, TimestampMixin):
    __tablename__ = "movies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    media_file_id: Mapped[int] = mapped_column(Integer, ForeignKey("media_files.id", ondelete="SET NULL"), unique=True, nullable=True)
    tmdb_id: Mapped[Optional[int]] = mapped_column(Integer, index=True, nullable=True)
    
    title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    original_title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    overview: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    release_date: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    year: Mapped[Optional[int]] = mapped_column(Integer, index=True, nullable=True)
    runtime_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    vote_average: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    poster_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    backdrop_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    
    # Watched state
    is_watched: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_position_seconds: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    last_watched_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)

    media_file: Mapped[Optional["MediaFile"]] = relationship("MediaFile", back_populates="movie")
    genres: Mapped[List["Genre"]] = relationship("Genre", secondary=movie_genres)


class Series(Base, TimestampMixin):
    __tablename__ = "series"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tmdb_id: Mapped[Optional[int]] = mapped_column(Integer, index=True, nullable=True)
    
    title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    original_title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    overview: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    first_air_date: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    year: Mapped[Optional[int]] = mapped_column(Integer, index=True, nullable=True)
    vote_average: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    poster_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    backdrop_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)

    seasons: Mapped[List["Season"]] = relationship("Season", back_populates="series", cascade="all, delete-orphan")
    genres: Mapped[List["Genre"]] = relationship("Genre", secondary=series_genres)


class Season(Base, TimestampMixin):
    __tablename__ = "seasons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    series_id: Mapped[int] = mapped_column(Integer, ForeignKey("series.id", ondelete="CASCADE"), nullable=False)
    tmdb_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    
    season_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    overview: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    poster_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    air_date: Mapped[Optional[datetime]] = mapped_column(nullable=True)

    series: Mapped["Series"] = relationship("Series", back_populates="seasons")
    episodes: Mapped[List["Episode"]] = relationship("Episode", back_populates="season", cascade="all, delete-orphan")


class Episode(Base, TimestampMixin):
    __tablename__ = "episodes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    season_id: Mapped[int] = mapped_column(Integer, ForeignKey("seasons.id", ondelete="CASCADE"), nullable=False)
    media_file_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("media_files.id", ondelete="SET NULL"), unique=True, nullable=True)
    tmdb_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    
    episode_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    overview: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    still_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    air_date: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    vote_average: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    runtime_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Watched state
    is_watched: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_position_seconds: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    last_watched_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)

    season: Mapped["Season"] = relationship("Season", back_populates="episodes")
    media_file: Mapped[Optional["MediaFile"]] = relationship("MediaFile", back_populates="episode")


class MediaMetadataCache(Base, TimestampMixin):
    __tablename__ = "media_metadata_cache"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cache_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    data: Mapped[dict] = mapped_column(JSON, nullable=False)
    expires_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
