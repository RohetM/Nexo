import pytest
from pathlib import Path
from app.models.media import MediaFile
from app.ai.extractors.subtitles import SubtitleExtractor
from app.ai.extractors.frames import FrameSampler


@pytest.mark.asyncio
async def test_subtitle_extractor_clean_srt():
    raw_srt = """1
00:01:20,000 --> 00:01:23,000
<i>Walter</i>: Jesse, we have to cook.

2
00:01:24,000 --> 00:01:26,000
{\\an8}Yes Mr. White!
"""
    cleaned = SubtitleExtractor._clean_srt_text(raw_srt)
    assert "00:01:20" not in cleaned
    assert "Walter: Jesse, we have to cook." in cleaned
    assert "Yes Mr. White!" in cleaned


@pytest.mark.asyncio
async def test_subtitle_extractor_adjacent_file(tmp_path):
    media = tmp_path / "test_episode.mkv"
    media.write_bytes(b"dummy video")

    srt = tmp_path / "test_episode.srt"
    srt.write_text("""1
00:00:10,000 --> 00:00:15,000
Walter White is back in Albuquerque.
""", encoding="utf-8")

    file_obj = MediaFile(
        media_root_id=1,
        file_path=str(media),
        original_path=str(media),
        relative_path="test_episode.mkv",
        filename="test_episode.mkv",
        extension=".mkv",
        file_size=100,
        modified_at=1000.0,
        fingerprint="fp1",
    )

    res = await SubtitleExtractor.extract(file_obj)
    assert res is not None
    assert "Walter White" in res.text
    assert "external_file" in res.source


@pytest.mark.asyncio
async def test_frame_sampler_cleanup(tmp_path):
    job_id = "test_cleanup_job_123"
    temp_dir = Path(f"./temp/nexo-ai/{job_id}").resolve()
    temp_dir.mkdir(parents=True, exist_ok=True)
    test_file = temp_dir / "test_frame.jpg"
    test_file.write_bytes(b"dummy image")

    assert temp_dir.exists()
    FrameSampler.cleanup_frames(job_id)
    assert not temp_dir.exists()
