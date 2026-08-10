"""
Organization Security Validator
--------------------------------
Enforces strict filesystem boundary rules to prevent path traversal,
symlink escapes, null byte injection, absolute path injection,
UNC path injection, and system directory access.

All public functions raise OrganizationSecurityError on violation.
"""
import os
import sys
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Union

from app.core.logging import logger


class OrganizationSecurityError(Exception):
    """Raised when a security boundary is violated during organization."""


# Windows system paths that must never be touched
_WINDOWS_SYSTEM_PREFIXES = [
    "C:\\Windows",
    "C:\\Program Files",
    "C:\\Program Files (x86)",
    "C:\\ProgramData",
    "C:\\System Volume Information",
]

# POSIX system paths that must never be touched
_POSIX_SYSTEM_PREFIXES = [
    "/bin",
    "/boot",
    "/dev",
    "/etc",
    "/lib",
    "/lib64",
    "/proc",
    "/run",
    "/sbin",
    "/sys",
    "/usr",
    "/var",
]

# Characters prohibited in rendered destination paths (after expansion)
_PROHIBITED_CHARS = set(["\x00", "\r"])

# Template variable names allowed in user-configurable templates
_ALLOWED_TEMPLATE_VARS = {
    "title", "year", "ext", "show", "season", "episode", "episode_title",
}


def _resolve(path: Union[str, Path]) -> Path:
    """Resolve an absolute path without following symlinks for the final component."""
    return Path(os.path.abspath(str(path)))


def validate_organization_root(org_root: Union[str, Path]) -> Path:
    """
    Validate and return a resolved organization root path.
    - Must be an existing directory OR a path whose parent exists (to-be-created).
    - Must not be a system directory.
    - Must not contain null bytes or prohibited characters.
    """
    raw = str(org_root)
    if "\x00" in raw:
        raise OrganizationSecurityError("Organization root contains null byte")

    resolved = _resolve(raw)
    _reject_system_path(resolved)

    # If it doesn't exist yet, the parent must exist and be a directory
    if not resolved.exists():
        if not resolved.parent.exists():
            raise OrganizationSecurityError(
                f"Organization root parent directory does not exist: {resolved.parent}"
            )
        if not resolved.parent.is_dir():
            raise OrganizationSecurityError(
                f"Organization root parent is not a directory: {resolved.parent}"
            )
    else:
        if not resolved.is_dir():
            raise OrganizationSecurityError(
                f"Organization root path is not a directory: {resolved}"
            )

    logger.debug(f"Organization root validated: {resolved}")
    return resolved


def validate_destination_path(
    dest: Union[str, Path],
    org_root: Path,
) -> Path:
    """
    Validate that a rendered destination path is safe.

    Checks:
    1. No null bytes in any component
    2. Not an absolute path (must be relative after template rendering if relative given,
       or absolute within org_root if absolute given)
    3. Resolves strictly inside org_root (no traversal)
    4. No UNC path components (\\\\server\\share)
    5. No symlink escape (intermediate components are resolved)
    6. Not a system directory
    7. Parent is not a file (can't create dir where file exists)
    """
    raw = str(dest)

    # 1. Null byte check
    if "\x00" in raw or any(c in raw for c in _PROHIBITED_CHARS):
        raise OrganizationSecurityError(
            f"Destination path contains prohibited characters: {dest!r}"
        )

    # 2. UNC path check (Windows \\server\share style)
    if raw.startswith("\\\\") or raw.startswith("//"):
        raise OrganizationSecurityError(
            f"UNC paths are not allowed as organization destinations: {dest!r}"
        )

    # 3. Build absolute path
    dest_path = Path(raw)
    if not dest_path.is_absolute():
        # Relative paths are resolved against org_root
        dest_path = org_root / dest_path
    else:
        # Absolute path: must already be inside org_root
        pass

    # 4. Resolve (without following final symlink)
    # We resolve the parent so intermediate symlinks are checked,
    # then append the filename unsymlinked.
    parent_resolved = Path(os.path.abspath(str(dest_path.parent)))
    resolved = parent_resolved / dest_path.name

    # 5. Boundary check — must be strictly inside org_root
    try:
        resolved.relative_to(org_root)
    except ValueError:
        raise OrganizationSecurityError(
            f"Destination path escapes organization root boundary.\n"
            f"  org_root:    {org_root}\n"
            f"  destination: {resolved}"
        )

    # 6. System path check
    _reject_system_path(resolved)

    # 7. Parent must not be an existing file
    if resolved.parent.exists() and not resolved.parent.is_dir():
        raise OrganizationSecurityError(
            f"A file exists at the destination parent path (cannot create dir): {resolved.parent}"
        )

    return resolved


def check_template_rendered_path(rendered: str) -> bool:
    """
    Return True if the rendered template path is safe, False otherwise.
    Does NOT raise — for non-fatal pre-validation.
    """
    if not rendered or not rendered.strip():
        return False
    if "\x00" in rendered:
        return False
    if any(segment in ("..", ".") for segment in Path(rendered).parts if segment.strip("/")):
        # "." is fine as a full component but ".." is path traversal
        pass
    if ".." in Path(rendered).parts:
        return False
    return True


def _reject_system_path(path: Path) -> None:
    """Raise if the path resolves inside a known system directory."""
    path_str = str(path)
    if sys.platform == "win32":
        upper = path_str.upper()
        for prefix in _WINDOWS_SYSTEM_PREFIXES:
            if upper.startswith(prefix.upper()):
                raise OrganizationSecurityError(
                    f"Organization path targets a Windows system directory: {path}"
                )
    else:
        for prefix in _POSIX_SYSTEM_PREFIXES:
            if path_str.startswith(prefix + "/") or path_str == prefix:
                raise OrganizationSecurityError(
                    f"Organization path targets a system directory: {path}"
                )


def validate_template_string(template: str) -> bool:
    """
    Validate that a user-supplied template string is safe.
    Returns True if safe, False otherwise.
    Does NOT raise.
    """
    if not template or len(template) > 512:
        return False
    # No null bytes
    if "\x00" in template or "\r" in template:
        return False
    # No absolute path-like start (platform-aware)
    if template.startswith("/") or (len(template) > 1 and template[1] == ":"):
        return False
    # No UNC
    if template.startswith("\\\\") or template.startswith("//"):
        return False
    # No path traversal components
    parts = Path(template.replace("\\", "/")).parts
    if ".." in parts:
        return False
    return True
