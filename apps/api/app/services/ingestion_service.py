"""
Library Ingestion Service
--------------------------
Promotes accepted IdentificationResult records into Movie / Series / Season / Episode
database rows so the library browse API returns real scanned content.

This is the pipeline step that bridges:
  MediaFile (scanned) → IdentificationResult (identified) → Movie / Episode (library)

Usage:
    service = LibraryIngestionService(db)
    summary = await service.ingest_all()          # ingest all accepted results
    summary = await service.ingest_root(root_id)  # ingest a specific media root
"""
from typing import Optional, Dict, Any, List
from datetime import datetime, timezone
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.logging import logger
from app.models.media import (
    MediaFile,
    MediaRoot,
    FileStatus,
    Movie,
    Series,
    Season,
    Episode,
    Genre,
)
from app.models.job import IdentificationResult
from app.services.metadata_service import MetadataService
from app.providers.base import MovieMetadata, SeriesMetadata


class IngestionSummary:
    def __init__(self):
        self.total: int = 0
        self.movies_created: int = 0
        self.movies_updated: int = 0
        self.episodes_created: int = 0
        self.episodes_updated: int = 0
        self.skipped: int = 0
        self.errors: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total": self.total,
            "movies_created": self.movies_created,
            "movies_updated": self.movies_updated,
            "episodes_created": self.episodes_created,
            "episodes_updated": self.episodes_updated,
            "skipped": self.skipped,
            "errors": self.errors,
        }


class LibraryIngestionService:
    """Converts accepted identification results into browsable library records."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.metadata_service = MetadataService(db=db)

    async def ingest_all(self) -> IngestionSummary:
        """Ingest all media files with accepted identification results."""
        res = await self.db.execute(
            select(MediaFile).where(
                MediaFile.scan_status.in_([
                    FileStatus.IDENTIFIED, FileStatus.ORGANIZED,
                    FileStatus.NEW, FileStatus.SCANNED,
                ])
            )
        )
        files = res.scalars().all()
        return await self._ingest_files(files)

    async def ingest_root(self, media_root_id: int) -> IngestionSummary:
        """Ingest media files belonging to a specific media root."""
        res = await self.db.execute(
            select(MediaFile).where(
                MediaFile.media_root_id == media_root_id,
                MediaFile.scan_status.in_([
                    FileStatus.IDENTIFIED, FileStatus.ORGANIZED,
                    FileStatus.NEW, FileStatus.SCANNED,
                ])
            )
        )
        files = res.scalars().all()
        return await self._ingest_files(files)

    async def ingest_file(self, media_file: MediaFile) -> bool:
        """Ingest a single media file. Returns True if a library record was created/updated."""
        # Fetch the latest accepted identification result
        result_res = await self.db.execute(
            select(IdentificationResult)
            .where(
                IdentificationResult.media_file_id == media_file.id,
                IdentificationResult.is_accepted == True,
            )
            .order_by(IdentificationResult.created_at.desc())
        )
        id_result = result_res.scalar_one_or_none()

        if not id_result:
            logger.debug(f"No accepted identification for {media_file.filename}, skipping ingest.")
            return False

        try:
            if id_result.media_type == "MOVIE":
                await self._ingest_movie(media_file, id_result)
            elif id_result.media_type in ("EPISODE", "TV"):
                await self._ingest_episode(media_file, id_result)
            else:
                # Unknown type — treat as movie if we have a title
                if id_result.title:
                    await self._ingest_movie(media_file, id_result)

            media_file.scan_status = FileStatus.ORGANIZED
            await self.db.commit()
            return True

        except Exception as e:
            logger.error(f"Failed to ingest {media_file.filename}: {e}", exc_info=True)
            await self.db.rollback()
            return False

    # ------------------------------------------------------------------ #
    # Private helpers                                                       #
    # ------------------------------------------------------------------ #

    async def _ingest_files(self, files: List[MediaFile]) -> IngestionSummary:
        summary = IngestionSummary()
        summary.total = len(files)

        for mf in files:
            result_res = await self.db.execute(
                select(IdentificationResult)
                .where(
                    IdentificationResult.media_file_id == mf.id,
                    IdentificationResult.is_accepted == True,
                )
                .order_by(IdentificationResult.created_at.desc())
            )
            id_result = result_res.scalar_one_or_none()

            if not id_result:
                summary.skipped += 1
                continue

            try:
                if id_result.media_type == "MOVIE":
                    created = await self._ingest_movie(mf, id_result)
                    if created:
                        summary.movies_created += 1
                    else:
                        summary.movies_updated += 1
                elif id_result.media_type in ("EPISODE", "TV"):
                    created = await self._ingest_episode(mf, id_result)
                    if created:
                        summary.episodes_created += 1
                    else:
                        summary.episodes_updated += 1
                else:
                    if id_result.title:
                        created = await self._ingest_movie(mf, id_result)
                        if created:
                            summary.movies_created += 1
                        else:
                            summary.movies_updated += 1
                    else:
                        summary.skipped += 1
                        continue

                mf.scan_status = FileStatus.ORGANIZED
                await self.db.commit()

            except Exception as e:
                logger.error(f"Failed to ingest {mf.filename}: {e}", exc_info=True)
                await self.db.rollback()
                summary.errors += 1

        return summary

    async def _get_or_create_genre(self, name: str) -> Genre:
        """Get or create a genre by name."""
        res = await self.db.execute(select(Genre).where(Genre.name == name))
        genre = res.scalar_one_or_none()
        if not genre:
            genre = Genre(name=name)
            self.db.add(genre)
            await self.db.flush()
        return genre

    async def _resolve_genres(self, genre_names: List[str]) -> List[Genre]:
        return [await self._get_or_create_genre(g) for g in genre_names if g]

    async def _ingest_movie(self, mf: MediaFile, id_result: IdentificationResult) -> bool:
        """Create or update a Movie record. Returns True if newly created."""
        # Check if a Movie already linked to this MediaFile
        # Eager-load genres: reassigning `existing.genres` would otherwise lazy-load
        # the old collection and raise MissingGreenlet in async SQLAlchemy.
        existing_res = await self.db.execute(
            select(Movie)
            .options(selectinload(Movie.genres))
            .where(Movie.media_file_id == mf.id)
        )
        existing = existing_res.scalar_one_or_none()

        # Also check by tmdb_id to avoid duplicates when same film is in multiple files
        tmdb_movie: Optional[MovieMetadata] = None
        if id_result.tmdb_id:
            try:
                tmdb_movie = await self.metadata_service.get_movie(id_result.tmdb_id)
            except Exception:
                pass

        title = (tmdb_movie.title if tmdb_movie else None) or id_result.title or mf.filename
        original_title = (tmdb_movie.original_title if tmdb_movie else None) or title
        overview = (tmdb_movie.overview if tmdb_movie else None)
        year = (tmdb_movie.year if tmdb_movie else None) or id_result.year
        runtime_minutes = (tmdb_movie.runtime_minutes if tmdb_movie else None)
        vote_average = (tmdb_movie.vote_average if tmdb_movie else None)
        poster_path = (tmdb_movie.poster_path if tmdb_movie else None)
        backdrop_path = (tmdb_movie.backdrop_path if tmdb_movie else None)

        genre_names: List[str] = (tmdb_movie.genres if tmdb_movie and tmdb_movie.genres else [])

        if existing:
            # Update metadata in place
            existing.tmdb_id = id_result.tmdb_id
            existing.title = title
            existing.original_title = original_title
            existing.overview = overview or existing.overview
            existing.year = year or existing.year
            existing.runtime_minutes = runtime_minutes or existing.runtime_minutes
            existing.vote_average = vote_average or existing.vote_average
            existing.poster_path = poster_path or existing.poster_path
            existing.backdrop_path = backdrop_path or existing.backdrop_path
            if genre_names:
                existing.genres = await self._resolve_genres(genre_names)
            await self.db.flush()
            return False
        else:
            movie = Movie(
                media_file_id=mf.id,
                tmdb_id=id_result.tmdb_id,
                title=title,
                original_title=original_title,
                overview=overview,
                year=year,
                runtime_minutes=runtime_minutes,
                vote_average=vote_average,
                poster_path=poster_path,
                backdrop_path=backdrop_path,
            )
            if genre_names:
                movie.genres = await self._resolve_genres(genre_names)
            self.db.add(movie)
            await self.db.flush()
            return True

    async def _ingest_episode(self, mf: MediaFile, id_result: IdentificationResult) -> bool:
        """Create or update Series/Season/Episode records. Returns True if episode newly created."""
        # Fetch series metadata from provider
        tmdb_series: Optional[SeriesMetadata] = None
        if id_result.tmdb_id:
            try:
                tmdb_series = await self.metadata_service.get_series(id_result.tmdb_id)
            except Exception:
                pass

        show_title = (tmdb_series.title if tmdb_series else None) or id_result.title or mf.filename
        show_year = (tmdb_series.year if tmdb_series else None) or id_result.year
        show_overview = (tmdb_series.overview if tmdb_series else None)
        show_poster = (tmdb_series.poster_path if tmdb_series else None)
        show_backdrop = (tmdb_series.backdrop_path if tmdb_series else None)
        show_vote = (tmdb_series.vote_average if tmdb_series else None)
        genre_names: List[str] = (tmdb_series.genres if tmdb_series and tmdb_series.genres else [])

        season_num = id_result.season or 1
        episode_num = id_result.episode or 1

        # Get or create Series
        series_res = await self.db.execute(
            select(Series).where(Series.tmdb_id == id_result.tmdb_id)
            if id_result.tmdb_id else
            select(Series).where(Series.title == show_title)
        )
        series = series_res.scalar_one_or_none()
        if not series:
            series = Series(
                tmdb_id=id_result.tmdb_id,
                title=show_title,
                original_title=(tmdb_series.original_title if tmdb_series else None) or show_title,
                overview=show_overview,
                year=show_year,
                vote_average=show_vote,
                poster_path=show_poster,
                backdrop_path=show_backdrop,
            )
            if genre_names:
                series.genres = await self._resolve_genres(genre_names)
            self.db.add(series)
            await self.db.flush()
        else:
            # Update series metadata
            if show_poster and not series.poster_path:
                series.poster_path = show_poster
            if show_backdrop and not series.backdrop_path:
                series.backdrop_path = show_backdrop
            if show_overview and not series.overview:
                series.overview = show_overview
            if show_vote and not series.vote_average:
                series.vote_average = show_vote

        # Get or create Season
        season_res = await self.db.execute(
            select(Season).where(
                Season.series_id == series.id,
                Season.season_number == season_num,
            )
        )
        season = season_res.scalar_one_or_none()
        if not season:
            # Try to get season metadata
            season_poster = None
            season_title = f"Season {season_num}"
            if tmdb_series and tmdb_series.seasons:
                for s in tmdb_series.seasons:
                    if s.season_number == season_num:
                        season_poster = s.poster_path
                        season_title = s.title or season_title
                        break

            season = Season(
                series_id=series.id,
                season_number=season_num,
                title=season_title,
                poster_path=season_poster,
            )
            self.db.add(season)
            await self.db.flush()

        # Get or create Episode
        ep_res = await self.db.execute(
            select(Episode).where(
                Episode.season_id == season.id,
                Episode.episode_number == episode_num,
            )
        )
        existing_ep = ep_res.scalar_one_or_none()

        # Try to get episode metadata
        ep_title = f"Episode {episode_num}"
        ep_overview = None
        ep_runtime = None
        ep_vote = None
        ep_still = None
        if tmdb_series and tmdb_series.seasons:
            for s in tmdb_series.seasons:
                if s.season_number == season_num:
                    for ep in s.episodes:
                        if ep.episode_number == episode_num:
                            ep_title = ep.title or ep_title
                            ep_overview = ep.overview
                            ep_runtime = ep.runtime_minutes
                            ep_vote = ep.vote_average
                            ep_still = ep.still_path
                            break

        if existing_ep:
            # Update media_file link if not set
            if not existing_ep.media_file_id:
                existing_ep.media_file_id = mf.id
            return False
        else:
            episode = Episode(
                season_id=season.id,
                media_file_id=mf.id,
                episode_number=episode_num,
                title=ep_title,
                overview=ep_overview,
                runtime_minutes=ep_runtime,
                vote_average=ep_vote,
                still_path=ep_still,
            )
            self.db.add(episode)
            await self.db.flush()
            return True
