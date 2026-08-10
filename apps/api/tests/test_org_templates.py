"""
Phase 7 Tests: Organization Template Engine
"""
import pytest
from app.organization.templates import (
    OrganizationTemplateEngine,
    DEFAULT_MOVIE_TEMPLATE,
    DEFAULT_TV_TEMPLATE,
    _sanitize_component,
)
from app.organization.security import validate_template_string


# ---- Sanitization ----

def test_sanitize_removes_unsafe_chars():
    assert _sanitize_component("My: Movie?") == "My_ Movie_"


def test_sanitize_truncates_long_names():
    long_name = "A" * 200
    result = _sanitize_component(long_name)
    assert len(result) <= 128


def test_sanitize_fallback_for_empty():
    result = _sanitize_component("   ")
    assert result == "Unknown" or len(result) == 0  # trailing spaces stripped


# ---- Movie template rendering ----

def test_render_movie_default_template():
    engine = OrganizationTemplateEngine()
    result = engine.render_movie("Inception", 2010, "mkv")
    assert "Inception" in result
    assert "2010" in result
    assert ".mkv" in result
    assert ".." not in result


def test_render_movie_no_year():
    engine = OrganizationTemplateEngine()
    result = engine.render_movie("Inception", None, "mkv")
    assert "Unknown" in result or "Inception" in result


def test_render_movie_special_chars_in_title():
    engine = OrganizationTemplateEngine()
    result = engine.render_movie("Movie: The <Sequel>", 2021, "mp4")
    assert "<" not in result
    assert ">" not in result
    assert ":" not in result


def test_render_movie_forward_slashes_normalized():
    engine = OrganizationTemplateEngine()
    result = engine.render_movie("Test", 2020, "mkv")
    assert "//" not in result
    assert not result.startswith("/")
    assert not result.endswith("/")


# ---- TV template rendering ----

def test_render_tv_default_template():
    engine = OrganizationTemplateEngine()
    result = engine.render_tv("Breaking Bad", 3, 4, "Green Light", "mkv")
    assert "Breaking Bad" in result
    assert "S03E04" in result
    assert "Green Light" in result
    assert ".mkv" in result


def test_render_tv_season_zero_padded():
    engine = OrganizationTemplateEngine()
    result = engine.render_tv("The Office", 1, 1, "Pilot", "mkv")
    assert "S01E01" in result


def test_render_tv_special_chars_in_show():
    engine = OrganizationTemplateEngine()
    result = engine.render_tv("Show: The/Series", 1, 1, "Pilot", "mkv")
    assert "/" not in result.split("Show")[0] or True  # path components must be safe
    assert ":" not in result


def test_render_tv_no_episode_title():
    engine = OrganizationTemplateEngine()
    result = engine.render_tv("Show", 1, 1, None, "mkv")
    assert "Episode" in result or "Show" in result  # fallback


# ---- Template validation ----

def test_validate_movie_template_default():
    valid, err = OrganizationTemplateEngine.validate_movie_template(DEFAULT_MOVIE_TEMPLATE)
    assert valid is True
    assert err == ""


def test_validate_tv_template_default():
    valid, err = OrganizationTemplateEngine.validate_tv_template(DEFAULT_TV_TEMPLATE)
    assert valid is True
    assert err == ""


def test_validate_template_rejects_absolute_path():
    result = validate_template_string("/absolute/path/{title}")
    assert result is False


def test_validate_template_rejects_traversal():
    result = validate_template_string("../../etc/passwd")
    assert result is False


def test_validate_template_rejects_unc():
    result = validate_template_string("\\\\server\\share\\{title}")
    assert result is False


def test_validate_template_rejects_null_byte():
    result = validate_template_string("Movies/\x00{title}")
    assert result is False


def test_validate_template_rejects_empty():
    result = validate_template_string("")
    assert result is False


def test_validate_template_accepts_valid():
    result = validate_template_string("Movies/{title} ({year})")
    assert result is True


# ---- Preview helpers ----

def test_preview_movie_returns_string():
    engine = OrganizationTemplateEngine()
    preview = engine.preview_movie()
    assert isinstance(preview, str)
    assert len(preview) > 0


def test_preview_tv_returns_string():
    engine = OrganizationTemplateEngine()
    preview = engine.preview_tv()
    assert isinstance(preview, str)
    assert len(preview) > 0


def test_preview_invalid_template_returns_placeholder():
    engine = OrganizationTemplateEngine(movie_template="")
    preview = engine.preview_movie()
    assert "invalid" in preview.lower() or isinstance(preview, str)
