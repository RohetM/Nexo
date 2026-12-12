import os
import shutil
import asyncio
from pathlib import Path
from typing import Optional
from app.core.config import settings
from app.core.logging import logger
from app.models.media import MediaFile


class AudioSampler:
    """Extracts short representative audio segments for speech-to-text transcription."""

    @classmethod
    async def sample_audio(
        cls,
        media_file: MediaFile,
        job_id: str,
        start_sec: float = 30.0,
        duration_sec: float = 45.0,
    ) -> Optional[Path]:
        file_path = Path(media_file.file_path)
        if not file_path.exists():
            return None

        ffmpeg_bin = shutil.which("ffmpeg")
        if not ffmpeg_bin:
            return None

        temp_dir = Path(f"./temp/nexo-ai/{job_id}/audio").resolve()
        temp_dir.mkdir(parents=True, exist_ok=True)
        out_audio = temp_dir / "sample.wav"

        try:
            cmd = [
                ffmpeg_bin,
                "-v", "quiet",
                "-ss", str(start_sec),
                "-i", str(file_path),
                "-t", str(duration_sec),
                "-vn",
                "-acodec", "pcm_s16le",
                "-ar", "16000",
                "-ac", "1",
                "-y",
                str(out_audio),
            ]
            proc = await asyncio.create_subprocess_exec(*cmd)
            try:
                await asyncio.wait_for(proc.communicate(), timeout=8.0)
            except asyncio.TimeoutError:
                logger.warning(f"Audio sampling timed out for {file_path.name}")
                try:
                    proc.kill()
                    await proc.wait()
                except Exception:
                    pass

            if out_audio.exists() and out_audio.stat().st_size > 0:
                logger.info(f"Sampled {duration_sec}s audio for {file_path.name}")
                return out_audio
        except Exception as e:
            logger.warning(f"Audio extraction skipped or failed for {file_path.name}: {e}")

        return None
