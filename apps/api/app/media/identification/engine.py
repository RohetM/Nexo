from typing import List, Optional, Dict, Any
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import logger
from app.models.media import MediaFile, FileStatus, MediaType, Movie, Series, Season, Episode
from app.models.job import IdentificationResult
from app.media.parser.filename_parser import MediaFilenameParser
from app.media.parser.schema import ParsedMedia
from app.media.identification.confidence import ConfidenceEngine, ConfidenceScoreResult
from app.services.metadata_service import MetadataService


class IdentificationEngine:
    """Deterministic identification and candidate generation engine using MetadataService."""

    def __init__(self, db: AsyncSession, metadata_service: Optional[MetadataService] = None):
        self.db = db
        self.parser = MediaFilenameParser()
        self.metadata_service = metadata_service or MetadataService(db=db)

    async def identify_file(self, media_file: MediaFile) -> IdentificationResult:
        logger.info(f"Running deterministic identification for: {media_file.filename}")

        # 1. Parse filename
        folder_parts = ()
        try:
            from pathlib import PurePath
            rel = (media_file.relative_path or "").replace("\\", "/")
            folder_parts = PurePath(rel).parent.parts
        except Exception:
            pass
        parsed = self.parser.parse(media_file.filename, folder_parts=folder_parts)
        
        candidates: List[Dict[str, Any]] = []
        top_match_title = parsed.title
        top_media_type = parsed.media_type
        top_season = parsed.season
        top_episode = parsed.episode
        top_year = parsed.year
        top_tmdb_id = None
        top_score = parsed.parser_confidence
        top_evidence: List[str] = [f"✓ Parsed filename structure: {parsed.title}"] + [f"✓ Flag: {f}" for f in parsed.parser_flags]

        # 2. Query Metadata Provider via MetadataService (with caching)
        if len(parsed.normalized_title) >= 2:
            if parsed.media_type == "EPISODE":
                try:
                    series_matches = await self.metadata_service.search_series(parsed.title, parsed.year)
                    for sm in series_matches[:5]:
                        show_meta = await self.metadata_service.get_series(sm.id)
                        ep_runtime = None
                        if show_meta and parsed.season and parsed.episode:
                            ep_meta = await self.metadata_service.get_episode(sm.id, parsed.season, parsed.episode)
                            if ep_meta:
                                ep_runtime = ep_meta.runtime_minutes

                        score_res = ConfidenceEngine.score_tv_candidate(
                            parsed=parsed,
                            candidate_title=sm.title,
                            candidate_season=parsed.season,
                            candidate_episode=parsed.episode,
                            candidate_year=sm.year,
                            candidate_runtime_min=ep_runtime or 45,
                            file_duration_sec=media_file.duration,
                        )

                        final_score = score_res.score
                        warnings = list(score_res.warnings)
                        if "season_assumed" in parsed.parser_flags:
                            # Season 1 was a guess (no season in the filename/folder): never auto-accept,
                            # but stay above the bulk-approve threshold so the user can confirm in one click.
                            final_score = min(final_score, 0.86)
                            warnings.append("△ Season assumed to be 1 (not stated in filename or folder)")

                        candidate_entry = {
                            "tmdb_id": sm.id,
                            "title": sm.title,
                            "media_type": "EPISODE",
                            "season": parsed.season,
                            "episode": parsed.episode,
                            "year": sm.year,
                            "overview": sm.overview,
                            "poster_path": sm.poster_path,
                            "score": final_score,
                            "evidence": score_res.evidence,
                            "warnings": warnings,
                        }
                        candidates.append(candidate_entry)
                except Exception as e:
                    logger.warning(f"Error querying TV metadata for {parsed.title}: {e}")

            elif parsed.media_type == "MOVIE":
                try:
                    movie_matches = await self.metadata_service.search_movies(parsed.title, parsed.year)
                    for mm in movie_matches[:5]:
                        movie_meta = await self.metadata_service.get_movie(mm.id)
                        runtime = movie_meta.runtime_minutes if movie_meta else None

                        score_res = ConfidenceEngine.score_movie_candidate(
                            parsed=parsed,
                            candidate_title=mm.title,
                            candidate_year=mm.year,
                            candidate_runtime_min=runtime,
                            file_duration_sec=media_file.duration,
                        )

                        candidate_entry = {
                            "tmdb_id": mm.id,
                            "title": mm.title,
                            "media_type": "MOVIE",
                            "season": None,
                            "episode": None,
                            "year": mm.year,
                            "overview": mm.overview,
                            "poster_path": mm.poster_path,
                            "score": score_res.score,
                            "evidence": score_res.evidence,
                            "warnings": score_res.warnings,
                        }
                        candidates.append(candidate_entry)
                except Exception as e:
                    logger.warning(f"Error querying Movie metadata for {parsed.title}: {e}")

            else: # UNKNOWN
                try:
                    movie_matches = await self.metadata_service.search_movies(parsed.title)
                    for mm in movie_matches[:3]:
                        score_res = ConfidenceEngine.score_movie_candidate(
                            parsed=parsed,
                            candidate_title=mm.title,
                            candidate_year=mm.year,
                            file_duration_sec=media_file.duration,
                        )
                        # Penalize unknown filename baseline
                        adjusted_score = round(score_res.score * 0.60, 4)
                        candidates.append({
                            "tmdb_id": mm.id,
                            "title": mm.title,
                            "media_type": "MOVIE",
                            "year": mm.year,
                            "score": adjusted_score,
                            "evidence": score_res.evidence + ["△ Ambiguous unclassified filename"],
                            "warnings": score_res.warnings,
                        })
                except Exception as e:
                    logger.warning(f"Error querying fallback metadata for {parsed.title}: {e}")

        # 3. Sort candidates by score descending
        candidates.sort(key=lambda c: c["score"], reverse=True)

        if candidates:
            best = candidates[0]
            top_match_title = best["title"]
            top_media_type = best["media_type"]
            top_season = best.get("season")
            top_episode = best.get("episode")
            top_year = best.get("year")
            top_tmdb_id = best.get("tmdb_id")
            top_score = best["score"]
            top_evidence = best["evidence"]

        is_auto_accepted = top_score >= settings.AUTO_ACCEPT_CONFIDENCE

        # 4. Remove previous identification records for this file
        await self.db.execute(
            delete(IdentificationResult).where(IdentificationResult.media_file_id == media_file.id)
        )

        # 5. Create new IdentificationResult record
        result = IdentificationResult(
            media_file_id=media_file.id,
            media_type=top_media_type,
            title=top_match_title,
            year=top_year,
            season=top_season,
            episode=top_episode,
            tmdb_id=top_tmdb_id,
            confidence=top_score,
            evidence=top_evidence,
            method="deterministic",
            is_accepted=is_auto_accepted,
            is_reviewed=False,
            candidates=candidates,
        )
        self.db.add(result)

        # Update MediaFile scan_status
        if is_auto_accepted:
            media_file.scan_status = FileStatus.IDENTIFIED
        else:
            media_file.scan_status = FileStatus.NEEDS_REVIEW

        await self.db.commit()
        await self.db.refresh(result)

        # Auto-sync ReviewItem for human-in-the-loop review queue
        try:
            from app.services.review_service import ReviewService
            review_service = ReviewService(self.db)
            await review_service.get_or_create_review_item(media_file.id)
        except Exception as rev_err:
            logger.warning(f"Could not auto-create review item for {media_file.id}: {rev_err}")

        logger.info(
            f"Identification complete for {media_file.filename}: {top_match_title} (Score: {top_score}, Status: {media_file.scan_status})"
        )
        return result
