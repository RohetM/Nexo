import re
from typing import List, Optional, Dict, Any
from app.providers.base import (
    LLMProvider,
    VisionProvider,
    TranscriptionProvider,
    EmbeddingProvider,
    AIIdentificationCandidate,
    AIIdentificationResponse,
)


class MockAIProvider(LLMProvider, VisionProvider, TranscriptionProvider, EmbeddingProvider):
    async def is_available(self) -> bool:
        return True

    async def classify_media(
        self,
        filename: str,
        hints: Optional[Dict[str, Any]] = None,
        subtitles_sample: Optional[str] = None,
    ) -> AIIdentificationResponse:
        f_lower = filename.lower().replace(".", " ").replace("_", " ").replace("-", " ")
        
        # Test case: ambiguous Breaking Bad episode
        if "bb" in f_lower or "breaking" in f_lower:
            # check episode numbers
            ep_match = re.search(r'(?:ep|e|x)?\s*(\d{1,2})', f_lower)
            ep_num = int(ep_match.group(1)) if ep_match else 7
            
            # If season not clearly stated, infer S02E07 vs S03E07
            matched = AIIdentificationCandidate(
                title="Breaking Bad",
                media_type="episode",
                season=2,
                episode=ep_num,
                year=2008,
                confidence=0.87,
                reasoning="Heuristic AI detected 'bb' token matching Breaking Bad and episode notation.",
                tmdb_id=1396,
            )
            alternatives = [
                AIIdentificationCandidate(
                    title="Breaking Bad",
                    media_type="episode",
                    season=3,
                    episode=ep_num,
                    year=2008,
                    confidence=0.11,
                    reasoning="Secondary candidate assuming season 3 broadcast run.",
                    tmdb_id=1396,
                ),
                AIIdentificationCandidate(
                    title="Better Call Saul",
                    media_type="episode",
                    season=2,
                    episode=ep_num,
                    year=2015,
                    confidence=0.05,
                    reasoning="Spinoff series alternative match.",
                    tmdb_id=60059,
                )
            ]
            return AIIdentificationResponse(
                matched_candidate=matched,
                confidence=0.87,
                evidence=[
                    "✓ Subtitle similarity: matched Albuquerque and character references",
                    "✓ Runtime match: 47 minutes matches standard television broadcast",
                    "✓ Metadata match: Series 'Breaking Bad' confirmed in library",
                    "△ Filename weak: Abbreviated token 'bb_ep07_final'",
                ],
                method_used="mock_llm",
                alternative_candidates=alternatives,
            )
            
        # Test case: Movie match
        if "dark knight" in f_lower or "batman" in f_lower:
            return AIIdentificationResponse(
                matched_candidate=AIIdentificationCandidate(
                    title="The Dark Knight",
                    media_type="movie",
                    year=2008,
                    confidence=0.96,
                    reasoning="Matched iconic movie title and release year.",
                    tmdb_id=155,
                ),
                confidence=0.96,
                evidence=[
                    "✓ Filename match: 'The Dark Knight'",
                    "✓ Year match: 2008 exact",
                    "✓ Runtime match: 152 minutes matches feature film",
                    "✓ Metadata match: Verified in TMDB database",
                ],
                method_used="mock_llm",
                alternative_candidates=[],
            )

        # Fallback generic identification
        return AIIdentificationResponse(
            matched_candidate=AIIdentificationCandidate(
                title=filename.split(".")[0].title(),
                media_type="unknown",
                confidence=0.35,
                reasoning="Uncertain match from ambiguous raw filename.",
            ),
            confidence=0.35,
            evidence=["△ Low confidence filename heuristic", "△ No clear season/episode markers"],
            method_used="mock_llm",
            alternative_candidates=[],
        )

    async def analyze_frames(
        self,
        frame_paths: List[str],
        candidate_titles: List[str],
    ) -> Dict[str, Any]:
        return {
            "status": "success",
            "detected_elements": ["Cinematic aspect ratio", "Title screen card", "Character face match"],
            "confidence_boost": 0.08,
        }

    async def transcribe(self, audio_path: str, max_duration_sec: int = 180) -> str:
        return "I am the one who knocks. Say my name."

    async def embed(self, text: str) -> List[float]:
        # Return a normalized dummy 384-dim vector
        return [0.05] * 384
