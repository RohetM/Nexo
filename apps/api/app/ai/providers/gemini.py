"""Google Gemini provider (LLM reasoning, frame vision, embeddings).

Uses the public Gemini REST API (https://ai.google.dev). The API key is read from
AI_API_KEY; the model from AI_MODEL (any ``gemini-*`` name, default
``gemini-flash-latest``; legacy OpenAI model names fall back automatically).

Transcription is intentionally not implemented here — Gemini is not used for
speech-to-text in Nexo; use TRANSCRIPTION_BACKEND=local (faster-whisper) or
TRANSCRIPTION_BACKEND=openai.
"""
import base64
import json
import mimetypes
from pathlib import Path
from typing import Any, Dict, List

import httpx
from pydantic import ValidationError

from app.ai.models import (
    Frame,
    LLMRequest,
    LLMResponse,
    VisionContext,
    VisionResult,
)
from app.ai.providers.base import (
    AIProviderAuthenticationError,
    AIProviderError,
    AIProviderRateLimited,
    AIProviderTimeout,
    EmbeddingProvider,
    LLMProvider,
    VisionProvider,
)
from app.core.config import settings

DEFAULT_MODEL = "gemini-3.5-flash"
DEFAULT_EMBEDDING_MODEL = "gemini-embedding-001"
# Tried in order when the primary model is overloaded/unavailable (503) or rate-limited.
FALLBACK_MODELS = ("gemini-3.5-flash", "gemini-flash-latest", "gemini-flash-lite-latest")

_SYSTEM_PROMPT = (
    "You are a media identification reasoner. You analyze filename, subtitle, transcript, and vision evidence, "
    "and match them against a list of candidates. You must respond in strict JSON matching this structure:\n"
    '{"selected_candidate_id": "...", "confidence": 0.95, "reasoning": ["...", "..."], '
    '"supporting_evidence": ["...", "..."], "contradicting_evidence": ["...", "..."], "needs_review": false}\n'
    "If no candidate matches reliably, set selected_candidate_id to null and set needs_review to true."
)


def _strip_code_fence(text: str) -> str:
    raw = text.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1] if "\n" in raw else raw
        if raw.endswith("```"):
            raw = raw[:-3]
        if raw.lstrip().startswith("json"):
            raw = raw.lstrip()[4:]
    return raw.strip()


class GeminiProvider(LLMProvider, VisionProvider, EmbeddingProvider):
    """Real Google Gemini integration for LLM reasoning, vision and embeddings."""

    def __init__(self) -> None:
        self.api_key = settings.AI_API_KEY
        configured = settings.AI_MODEL or ""
        self.model = configured if configured.startswith("gemini") else DEFAULT_MODEL
        self.embedding_model = DEFAULT_EMBEDDING_MODEL
        self.api_url = "https://generativelanguage.googleapis.com/v1beta"

    async def is_available(self) -> bool:
        return bool(self.api_key)

    # ---------------------------------------------------------------- helpers
    def _require_key(self) -> None:
        if not self.api_key:
            raise AIProviderError("Gemini API key is missing. Please set AI_API_KEY in .env.", provider="gemini")

    async def _generate(self, payload: Dict[str, Any], timeout: float) -> str:
        self._require_key()
        models = [self.model] + [m for m in FALLBACK_MODELS if m != self.model]
        last_error: AIProviderError | None = None

        for model in models:
            url = f"{self.api_url}/models/{model}:generateContent"
            try:
                async with httpx.AsyncClient() as client:
                    resp = await client.post(url, params={"key": self.api_key}, json=payload, timeout=timeout)
            except httpx.TimeoutException as e:
                raise AIProviderTimeout(f"Gemini request timed out: {e}", provider="gemini") from e
            except httpx.HTTPError as e:
                raise AIProviderError(f"Gemini request failed: {e}", provider="gemini") from e

            if resp.status_code in (401, 403):
                raise AIProviderAuthenticationError(
                    "Gemini rejected the API key (check AI_API_KEY).", provider="gemini"
                )
            if resp.status_code == 429:
                last_error = AIProviderRateLimited(provider="gemini")
                continue
            if resp.status_code >= 500:
                last_error = AIProviderError(
                    f"Gemini model '{model}' unavailable ({resp.status_code}): {resp.text[:200]}",
                    provider="gemini",
                )
                continue
            if resp.status_code in (400, 404):
                # Model not enabled for this key/API version — try the next fallback.
                last_error = AIProviderError(
                    f"Gemini model '{model}' not available ({resp.status_code}): {resp.text[:200]}",
                    provider="gemini",
                )
                continue
            if resp.status_code >= 400:
                raise AIProviderError(
                    f"Gemini API error {resp.status_code}: {resp.text[:300]}", provider="gemini"
                )

            try:
                data = resp.json()
                candidates = data.get("candidates") or []
                parts = (candidates[0].get("content") or {}).get("parts") or []
                text = "".join(p.get("text", "") for p in parts).strip()
            except (ValueError, IndexError, AttributeError) as e:
                raise AIProviderError(f"Malformed Gemini response: {e}", provider="gemini") from e

            if not text:
                last_error = AIProviderError(
                    f"Gemini model '{model}' returned an empty response.", provider="gemini"
                )
                continue
            return text

        if last_error is not None:
            raise last_error
        raise AIProviderError("Gemini request failed without a response.", provider="gemini")

    # -------------------------------------------------------------------- LLM
    async def analyze(self, request: LLMRequest) -> LLMResponse:
        prompt = f"Filename: {request.filename}\n"
        if request.duration_sec:
            prompt += f"Duration: {request.duration_sec} seconds\n"
        prompt += f"Candidates: {request.candidates}\n"
        if request.subtitle_evidence:
            prompt += f"Subtitle Evidence: {request.subtitle_evidence}\n"
        if request.transcript_evidence:
            prompt += f"Transcript Evidence: {request.transcript_evidence}\n"
        if request.vision_evidence:
            prompt += f"Vision Evidence: {request.vision_evidence}\n"

        payload = {
            "systemInstruction": {"parts": [{"text": _SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "maxOutputTokens": 800,
                "responseMimeType": "application/json",
            },
        }

        text = await self._generate(payload, timeout=45.0)
        try:
            parsed = json.loads(_strip_code_fence(text))
        except json.JSONDecodeError as e:
            raise AIProviderError(
                f"Gemini returned non-JSON output: {text[:200]}", provider="gemini"
            ) from e

        if not isinstance(parsed, dict):
            raise AIProviderError("Gemini returned JSON that is not an object.", provider="gemini")

        try:
            confidence = float(parsed.get("confidence") or 0.0)
        except (TypeError, ValueError):
            confidence = 0.0
        confidence = min(max(confidence, 0.0), 1.0)

        selected = parsed.get("selected_candidate_id")
        payload_out = {
            "selected_candidate_id": str(selected) if selected not in (None, "") else None,
            "confidence": confidence,
            "reasoning": [str(x) for x in (parsed.get("reasoning") or [])],
            "supporting_evidence": [str(x) for x in (parsed.get("supporting_evidence") or [])],
            "contradicting_evidence": [str(x) for x in (parsed.get("contradicting_evidence") or [])],
            "needs_review": bool(parsed.get("needs_review", False)),
        }
        try:
            return LLMResponse(**payload_out)
        except ValidationError as e:
            raise AIProviderError(f"Gemini response failed validation: {e}", provider="gemini") from e

    # ----------------------------------------------------------------- vision
    async def analyze_frames(self, frames: List[Frame], context: VisionContext) -> VisionResult:
        prompt = (
            f"Analyze these frames from a video file '{context.filename}' and match against "
            f"candidates '{context.candidate_titles}'. Describe what is shown in these frames, "
            "and if any matches the candidate titles."
        )
        parts: List[Dict[str, Any]] = [{"text": prompt}]
        for frame in frames:
            path = Path(frame.path)
            if not path.exists():
                continue
            mime, _ = mimetypes.guess_type(str(path))
            if not mime:
                mime = "image/jpeg"
            try:
                encoded = base64.b64encode(path.read_bytes()).decode("utf-8")
            except OSError:
                continue
            parts.append({"inlineData": {"mimeType": mime, "data": encoded}})

        payload = {
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 400},
        }
        text = await self._generate(payload, timeout=60.0)
        return VisionResult(descriptions=[text], confidence=0.85, raw_response=text)

    # -------------------------------------------------------------- embedding
    async def embed(self, text: str) -> List[float]:
        self._require_key()
        url = f"{self.api_url}/models/{self.embedding_model}:embedContent"
        payload = {
            "model": f"models/{self.embedding_model}",
            "content": {"parts": [{"text": text}]},
        }
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(url, params={"key": self.api_key}, json=payload, timeout=20.0)
        except httpx.HTTPError as e:
            raise AIProviderError(f"Gemini embedding request failed: {e}", provider="gemini") from e

        if resp.status_code >= 400:
            raise AIProviderError(
                "Gemini embeddings are not available for this API key/model "
                f"({self.embedding_model}, HTTP {resp.status_code}).",
                provider="gemini",
            )
        try:
            return resp.json()["embedding"]["values"]
        except (KeyError, TypeError, ValueError) as e:
            raise AIProviderError(f"Malformed Gemini embedding response: {e}", provider="gemini") from e
