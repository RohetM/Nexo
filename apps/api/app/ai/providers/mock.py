import hashlib
from typing import List, Optional, Dict, Any
from pathlib import Path
from app.ai.providers.base import (
    LLMProvider,
    VisionProvider,
    TranscriptionProvider,
    EmbeddingProvider,
)
from app.ai.models import (
    LLMRequest,
    LLMResponse,
    Frame,
    VisionContext,
    VisionResult,
    TranscriptResult,
)


class MockLLMProvider(LLMProvider):
    """Deterministic offline Mock LLM provider producing structured candidate evaluations."""

    def __init__(self, model_name: str = "mock-gpt-4o-mini"):
        self.model_name = model_name

    async def is_available(self) -> bool:
        return True

    async def analyze(self, request: LLMRequest) -> LLMResponse:
        fname = request.filename.lower()
        sub = (request.subtitle_evidence or "").lower()
        trans = (request.transcript_evidence or "").lower()
        comb = f"{fname} {sub} {trans}"

        if not request.candidates:
            return LLMResponse(
                selected_candidate_id=None,
                confidence=0.10,
                reasoning=["No metadata candidates supplied to evaluate."],
                supporting_evidence=[],
                contradicting_evidence=["Zero candidates available."],
                needs_review=True,
            )

        # Breaking Bad signals
        if any(k in comb for k in ("breaking", "walter", "jesse", "pinkman", "pollos", "gale", "s03e04")):
            for c in request.candidates:
                if "breaking bad" in c.get("title", "").lower():
                    return LLMResponse(
                        selected_candidate_id=str(c.get("tmdb_id") or c.get("candidate_id") or "1396"),
                        confidence=0.96,
                        reasoning=[
                            "Dialogue and subtitle cues strongly identify Walter White and Jesse Pinkman.",
                            "Episode character interactions align with Season 3 narrative.",
                        ],
                        supporting_evidence=[
                            "Character names 'Walter' and 'Jesse' present in sampled dialogue.",
                            "Los Pollos Hermanos and chemistry lab references in transcript.",
                        ],
                        contradicting_evidence=[],
                        needs_review=False,
                    )

        # Dark Knight signals
        if any(k in comb for k in ("dark knight", "batman", "joker", "gordon", "harvey dent", "gotham", "2008")):
            for c in request.candidates:
                if "dark knight" in c.get("title", "").lower() or "batman" in c.get("title", "").lower():
                    return LLMResponse(
                        selected_candidate_id=str(c.get("tmdb_id") or c.get("candidate_id") or "155"),
                        confidence=0.97,
                        reasoning=[
                            "Visual and dialogue references match Christopher Nolan's The Dark Knight (2008).",
                            "Gotham and Harvey Dent named entities present in text.",
                        ],
                        supporting_evidence=[
                            "Named entities 'Batman', 'Joker', 'Gotham' in dialogue.",
                            "Feature runtime ~152 min matches candidate.",
                        ],
                        contradicting_evidence=[],
                        needs_review=False,
                    )

        # Inception signals
        if any(k in comb for k in ("inception", "cobb", "subconscious", "dream", "mal", "totem", "2010")):
            for c in request.candidates:
                if "inception" in c.get("title", "").lower():
                    return LLMResponse(
                        selected_candidate_id=str(c.get("tmdb_id") or c.get("candidate_id") or "27205"),
                        confidence=0.95,
                        reasoning=[
                            "Key character 'Cobb' and dream architecture terminology identified.",
                        ],
                        supporting_evidence=["Keywords 'subconscious', 'dream level', 'totem' in dialogue."],
                        contradicting_evidence=[],
                        needs_review=False,
                    )

        # Ambiguous / generic files (e.g. random_video_final.mkv)
        return LLMResponse(
            selected_candidate_id=None,
            confidence=0.25,
            reasoning=[
                "Evidence is insufficient to reliably match any single candidate.",
                "Filename is unstructured and dialogue samples lack distinctive identifiers.",
            ],
            supporting_evidence=[],
            contradicting_evidence=["Lack of distinctive character names or recognizable narrative markers."],
            needs_review=True,
        )


class MockVisionProvider(VisionProvider):
    """Deterministic offline Mock Vision provider describing observable scenes without hallucinating."""

    async def is_available(self) -> bool:
        return True

    async def analyze_frames(
        self,
        frames: List[Frame],
        context: VisionContext,
    ) -> VisionResult:
        fname = context.filename.lower()
        if "breaking" in fname or "bad" in fname or "s03" in fname:
            return VisionResult(
                descriptions=[
                    "Two male characters in yellow protective suits inside a chemistry laboratory.",
                    "Industrial equipment with metallic distillation glassware and ventilation.",
                    "Exterior desert highway under clear daylight.",
                ],
                confidence=0.88,
            )
        elif "knight" in fname or "dark" in fname or "batman" in fname:
            return VisionResult(
                descriptions=[
                    "Dark urban cityscape with skyscrapers and night lighting.",
                    "Dramatic cinematic lighting with armored police vehicles.",
                    "Character in dark suit and cape overlooking city streets.",
                ],
                confidence=0.90,
            )
        elif "inception" in fname:
            return VisionResult(
                descriptions=[
                    "Contemporary city street architecture with rotating corridor perspective.",
                    "Business interior with multiple characters gathered around a table.",
                ],
                confidence=0.85,
            )
        else:
            return VisionResult(
                descriptions=[
                    "Standard interior scene with indoor domestic lighting.",
                    "Unidentified person speaking in a room.",
                ],
                confidence=0.40,
            )


class MockTranscriptionProvider(TranscriptionProvider):
    """Deterministic offline Mock audio transcription provider."""

    async def is_available(self) -> bool:
        return True

    async def transcribe(self, audio_path: Path) -> TranscriptResult:
        fname = audio_path.name.lower()
        if "breaking" in fname or "bad" in fname:
            return TranscriptResult(
                text="Jesse, we need to ensure the purity stays at 99 percent. Meet me at Los Pollos Hermanos.",
                duration_sec=30.0,
            )
        elif "knight" in fname or "dark" in fname:
            return TranscriptResult(
                text="Because he's the hero Gotham deserves, but not the one it needs right now.",
                duration_sec=25.0,
            )
        elif "inception" in fname:
            return TranscriptResult(
                text="An idea is like a virus. Resilient, highly contagious. Once an idea takes hold of the brain, it's almost impossible to eradicate.",
                duration_sec=30.0,
            )
        else:
            return TranscriptResult(
                text="Testing video recording one two three, final version audio check.",
                duration_sec=10.0,
            )


class MockEmbeddingProvider(EmbeddingProvider):
    """Deterministic offline Mock embedding provider producing 64-dimensional vectors."""

    async def is_available(self) -> bool:
        return True

    async def embed(self, text: str) -> List[float]:
        # Hash text to generate deterministic pseudo-vector (64 elements)
        h = hashlib.sha256(text.encode("utf-8")).digest()
        vec = [float((b - 128) / 128.0) for b in h] + [float(((b * 2) % 256 - 128) / 128.0) for b in h]
        return vec[:64]
