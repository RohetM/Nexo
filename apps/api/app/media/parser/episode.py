import re
from typing import Optional, Dict, Any, Tuple


class EpisodeParser:
    """Regex-based parser for television series season and episode notations."""

    # Ordered from most explicit to more generic
    PATTERNS = [
        # Leading season-episode tag: "[S01-E01] Baki-Dou", "[S01-E11] [Dual] Vermeil in Gold"
        (
            r"^[\[\(]\s*[sS](?P<season>[0-9]{1,2})\s*[-_.]\s*[eE](?P<episode>[0-9]{1,3})\s*[\]\)]\s*(?:(?:\[[^\]]*\]|\([^)]*\))\s*)*(?P<title>[^\[\]\(\)]+)",
            "leading_se_tag",
        ),
        # "[S1 E-01] New Saga" (dash after the E)
        (
            r"^[\[\(]\s*[sS](?P<season>[0-9]{1,2})\s*[eE]\s*[-_.]\s*(?P<episode>[0-9]{1,3})\s*[\]\)]\s*(?:(?:\[[^\]]*\]|\([^)]*\))\s*)*(?P<title>[^\[\]\(\)]+)",
            "leading_se_tag",
        ),
        # Leading "S1E01 - Arcane" (episode tag before the title)
        (
            r"^[sS](?P<season>[0-9]{1,2})\s*[eE](?P<episode>[0-9]{1,3})(?!\d)\s*[-_.]\s*(?P<title>[^\[\]\(\)]+)",
            "leading_se_title",
        ),
        # Leading episode tag: "[E02] [480p] Second Prettiest Girl"
        (
            r"^[\[\(]\s*(?:ep|episode|e)\s*[-_.]?\s*(?P<episode>[0-9]{1,3})\s*[\]\)]\s*(?:(?:\[[^\]]*\]|\([^)]*\))\s*)*(?P<title>[^\[\]\(\)]+)",
            "leading_ep_tag",
        ),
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
        # Anime bracket / dash form: "[S1-E01]", "S04 - E01", "S01_E02"
        (
            r"^(?P<title>.*?)[\[\(]?\s*[sS](?P<season>[0-9]{1,2})\s*[-_.]\s*[eE](?P<episode>[0-9]{1,3})(?:[^0-9]|$)",
            "standard_se_dash",
        ),
        # Embedded tag with space before E and dash after it: "New Saga [S1 E-01]"
        (
            r"^(?P<title>.*?)[\[\(]?\s*[sS](?P<season>[0-9]{1,2})\s+[eE]\s*[-_.]\s*(?P<episode>[0-9]{1,3})(?!\d)",
            "standard_se_space_dash",
        ),
        # 1x02 or 01x02
        (
            r"^(?P<title>.*?)[_.\s]+(?P<season>[0-9]{1,2})[xX](?P<episode>[0-9]{1,3})(?:[^0-9]|$)",
            "standard_x",
        ),
        # Season 1 Episode 2 or Season 1 - Episode 2 or Series Name - Ep 07
        (
            r"^(?P<title>.*?)[_.\s]+(?:season|seasons|s)[_.\s]*(?P<season>[0-9]{1,2})[-_.\s]+(?:episode|episodes|ep|e)[_.\s]*[-_.\s]*(?P<episode>[0-9]{1,3})",
            "verbal_se",
        ),
        # "S1 - 01" (season, then a bare episode number): "Durarara!! S1 - 01"
        (
            r"^(?P<title>.*?)[_.\s]+[sS](?P<season>[0-9]{1,2})\s*[-_.]\s*(?P<episode>[0-9]{1,3})(?!\d)",
            "standard_se_number_dash",
        ),
        # "S-1 ... Ep - 01": "Moriarty The Patriot S-1 [Dual] Ep - 01 720p"
        (
            r"^(?P<title>.*?)[_.\s]+[sS]\s*[-_.]\s*(?P<season>[0-9]{1,2})(?!\d).*?(?:[_.\s]+)(?:ep|episode)\s*[-_.]?\s*(?P<episode>[0-9]{1,3})(?:[^0-9]|$)",
            "verbal_se_dash",
        ),
        # S02 - Ep 07 or Series Name - Ep 07 or Episode - 07
        (
            r"^(?P<title>.*?)[_.\s]+(?:ep|episode|e)\s*[-_.]?\s*(?P<episode>[0-9]{1,3})(?:[^0-9]|$)",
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

    # ------------------------------------------------------------------
    # Anime / fansub style: the episode is just a bare number.
    #   "01.[@AnimeDubbed_1] Isekai Cheat Magician (720p)"  -> series + ep 1
    #   "[SubsPlease] Frieren - 05 (1080p)"                -> series + ep 5
    #   "Isekai Cheat Magician - 03"                       -> series + ep 3
    #   "01 - Frightened Corpse"                           -> ep 1, but the text is an EPISODE
    #                                                         title; series must come from the folder
    # Names containing a 4-digit year are movie releases and are never treated this way.
    # ------------------------------------------------------------------
    _YEAR_RE = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")

    @classmethod
    def parse_bare_number_episode(cls, stem: str) -> Optional[Dict[str, Any]]:
        if cls._YEAR_RE.search(stem):
            return None

        had_group = bool(re.search(r"\[[^\]]+\]", stem))
        s = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", stem)   # drop [Group] and (720p)
        s = s.replace("_", " ")
        s = re.sub(r"\s+", " ", s).strip(" -_.")
        if not s:
            return None

        # Leading number: "01 - Title" or "01.[Group] Series"
        m = re.match(r"^(?P<ep>\d{1,3})(?:v\d)?\s*[-._]\s*(?P<rest>[A-Za-z].*)$", s)
        if m and (had_group or re.match(r"^\d{1,3}\s+-\s+\S", s)):
            rest = re.sub(r"^[-_.\s]+|[-_.\s]+$", "", m.group("rest"))
            return {
                "series_title": rest if had_group else None,
                "episode_title": None if had_group else rest,
                "episode": int(m.group("ep")),
                "had_group": had_group,
                "pattern_type": "bare_leading",
            }

        # Trailing number: "Series - 05"  (or "[Group] Series 05" when a group tag is present).
        # Also accepts a trailing release suffix: "Busou Shoujo - 01 - 720p ...", "Hyakuemu - 01 720p".
        m = re.match(
            r"^(?P<title>.+?)\s+-\s+(?P<ep>\d{1,3})(?:v\d)?(?:\s+-\s+.*|\s+\d{3,4}p\b.*)?$",
            s,
        )
        if not m and had_group:
            m = re.match(r"^(?P<title>.+?)\s+(?P<ep>\d{1,3})(?:v\d)?$", s)
        if m:
            return {
                "series_title": m.group("title").strip(" -_."),
                "episode_title": None,
                "episode": int(m.group("ep")),
                "had_group": had_group,
                "pattern_type": "bare_trailing",
            }
        return None
