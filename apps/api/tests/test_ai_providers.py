import pytest
from pathlib import Path
from app.ai.providers.mock import (
    MockLLMProvider,
    MockVisionProvider,
    MockTranscriptionProvider,
    MockEmbeddingProvider,
)
from app.ai.models import LLMRequest, Frame, VisionContext


@pytest.mark.asyncio
async def test_mock_llm_breaking_bad():
    llm = MockLLMProvider()
    req = LLMRequest(
        filename="episode.mkv",
        candidates=[{"candidate_id": "1396", "title": "Breaking Bad", "tmdb_id": 1396}],
        subtitle_evidence="Walter: Jesse we have to cook. Meet me at Los Pollos Hermanos with Gale.",
    )
    res = await llm.analyze(req)
    assert res.selected_candidate_id == "1396"
    assert res.confidence >= 0.90
    assert res.needs_review is False
    assert len(res.supporting_evidence) > 0


@pytest.mark.asyncio
async def test_mock_llm_dark_knight():
    llm = MockLLMProvider()
    req = LLMRequest(
        filename="movie_test.mkv",
        candidates=[{"candidate_id": "155", "title": "The Dark Knight", "tmdb_id": 155}],
        subtitle_evidence="Batman raises the stakes in Gotham. Joker and Harvey Dent are involved.",
    )
    res = await llm.analyze(req)
    assert res.selected_candidate_id == "155"
    assert res.confidence >= 0.90


@pytest.mark.asyncio
async def test_mock_llm_unknown_ambiguous_file():
    llm = MockLLMProvider()
    req = LLMRequest(
        filename="random_video_final.mkv",
        candidates=[{"candidate_id": "999", "title": "Random Movie"}],
        subtitle_evidence="Just standard talking with no character names.",
    )
    res = await llm.analyze(req)
    assert res.selected_candidate_id is None
    assert res.confidence <= 0.40
    assert res.needs_review is True


@pytest.mark.asyncio
async def test_mock_vision_provider():
    vision = MockVisionProvider()
    ctx = VisionContext(filename="Breaking.Bad.S03E04.mkv")
    res = await vision.analyze_frames([], ctx)
    assert res.confidence >= 0.80
    assert len(res.descriptions) >= 1
    assert any("laboratory" in d for d in res.descriptions)


@pytest.mark.asyncio
async def test_mock_transcription_provider(tmp_path):
    trans = MockTranscriptionProvider()
    dummy_audio = tmp_path / "breaking_sample.wav"
    dummy_audio.write_bytes(b"RIFF dummy audio")
    res = await trans.transcribe(dummy_audio)
    assert "Jesse" in res.text or "Pollos" in res.text
    assert res.duration_sec is not None


@pytest.mark.asyncio
async def test_mock_embedding_provider():
    embed = MockEmbeddingProvider()
    vec = await embed.embed("Walter White chemistry teacher")
    assert len(vec) == 64
    assert all(isinstance(v, float) for v in vec)
