"""
Organization Template Engine
------------------------------
Renders configurable path templates for movies and TV shows.

Default templates:
  Movie : Movies/{title} ({year})/{title} ({year}){ext}
  TV    : TV Shows/{show}/Season {season:02d}/{show} - S{season:02d}E{episode:02d} - {episode_title}{ext}

Template syntax uses Python str.format_map() with a safe mapping that replaces
undefined variables with placeholder text rather than raising KeyError.

Security:
  - Rendered paths are validated by OrganizationSecurityValidator.
  - Templates must not contain ".." components, absolute path starters, or UNC paths.
  - Filesystem-unsafe characters in field values are sanitized before rendering.
"""
import re
from pathlib import Path, PurePosixPath
from typing import Optional

from app.organization.security import validate_template_string, check_template_rendered_path

# Characters not allowed in individual path components on either Windows or POSIX
_UNSAFE_CHARS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
# Multiple whitespace/dots at the end of path components
_TRAILING_DOTS_SPACES_RE = re.compile(r"[\s.]+$")

DEFAULT_MOVIE_TEMPLATE = "Movies/{title} ({year})/{title} ({year}){ext}"
DEFAULT_TV_TEMPLATE = (
    "TV Shows/{show}/Season {season:02d}/{show} - S{season:02d}E{episode:02d} - {episode_title}{ext}"
)


def _sanitize_component(value: str, max_len: int = 128) -> str:
    """Sanitize a single path component value to be filesystem-safe."""
    # Remove/replace unsafe chars
    safe = _UNSAFE_CHARS_RE.sub("_", str(value))
    # Remove trailing dots/spaces (Windows does not allow them)
    safe = _TRAILING_DOTS_SPACES_RE.sub("", safe)
    # Truncate
    safe = safe[:max_len] if len(safe) > max_len else safe
    # Fallback
    if not safe:
        safe = "Unknown"
    return safe


def _format_safe(template: str, mapping: dict) -> str:
    """
    Format a template string using format_map with a safe fallback dict.
    Undefined keys become 'Unknown'.
    """
    class SafeDict(dict):
        def __missing__(self, key: str) -> str:
            return "Unknown"

    return template.format_map(SafeDict(mapping))


class OrganizationTemplateEngine:
    """
    Renders file destination paths from configurable templates.
    """

    def __init__(
        self,
        movie_template: str = DEFAULT_MOVIE_TEMPLATE,
        tv_template: str = DEFAULT_TV_TEMPLATE,
    ) -> None:
        self.movie_template = movie_template
        self.tv_template = tv_template

    # ------------------------------------------------------------------
    # Public render methods
    # ------------------------------------------------------------------

    def render_movie(
        self,
        title: str,
        year: Optional[int],
        ext: str,
    ) -> str:
        """Render a movie destination relative path. Returns a forward-slash path string."""
        mapping = {
            "title": _sanitize_component(title),
            "year": str(year) if year else "Unknown",
            "ext": f".{ext.lstrip('.')}" if ext else "",
        }
        rendered = _format_safe(self.movie_template, mapping)
        if not check_template_rendered_path(rendered):
            raise ValueError(f"Rendered movie template is unsafe: {rendered!r}")
        return _normalize_path(rendered)

    def render_tv(
        self,
        show: str,
        season: int,
        episode: int,
        episode_title: Optional[str],
        ext: str,
    ) -> str:
        """Render a TV episode destination relative path. Returns a forward-slash path string."""
        mapping = {
            "show": _sanitize_component(show),
            "season": season,
            "episode": episode,
            "episode_title": _sanitize_component(episode_title or "Episode"),
            "ext": f".{ext.lstrip('.')}" if ext else "",
        }
        rendered = _format_safe(self.tv_template, mapping)
        if not check_template_rendered_path(rendered):
            raise ValueError(f"Rendered TV template is unsafe: {rendered!r}")
        return _normalize_path(rendered)

    # ------------------------------------------------------------------
    # Validation helpers
    # ------------------------------------------------------------------

    @staticmethod
    def validate_movie_template(template: str) -> tuple[bool, str]:
        """
        Return (is_valid, error_message).
        Validates that a movie template is safe and renders a non-empty path.
        """
        if not validate_template_string(template):
            return False, "Template failed basic security validation"
        try:
            engine = OrganizationTemplateEngine(movie_template=template)
            engine.render_movie("Sample Movie", 2024, ".mkv")
            return True, ""
        except Exception as e:
            return False, str(e)

    @staticmethod
    def validate_tv_template(template: str) -> tuple[bool, str]:
        """Return (is_valid, error_message)."""
        if not validate_template_string(template):
            return False, "Template failed basic security validation"
        try:
            engine = OrganizationTemplateEngine(tv_template=template)
            engine.render_tv("Sample Show", 1, 3, "The Pilot", ".mkv")
            return True, ""
        except Exception as e:
            return False, str(e)

    # ------------------------------------------------------------------
    # Preview helpers
    # ------------------------------------------------------------------

    def preview_movie(self, title: str = "Inception", year: int = 2010, ext: str = ".mkv") -> str:
        """Return a sample rendered movie path for UI preview."""
        try:
            return self.render_movie(title, year, ext)
        except Exception:
            return "<invalid template>"

    def preview_tv(
        self,
        show: str = "Breaking Bad",
        season: int = 3,
        episode: int = 4,
        episode_title: str = "Green Light",
        ext: str = ".mkv",
    ) -> str:
        """Return a sample rendered TV path for UI preview."""
        try:
            return self.render_tv(show, season, episode, episode_title, ext)
        except Exception:
            return "<invalid template>"


def _normalize_path(rendered: str) -> str:
    """Normalize a rendered path: convert backslashes to forward slashes, collapse doubles."""
    # Replace Windows backslashes
    normalized = rendered.replace("\\", "/")
    # Collapse multiple slashes
    while "//" in normalized:
        normalized = normalized.replace("//", "/")
    # Strip leading/trailing slashes
    normalized = normalized.strip("/")
    return normalized
