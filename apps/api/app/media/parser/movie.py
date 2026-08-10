import re
from typing import Optional, Dict, Any, Tuple

MIN_PLAUSIBLE_YEAR = 1900
MAX_PLAUSIBLE_YEAR = 2035


class MovieParser:
    """Regex-based parser for feature film title and release year detection."""

    # Matches year enclosed in brackets, parentheses, or delimited by dots/underscores/spaces
    YEAR_PATTERN = re.compile(
        r"[\(\[\._\s-](?P<year>(?:19[0-9]{2}|20[0-3][0-9]))[\)\]\._\s-]",
        re.IGNORECASE,
    )

    @classmethod
    def parse_movie(cls, filename_stem: str) -> Optional[Dict[str, Any]]:
        # Avoid false positives on video resolutions like 1080p, 720p
        clean_text = filename_stem

        # Look for explicit year delimiters
        matches = list(cls.YEAR_PATTERN.finditer(clean_text))
        if not matches:
            # Try matching year at end of filename or with parentheses e.g. "Inception (2010)"
            end_match = re.search(r"[\(\[\._\s-](?P<year>(?:19[0-9]{2}|20[0-3][0-9]))(?:\.[a-zA-Z0-9]{2,4})?$", clean_text)
            if end_match:
                matches = [end_match]

        if matches:
            # Use the first plausible year token as the title boundary
            m = matches[0]
            year = int(m.group("year"))
            if MIN_PLAUSIBLE_YEAR <= year <= MAX_PLAUSIBLE_YEAR:
                raw_title = clean_text[: m.start()].strip()
                raw_title = re.sub(r"^[-_.\s]+|[-_.\s]+$", "", raw_title)
                
                # Check that raw_title is not empty
                if raw_title:
                    return {
                        "raw_title": raw_title,
                        "year": year,
                    }

        return None
