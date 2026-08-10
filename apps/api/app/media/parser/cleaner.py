import re
from typing import Optional, Tuple, Dict, Any, List

# Resolution mapping
RESOLUTION_PATTERNS = [
    (r"\b(4320p|8k)\b", "4320p"),
    (r"\b(2160p|4k|uhd)\b", "2160p"),
    (r"\b(1440p|2k)\b", "1440p"),
    (r"\b(1080p|1080i|fhd)\b", "1080p"),
    (r"\b(720p|hd)\b", "720p"),
    (r"\b(576p|576i|480p|480i|sd)\b", "480p"),
]

# Video Codec mapping
VIDEO_CODEC_PATTERNS = [
    (r"\b(x265|h265|hevc)\b", "HEVC"),
    (r"\b(x264|h264|avc)\b", "H.264"),
    (r"\b(av1)\b", "AV1"),
    (r"\b(vp9)\b", "VP9"),
    (r"\b(xvid|divx)\b", "XviD"),
]

# Audio Codec mapping
AUDIO_CODEC_PATTERNS = [
    (r"\b(truehd[\.\s_-]?atmos|atmos)\b", "Dolby Atmos"),
    (r"\b(dts[\.\s_-]?hd[\.\s_-]?ma|dts[\.\s_-]?hd|dts[\.\s_-]?x|dts)\b", "DTS"),
    (r"\b(eac3|ddp[\.\s_-]?5[\.\s_-]?1|ddp|dd\+)\b", "E-AC3"),
    (r"\b(ac3|dd[\.\s_-]?5[\.\s_-]?1|dd)\b", "AC3"),
    (r"\b(flac)\b", "FLAC"),
    (r"\b(aac[\.\s_-]?2[\.\s_-]?0|aac)\b", "AAC"),
    (r"\b(mp3)\b", "MP3"),
]

# Source mapping
SOURCE_PATTERNS = [
    (r"\b(remux)\b", "REMUX"),
    (r"\b(bluray|bdrip|brrip|blu-ray)\b", "BluRay"),
    (r"\b(web[\.\s_-]?dl|webrip|web-dl|web)\b", "WEB-DL"),
    (r"\b(hdtv|pdtv|dsr)\b", "HDTV"),
    (r"\b(dvdrip|dvd|dvd-r)\b", "DVD"),
    (r"\b(cam|camrip|ts|telesync|hdcam)\b", "CAM"),
]

# Extra release tags to strip
RELEASE_TAGS = [
    r"\b(proper|repack|rerip|real|extended|unrated|directors[\.\s_-]?cut|theatrical|imax|hdr|hdr10|hdr10\+|dolbyvision|dv|10bit|8bit|complete|multi|vostfr|subfrench|ita|eng|rus|internal|limited|festival|retail)\b"
]


class ReleaseTagCleaner:
    @classmethod
    def extract_technical_metadata(cls, text: str) -> Dict[str, Any]:
        t_lower = text.lower()
        res = None
        for pattern, val in RESOLUTION_PATTERNS:
            if re.search(pattern, t_lower):
                res = val
                break

        v_codec = None
        for pattern, val in VIDEO_CODEC_PATTERNS:
            if re.search(pattern, t_lower):
                v_codec = val
                break

        a_codec = None
        for pattern, val in AUDIO_CODEC_PATTERNS:
            if re.search(pattern, t_lower):
                a_codec = val
                break

        src = None
        for pattern, val in SOURCE_PATTERNS:
            if re.search(pattern, t_lower):
                src = val
                break

        return {
            "resolution": res,
            "video_codec": v_codec,
            "audio_codec": a_codec,
            "source": src,
        }

    @classmethod
    def extract_part(cls, text: str) -> Optional[int]:
        m = re.search(r"\b(?:part|pt|cd|disc)[\.\s_-]?([0-9]{1,2})\b", text, re.IGNORECASE)
        if m:
            try:
                return int(m.group(1))
            except ValueError:
                pass
        return None

    @classmethod
    def extract_release_group(cls, text: str) -> Optional[str]:
        # Typically after the last dash in scene naming e.g. "Breaking.Bad.S03E04.1080p-NTb"
        m = re.search(r"-([a-zA-Z0-9]{2,15})(?:\[.*?\])?$", text)
        if m:
            candidate = m.group(1)
            # Avoid matching codecs or resolution as group
            if not re.search(r"^(?:x264|x265|hevc|h264|720p|1080p|2160p|aac|dts)$", candidate, re.IGNORECASE):
                return candidate
        return None

    @classmethod
    def clean_title(cls, raw_title: str) -> str:
        """Clean raw title string by removing release tags, brackets, and extra punctuation."""
        t = raw_title
        # Split PascalCase/CamelCase like BreakingBad -> Breaking Bad
        t = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", t)
        
        # Remove bracketed tags e.g. [YTS.LT], [1080p]
        t = re.sub(r"\[.*?\]|\(.*?\)", " ", t)

        # Remove known resolution/source/codec tags
        for pattern, _ in RESOLUTION_PATTERNS + VIDEO_CODEC_PATTERNS + AUDIO_CODEC_PATTERNS + SOURCE_PATTERNS:
            t = re.sub(pattern, " ", t, flags=re.IGNORECASE)

        for pattern in RELEASE_TAGS:
            t = re.sub(pattern, " ", t, flags=re.IGNORECASE)

        # Remove common delimiters while preserving legitimate word punctuation (like Mr. or Spider-Man)
        t = t.replace(".", " ").replace("_", " ").replace("-", " ")
        # Clean extra whitespaces
        t = re.sub(r"\s+", " ", t).strip()
        return t

    @classmethod
    def normalize_for_comparison(cls, title: str) -> str:
        """Normalize title for fuzzy comparison (lowercase, alphanumeric only)."""
        t = title.lower()
        t = re.sub(r"[^a-z0-9\s]", " ", t)
        t = re.sub(r"\s+", " ", t).strip()
        return t
