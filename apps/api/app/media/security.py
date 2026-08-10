import os
from pathlib import Path
from typing import Union


class PathSecurityException(Exception):
    pass


def normalize_and_resolve_path(path: Union[str, Path]) -> Path:
    """Normalize and resolve an absolute path, resolving relative components and symlinks."""
    p = Path(path).expanduser().resolve()
    return p


def validate_media_root_path(path: Union[str, Path]) -> Path:
    """Validate that a target media root path exists, is a directory, and is accessible."""
    resolved = normalize_and_resolve_path(path)
    if not resolved.exists():
        raise PathSecurityException(f"Media root path does not exist: {resolved}")
    if not resolved.is_dir():
        raise PathSecurityException(f"Media root path is not a directory: {resolved}")
    return resolved


def is_safe_subpath(parent: Union[str, Path], child: Union[str, Path]) -> bool:
    """Ensure child path strictly resides within the parent directory boundary (no path traversal)."""
    parent_resolved = normalize_and_resolve_path(parent)
    child_resolved = normalize_and_resolve_path(child)
    
    try:
        child_resolved.relative_to(parent_resolved)
        return True
    except ValueError:
        return False
