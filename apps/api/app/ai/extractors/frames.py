import os
import shutil
import asyncio
import uuid
from pathlib import Path
from typing import List, Optional
from app.core.config import settings
from app.core.logging import logger
from app.models.media import MediaFile
from app.ai.models import Frame


class FrameSampler:
    """Safely samples keyframe snapshots across media timestamps without loading entire video."""

    @classmethod
    async def sample_frames(
        cls,
        media_file: MediaFile,
        job_id: str,
        max_frames: int = 5,
    ) -> List[Frame]:
        file_path = Path(media_file.file_path)
        if not file_path.exists():
            return []

        ffmpeg_bin = shutil.which("ffmpeg")
        if not ffmpeg_bin:
            logger.info("FFmpeg not installed, frame extraction skipped.")
            return []

        duration = media_file.duration or 300.0 # Default fallback 5 min
        percentages = [0.05, 0.25, 0.50, 0.75, 0.95][:max_frames]

        temp_dir = Path(f"./temp/nexo-ai/{job_id}/frames").resolve()
        temp_dir.mkdir(parents=True, exist_ok=True)

        frames: List[Frame] = []
        for idx, pct in enumerate(percentages):
            ts = round(duration * pct, 2)
            out_img = temp_dir / f"frame_{idx}_{int(ts)}s.jpg"
            try:
                cmd = [
                    ffmpeg_bin,
                    "-v", "quiet",
                    "-ss", str(ts),
                    "-i", str(file_path),
                    "-frames:v", "1",
                    "-q:v", "2",
                    "-y",
                    str(out_img),
                ]
                proc = await asyncio.create_subprocess_exec(*cmd)
                try:
                    await asyncio.wait_for(proc.communicate(), timeout=6.0)
                except asyncio.TimeoutError:
                    logger.warning(f"Frame sampling timed out at {ts}s for {file_path.name}")
                    try:
                        proc.kill()
                        await proc.wait()
                    except Exception:
                        pass

                if out_img.exists() and out_img.stat().st_size > 0:
                    frames.append(
                        Frame(
                            timestamp_sec=ts,
                            path=str(out_img),
                            width=media_file.width,
                            height=media_file.height,
                        )
                    )
            except Exception as e:
                logger.warning(f"Failed to sample frame at {ts}s for {file_path.name}: {e}")

        logger.info(f"Sampled {len(frames)} frames for {file_path.name}")
        return frames

    @classmethod
    def cleanup_frames(cls, job_id: str):
        if settings.AI_DEBUG_KEEP_FRAMES:
            return
        temp_dir = Path(f"./temp/nexo-ai/{job_id}").resolve()
        if temp_dir.exists():
            try:
                shutil.rmtree(temp_dir, ignore_errors=True)
            except Exception as e:
                logger.warning(f"Failed to clean temporary frames: {e}")
