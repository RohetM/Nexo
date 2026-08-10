from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from pathlib import Path
from app.ai.models import (
    LLMRequest,
    LLMResponse,
    Frame,
    VisionContext,
    VisionResult,
    TranscriptResult,
)


class AIProviderError(Exception):
    """Base exception for AI provider failures."""
    def __init__(self, message: str, provider: str = "unknown"):
        super().__init__(message)
        self.message = message
        self.provider = provider


class AIProviderTimeout(AIProviderError):
    pass


class AIProviderRateLimited(AIProviderError):
    def __init__(self, message: str = "AI rate limit exceeded", provider: str = "unknown", retry_after: float = 1.0):
        super().__init__(message, provider)
        self.retry_after = retry_after


class AIProviderAuthenticationError(AIProviderError):
    pass


class LLMProvider(ABC):
    @abstractmethod
    async def is_available(self) -> bool:
        pass

    @abstractmethod
    async def analyze(self, request: LLMRequest) -> LLMResponse:
        pass


class VisionProvider(ABC):
    @abstractmethod
    async def is_available(self) -> bool:
        pass

    @abstractmethod
    async def analyze_frames(
        self,
        frames: List[Frame],
        context: VisionContext,
    ) -> VisionResult:
        pass


class TranscriptionProvider(ABC):
    @abstractmethod
    async def is_available(self) -> bool:
        pass

    @abstractmethod
    async def transcribe(
        self,
        audio_path: Path,
    ) -> TranscriptResult:
        pass


class EmbeddingProvider(ABC):
    @abstractmethod
    async def is_available(self) -> bool:
        pass

    @abstractmethod
    async def embed(
        self,
        text: str,
    ) -> List[float]:
        pass
