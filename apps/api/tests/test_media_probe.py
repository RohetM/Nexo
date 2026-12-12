import pytest
from pathlib import Path
from unittest.mock import patch, AsyncMock
from app.media.probe import MediaProbe, MediaProbeResult
from app.models.media import ProbeStatus

SAMPLE_FFPROBE_OUTPUT = {
    "format": {
        "filename": "Breaking.Bad.S03E04.1080p.mkv",
        "format_name": "matroska,webm",
        "duration": "2845.24",
        "size": "2450123456",
        "bit_rate": "6889123",
    },
    "streams": [
        {
            "codec_type": "video",
            "codec_name": "h264",
            "width": 1920,
            "height": 1080,
            "pix_fmt": "yuv420p",
            "r_frame_rate": "24000/1001",
            "avg_frame_rate": "23.976",
        },
        {
            "codec_type": "audio",
            "codec_name": "aac",
            "channels": 6,
            "sample_rate": "48000",
            "tags": {"language": "eng"},
        },
        {
            "codec_type": "subtitle",
            "codec_name": "subrip",
            "tags": {"language": "eng"},
        },
        {
            "codec_type": "subtitle",
            "codec_name": "subrip",
            "tags": {"language": "spa"},
        },
    ],
}


def test_parse_ffprobe_output():
    res = MediaProbe._parse_ffprobe_output(SAMPLE_FFPROBE_OUTPUT)
    assert res.status == ProbeStatus.SUCCESS
    assert res.container == "matroska,webm"
    assert res.duration == 2845.24
    assert res.bitrate == 6889123
    assert res.width == 1920
    assert res.height == 1080
    assert res.video_codec == "h264"
    assert res.frame_rate == 23.976
    assert res.pixel_format == "yuv420p"
    assert res.audio_codec == "aac"
    assert res.audio_channels == 6
    assert res.audio_sample_rate == 48000
    assert res.audio_language == "eng"
    assert res.has_subtitles is True
    assert "eng" in res.subtitle_languages
    assert "spa" in res.subtitle_languages


@pytest.mark.asyncio
async def test_probe_when_ffprobe_not_installed(tmp_path):
    f = tmp_path / "movie.mkv"
    f.write_bytes(b"dummy")

    with patch("shutil.which", return_value=None):
        res = await MediaProbe.probe(f)
        assert res.status == ProbeStatus.UNAVAILABLE
        assert "not installed" in res.error.lower()


@pytest.mark.asyncio
async def test_probe_non_existent_file(tmp_path):
    f = tmp_path / "ghost.mkv"
    res = await MediaProbe.probe(f)
    assert res.status == ProbeStatus.FAILED
    assert "does not exist" in res.error.lower()


@pytest.mark.asyncio
async def test_probe_timeout_kills_process(tmp_path):
    f = tmp_path / "timeout.mkv"
    f.write_bytes(b"dummy_bytes")

    import asyncio
    from unittest.mock import Mock, AsyncMock
    mock_proc = AsyncMock()
    mock_proc.communicate = AsyncMock(side_effect=asyncio.TimeoutError())
    mock_proc.kill = Mock()
    mock_proc.wait = AsyncMock()

    with patch("shutil.which", return_value="ffprobe"), \
         patch("asyncio.create_subprocess_exec", return_value=mock_proc):
        res = await MediaProbe.probe(f)
        assert res.status == ProbeStatus.FAILED
        assert "timed out" in res.error.lower()
        mock_proc.kill.assert_called_once()
        mock_proc.wait.assert_called_once()
