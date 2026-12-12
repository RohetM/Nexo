from pathlib import Path
from typing import List, Literal, Dict, Any, Optional
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ConfigurationError(Exception):
    """Raised when application configuration is invalid for the specified environment."""


def _find_repo_root() -> Path:
    """Directory that holds docker-compose.yml / .git, so relative paths never depend on the CWD."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "docker-compose.yml").exists() or (parent / ".git").exists():
            return parent
    return Path.cwd()


REPO_ROOT = _find_repo_root()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(REPO_ROOT / ".env"), ".env", "../../.env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # General
    PROJECT_NAME: str = "Nexo"
    VERSION: str = "0.1.0"
    ENVIRONMENT: Literal["development", "production", "test"] = "development"
    LOG_LEVEL: str = "INFO"
    APP_PORT: int = 8000
    WEB_PORT: int = 3000
    # CORS: comma-separated list of allowed origins, or "*" for development open access.
    # Example: "http://localhost:3000,http://172.25.12.20:3000"
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:8000,http://127.0.0.1:8000"
    # When true (development default), allow ALL origins — eliminates cross-IP CORS errors.
    CORS_ALLOW_ALL_ORIGINS: bool = True

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./nexo.db"

    # Message Broker / Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # Background Job Engine
    JOB_ENGINE: Literal["local", "celery"] = "local"

    # Media Metadata Provider
    METADATA_PROVIDER: Literal["mock", "tmdb"] = "mock"
    TMDB_API_KEY: str = ""
    TMDB_BASE_URL: str = "https://api.themoviedb.org/3"
    TMDB_IMAGE_BASE_URL: str = "https://image.tmdb.org/t/p"
    TMDB_LANGUAGE: str = "en-US"
    TMDB_TIMEOUT_SECONDS: float = 8.0
    TMDB_MAX_RETRIES: int = 3
    TMDB_RATE_LIMIT_PER_SEC: float = 4.0

    # Metadata Cache TTLs
    CACHE_TTL_DAYS_MOVIE: int = 7
    CACHE_TTL_DAYS_SERIES: int = 7
    CACHE_TTL_DAYS_SEASON: int = 7
    CACHE_TTL_DAYS_EPISODE: int = 7
    CACHE_TTL_DAYS_SEARCH: int = 1

    # AI Provider & Pipeline Configuration
    AI_PROVIDER: Literal["mock", "openai", "anthropic", "gemini"] = "mock"
    LLM_PROVIDER: str = "mock"
    VISION_PROVIDER: str = "mock"
    TRANSCRIPTION_PROVIDER: str = "mock"
    EMBEDDING_PROVIDER: str = "mock"
    AI_API_KEY: str = ""
    AI_MODEL: str = "gpt-4o-mini"
    AI_TEMPERATURE: float = 0.2
    AI_PIPELINE_VERSION: int = 1
    AI_ANALYSIS_THRESHOLD: float = 0.88
    AI_ALLOW_EXTERNAL_MEDIA_ANALYSIS: bool = False
    AI_DEBUG_KEEP_FRAMES: bool = False
    AI_MAX_FRAMES: int = 5
    AI_MAX_SUBTITLE_SNIPPET_CHARS: int = 4000
    AI_CACHE_TTL_DAYS: int = 30

    # Speech-to-Text & Vision
    WHISPER_MODEL: str = "base"
    # Transcription backend for speech-to-text evidence:
    #   'local'  = faster-whisper running on this machine (offline; downloads model weights on first use)
    #   'openai' = OpenAI Whisper API (requires AI_API_KEY; sends audio to the cloud)
    TRANSCRIPTION_BACKEND: Literal["local", "openai"] = "local"
    # Device for local transcription: 'cpu' (default, most reliable), 'cuda' (needs cuBLAS/cuDNN),
    # or 'auto' (lets ctranslate2 choose, falls back to CPU if the GPU runtime is broken).
    TRANSCRIPTION_DEVICE: Literal["cpu", "cuda", "auto"] = "cpu"
    ENABLE_VISION_ANALYSIS: bool = True
    ENABLE_SUBTITLE_EXTRACTION: bool = True
    ENABLE_TRANSCRIPTION: bool = True

    # Media Library Paths
    DEFAULT_MEDIA_ROOT: str = "D:\\Telegram Desktop"
    ALLOWED_EXTENSIONS: str = ".mkv,.mp4,.avi,.mov,.m4v,.webm,.wmv,.flv"

    # Confidence Thresholds
    AUTO_ACCEPT_CONFIDENCE: float = 0.88
    NEEDS_REVIEW_CONFIDENCE: float = 0.60

    # Secret Scanning
    SECRET_SCANNER_MASKED_PREVIEW_LEN: int = 4
    SECRET_SCANNER_EXCLUDE_BINARY: bool = True

    # Public APIs Integration
    PUBLIC_APIS_CATALOG_URL: str = "https://raw.githubusercontent.com/public-apis/public-apis/master/README.md"
    PUBLIC_APIS_CACHE_FILE: str = "public_apis_cache.json"
    PUBLIC_APIS_CACHE_TTL_HOURS: int = 24

    @field_validator("DATABASE_URL")
    @classmethod
    def _anchor_sqlite_path(cls, v: str) -> str:
        """sqlite:///./nexo.db used to resolve against the CWD, so seeding from the repo root and
        serving from apps/api silently used two different databases."""
        prefix = "sqlite+aiosqlite:///"
        if v.startswith(prefix):
            raw = v[len(prefix):]
            if raw and raw != ":memory:" and not raw.startswith("file:") and not Path(raw).is_absolute() \
                    and not (len(raw) > 1 and raw[1] == ":"):
                return prefix + (REPO_ROOT / raw).resolve().as_posix()
        return v

    @field_validator("DEFAULT_MEDIA_ROOT")
    @classmethod
    def _anchor_media_root(cls, v: str) -> str:
        p = Path(v).expanduser()
        return str(p if p.is_absolute() else (REPO_ROOT / p).resolve())

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def allowed_extensions_list(self) -> List[str]:
        return [ext.strip().lower() for ext in self.ALLOWED_EXTENSIONS.split(",") if ext.strip()]

    def validate_configuration(self) -> List[str]:
        """
        Validate settings and return a list of warnings or issues.
        Raises ConfigurationError if a strict production invariant is violated.
        """
        issues: List[str] = []

        if self.METADATA_PROVIDER == "mock":
            issues.append("METADATA_PROVIDER is 'mock' which is disabled. A real metadata provider (e.g. 'tmdb') must be configured.")
        elif self.METADATA_PROVIDER == "tmdb" and not self.TMDB_API_KEY:
            issues.append("METADATA_PROVIDER is 'tmdb' but TMDB_API_KEY is not configured.")

        if self.JOB_ENGINE == "celery" and not self.REDIS_URL:
            issues.append("JOB_ENGINE is 'celery' but REDIS_URL is not configured.")

        if self.AI_PROVIDER == "mock":
            issues.append("AI_PROVIDER is 'mock' which is disabled. A real AI provider (e.g. 'openai') must be configured.")
        elif self.AI_PROVIDER != "mock" and not self.AI_API_KEY:
            issues.append(f"AI_PROVIDER is '{self.AI_PROVIDER}' but AI_API_KEY is not configured.")

        if self.ENVIRONMENT == "production":
            if "sqlite" in self.DATABASE_URL.lower():
                issues.append("Production environment detected with SQLite database. PostgreSQL recommended.")

        return issues

    def get_masked_settings(self) -> Dict[str, Any]:
        """Return safe settings dict with secrets/keys masked."""
        return {
            "PROJECT_NAME": self.PROJECT_NAME,
            "VERSION": self.VERSION,
            "ENVIRONMENT": self.ENVIRONMENT,
            "DATABASE_TYPE": "sqlite" if "sqlite" in self.DATABASE_URL.lower() else "postgresql",
            "JOB_ENGINE": self.JOB_ENGINE,
            "METADATA_PROVIDER": self.METADATA_PROVIDER,
            "TMDB_API_KEY_CONFIGURED": bool(self.TMDB_API_KEY),
            "AI_PROVIDER": self.AI_PROVIDER,
            "AI_MODEL": self.AI_MODEL,
            "AI_API_KEY_CONFIGURED": bool(self.AI_API_KEY),
            "LOG_LEVEL": self.LOG_LEVEL,
            "ALLOWED_EXTENSIONS": self.allowed_extensions_list,
        }


settings = Settings()
