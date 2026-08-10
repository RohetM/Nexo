import re
from pathlib import Path
from typing import Optional, List
from app.media.parser.schema import ParsedMedia
from app.media.parser.cleaner import ReleaseTagCleaner
from app.media.parser.episode import EpisodeParser
from app.media.parser.movie import MovieParser


class MediaFilenameParser:
    """Master deterministic filename parser for movies and TV episodes."""

    def parse(self, filename: str) -> ParsedMedia:
        stem = Path(filename).stem
        tech_meta = ReleaseTagCleaner.extract_technical_metadata(stem)
        part = ReleaseTagCleaner.extract_part(stem)
        release_group = ReleaseTagCleaner.extract_release_group(stem)

        # 1. Try Episode Parser first (TV shows take precedence when SxxExx or 1x02 is explicit)
        ep_match = EpisodeParser.parse_episode(stem)
        if ep_match and ep_match["raw_title"]:
            cleaned_title = ReleaseTagCleaner.clean_title(ep_match["raw_title"])
            norm_title = ReleaseTagCleaner.normalize_for_comparison(cleaned_title)

            # Confidence based on pattern clarity
            confidence = 0.95
            flags = ["explicit_tv_pattern"]
            if ep_match["is_multi_episode"]:
                flags.append("multi_episode")
                confidence = 0.97
            if ep_match["pattern_type"] == "ep_only" and not ep_match["season"]:
                confidence = 0.65 # Season is missing
                flags.append("missing_season")

            return ParsedMedia(
                raw_filename=filename,
                media_type="EPISODE",
                title=cleaned_title or ep_match["raw_title"],
                normalized_title=norm_title,
                season=ep_match["season"],
                episode=ep_match["episode"],
                episode_end=ep_match["episode_end"],
                is_multi_episode=ep_match["is_multi_episode"],
                part=part,
                resolution=tech_meta["resolution"],
                quality=tech_meta["resolution"],
                video_codec=tech_meta["video_codec"],
                audio_codec=tech_meta["audio_codec"],
                source=tech_meta["source"],
                release_group=release_group,
                parser_confidence=confidence,
                parser_flags=flags,
            )

        # 2. Try Movie Parser (detects release year and boundary)
        movie_match = MovieParser.parse_movie(stem)
        if movie_match and movie_match["raw_title"]:
            cleaned_title = ReleaseTagCleaner.clean_title(movie_match["raw_title"])
            norm_title = ReleaseTagCleaner.normalize_for_comparison(cleaned_title)

            # Check if cleaned title is meaningful
            if len(norm_title) >= 2:
                confidence = 0.92
                flags = ["explicit_movie_year"]
                if tech_meta["resolution"] or tech_meta["source"]:
                    confidence = 0.96
                    flags.append("standard_scene_release")

                return ParsedMedia(
                    raw_filename=filename,
                    media_type="MOVIE",
                    title=cleaned_title or movie_match["raw_title"],
                    normalized_title=norm_title,
                    year=movie_match["year"],
                    part=part,
                    resolution=tech_meta["resolution"],
                    quality=tech_meta["resolution"],
                    video_codec=tech_meta["video_codec"],
                    audio_codec=tech_meta["audio_codec"],
                    source=tech_meta["source"],
                    release_group=release_group,
                    parser_confidence=confidence,
                    parser_flags=flags,
                )

        # 3. Fallback / Ambiguous Raw Filename
        cleaned_title = ReleaseTagCleaner.clean_title(stem)
        norm_title = ReleaseTagCleaner.normalize_for_comparison(cleaned_title)

        return ParsedMedia(
            raw_filename=filename,
            media_type="UNKNOWN",
            title=cleaned_title or stem,
            normalized_title=norm_title,
            part=part,
            resolution=tech_meta["resolution"],
            quality=tech_meta["resolution"],
            video_codec=tech_meta["video_codec"],
            audio_codec=tech_meta["audio_codec"],
            source=tech_meta["source"],
            release_group=release_group,
            parser_confidence=0.20,
            parser_flags=["unstructured_filename"],
        )
