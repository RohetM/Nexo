import os
import re
import shutil
import asyncio
from pathlib import Path
from typing import Optional, Dict, Any, List
from app.core.config import settings
from app.core.logging import logger
from app.models.media import MediaFile


class SubtitleResult:
    def __init__(self, text: str, source: str, language: str = "en", line_count: int = 0):
        self.text = text
        self.source = source
        self.language = language
        self.line_count = line_count


class SubtitleExtractor:
    """Safely extracts and samples dialogue from adjacent subtitle files or embedded streams."""

    @classmethod
    def _clean_srt_text(cls, raw_srt: str) -> str:
        # Strip timestamps, sequence numbers, and formatting tags
        lines = []
        for line in raw_srt.splitlines():
            line_str = line.strip()
            if not line_str:
                continue
            if line_str.isdigit():
                continue
            if "-->" in line_str:
                continue
            # Strip HTML/ASS tags like <i>, </i>, {\an8}
            clean_line = re.sub(r"<[^>]+>|\{[^}]+\}", "", line_str).strip()
            if clean_line:
                lines.append(clean_line)
        return "\n".join(lines)

    @classmethod
    async def extract(cls, media_file: MediaFile) -> Optional[SubtitleResult]:
        file_path = Path(media_file.file_path)
        if not file_path.exists():
            return None

        # 1. Search for adjacent external subtitle files (.srt, .vtt, .ass) in same folder
        parent_dir = file_path.parent
        stem = file_path.stem

        candidate_exts = [
            f"{stem}.srt",
            f"{stem}.en.srt",
            f"{stem}.eng.srt",
            f"{stem}.vtt",
            f"{stem}.en.vtt",
            f"{stem}.ass",
        ]

        for fname in candidate_exts:
            sub_path = parent_dir / fname
            if sub_path.exists() and sub_path.is_file():
                try:
                    content = sub_path.read_text(encoding="utf-8", errors="ignore")
                    cleaned = cls._clean_srt_text(content)
                    sampled = cleaned[: settings.AI_MAX_SUBTITLE_SNIPPET_CHARS]
                    logger.info(f"Extracted external subtitle from: {sub_path.name}")
                    return SubtitleResult(
                        text=sampled,
                        source=f"external_file:{sub_path.name}",
                        line_count=len(cleaned.splitlines()),
                    )
                except Exception as e:
                    logger.warning(f"Failed to read subtitle {sub_path}: {e}")

        # 2. Extract embedded subtitle stream via FFmpeg if available and media has subtitles
        ffmpeg_bin = shutil.which("ffmpeg")
        if ffmpeg_bin and media_file.has_subtitles:
            try:
                cmd = [
                    ffmpeg_bin,
                    "-v", "quiet",
                    "-i", str(file_path),
                    "-map", "0:s:0",
                    "-f", "srt",
                    "-",
                ]
                proc = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                try:
                    stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=8.0)
                except asyncio.TimeoutError:
                    logger.warning(f"Embedded subtitle extraction timed out for {file_path.name}")
                    try:
                        proc.kill()
                        await proc.wait()
                    except Exception:
                        pass
                    stdout = None
                if stdout:
                    raw_text = stdout.decode("utf-8", errors="ignore")
                    cleaned = cls._clean_srt_text(raw_text)
                    if cleaned:
                        sampled = cleaned[: settings.AI_MAX_SUBTITLE_SNIPPET_CHARS]
                        logger.info(f"Extracted embedded subtitle stream from: {file_path.name}")
                        return SubtitleResult(
                            text=sampled,
                            source="embedded_stream",
                            line_count=len(cleaned.splitlines()),
                        )
            except Exception as e:
                logger.warning(f"Embedded subtitle extraction skipped or failed: {e}")

        return None
