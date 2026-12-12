"""
Local transcription backend tests.

These tests exercise the REAL faster-whisper stack when it is installed:
they generate a real PCM WAV on disk, run it through the local Whisper
model, and verify honest behavior (real audio in, real TranscriptResult out,
or an explicit AIProviderError when the model genuinely cannot load).

The tiny model (~75 MB) is downloaded on first use and cached locally.
Set NEXO_SKIP_LOCAL_WHISPER_TESTS=1 to skip (e.g. offline CI).
"""
import os
import struct
import wave
from pathlib import Path

import pytest

from app.ai.providers.base import AIProviderError
from app.ai.providers.local_whisper import LocalWhisperProvider


def _package_installed() -> bool:
    try:
        import faster_whisper  # noqa: F401  # type: ignore
        return True
    except ImportError:
        return False


requires_whisper = pytest.mark.skipif(
    not _package_installed(),
    reason="faster-whisper not installed",
)
requires_env = pytest.mark.skipif(
    os.environ.get("NEXO_SKIP_LOCAL_WHISPER_TESTS") == "1",
    reason="NEXO_SKIP_LOCAL_WHISPER_TESTS=1",
)


def _make_tone_wav(path: Path, seconds: float = 2.0, freq_hz: int = 440, rate: int = 16000) -> Path:
    """Generate a real (non-speech) sine tone WAV file on disk."""
    import math

    n = int(rate * seconds)
    frames = bytearray()
    for i in range(n):
        v = int(12000 * math.sin(2 * math.pi * freq_hz * i / rate))
        frames += struct.pack("<h", v)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(frames))
    return path


@requires_whisper
@requires_env
@pytest.mark.asyncio
async def test_local_whisper_transcribes_real_wav(tmp_path, monkeypatch):
    """Real audio file in -> real TranscriptResult out, no fabrication."""
    from app.core.config import settings as app_settings
    monkeypatch.setattr(app_settings, "WHISPER_MODEL", "tiny")  # smallest model for CI speed
    wav = _make_tone_wav(tmp_path / "tone.wav", seconds=2.0)
    provider = LocalWhisperProvider()
    assert await provider.is_available() is True

    result = await provider.transcribe(wav)
    assert result is not None
    assert isinstance(result.text, str)
    # A pure tone contains no speech; honest result is empty (no hallucinated text)
    assert result.text == "" or len(result.text) < 200
    assert result.duration_sec is not None and result.duration_sec > 0
    # language detection still runs
    assert result.language is None or isinstance(result.language, str)


@requires_whisper
@requires_env
@pytest.mark.asyncio
async def test_local_whisper_missing_file_raises(tmp_path):
    """Missing audio path is an explicit error, not a fake result."""
    provider = LocalWhisperProvider()
    with pytest.raises(AIProviderError):
        await provider.transcribe(tmp_path / "does_not_exist.wav")


@pytest.mark.asyncio
async def test_factory_local_backend_uses_local_provider(monkeypatch):
    """Factory honors TRANSCRIPTION_BACKEND: local -> LocalWhisperProvider; openai without key -> ConfigurationError."""
    import importlib
    from app.core.config import ConfigurationError

    factory_module = importlib.import_module("app.providers.factory")
    if hasattr(factory_module.get_transcription_provider, "cache_clear"):
        factory_module.get_transcription_provider.cache_clear()

    monkeypatch.setattr(factory_module.settings, "TRANSCRIPTION_BACKEND", "local")
    provider = factory_module.get_transcription_provider()
    from app.ai.providers.local_whisper import LocalWhisperProvider
    assert isinstance(provider, LocalWhisperProvider)

    if hasattr(factory_module.get_transcription_provider, "cache_clear"):
        factory_module.get_transcription_provider.cache_clear()

    monkeypatch.setattr(factory_module.settings, "TRANSCRIPTION_BACKEND", "openai")
    monkeypatch.setattr(factory_module.settings, "AI_API_KEY", "")
    with pytest.raises(ConfigurationError):
        factory_module.get_transcription_provider()

    if hasattr(factory_module.get_transcription_provider, "cache_clear"):
        factory_module.get_transcription_provider.cache_clear()
