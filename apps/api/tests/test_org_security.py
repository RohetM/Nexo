"""
Phase 7 Tests: Organization Security Validator
"""
import os
import sys
import pytest
import tempfile
from pathlib import Path

from app.organization.security import (
    OrganizationSecurityError,
    validate_organization_root,
    validate_destination_path,
    check_template_rendered_path,
    validate_template_string,
)


@pytest.fixture
def temp_org_root(tmp_path):
    """A temporary directory that acts as the organization root."""
    org = tmp_path / "MediaOrg"
    org.mkdir()
    return org


# ---- Organization root validation ----

def test_valid_existing_org_root(temp_org_root):
    result = validate_organization_root(temp_org_root)
    assert result == temp_org_root.resolve()


def test_valid_non_existing_org_root_with_existing_parent(tmp_path):
    new_root = tmp_path / "NewOrg"
    result = validate_organization_root(new_root)
    assert result is not None


def test_org_root_null_byte_rejected():
    with pytest.raises(OrganizationSecurityError, match="null byte"):
        validate_organization_root("/some/path\x00/org")


def test_org_root_file_rejected(tmp_path):
    f = tmp_path / "file.txt"
    f.write_text("content")
    with pytest.raises(OrganizationSecurityError, match="not a directory"):
        validate_organization_root(f)


def test_org_root_parent_missing_rejected():
    with pytest.raises(OrganizationSecurityError, match="parent directory does not exist"):
        validate_organization_root("/nonexistent_very_unlikely_path/org/sub")


# ---- Destination path validation ----

def test_valid_destination_inside_root(temp_org_root):
    dest = temp_org_root / "Movies" / "Inception (2010)" / "Inception (2010).mkv"
    result = validate_destination_path(dest, temp_org_root)
    assert str(result).startswith(str(temp_org_root))


def test_destination_traversal_rejected(temp_org_root):
    evil = temp_org_root / ".." / ".." / "etc" / "passwd"
    with pytest.raises(OrganizationSecurityError, match="escapes organization root"):
        validate_destination_path(evil, temp_org_root)


def test_destination_null_byte_rejected(temp_org_root):
    evil = str(temp_org_root / "Movies") + "\x00/file.mkv"
    with pytest.raises(OrganizationSecurityError, match="prohibited characters"):
        validate_destination_path(evil, temp_org_root)


def test_destination_unc_path_rejected(temp_org_root):
    with pytest.raises(OrganizationSecurityError, match="UNC"):
        validate_destination_path("\\\\server\\share\\file.mkv", temp_org_root)


def test_destination_unc_with_slashes_rejected(temp_org_root):
    with pytest.raises(OrganizationSecurityError, match="UNC"):
        validate_destination_path("//server/share/file.mkv", temp_org_root)


def test_destination_absolute_outside_root_rejected(temp_org_root, tmp_path):
    # An absolute path that doesn't start with org_root
    other = tmp_path / "other_dir"
    other.mkdir()
    with pytest.raises(OrganizationSecurityError, match="escapes organization root"):
        validate_destination_path(other / "file.mkv", temp_org_root)


def test_relative_destination_resolves_inside_root(temp_org_root):
    # Relative path should be resolved relative to org_root
    relative = "Movies/Inception (2010)/Inception (2010).mkv"
    result = validate_destination_path(relative, temp_org_root)
    assert str(result).startswith(str(temp_org_root))
    assert "Inception" in str(result)


def test_destination_parent_is_file_rejected(temp_org_root):
    # Create a file where we'd try to create a directory
    file_as_dir = temp_org_root / "collision.txt"
    file_as_dir.write_text("I am a file")
    with pytest.raises(OrganizationSecurityError, match="cannot create dir"):
        validate_destination_path(file_as_dir / "some_file.mkv", temp_org_root)


# ---- Template path check ----

def test_safe_rendered_path_accepted():
    assert check_template_rendered_path("Movies/Inception (2010)/Inception.mkv") is True


def test_rendered_path_with_traversal_rejected():
    assert check_template_rendered_path("Movies/../../../etc/passwd") is False


def test_empty_rendered_path_rejected():
    assert check_template_rendered_path("") is False
    assert check_template_rendered_path("   ") is False


def test_null_byte_in_rendered_path_rejected():
    assert check_template_rendered_path("Movies/\x00/file.mkv") is False


# ---- Template string validation ----

def test_template_string_valid():
    assert validate_template_string("Movies/{title} ({year})/{title} ({year}){ext}") is True


def test_template_string_too_long():
    assert validate_template_string("A" * 513) is False


def test_template_string_traversal():
    assert validate_template_string("../../{title}") is False
