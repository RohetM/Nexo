from functools import lru_cache
from app.core.config import settings, ConfigurationError
from app.core.logging import logger
from app.providers.base import MetadataProvider
from app.providers.tmdb import TMDBProvider
from app.ai.providers.base import (
    LLMProvider,
    VisionProvider,
    TranscriptionProvider,
    EmbeddingProvider,
)
from app.ai.providers.openai import OpenAIProvider
from app.ai.providers.gemini import GeminiProvider


@lru_cache()
def get_metadata_provider() -> MetadataProvider:
    if settings.METADATA_PROVIDER == "mock":
        raise ConfigurationError(
            "METADATA_PROVIDER is configured as 'mock' which is disabled. "
            "A real metadata provider (e.g. 'tmdb') must be configured."
        )
    elif settings.METADATA_PROVIDER == "tmdb":
        if not settings.TMDB_API_KEY:
            raise ConfigurationError("METADATA_PROVIDER is 'tmdb' but TMDB_API_KEY is not configured.")
        logger.info("Using TMDB metadata provider")
        return TMDBProvider()
    else:
        raise ConfigurationError(f"Unsupported METADATA_PROVIDER: {settings.METADATA_PROVIDER}")


@lru_cache()
def get_llm_provider() -> LLMProvider:
    if settings.AI_PROVIDER == "mock":
        raise ConfigurationError(
            "AI_PROVIDER is configured as 'mock' which is disabled. "
            "A real AI provider (e.g. 'openai') must be configured."
        )
    elif settings.AI_PROVIDER == "openai":
        if not settings.AI_API_KEY:
            raise ConfigurationError("AI_PROVIDER is 'openai' but AI_API_KEY is not configured.")
        logger.info("Using OpenAI LLM provider")
        return OpenAIProvider()
    elif settings.AI_PROVIDER == "gemini":
        if not settings.AI_API_KEY:
            raise ConfigurationError("AI_PROVIDER is 'gemini' but AI_API_KEY is not configured.")
        logger.info("Using Gemini LLM provider")
        return GeminiProvider()
    else:
        raise ConfigurationError(f"Unsupported AI_PROVIDER: {settings.AI_PROVIDER}")


@lru_cache()
def get_vision_provider() -> VisionProvider:
    if settings.AI_PROVIDER == "mock":
        raise ConfigurationError("AI_PROVIDER is configured as 'mock' which is disabled.")
    elif settings.AI_PROVIDER == "openai":
        if not settings.AI_API_KEY:
            raise ConfigurationError("AI_PROVIDER is 'openai' but AI_API_KEY is not configured.")
        return OpenAIProvider()
    elif settings.AI_PROVIDER == "gemini":
        if not settings.AI_API_KEY:
            raise ConfigurationError("AI_PROVIDER is 'gemini' but AI_API_KEY is not configured.")
        return GeminiProvider()
    else:
        raise ConfigurationError(f"Unsupported AI_PROVIDER: {settings.AI_PROVIDER}")


@lru_cache()
def get_transcription_provider() -> TranscriptionProvider:
    """Transcription backend is independent of AI_PROVIDER and config-driven.

    TRANSCRIPTION_BACKEND=local  -> faster-whisper on this machine (offline)
    TRANSCRIPTION_BACKEND=openai -> OpenAI Whisper API (requires AI_API_KEY)
    """
    from app.ai.providers.local_whisper import LocalWhisperProvider

    if settings.TRANSCRIPTION_BACKEND == "local":
        provider = LocalWhisperProvider()

    elif settings.TRANSCRIPTION_BACKEND == "openai":
        if not settings.AI_API_KEY:
            raise ConfigurationError(
                "TRANSCRIPTION_BACKEND is 'openai' but AI_API_KEY is not configured."
            )
        provider = OpenAIProvider()

    else:
        raise ConfigurationError(
            f"Unsupported TRANSCRIPTION_BACKEND: {settings.TRANSCRIPTION_BACKEND} "
            "(supported values: 'local', 'openai')"
        )

    logger.info(f"Using {settings.TRANSCRIPTION_BACKEND} transcription backend (WHISPER_MODEL={settings.WHISPER_MODEL})")
    return provider


@lru_cache()
def get_embedding_provider() -> EmbeddingProvider:
    if settings.AI_PROVIDER == "mock":
        raise ConfigurationError("AI_PROVIDER is configured as 'mock' which is disabled.")
    elif settings.AI_PROVIDER == "openai":
        if not settings.AI_API_KEY:
            raise ConfigurationError("AI_PROVIDER is 'openai' but AI_API_KEY is not configured.")
        return OpenAIProvider()
    elif settings.AI_PROVIDER == "gemini":
        if not settings.AI_API_KEY:
            raise ConfigurationError("AI_PROVIDER is 'gemini' but AI_API_KEY is not configured.")
        return GeminiProvider()
    else:
        raise ConfigurationError(f"Unsupported AI_PROVIDER: {settings.AI_PROVIDER}")
