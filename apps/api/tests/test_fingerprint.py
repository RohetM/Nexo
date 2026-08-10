import os
import pytest
from app.media.fingerprint import FileFingerprinter


@pytest.mark.asyncio
async def test_fingerprinter_consistency(tmp_path):
    f1 = tmp_path / "video1.mkv"
    f1.write_bytes(b"A" * 100000)

    fp1 = await FileFingerprinter.fingerprint(f1)
    fp2 = await FileFingerprinter.fingerprint(f1)
    assert fp1 == fp2
    assert len(fp1) == 64 # SHA-256 hex length


@pytest.mark.asyncio
async def test_fingerprinter_detects_content_change(tmp_path):
    f = tmp_path / "video.mp4"
    f.write_bytes(b"Original Content" + b"X" * 100000)
    fp_orig = await FileFingerprinter.fingerprint(f)

    # Modify content (head slice)
    f.write_bytes(b"Modified Content" + b"X" * 100000)
    fp_mod = await FileFingerprinter.fingerprint(f)

    assert fp_orig != fp_mod


@pytest.mark.asyncio
async def test_fingerprinter_detects_size_change(tmp_path):
    f = tmp_path / "video.mkv"
    f.write_bytes(b"A" * 50000)
    fp_small = await FileFingerprinter.fingerprint(f)

    f.write_bytes(b"A" * 100000)
    fp_large = await FileFingerprinter.fingerprint(f)

    assert fp_small != fp_large
