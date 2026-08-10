"""
Phase 9 Tests: Configuration Hardening & Secret Masking
"""
import pytest
from app.core.config import Settings


def test_settings_masked_output_does_not_leak_secrets():
    """Verify get_masked_settings hides raw secret API keys."""
    s = Settings(
        TMDB_API_KEY="secret_tmdb_key_12345",
        AI_API_KEY="sk-secret-ai-key-99999",
    )
    masked = s.get_masked_settings()

    assert "TMDB_API_KEY" not in masked
    assert "AI_API_KEY" not in masked
    assert masked["TMDB_API_KEY_CONFIGURED"] is True
    assert masked["AI_API_KEY_CONFIGURED"] is True


def test_settings_validation_detects_missing_tmdb_key_when_provider_tmdb():
    """Verify validation flags TMDB provider without API key."""
    s = Settings(
        METADATA_PROVIDER="tmdb",
        TMDB_API_KEY="",
    )
    issues = s.validate_configuration()
    assert any("TMDB_API_KEY is not configured" in issue for issue in issues)


def test_settings_validation_passes_cleanly_for_mock_defaults():
    """Verify zero-setup default mode passes validation without issues."""
    s = Settings(
        ENVIRONMENT="development",
        METADATA_PROVIDER="mock",
        AI_PROVIDER="mock",
        JOB_ENGINE="local",
    )
    issues = s.validate_configuration()
    assert len(issues) == 0
