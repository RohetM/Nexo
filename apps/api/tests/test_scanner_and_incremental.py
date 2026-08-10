import time
import pytest
from app.models.media import MediaRoot, MediaFile, FileStatus
from app.models.job import ScanJob
from app.media.scanner import MediaScanner


@pytest.mark.asyncio
async def test_scanner_recursive_discovery_and_incremental(db_session, tmp_path):
    # 1. Setup media directory structure
    root_dir = tmp_path / "Downloads"
    root_dir.mkdir()

    movie_file = root_dir / "The.Dark.Knight.2008.1080p.mkv"
    movie_file.write_bytes(b"Movie payload" * 5000)

    sub_dir = root_dir / "TV" / "Breaking Bad"
    sub_dir.mkdir(parents=True)
    
    ep1_file = sub_dir / "BreakingBad_1x02.mp4"
    ep1_file.write_bytes(b"Episode 1 payload" * 5000)

    # Case-insensitive uppercase extension test
    ep2_file = sub_dir / "Breaking.Bad.S03E04.MKV"
    ep2_file.write_bytes(b"Episode 2 payload" * 5000)

    # Ignored unsupported files
    ignored_nfo = sub_dir / "info.nfo"
    ignored_nfo.write_text("metadata text")
    ignored_txt = root_dir / "notes.txt"
    ignored_txt.write_text("some notes")

    # 2. Create MediaRoot in DB
    root = MediaRoot(name="Downloads", path=str(root_dir))
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    # Create ScanJob
    scan_job = ScanJob(id="scan-1", media_root_id=root.id)
    db_session.add(scan_job)
    await db_session.commit()

    # 3. FIRST SCAN (All files should be NEW)
    scanner = MediaScanner(db=db_session)
    summary1 = await scanner.scan_root(media_root_id=root.id, scan_id="scan-1")

    assert summary1.total == 3
    assert summary1.new_count == 3
    assert summary1.unchanged_count == 0
    assert summary1.modified_count == 0
    assert summary1.missing_count == 0

    # 4. SECOND SCAN (No changes -> all UNCHANGED)
    scan_job2 = ScanJob(id="scan-2", media_root_id=root.id)
    db_session.add(scan_job2)
    await db_session.commit()

    summary2 = await scanner.scan_root(media_root_id=root.id, scan_id="scan-2")
    assert summary2.total == 3
    assert summary2.new_count == 0
    assert summary2.unchanged_count == 3
    assert summary2.modified_count == 0
    assert summary2.missing_count == 0

    # 5. THIRD SCAN (Modify one file, delete one file, add one new file)
    time.sleep(0.05)
    # Modify ep1
    ep1_file.write_bytes(b"Modified content here" * 6000)
    # Delete movie
    movie_file.unlink()
    # Add new file
    new_video = root_dir / "Interstellar.2014.avi"
    new_video.write_bytes(b"New movie" * 4000)

    scan_job3 = ScanJob(id="scan-3", media_root_id=root.id)
    db_session.add(scan_job3)
    await db_session.commit()

    summary3 = await scanner.scan_root(media_root_id=root.id, scan_id="scan-3")
    assert summary3.total == 3
    assert summary3.new_count == 1 # Interstellar.avi
    assert summary3.unchanged_count == 1 # Breaking.Bad.S03E04.MKV
    assert summary3.modified_count == 1 # BreakingBad_1x02.mp4
    assert summary3.missing_count == 1 # The.Dark.Knight.2008.1080p.mkv
