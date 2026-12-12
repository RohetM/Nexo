import hashlib
import os
from pathlib import Path
from typing import Union
from app.core.logging import logger

CHUNK_SIZE = 64 * 1024 # 64 KB head and tail sample


class FileFingerprinter:
    """
    Fast, efficient partial file fingerprinter for media files.
    
    Tradeoff Notice:
    Fast fingerprinting samples file metadata (size, mtime) and content slices (head and tail chunks)
    using SHA-256. While it offers sub-millisecond execution on multi-gigabyte files to reliably detect
    modifications between scans, it is not a mathematically guaranteed unique cryptographic identity across
    the entire binary payload.
    """

    @staticmethod
    async def fingerprint(path: Union[str, Path]) -> str:
        p = Path(path)
        if not p.exists() or not p.is_file():
            raise FileNotFoundError(f"File not found for fingerprinting: {p}")

        stat = p.stat()
        file_size = stat.st_size
        mtime = stat.st_mtime

        hasher = hashlib.sha256()
        # Seed hash with metadata
        hasher.update(f"size:{file_size}|mtime:{mtime}|".encode("utf-8"))

        # Read head and tail chunks safely
        try:
            with open(p, "rb") as f:
                head = f.read(CHUNK_SIZE)
                hasher.update(head)

                if file_size > CHUNK_SIZE * 2:
                    f.seek(max(0, file_size - CHUNK_SIZE))
                    tail = f.read(CHUNK_SIZE)
                    hasher.update(tail)
        except (OSError, PermissionError) as e:
            logger.warning(f"Partial read failed for fingerprinting {p}: {e}")
            # Fallback to metadata-only fingerprint
            hasher.update(b"metadata_only_fallback")

        return hasher.hexdigest()

    @staticmethod
    def _content_fingerprint_sync(path: Union[str, Path]) -> str:
        p = Path(path)
        file_size = p.stat().st_size
        hasher = hashlib.sha256()
        hasher.update(f"content:{file_size}|".encode("utf-8"))
        try:
            with open(p, "rb") as f:
                head = f.read(CHUNK_SIZE)
                hasher.update(head)
                if file_size > CHUNK_SIZE * 2:
                    f.seek(max(0, file_size - CHUNK_SIZE))
                    tail = f.read(CHUNK_SIZE)
                    hasher.update(tail)
        except (OSError, PermissionError) as e:
            logger.warning(f"Partial read failed for content fingerprinting {p}: {e}")
            hasher.update(b"metadata_only_fallback")
        return hasher.hexdigest()

    @staticmethod
    async def content_fingerprint(path: Union[str, Path]) -> str:
        """Content-only fingerprint (size + head/tail SHA-256, no mtime).

        Files with identical content produce identical values regardless of when
        they were written, which makes them suitable for duplicate detection.
        """
        p = Path(path)
        if not p.exists() or not p.is_file():
            raise FileNotFoundError(f"File not found for fingerprinting: {p}")
        import asyncio
        return await asyncio.get_running_loop().run_in_executor(
            None, FileFingerprinter._content_fingerprint_sync, p
        )
