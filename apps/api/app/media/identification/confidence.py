from typing import Dict, Any, List, Optional, Tuple
from app.media.parser.schema import ParsedMedia
from app.media.identification.similarity import calculate_text_similarity


class ConfidenceScoreResult:
    def __init__(
        self,
        score: float,
        evidence: List[str],
        warnings: List[str],
        breakdown: Dict[str, float],
    ):
        self.score = round(max(0.0, min(1.0, score)), 4)
        self.evidence = evidence
        self.warnings = warnings
        self.breakdown = breakdown


class ConfidenceEngine:
    """Heuristic confidence calculation engine with explainable evidence breakdown."""

    @classmethod
    def score_tv_candidate(
        cls,
        parsed: ParsedMedia,
        candidate_title: str,
        candidate_season: Optional[int],
        candidate_episode: Optional[int],
        candidate_year: Optional[int] = None,
        candidate_runtime_min: Optional[int] = None,
        file_duration_sec: Optional[float] = None,
    ) -> ConfidenceScoreResult:
        evidence = []
        warnings = []
        breakdown = {}

        # 1. Title similarity (40%)
        title_sim = calculate_text_similarity(parsed.title, candidate_title)
        breakdown["title_similarity"] = title_sim
        if title_sim >= 0.95:
            evidence.append(f"✓ Exact title match: '{candidate_title}' ({title_sim:.2f})")
        elif title_sim >= 0.70:
            evidence.append(f"✓ High title similarity: '{candidate_title}' ({title_sim:.2f})")
        else:
            warnings.append(f"△ Moderate/low title match: '{candidate_title}' ({title_sim:.2f})")

        # 2. Season match (20%)
        season_score = 0.0
        if parsed.season is not None and candidate_season is not None:
            if parsed.season == candidate_season:
                season_score = 1.0
                evidence.append(f"✓ Exact season match: Season {candidate_season}")
            else:
                season_score = 0.0
                warnings.append(f"✗ Season mismatch (Parsed: S{parsed.season:02d}, Candidate: S{candidate_season:02d})")
        elif parsed.season is None:
            season_score = 0.4
            warnings.append("△ Season not specified in filename")
        breakdown["season_score"] = season_score

        # 3. Episode match (20%)
        episode_score = 0.0
        if parsed.episode is not None and candidate_episode is not None:
            if parsed.episode == candidate_episode:
                episode_score = 1.0
                evidence.append(f"✓ Exact episode match: Episode {candidate_episode}")
            else:
                episode_score = 0.0
                warnings.append(f"✗ Episode mismatch (Parsed: E{parsed.episode:02d}, Candidate: E{candidate_episode:02d})")
        elif parsed.episode is None:
            episode_score = 0.3
            warnings.append("△ Episode number not specified in filename")
        breakdown["episode_score"] = episode_score

        # 4. Year match (10%)
        year_score = 0.8 # Default neutral
        if parsed.year and candidate_year:
            if abs(parsed.year - candidate_year) <= 1:
                year_score = 1.0
                evidence.append(f"✓ Release year match: {candidate_year}")
            else:
                year_score = 0.2
                warnings.append(f"△ Year difference (Parsed: {parsed.year}, Series: {candidate_year})")
        breakdown["year_score"] = year_score

        # 5. Runtime match (10%)
        runtime_score = 0.8
        if file_duration_sec and candidate_runtime_min:
            file_min = file_duration_sec / 60.0
            diff = abs(file_min - candidate_runtime_min)
            if diff <= 3.0:
                runtime_score = 1.0
                evidence.append(f"✓ Runtime match: {int(file_min)} min matches expected {candidate_runtime_min} min")
            elif diff <= 10.0:
                runtime_score = 0.8
                evidence.append(f"✓ Runtime compatible: {int(file_min)} min (expected ~{candidate_runtime_min} min)")
            else:
                runtime_score = 0.4
                warnings.append(f"△ Runtime variance: {int(file_min)} min vs expected {candidate_runtime_min} min")
        breakdown["runtime_score"] = runtime_score

        # Weighted aggregate
        total_score = (
            title_sim * 0.40
            + season_score * 0.20
            + episode_score * 0.20
            + year_score * 0.10
            + runtime_score * 0.10
        )

        return ConfidenceScoreResult(
            score=total_score,
            evidence=evidence,
            warnings=warnings,
            breakdown=breakdown,
        )

    @classmethod
    def score_movie_candidate(
        cls,
        parsed: ParsedMedia,
        candidate_title: str,
        candidate_year: Optional[int],
        candidate_runtime_min: Optional[int] = None,
        file_duration_sec: Optional[float] = None,
    ) -> ConfidenceScoreResult:
        evidence = []
        warnings = []
        breakdown = {}

        # 1. Title similarity (55%)
        title_sim = calculate_text_similarity(parsed.title, candidate_title)
        breakdown["title_similarity"] = title_sim
        if title_sim >= 0.95:
            evidence.append(f"✓ Exact title match: '{candidate_title}' ({title_sim:.2f})")
        elif title_sim >= 0.70:
            evidence.append(f"✓ High title similarity: '{candidate_title}' ({title_sim:.2f})")
        else:
            warnings.append(f"△ Moderate title match: '{candidate_title}' ({title_sim:.2f})")

        # 2. Year match (20%)
        year_score = 0.5
        if parsed.year and candidate_year:
            if parsed.year == candidate_year:
                year_score = 1.0
                evidence.append(f"✓ Exact release year match: {candidate_year}")
            elif abs(parsed.year - candidate_year) <= 1:
                year_score = 0.8
                evidence.append(f"✓ Close release year: {candidate_year} vs {parsed.year}")
            else:
                year_score = 0.1
                warnings.append(f"✗ Year mismatch: {parsed.year} vs {candidate_year}")
        elif not parsed.year:
            year_score = 0.4
            warnings.append("△ No release year in filename")
        breakdown["year_score"] = year_score

        # 3. Runtime match (15%)
        runtime_score = 0.8
        if file_duration_sec and candidate_runtime_min:
            file_min = file_duration_sec / 60.0
            diff = abs(file_min - candidate_runtime_min)
            if diff <= 5.0:
                runtime_score = 1.0
                evidence.append(f"✓ Feature runtime match: {int(file_min)} min matches {candidate_runtime_min} min")
            elif diff <= 20.0:
                runtime_score = 0.8
                evidence.append(f"✓ Runtime compatible: {int(file_min)} min (~{candidate_runtime_min} min)")
            else:
                runtime_score = 0.3
                warnings.append(f"△ Runtime discrepancy: {int(file_min)} min vs expected {candidate_runtime_min} min")
        breakdown["runtime_score"] = runtime_score

        # 4. Technical consistency (10%)
        tech_score = 0.8
        if parsed.resolution or parsed.source:
            tech_score = 1.0
            evidence.append(f"✓ Clean release tags ({parsed.resolution or ''} {parsed.source or ''})".strip())
        breakdown["technical_score"] = tech_score

        # Weighted aggregate
        total_score = (
            title_sim * 0.55
            + year_score * 0.20
            + runtime_score * 0.15
            + tech_score * 0.10
        )

        return ConfidenceScoreResult(
            score=total_score,
            evidence=evidence,
            warnings=warnings,
            breakdown=breakdown,
        )
