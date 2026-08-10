import pytest
from app.media.parser.schema import ParsedMedia
from app.media.identification.confidence import ConfidenceEngine


def test_tv_exact_match_scoring():
    parsed = ParsedMedia(
        raw_filename="Breaking.Bad.S03E04.1080p.mkv",
        media_type="EPISODE",
        title="Breaking Bad",
        normalized_title="breaking bad",
        season=3,
        episode=4,
    )
    result = ConfidenceEngine.score_tv_candidate(
        parsed=parsed,
        candidate_title="Breaking Bad",
        candidate_season=3,
        candidate_episode=4,
        candidate_year=2008,
        candidate_runtime_min=47,
        file_duration_sec=2820.0, # 47 minutes
    )
    assert result.score >= 0.95
    assert len(result.evidence) >= 3
    assert len(result.warnings) == 0


def test_tv_season_mismatch_penalty():
    parsed = ParsedMedia(
        raw_filename="Breaking.Bad.S02E07.mkv",
        media_type="EPISODE",
        title="Breaking Bad",
        normalized_title="breaking bad",
        season=2,
        episode=7,
    )
    result = ConfidenceEngine.score_tv_candidate(
        parsed=parsed,
        candidate_title="Breaking Bad",
        candidate_season=3, # Mismatch
        candidate_episode=7,
    )
    assert result.score < 0.85
    assert any("Season mismatch" in w for w in result.warnings)


def test_movie_exact_match_scoring():
    parsed = ParsedMedia(
        raw_filename="The.Dark.Knight.2008.1080p.mkv",
        media_type="MOVIE",
        title="The Dark Knight",
        normalized_title="the dark knight",
        year=2008,
        resolution="1080p",
    )
    result = ConfidenceEngine.score_movie_candidate(
        parsed=parsed,
        candidate_title="The Dark Knight",
        candidate_year=2008,
        candidate_runtime_min=152,
        file_duration_sec=9120.0,
    )
    assert result.score >= 0.95
    assert len(result.evidence) >= 3
    assert len(result.warnings) == 0


def test_movie_year_mismatch_penalty():
    parsed = ParsedMedia(
        raw_filename="The.Dark.Knight.1995.1080p.mkv",
        media_type="MOVIE",
        title="The Dark Knight",
        normalized_title="the dark knight",
        year=1995,
    )
    result = ConfidenceEngine.score_movie_candidate(
        parsed=parsed,
        candidate_title="The Dark Knight",
        candidate_year=2008,
    )
    assert result.score < 0.80
    assert any("Year mismatch" in w for w in result.warnings)
