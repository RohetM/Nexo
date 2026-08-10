import pytest
from app.media.security import (
    validate_media_root_path,
    is_safe_subpath,
    normalize_and_resolve_path,
    PathSecurityException,
)


def test_validate_existing_directory(tmp_path):
    validated = validate_media_root_path(tmp_path)
    assert validated == tmp_path.resolve()


def test_validate_non_existent_directory(tmp_path):
    with pytest.raises(PathSecurityException):
        validate_media_root_path(tmp_path / "non_existent_folder")


def test_validate_file_rejected_as_root(tmp_path):
    f = tmp_path / "video.mkv"
    f.write_bytes(b"dummy")
    with pytest.raises(PathSecurityException):
        validate_media_root_path(f)


def test_is_safe_subpath(tmp_path):
    media_dir = tmp_path / "Media"
    media_dir.mkdir()
    nested_file = media_dir / "Season 1" / "video.mkv"
    nested_file.parent.mkdir()
    nested_file.touch()

    # Valid subpath
    assert is_safe_subpath(media_dir, nested_file) is True

    # Path traversal attack
    outside_file = tmp_path / "secret.txt"
    outside_file.touch()
    assert is_safe_subpath(media_dir, outside_file) is False
    assert is_safe_subpath(media_dir, media_dir / ".." / "secret.txt") is False
