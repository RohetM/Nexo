import asyncio
import json
import shutil
from pathlib import Path
from typing import Optional, List, Dict, Any, Union
from pydantic import BaseModel, Field
from app.core.logging import logger
from app.models.media import ProbeStatus


class MediaProbeResult(BaseModel):
    status: ProbeStatus
    error: Optional[str] = None
    container: Optional[str] = None
    duration: Optional[float] = None
    bitrate: Optional[int] = None
    
    # Video
    width: Optional[int] = None
    height: Optional[int] = None
    video_codec: Optional[str] = None
    frame_rate: Optional[float] = None
    pixel_format: Optional[str] = None
    
    # Audio
    audio_codec: Optional[str] = None
    audio_channels: Optional[int] = None
    audio_sample_rate: Optional[int] = None
    audio_language: Optional[str] = None
    
    # Subtitles
    has_subtitles: bool = False
    subtitle_languages: List[str] = Field(default_factory=list)
    raw_data: Optional[Dict[str, Any]] = None


class MediaProbe:
    """FFprobe media extraction wrapper using safe subprocess argument arrays."""

    @staticmethod
    def is_ffprobe_available() -> bool:
        return shutil.which("ffprobe") is not None

    @classmethod
    async def probe(cls, path: Union[str, Path]) -> MediaProbeResult:
        p = Path(path).resolve()
        if not p.exists():
            return MediaProbeResult(
                status=ProbeStatus.FAILED,
                error=f"File does not exist: {p}",
            )

        ffprobe_bin = shutil.which("ffprobe")
        if not ffprobe_bin:
            return MediaProbeResult(
                status=ProbeStatus.UNAVAILABLE,
                error="ffprobe is not installed or not in PATH.",
            )

        cmd = [
            ffprobe_bin,
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            str(p),
        ]

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=30.0)
            
            if proc.returncode != 0:
                err_msg = stderr.decode("utf-8", errors="ignore").strip() or "ffprobe returned non-zero exit code"
                logger.warning(f"ffprobe failed for {p.name}: {err_msg}")
                return MediaProbeResult(status=ProbeStatus.FAILED, error=err_msg)

            data = json.loads(stdout.decode("utf-8", errors="ignore"))
            return cls._parse_ffprobe_output(data)

        except asyncio.TimeoutError:
            logger.error(f"ffprobe timed out on {p}")
            try:
                proc.kill()
                await proc.wait()
            except Exception:
                pass
            return MediaProbeResult(status=ProbeStatus.FAILED, error="ffprobe analysis timed out")
        except json.JSONDecodeError as e:
            logger.error(f"Malformed ffprobe JSON output for {p}: {e}")
            return MediaProbeResult(status=ProbeStatus.FAILED, error="Malformed ffprobe JSON output")
        except Exception as e:
            logger.error(f"Unexpected error probing {p}: {e}", exc_info=True)
            return MediaProbeResult(status=ProbeStatus.FAILED, error=str(e))

    @classmethod
    def _parse_ffprobe_output(cls, data: Dict[str, Any]) -> MediaProbeResult:
        format_info = data.get("format", {})
        streams = data.get("streams", [])

        container = format_info.get("format_name")
        duration = None
        if "duration" in format_info:
            try:
                duration = float(format_info["duration"])
            except (ValueError, TypeError):
                pass
                
        bitrate = None
        if "bit_rate" in format_info:
            try:
                bitrate = int(format_info["bit_rate"])
            except (ValueError, TypeError):
                pass

        video_stream = None
        audio_stream = None
        subtitle_languages: List[str] = []
        has_subtitles = False

        for st in streams:
            codec_type = st.get("codec_type")
            if codec_type == "video" and not video_stream:
                video_stream = st
            elif codec_type == "audio" and not audio_stream:
                audio_stream = st
            elif codec_type == "subtitle":
                has_subtitles = True
                tags = st.get("tags", {})
                lang = tags.get("language") or tags.get("LANGUAGE") or tags.get("title")
                if lang and lang not in subtitle_languages:
                    subtitle_languages.append(str(lang))

        # Video metadata
        width = None
        height = None
        video_codec = None
        frame_rate = None
        pixel_format = None

        if video_stream:
            width = video_stream.get("width")
            height = video_stream.get("height")
            video_codec = video_stream.get("codec_name")
            pixel_format = video_stream.get("pix_fmt")

            # Parse framerate like "24000/1001" or "23.976"
            avg_fr = video_stream.get("avg_frame_rate") or video_stream.get("r_frame_rate")
            if avg_fr and "/" in avg_fr:
                try:
                    num, den = avg_fr.split("/")
                    if float(den) > 0:
                        frame_rate = round(float(num) / float(den), 3)
                except Exception:
                    pass
            elif avg_fr:
                try:
                    frame_rate = round(float(avg_fr), 3)
                except Exception:
                    pass

        # Audio metadata
        audio_codec = None
        audio_channels = None
        audio_sample_rate = None
        audio_language = None

        if audio_stream:
            audio_codec = audio_stream.get("codec_name")
            audio_channels = audio_stream.get("channels")
            try:
                audio_sample_rate = int(audio_stream.get("sample_rate", 0)) or None
            except Exception:
                pass
            audio_tags = audio_stream.get("tags", {})
            audio_language = audio_tags.get("language") or audio_tags.get("LANGUAGE")

        return MediaProbeResult(
            status=ProbeStatus.SUCCESS,
            container=container,
            duration=duration,
            bitrate=bitrate,
            width=width,
            height=height,
            video_codec=video_codec,
            frame_rate=frame_rate,
            pixel_format=pixel_format,
            audio_codec=audio_codec,
            audio_channels=audio_channels,
            audio_sample_rate=audio_sample_rate,
            audio_language=audio_language,
            has_subtitles=has_subtitles,
            subtitle_languages=subtitle_languages,
            raw_data=data,
        )
