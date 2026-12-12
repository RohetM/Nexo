import pytest
import pytest_asyncio
import httpx
from sqlalchemy.pool import StaticPool
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.main import app as fastapi_app
from app.core.database import get_db, set_custom_session_factory
import app.models  # Ensure all model tables are registered
from app.models.base import Base

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(
    TEST_DATABASE_URL,
    echo=False,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)


@pytest_asyncio.fixture(scope="function")
async def db_session():
    set_custom_session_factory(TestingSessionLocal)
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    async with TestingSessionLocal() as session:
        yield session
        await session.rollback()

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    set_custom_session_factory(None)


@pytest_asyncio.fixture(scope="function")
async def client(db_session):
    async def override_get_db():
        yield db_session

    fastapi_app.dependency_overrides[get_db] = override_get_db
    
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=fastapi_app),
        base_url="http://testserver"
    ) as ac:
        yield ac

    fastapi_app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def mock_providers_for_testing(request):
    """Globally mock metadata and AI providers for existing tests to avoid network calls and configuration errors."""
    exempt = ("test_real_library_no_demo.py", "test_config_hardening.py", "test_local_whisper.py")
    if any(name in request.node.fspath.strpath for name in exempt):
        yield
        return

    import sys
    from unittest.mock import MagicMock, AsyncMock
    from app.providers.base import MetadataSearchResult, MovieMetadata, SeriesMetadata, SeasonMetadata, EpisodeMetadata
    from app.ai.models import LLMResponse, VisionResult, TranscriptResult

    mock_metadata = MagicMock()
    mock_metadata.is_available = AsyncMock(return_value=True)

    async def mock_search_movie(query: str, year=None):
        q = query.lower() if query else ""
        if "inception" in q:
            return [MetadataSearchResult(id=155, title="Inception", media_type="movie", year=2010)]
        elif "dark knight" in q:
            return [MetadataSearchResult(id=155, title="The Dark Knight", media_type="movie", year=2008)]
        elif "random" in q:
            return []
        return [MetadataSearchResult(id=155, title="The Dark Knight", media_type="movie", year=2008)]

    mock_metadata.search_movie = mock_search_movie

    async def mock_search_series(query: str, year=None):
        q = query.lower() if query else ""
        if "breaking bad" in q or "walter" in q or "pinkman" in q:
            return [MetadataSearchResult(id=1396, title="Breaking Bad", media_type="series", year=2008)]
        elif "random" in q:
            return []
        return [MetadataSearchResult(id=1396, title="Breaking Bad", media_type="series", year=2008)]

    mock_metadata.search_series = mock_search_series

    mock_metadata.get_movie = AsyncMock(return_value=MovieMetadata(
        id=155, title="The Dark Knight", year=2008, runtime_minutes=152
    ))
    mock_metadata.get_series = AsyncMock(return_value=SeriesMetadata(
        id=1396, title="Breaking Bad", year=2008, seasons=[
            SeasonMetadata(id=1, season_number=1, episodes=[])
        ]
    ))
    mock_metadata.get_season = AsyncMock(return_value=SeasonMetadata(
        id=1, season_number=1, episodes=[]
    ))
    mock_metadata.get_episode = AsyncMock(return_value=EpisodeMetadata(
        id=999, title="Pilot", season_number=1, episode_number=1, overview="Test overview"
    ))

    mock_llm = MagicMock()

    async def mock_llm_analyze(request):
        if not request.candidates:
            return LLMResponse(
                selected_candidate_id=None,
                confidence=0.0,
                reasoning=["No candidates available."],
                supporting_evidence=[],
                contradicting_evidence=[],
                needs_review=True
            )
        # Select first candidate ID
        selected_id = str(request.candidates[0].get("id", "155"))
        return LLMResponse(
            selected_candidate_id=selected_id,
            confidence=0.95,
            reasoning=["Test logic matched candidate."],
            supporting_evidence=["Test cue found."],
            contradicting_evidence=[],
            needs_review=False
        )

    mock_llm.analyze = mock_llm_analyze

    mock_vision = MagicMock()
    mock_vision.analyze_frames = AsyncMock(return_value=VisionResult(
        descriptions=["Scenic cityscape view."],
        confidence=0.90
    ))

    mock_trans = MagicMock()
    mock_trans.transcribe = AsyncMock(return_value=TranscriptResult(
        text="Because he's the hero Gotham deserves.",
        duration_sec=10.0
    ))

    mock_embed = MagicMock()
    mock_embed.embed = AsyncMock(return_value=[0.1] * 64)

    # Save original attributes for restore
    original_attrs = []

    for name, module in list(sys.modules.items()):
        if name.endswith("services.metadata_service"):
            if hasattr(module, "get_metadata_provider"):
                original_attrs.append((module, "get_metadata_provider", getattr(module, "get_metadata_provider")))
                setattr(module, "get_metadata_provider", lambda *args, **kwargs: mock_metadata)
        elif name.endswith("ai.pipeline"):
            if hasattr(module, "get_llm_provider"):
                original_attrs.append((module, "get_llm_provider", getattr(module, "get_llm_provider")))
                setattr(module, "get_llm_provider", lambda *args, **kwargs: mock_llm)
            if hasattr(module, "get_vision_provider"):
                original_attrs.append((module, "get_vision_provider", getattr(module, "get_vision_provider")))
                setattr(module, "get_vision_provider", lambda *args, **kwargs: mock_vision)
            if hasattr(module, "get_transcription_provider"):
                original_attrs.append((module, "get_transcription_provider", getattr(module, "get_transcription_provider")))
                setattr(module, "get_transcription_provider", lambda *args, **kwargs: mock_trans)
        elif name.endswith("providers.factory"):
            if hasattr(module, "get_metadata_provider"):
                original_attrs.append((module, "get_metadata_provider", getattr(module, "get_metadata_provider")))
                setattr(module, "get_metadata_provider", lambda *args, **kwargs: mock_metadata)
            if hasattr(module, "get_llm_provider"):
                original_attrs.append((module, "get_llm_provider", getattr(module, "get_llm_provider")))
                setattr(module, "get_llm_provider", lambda *args, **kwargs: mock_llm)
            if hasattr(module, "get_vision_provider"):
                original_attrs.append((module, "get_vision_provider", getattr(module, "get_vision_provider")))
                setattr(module, "get_vision_provider", lambda *args, **kwargs: mock_vision)
            if hasattr(module, "get_transcription_provider"):
                original_attrs.append((module, "get_transcription_provider", getattr(module, "get_transcription_provider")))
                setattr(module, "get_transcription_provider", lambda *args, **kwargs: mock_trans)
            if hasattr(module, "get_embedding_provider"):
                original_attrs.append((module, "get_embedding_provider", getattr(module, "get_embedding_provider")))
                setattr(module, "get_embedding_provider", lambda *args, **kwargs: mock_embed)

    try:
        yield
    finally:
        # Restore original attributes
        for module, attr, val in original_attrs:
            setattr(module, attr, val)

