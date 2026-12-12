"""
Local Whisper transcription provider (faster-whisper).

Fully offline speech-to-text running on this machine. Model weights are
downloaded from HuggingFace on first use (per WHISPER_MODEL size) and then
cached. Long recordings are supported; faster-whisper internally windows the
audio, and this provider stitches segment texts with their timestamps.

Failure contract: if the package or model is unavailable, availability is
reported honestly and transcription raises AIProviderError — silence is never
fabricated into a fake success.
"""
import asyncio
from pathlib import Path
from typing import List, Optional

from app.ai.providers.base import (
    AIProviderError,
    TranscriptionProvider,
)
from app.ai.models import TranscriptResult
from app.core.config import settings
from app.core.logging import logger


class LocalWhisperProvider(TranscriptionProvider):
    """Speech-to-text via faster-whisper on local hardware (CPU or CUDA)."""

    def __init__(self):
        self.model_name = settings.WHISPER_MODEL or "base"
        self.device = settings.TRANSCRIPTION_DEVICE or "cpu"
        self._model = None  # lazy-loaded; models are heavy
        self._model_lock = asyncio.Lock()

    # ------------------------------------------------------------------
    # Model lifecycle
    # ------------------------------------------------------------------

    def _faster_whisper(self):
        try:
            import faster_whisper  # type: ignore
        except ImportError as e:
            raise AIProviderError(
                "Local transcription backend is set to 'local' but faster-whisper is not installed. "
                "Install it with:  pip install faster-whisper  (or set TRANSCRIPTION_BACKEND=openai).",
                provider="local-whisper",
            ) from e
        return faster_whisper

    def _load_model(self):
        if self._model is not None:
            return self._model
        faster_whisper = self._faster_whisper()

        def _attempt(device: str):
            return faster_whisper.WhisperModel(
                self.model_name,
                device=device,
                compute_type="auto",
            )

        try:
            self._model = _attempt(self.device)
        except Exception as e:
            # GPU runtime can be broken (missing cuBLAS/cuDNN etc.); fall back to CPU.
            if self.device in ("auto", "cuda"):
                logger.warning(f"Local Whisper device '{self.device}' failed ({e}); falling back to CPU.")
                try:
                    self._model = _attempt("cpu")
                except Exception as cpu_err:
                    raise AIProviderError(
                        f"Could not load local Whisper model '{self.model_name}' on GPU or CPU: {cpu_err}. "
                        "Check network access for the first download or pick another WHISPER_MODEL.",
                        provider="local-whisper",
                    ) from cpu_err
            else:
                raise AIProviderError(
                    f"Could not load local Whisper model '{self.model_name}': {e}. "
                    "Check network access for the first download or pick another WHISPER_MODEL.",
                    provider="local-whisper",
                ) from e
        return self._model

    async def is_available(self) -> bool:
        try:
            import faster_whisper  # noqa: F401  # type: ignore
        except ImportError:
            return False
        return True

    # ------------------------------------------------------------------
    # Transcription
    # ------------------------------------------------------------------

    async def transcribe(self, audio_path: Path) -> TranscriptResult:
        if not Path(audio_path).exists():
            raise AIProviderError(
                f"Audio file not found: {audio_path}", provider="local-whisper"
            )
        try:
            async with self._model_lock:
                return await asyncio.get_running_loop().run_in_executor(
                    None, self._transcribe_sync, audio_path
                )
        except AIProviderError:
            raise
        except Exception as e:
            raise AIProviderError(
                f"Local transcription failed for {Path(audio_path).name}: {e}",
                provider="local-whisper",
            ) from e

    def _transcribe_sync(self, audio_path: Path) -> TranscriptResult:
        model = self._load_model()
        texts: List[str] = []
        seg_records: List[dict] = []
        language: Optional[str] = None
        duration = 0.0

        segments_iter, info = model.transcribe(
            str(audio_path),
            beam_size=2,
            vad_filter=True,
        )
        language = getattr(info, "language", None)
        duration = float(getattr(info, "duration", 0.0) or 0.0)

        for seg in segments_iter:
            txt = (seg.text or "").strip()
            if txt:
                texts.append(txt)
                seg_records.append({
                    "start": float(seg.start or 0.0),
                    "end": float(seg.end or 0.0),
                    "text": txt,
                })
                duration = max(duration, float(seg.end or 0.0))

        text = " ".join(texts).strip()
        if not text:
            logger.info(f"Local Whisper produced no speech text for {Path(audio_path).name} (may be non-speech audio)")
        return TranscriptResult(
            text=text,
            language=language,
            duration_sec=duration,
            segments=seg_records,
        )
