import httpx
import json
import base64
from typing import List, Dict, Any, Optional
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
from app.core.config import settings


class OpenAIProvider(LLMProvider, VisionProvider, TranscriptionProvider, EmbeddingProvider):
    """Real OpenAI API integration for LLM reasoning, Vision frame sampling, and Whisper transcriptions."""

    def __init__(self):
        self.api_key = settings.AI_API_KEY
        self.model = settings.AI_MODEL or "gpt-4o-mini"
        self.api_url = "https://api.openai.com/v1"

    async def is_available(self) -> bool:
        return bool(self.api_key)

    async def analyze(self, request: LLMRequest) -> LLMResponse:
        if not self.api_key:
            raise ValueError("OpenAI API key is missing. Please set AI_API_KEY in .env.")

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        system_prompt = (
            "You are a media identification reasoner. You analyze filename, subtitle, transcript, and vision evidence, "
            "and match them against a list of candidates. You must respond in strict JSON matching this structure:\n"
            '{"selected_candidate_id": "...", "confidence": 0.95, "reasoning": ["...", "..."], '
            '"supporting_evidence": ["...", "..."], "contradicting_evidence": ["...", "..."], "needs_review": false}\n'
            "If no candidate matches reliably, set selected_candidate_id to null and set needs_review to true."
        )

        user_prompt = f"Filename: {request.filename}\n"
        if request.duration_sec:
            user_prompt += f"Duration: {request.duration_sec} seconds\n"
        user_prompt += f"Candidates: {request.candidates}\n"
        if request.subtitle_evidence:
            user_prompt += f"Subtitle Evidence: {request.subtitle_evidence}\n"
        if request.transcript_evidence:
            user_prompt += f"Transcript Evidence: {request.transcript_evidence}\n"
        if request.vision_evidence:
            user_prompt += f"Vision Evidence: {request.vision_evidence}\n"

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "response_format": {"type": "json_object"},
            "temperature": settings.AI_TEMPERATURE,
        }

        async with httpx.AsyncClient() as client:
            resp = await client.post(f"{self.api_url}/chat/completions", json=payload, headers=headers, timeout=20.0)
            resp.raise_for_status()
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            res = json.loads(content)
            return LLMResponse(
                selected_candidate_id=res.get("selected_candidate_id"),
                confidence=res.get("confidence", 0.50),
                reasoning=res.get("reasoning", []),
                supporting_evidence=res.get("supporting_evidence", []),
                contradicting_evidence=res.get("contradicting_evidence", []),
                needs_review=res.get("needs_review", False),
            )

    async def analyze_frames(self, frames: List[Frame], context: VisionContext) -> VisionResult:
        if not self.api_key:
            raise ValueError("OpenAI API key is missing. Please set AI_API_KEY in .env.")

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        messages_content = [
            {
                "type": "text",
                "text": f"Analyze these frames from a video file '{context.filename}' and match against candidates '{context.candidate_titles}'. Describe what is shown in these frames, and if any matches the candidate titles."
            }
        ]

        for frame in frames:
            path_obj = Path(frame.path)
            if path_obj.exists():
                try:
                    img_data = path_obj.read_bytes()
                    encoded = base64.b64encode(img_data).decode("utf-8")
                    messages_content.append({
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{encoded}"}
                    })
                except Exception:
                    pass

        payload = {
            "model": self.model,
            "messages": [
                {"role": "user", "content": messages_content}
            ],
            "max_tokens": 300,
        }

        async with httpx.AsyncClient() as client:
            resp = await client.post(f"{self.api_url}/chat/completions", json=payload, headers=headers, timeout=25.0)
            resp.raise_for_status()
            data = resp.json()
            description = data["choices"][0]["message"]["content"]
            return VisionResult(
                descriptions=[description],
                confidence=0.85,
            )

    async def transcribe(self, audio_path: Path) -> TranscriptResult:
        if not self.api_key:
            raise ValueError("OpenAI API key is missing. Please set AI_API_KEY in .env.")

        headers = {
            "Authorization": f"Bearer {self.api_key}",
        }

        files = {
            "file": (audio_path.name, audio_path.read_bytes(), "audio/mpeg"),
        }
        data = {
            "model": "whisper-1",
        }

        async with httpx.AsyncClient() as client:
            resp = await client.post(f"{self.api_url}/audio/transcriptions", files=files, data=data, headers=headers, timeout=40.0)
            resp.raise_for_status()
            res_data = resp.json()
            return TranscriptResult(
                text=res_data.get("text", ""),
                duration_sec=0.0,
            )

    async def embed(self, text: str) -> List[float]:
        if not self.api_key:
            raise ValueError("OpenAI API key is missing. Please set AI_API_KEY in .env.")

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": "text-embedding-3-small",
            "input": text,
        }
        async with httpx.AsyncClient() as client:
            resp = await client.post(f"{self.api_url}/embeddings", json=payload, headers=headers, timeout=15.0)
            resp.raise_for_status()
            res_data = resp.json()
            return res_data["data"][0]["embedding"]
