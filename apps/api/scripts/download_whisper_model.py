"""
Pre-download the local Whisper model used by Nexo's offline transcription.

Usage (Windows, from the repository root):
    .\\.venv\\Scripts\\python apps\\api\\scripts\\download_whisper_model.py [model]

Model defaults to WHISPER_MODEL from .env, or 'base'.
Model sizes: tiny (~75 MB), base (~145 MB), small (~470 MB), medium (~1.5 GB), large-v3 (~2.9 GB).
Run once while online; transcription is fully offline afterwards.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "apps" / "api"))

from app.core.config import settings  # noqa: E402
from app.core.logging import logger  # noqa: E402


def main() -> int:
    model_name = sys.argv[1] if len(sys.argv) > 1 else settings.WHISPER_MODEL
    try:
        from faster_whisper import WhisperModel  # type: ignore
    except ImportError:
        print("faster-whisper is not installed. Run: pip install faster-whisper")
        return 1

    print(f"Downloading/loading Whisper model '{model_name}' (cached after first run)...")
    WhisperModel(model_name, device="auto", compute_type="auto")
    logger.info(f"Whisper model '{model_name}' is ready and cached locally.")
    print(f"Model '{model_name}' is ready and cached locally.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
