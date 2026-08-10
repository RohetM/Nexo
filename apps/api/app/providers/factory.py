from functools import lru_cache
from app.core.config import settings
from app.core.logging import logger
from app.providers.base import (
    MetadataProvider,
    LLMProvider,
    VisionProvider,
    TranscriptionProvider,
    EmbeddingProvider,
)
from app.providers.mock_metadata import MockMetadataProvider
from app.providers.tmdb import TMDBProvider
from app.providers.mock_ai import MockAIProvider


@lru_cache()
def get_metadata_provider() -> MetadataProvider:
    if settings.METADATA_PROVIDER == "tmdb" and settings.TMDB_API_KEY:
        logger.info("Using TMDB metadata provider")
        return TMDBProvider()
    else:
        logger.info("Using Mock metadata provider (zero-setup mode)")
        return MockMetadataProvider()


@lru_cache()
def get_llm_provider() -> LLMProvider:
    if settings.AI_PROVIDER != "mock" and settings.AI_API_KEY:
        # Phase 5 will introduce OpenAI / Anthropic / Gemini providers
        logger.info(f"Using {settings.AI_PROVIDER} LLM provider")
    else:
        logger.info("Using Mock LLM provider (zero-setup mode)")
    return MockAIProvider()


@lru_cache()
def get_vision_provider() -> VisionProvider:
    return MockAIProvider()


@lru_cache()
def get_transcription_provider() -> TranscriptionProvider:
    return MockAIProvider()


@lru_cache()
def get_embedding_provider() -> EmbeddingProvider:
    return MockAIProvider()
