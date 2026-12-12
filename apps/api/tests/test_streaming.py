"""
Streaming API Tests: HTTP Range video delivery, security, and subtitle serving.

These tests exercise real files on a real (temporary) filesystem through the
actual streaming endpoints, verifying byte-accurate Range behavior.
"""
import os
import tempfile
from pathlib import Path

import pytest
import pytest_asyncio

from app.models.media import MediaRoot, MediaFile, FileStatus, ProbeStatus, Movie


VIDEO_EXT = ".mp4"


@pytest_asyncio.fixture
async def stream_library(db_session, tmp_path):
    """Create a real directory with real video files and matching DB records."""
    media_dir = tmp_path / "stream_media"
    media_dir.mkdir()

    # Real file with known deterministic content
    payload = (b"NEXOSTREAM" * 100)[:1000]  # 1000 bytes
    video_path = media_dir / "sample.mp4"
    video_path.write_bytes(payload)

    # Second file outside any registered root (for security test)
    outside_dir = tmp_path / "outside"
    outside_dir.mkdir()
    outside_file = outside_dir / "secret.mp4"
    outside_file.write_bytes(b"OUTSIDE" * 100)

    # Subtitle files: .srt companion for SRT->VTT conversion, and .vtt
    srt_path = media_dir / "sample.srt"
    srt_path.write_text(
        "1\n00:00:01,000 --> 00:00:02,000\nHello from SRT\n\n2\n00:00:03,000 --> 00:00:04,000\nSecond\n",
        encoding="utf-8",
    )
    vtt_path = media_dir / "sample.en.vtt"
    vtt_path.write_text("WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nHello from VTT\n", encoding="utf-8")

    root = MediaRoot(name="Stream Root", path=str(media_dir), is_active=True)
    db_session.add(root)
    await db_session.flush()

    mf = MediaFile(
        media_root_id=root.id,
        file_path=str(video_path),
        original_path=str(video_path),
        relative_path="sample.mp4",
        filename="sample.mp4",
        extension=VIDEO_EXT,
        file_size=video_path.stat().st_size,
        modified_at=os.path.getmtime(video_path),
        fingerprint="deadbeef" * 8,
        scan_status=FileStatus.ORGANIZED,
        probe_status=ProbeStatus.SUCCESS,
        duration=120.0,
        width=1920,
        height=1080,
        video_codec="h264",
        audio_codec="aac",
        container="mp4",
        bitrate=4800000,
        frame_rate="23.976",
        audio_channels=2,
        audio_language="eng",
        has_subtitles=True,
        subtitle_languages=["eng"],
    )
    db_session.add(mf)
    await db_session.flush()

    mf_outside = MediaFile(
        media_root_id=root.id,
        file_path=str(outside_file),
        original_path=str(outside_file),
        relative_path="secret.mp4",
        filename="secret.mp4",
        extension=VIDEO_EXT,
        file_size=outside_file.stat().st_size,
        modified_at=os.path.getmtime(outside_file),
        fingerprint="01234567" * 8,
        scan_status=FileStatus.ORGANIZED,
        probe_status=ProbeStatus.SUCCESS,
        duration=60.0,
        width=1280,
        height=720,
        container="mp4",
    )
    db_session.add(mf_outside)
    await db_session.flush()

    movie = Movie(
        media_file_id=mf.id,
        title="Sample",
        year=2024,
    )
    db_session.add(movie)
    await db_session.flush()

    return {
        "media_file_id": mf.id,
        "outside_media_file_id": mf_outside.id,
        "movie_id": movie.id,
        "video_path": video_path,
        "payload": payload,
        "srt_path": srt_path,
        "vtt_path": vtt_path,
        "media_dir": media_dir,
    }


@pytest.mark.asyncio
async def test_stream_full_file_200(client, stream_library):
    """Full-file stream returns 200 with correct body, length and Accept-Ranges."""
    res = await client.get(f"/api/library/stream/media/{stream_library['media_file_id']}")
    assert res.status_code == 200
    assert res.headers["accept-ranges"] == "bytes"
    assert int(res.headers["content-length"]) == len(stream_library["payload"])
    assert res.content == stream_library["payload"]
    assert res.headers["content-type"].startswith("video/mp4")


@pytest.mark.asyncio
async def test_stream_range_partial(client, stream_library):
    """Byte range 0-99 returns 206 with exactly 100 bytes and a correct Content-Range."""
    res = await client.get(
        f"/api/library/stream/media/{stream_library['media_file_id']}",
        headers={"Range": "bytes=0-99"},
    )
    assert res.status_code == 206
    assert res.headers["content-range"] == f"bytes 0-99/{len(stream_library['payload'])}"
    assert res.content == stream_library["payload"][:100]


@pytest.mark.asyncio
async def test_stream_range_mid(client, stream_library):
    """Mid-file range returns the exact byte window."""
    res = await client.get(
        f"/api/library/stream/media/{stream_library['media_file_id']}",
        headers={"Range": "bytes=100-199"},
    )
    assert res.status_code == 206
    assert res.content == stream_library["payload"][100:200]


@pytest.mark.asyncio
async def test_stream_range_open_ended(client, stream_library):
    """Open-ended range bytes=200- returns the tail of the file."""
    res = await client.get(
        f"/api/library/stream/media/{stream_library['media_file_id']}",
        headers={"Range": "bytes=200-"},
    )
    assert res.status_code == 206
    assert res.content == stream_library["payload"][200:]


@pytest.mark.asyncio
async def test_stream_range_suffix(client, stream_library):
    """Suffix range bytes=-50 returns the last 50 bytes."""
    res = await client.get(
        f"/api/library/stream/media/{stream_library['media_file_id']}",
        headers={"Range": "bytes=-50"},
    )
    assert res.status_code == 206
    assert res.content == stream_library["payload"][-50:]


@pytest.mark.asyncio
async def test_stream_range_out_of_bounds_416(client, stream_library):
    """A range starting at or beyond EOF is rejected with 416 and Content-Range hint."""
    size = len(stream_library["payload"])
    res = await client.get(
        f"/api/library/stream/media/{stream_library['media_file_id']}",
        headers={"Range": f"bytes={size}-"},
    )
    assert res.status_code == 416
    assert res.headers["content-range"] == f"bytes */{size}"


@pytest.mark.asyncio
async def test_stream_range_clamped_end(client, stream_library):
    """End beyond EOF is clamped to the last byte."""
    size = len(stream_library["payload"])
    res = await client.get(
        f"/api/library/stream/media/{stream_library['media_file_id']}",
        headers={"Range": f"bytes=900-99999"},
    )
    assert res.status_code == 206
    assert res.headers["content-range"] == f"bytes 900-{size - 1}/{size}"
    assert res.content == stream_library["payload"][900:]


@pytest.mark.asyncio
async def test_stream_movie_endpoint(client, stream_library):
    """Movie-linked streaming resolves the underlying media file."""
    res = await client.get(
        f"/api/library/stream/movie/{stream_library['movie_id']}",
        headers={"Range": "bytes=0-9"},
    )
    assert res.status_code == 206
    assert res.content == stream_library["payload"][:10]


@pytest.mark.asyncio
async def test_stream_missing_media_file_404(client, stream_library):
    """Unknown media file id returns 404."""
    res = await client.get("/api/library/stream/media/999999")
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_stream_missing_file_on_disk_404(client, db_session, tmp_path):
    """A DB record whose file no longer exists on disk returns 404."""
    media_dir = tmp_path / "gone_media"
    media_dir.mkdir()
    root = MediaRoot(name="Gone Root", path=str(media_dir), is_active=True)
    db_session.add(root)
    await db_session.flush()

    ghost_path = media_dir / "ghost.mp4"
    mf = MediaFile(
        media_root_id=root.id,
        file_path=str(ghost_path),
        original_path=str(ghost_path),
        relative_path="ghost.mp4",
        filename="ghost.mp4",
        extension=".mp4",
        file_size=123,
        modified_at=0.0,
        fingerprint="11111111" * 8,
        scan_status=FileStatus.ORGANIZED,
        probe_status=ProbeStatus.SUCCESS,
    )
    db_session.add(mf)
    await db_session.flush()

    res = await client.get(f"/api/library/stream/media/{mf.id}")
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_stream_outside_registered_roots_403(client, stream_library):
    """A record pointing outside every registered root is refused (403)."""
    res = await client.get(f"/api/library/stream/media/{stream_library['outside_media_file_id']}")
    assert res.status_code == 403


@pytest.mark.asyncio
async def test_subtitles_listing_and_srt_conversion(client, stream_library):
    """Subtitle listing finds sidecars; SRT is converted to WebVTT MIME with WEBVTT header."""
    mid = stream_library["media_file_id"]

    listing = await client.get(f"/api/library/stream/media/{mid}/subtitles")
    assert listing.status_code == 200
    data = listing.json()
    names = {s["filename"] for s in data["subtitles"]}
    assert names == {"sample.srt", "sample.en.vtt"}
    for s in data["subtitles"]:
        assert s["url"].startswith(f"/api/library/stream/media/{mid}/subtitle/")

    srt_entry = next(s for s in data["subtitles"] if s["filename"] == "sample.srt")
    srt_res = await client.get(srt_entry["url"])
    assert srt_res.status_code == 200
    assert srt_res.headers["content-type"].startswith("text/vtt")
    assert srt_res.text.startswith("WEBVTT")
    assert "00:00:01.000 --> 00:00:02.000" in srt_res.text  # comma converted to dot

    vtt_entry = next(s for s in data["subtitles"] if s["filename"] == "sample.en.vtt")
    vtt_res = await client.get(vtt_entry["url"])
    assert vtt_res.status_code == 200
    assert "Hello from VTT" in vtt_res.text


@pytest.mark.asyncio
async def test_subtitles_path_traversal_rejected(client, stream_library):
    """Subtitle endpoint refuses traversal outside the media's directory."""
    mid = stream_library["media_file_id"]
    res = await client.get(f"/api/library/stream/media/{mid}/subtitle/..%5Coutside%5Csecret.mp4")
    assert res.status_code in (400, 403, 404)


@pytest.mark.asyncio
async def test_subtitles_wrong_media_refused(client, stream_library):
    """A subtitle from a different base name belongs to no media (403)."""
    mid = stream_library["media_file_id"]
    res = await client.get(f"/api/library/stream/media/{mid}/subtitle/other.srt")
    assert res.status_code in (403, 404)
