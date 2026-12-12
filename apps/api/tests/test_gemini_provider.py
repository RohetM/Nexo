import json

import httpx
import pytest

import app.ai.providers.gemini as gemini_mod
from app.ai.models import Frame, LLMRequest, VisionContext
from app.ai.providers.base import AIProviderError
from app.ai.providers.gemini import GeminiProvider
from app.providers.factory import (
    get_embedding_provider,
    get_llm_provider,
    get_vision_provider,
)
from app.core.config import settings


_REAL_ASYNC_CLIENT = httpx.AsyncClient


def _ok_generate(text: str) -> httpx.Response:
    return httpx.Response(
        200,
        json={"candidates": [{"content": {"parts": [{"text": text}]}}]},
    )


def _install_transport(monkeypatch, handler):
    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return _REAL_ASYNC_CLIENT(*args, **kwargs)

    monkeypatch.setattr(gemini_mod.httpx, "AsyncClient", factory)


@pytest.mark.asyncio
async def test_gemini_analyze_parses_json(monkeypatch):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content.decode())
        return _ok_generate(json.dumps({
            "selected_candidate_id": "155",
            "confidence": 0.91,
            "reasoning": ["Title matched."],
            "supporting_evidence": ["Inception"],
            "contradicting_evidence": [],
            "needs_review": False,
        }))

    _install_transport(monkeypatch, handler)
    monkeypatch.setattr(settings, "AI_PROVIDER", "gemini")
    monkeypatch.setattr(settings, "AI_API_KEY", "test-key")
    monkeypatch.setattr(settings, "AI_MODEL", "gemini-flash-latest")

    provider = GeminiProvider()
    result = await provider.analyze(LLMRequest(
        filename="Inception.2010.1080p.mkv",
        candidates=[{"id": "155", "title": "Inception"}],
    ))

    assert result.selected_candidate_id == "155"
    assert result.confidence == 0.91
    assert "generateContent" in seen["url"]
    assert seen["body"]["generationConfig"]["responseMimeType"] == "application/json"


@pytest.mark.asyncio
async def test_gemini_analyze_strips_code_fence(monkeypatch):
    fenced = "```json\n" + json.dumps({
        "selected_candidate_id": None,
        "confidence": 0.2,
        "reasoning": ["No match."],
        "needs_review": True,
    }) + "\n```"

    _install_transport(monkeypatch, lambda request: _ok_generate(fenced))
    monkeypatch.setattr(settings, "AI_API_KEY", "test-key")

    result = await GeminiProvider().analyze(LLMRequest(filename="x.mkv", candidates=[]))
    assert result.selected_candidate_id is None
    assert result.needs_review is True


@pytest.mark.asyncio
async def test_gemini_analyze_missing_key_raises(monkeypatch):
    monkeypatch.setattr(settings, "AI_API_KEY", "")
    with pytest.raises(AIProviderError):
        await GeminiProvider().analyze(LLMRequest(filename="x.mkv", candidates=[]))


@pytest.mark.asyncio
async def test_gemini_vision_sends_inline_image(monkeypatch, tmp_path):
    frame_path = tmp_path / "frame.jpg"
    frame_path.write_bytes(b"\xff\xd8\xff\xe0fakejpeg")
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content.decode())
        return _ok_generate("A dark city skyline at night.")

    _install_transport(monkeypatch, handler)
    monkeypatch.setattr(settings, "AI_API_KEY", "test-key")

    result = await GeminiProvider().analyze_frames(
        [Frame(timestamp_sec=12.0, path=str(frame_path))],
        VisionContext(filename="x.mkv", candidate_titles=["Inception"]),
    )

    parts = seen["body"]["contents"][0]["parts"]
    assert any("inlineData" in p for p in parts)
    assert result.descriptions == ["A dark city skyline at night."]


def test_factory_selects_gemini_provider(monkeypatch):
    monkeypatch.setattr(settings, "AI_PROVIDER", "gemini")
    monkeypatch.setattr(settings, "AI_API_KEY", "test-key")
    for fn in (get_llm_provider, get_vision_provider, get_embedding_provider):
        fn.cache_clear()

    try:
        assert isinstance(get_llm_provider(), GeminiProvider)
        assert isinstance(get_vision_provider(), GeminiProvider)
        assert isinstance(get_embedding_provider(), GeminiProvider)
    finally:
        for fn in (get_llm_provider, get_vision_provider, get_embedding_provider):
            fn.cache_clear()


@pytest.mark.asyncio
async def test_gemini_falls_back_when_model_overloaded(monkeypatch):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        if len(calls) == 1:
            return httpx.Response(503, json={"error": {"code": 503, "status": "UNAVAILABLE"}})
        return _ok_generate(json.dumps({
            "selected_candidate_id": "155",
            "confidence": 0.8,
            "reasoning": ["Fallback model answered."],
            "needs_review": False,
        }))

    _install_transport(monkeypatch, handler)
    monkeypatch.setattr(settings, "AI_API_KEY", "test-key")
    monkeypatch.setattr(settings, "AI_MODEL", "gemini-3.5-flash")

    result = await GeminiProvider().analyze(LLMRequest(filename="x.mkv", candidates=[{"id": "155"}]))
    assert result.selected_candidate_id == "155"
    assert len(calls) == 2
    assert "gemini-3.5-flash" in calls[0]
    assert "gemini-flash-latest" in calls[1]
