import re
from typing import Optional, Dict, Any, Tuple


class EpisodeParser:
    """Regex-based parser for television series season and episode notations."""

    # Ordered from most explicit to more generic
    PATTERNS = [
        # Explicit Multi-episode S01E01E02 or S01E01-E02 or S01E01-02
        (
            r"^(?P<title>.*?)[_.\s]+[sS](?P<season>[0-9]{1,2})[_.\s]*[eE](?P<ep1>[0-9]{1,3})(?:[eE]|[-_.\s]+[eE]?)(?P<ep2>[0-9]{1,3})(?:[^0-9]|$)",
            "standard_multi",
        ),
        # Standard S01E02 or S01.E02 or S1E2 or S01E03
        (
            r"^(?P<title>.*?)[_.\s]+[sS](?P<season>[0-9]{1,2})[_.\s]*[eE](?P<episode>[0-9]{1,3})(?:[^0-9]|$)",
            "standard_se",
        ),
        # 1x02 or 01x02
        (
            r"^(?P<title>.*?)[_.\s]+(?P<season>[0-9]{1,2})[xX](?P<episode>[0-9]{1,3})(?:[^0-9]|$)",
            "standard_x",
        ),
        # Season 1 Episode 2 or Season.01.Episode.02
        (
            r"^(?P<title>.*?)[_.\s]+(?:season|seasons|s)[_.\s]*(?P<season>[0-9]{1,2})[_.\s]+(?:episode|episodes|ep|e)[_.\s]*(?P<episode>[0-9]{1,3})",
            "verbal_se",
        ),
        # S02 - Ep 07 or Series Name - Ep 07
        (
            r"^(?P<title>.*?)[_.\s]+(?:ep|episode|e)[_.\s]*(?P<episode>[0-9]{1,3})(?:[^0-9]|$)",
            "ep_only",
        ),
    ]

    @classmethod
    def parse_episode(cls, filename_stem: str) -> Optional[Dict[str, Any]]:
        for pattern, pattern_type in cls.PATTERNS:
            m = re.search(pattern, filename_stem, re.IGNORECASE)
            if m:
                groups = m.groupdict()
                raw_title = groups.get("title", "").strip()

                # Clean leading/trailing symbols in raw title
                raw_title = re.sub(r"^[-_.\s]+|[-_.\s]+$", "", raw_title)

                season = int(groups["season"]) if "season" in groups and groups["season"] else None
                
                if pattern_type == "standard_multi":
                    ep1 = int(groups["ep1"])
                    ep2 = int(groups["ep2"])
                    return {
                        "raw_title": raw_title,
                        "season": season,
                        "episode": ep1,
                        "episode_end": ep2,
                        "is_multi_episode": True,
                        "pattern_type": pattern_type,
                    }
                else:
                    episode = int(groups["episode"]) if "episode" in groups and groups["episode"] else None
                    return {
                        "raw_title": raw_title,
                        "season": season,
                        "episode": episode,
                        "episode_end": None,
                        "is_multi_episode": False,
                        "pattern_type": pattern_type,
                    }
        return None
