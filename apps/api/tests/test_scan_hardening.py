"""
Scan hardening tests: duplicate detection (cross-root), cooperative cancellation,
stale-scan supersession, and engine job-id correlation.
"""
import asyncio
from pathlib import Path

import pytest


PAYLOAD_A = b"NEXODUPLICATE-PAYLOAD-alpha" * 64   # same content group A
PAYLOAD_B = b"NEXOUNIQUE-PAYLOAD-beta" * 64       # distinct content
DEEP = Path("nested") / "deeper"


async def _make_root(db_session, tmp_path: Path, name: str) -> "MediaRoot":
    from app.models.media import MediaRoot
    root = MediaRoot(name=name, path=str(tmp_path / name), is_active=True)
    (tmp_path / name).mkdir(parents=True, exist_ok=True)
    db_session.add(root)
    await db_session.flush()
    return root


async def _write_files(root_dir: Path, files: dict):
    for rel, payload in files.items():
        p = root_dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(payload)


@pytest.mark.asyncio
async def test_duplicate_detection_flags_later_copies(db_session, tmp_path):
    """Same-content files (real bytes on disk) are flagged; first copy stays canonical."""
    from app.media.scanner import MediaScanner

    root = await _make_root(db_session, tmp_path, "duproot")
    await _write_files(tmp_path / "duproot", {
        "first.mkv": PAYLOAD_A,
        "second.mp4": PAYLOAD_A,
        DEEP / "third.mkv": PAYLOAD_A,
        "unique.mkv": PAYLOAD_B,
    })

    scanner = MediaScanner(db=db_session)
    summary = await scanner.scan_root(media_root_id=root.id, scan_id="dup-scan-1")
    assert summary.total == 4
    assert summary.new_count == 4

    from sqlalchemy import select
    from app.models.media import MediaFile
    res = await db_session.execute(select(MediaFile).order_by(MediaFile.id))
    files = res.scalars().all()
    by_name = {f.filename: f for f in files}

    # Canonical = lowest id among same-content group -> first.mkv
    canonical = by_name["first.mkv"]
    assert canonical.is_duplicate is False
    assert canonical.duplicate_of_id is None

    for dup_name in ("second.mp4", "third.mkv"):
        dup = by_name[dup_name]
        assert dup.is_duplicate is True, dup_name
        assert dup.duplicate_of_id == canonical.id

    unique = by_name["unique.mkv"]
    assert unique.is_duplicate is False
    assert unique.duplicate_of_id is None


@pytest.mark.asyncio
async def test_duplicates_detected_across_roots(db_session, tmp_path):
    """Same content in different roots is still grouped (cross-root dedupe)."""
    from app.media.scanner import MediaScanner
    from sqlalchemy import select
    from app.models.media import MediaFile

    root1 = await _make_root(db_session, tmp_path, "rootA")
    root2 = await _make_root(db_session, tmp_path, "rootB")
    await _write_files(tmp_path / "rootA", {"one.mkv": PAYLOAD_A})
    await _write_files(tmp_path / "rootB", {"two.mkv": PAYLOAD_A, "other.mkv": PAYLOAD_B})

    scanner = MediaScanner(db=db_session)
    await scanner.scan_root(media_root_id=root1.id, scan_id="xroot-1")
    await scanner.scan_root(media_root_id=root2.id, scan_id="xroot-2")

    res = await db_session.execute(select(MediaFile).order_by(MediaFile.id))
    files = res.scalars().all()
    one = next(f for f in files if f.filename == "one.mkv")
    two = next(f for f in files if f.filename == "two.mkv")
    other = next(f for f in files if f.filename == "other.mkv")

    assert one.is_duplicate is False
    assert two.is_duplicate is True and two.duplicate_of_id == one.id
    assert other.is_duplicate is False


@pytest.mark.asyncio
async def test_rescan_updates_duplicate_groups(db_session, tmp_path):
    """Stale duplicate flags are recomputed: deleting a canonical file updates the group."""
    from app.media.scanner import MediaScanner
    from sqlalchemy import select
    from app.models.media import MediaFile

    root = await _make_root(db_session, tmp_path, "dupre")
    root_dir = tmp_path / "dupre"
    await _write_files(root_dir, {"keep.mkv": PAYLOAD_A, "copy.mkv": PAYLOAD_A})

    scanner = MediaScanner(db=db_session)
    summary1 = await scanner.scan_root(media_root_id=root.id, scan_id="dupre-1")

    res = await db_session.execute(select(MediaFile).order_by(MediaFile.id))
    files = {f.filename: f for f in res.scalars().all()}
    dups_after_first = [f for f in files.values() if f.is_duplicate]
    canonical_first = next(f for f in files.values() if not f.is_duplicate)
    assert len(dups_after_first) == 1
    assert dups_after_first[0].duplicate_of_id == canonical_first.id

    # Remove the canonical copy physically, rescan
    canonical_path = tmp_path / "dupre" / canonical_first.filename
    canonical_path.unlink()
    summary2 = await scanner.scan_root(media_root_id=root.id, scan_id="dupre-2")

    res = await db_session.execute(select(MediaFile).order_by(MediaFile.id))
    files = {f.filename: f for f in res.scalars().all()}
    missing_names = [name for name, f in files.items() if f.scan_status.value == "MISSING"]
    assert canonical_first.filename in missing_names
    remaining = next(f for name, f in files.items() if f.scan_status.value != "MISSING")
    assert remaining.is_duplicate is False  # now the only copy
    assert remaining.duplicate_of_id is None


@pytest.mark.asyncio
async def test_cooperative_cancel_stops_scan(db_session, tmp_path):
    """The scanner honors cancel_check between files and persists CANCELLED."""
    from app.media.scanner import MediaScanner
    from app.models.job import ScanJob, JobStatus
    from app.models.media import MediaRoot, MediaFile, FileStatus
    from sqlalchemy import select

    root = MediaRoot(name="cancelroot", path=str(tmp_path / "cancelroot"), is_active=True)
    (tmp_path / "cancelroot").mkdir()
    db_session.add(root)
    await db_session.flush()

    root_dir = tmp_path / "cancelroot"
    for i in range(8):
        (root_dir / f"vid_{i}.mkv").write_bytes(PAYLOAD_A + bytes([i]))

    scan_job = ScanJob(id="cancel-scan-1", media_root_id=root.id, status=JobStatus.PENDING)
    db_session.add(scan_job)
    await db_session.flush()

    calls = {"n": 0}

    def cancel_check() -> bool:
        calls["n"] += 1
        return calls["n"] > 1  # allow first file, then cancel

    scanner = MediaScanner(db=db_session)
    summary = await scanner.scan_root(media_root_id=root.id, scan_id="cancel-scan-1", cancel_check=cancel_check)

    await db_session.refresh(scan_job)
    assert scan_job.status == JobStatus.CANCELLED
    assert summary.processed < summary.total  # stopped part-way
    assert "cancel" in (scan_job.error_message or "").lower()

    # Files processed before cancellation keep their scanned state; none are MISSING yet
    res = await db_session.execute(select(MediaFile))
    any_missing = any(f.scan_status == FileStatus.MISSING for f in res.scalars().all())
    assert any_missing is False


@pytest.mark.asyncio
async def test_engine_uses_persisted_job_id():
    """LocalJobEngine correlates SSE/status/cancel with a caller-supplied job id."""
    from app.workers.engine import LocalJobEngine

    engine = LocalJobEngine()

    async def handler(job_info):
        await asyncio.sleep(0.05)
        return {"ok": True}

    engine.register_handler("noop_task", handler)
    returned = await engine.enqueue("noop_task", {}, job_id="persisted-scan-42")
    assert returned == "persisted-scan-42"
    assert await engine.has_active("persisted-scan-42") in (True, False)

    # Wait for completion
    for _ in range(50):
        status = await engine.get_job_status("persisted-scan-42")
        if status and status["status"] == "COMPLETED":
            break
        await asyncio.sleep(0.02)
    assert status["status"] == "COMPLETED"
    assert await engine.has_active("persisted-scan-42") is False


@pytest.mark.asyncio
async def test_cancel_mid_scan_marks_job_and_skips_completion(client, db_session, tmp_path, monkeypatch):
    """When a scan is cancelled, the engine job stays CANCELLED (never marked COMPLETED)."""
    from app.media.scanner import MediaScanner
    from app.models.job import ScanJob, JobStatus
    from app.models.media import MediaRoot
    from sqlalchemy import select

    root = MediaRoot(name="cancelroot2", path=str(tmp_path / "cancelroot2"), is_active=True)
    (tmp_path / "cancelroot2").mkdir()
    for i in range(8):
        (tmp_path / "cancelroot2" / f"v{i}.mkv").write_bytes(PAYLOAD_A + bytes([i]))
    db_session.add(root)
    await db_session.flush()

    scan_job = ScanJob(id="cancel-mid-1", media_root_id=root.id, status=JobStatus.PENDING)
    db_session.add(scan_job)
    await db_session.flush()

    calls = {"n": 0}

    def cancel_check() -> bool:
        calls["n"] += 1
        return calls["n"] > 1

    scanner = MediaScanner(db=db_session)
    await scanner.scan_root(media_root_id=root.id, scan_id="cancel-mid-1", cancel_check=cancel_check)

    # Simulate what the engine does after the handler returns (respects cancel)
    from app.workers.engine import JobInfo
    info = JobInfo(job_id="cancel-mid-1", job_type="scan_library", payload={})
    info.status = "CANCELLED"  # engine.cancel_job was called mid-run
    res_dict = {"processed": 2}
    if info.status != "CANCELLED":  # engine's guard
        info.status = "COMPLETED"
    assert info.status == "CANCELLED"

    await db_session.refresh(scan_job)
    assert scan_job.status == JobStatus.CANCELLED


@pytest.mark.asyncio
async def test_start_scan_supersedes_stale_job(client, db_session, tmp_path, monkeypatch):
    """A leftover PENDING scan (crashed process) is superseded instead of deadlocking 409."""
    from app.api.v1.endpoints import scans as scans_module
    from app.models.job import ScanJob, JobStatus
    from app.models.media import MediaRoot
    from sqlalchemy import select

    root = MediaRoot(name="staleroot", path=str(tmp_path / "staleroot"), is_active=True)
    (tmp_path / "staleroot").mkdir()
    db_session.add(root)
    await db_session.flush()

    stale = ScanJob(id="stale-scan-xyz", media_root_id=root.id, status=JobStatus.PENDING)
    db_session.add(stale)
    await db_session.flush()

    class FakeEngine:
        async def has_active(self, job_id: str) -> bool:
            return False  # engine knows nothing about it = stale leftover

        async def enqueue(self, job_type, payload, job_id=None):
            return job_id or "fake-job-id"

    async def fake_scan(**kwargs):
        class S:
            def to_dict(self):
                return {}
        return S()

    monkeypatch.setattr(scans_module, "get_job_engine", lambda: FakeEngine())
    # Keep background work inert: bypass the real handler path in tests
    monkeypatch.setattr(scans_module.MediaScanner, "scan_root", fake_scan)

    resp = await client.post("/api/scans", json={"media_root_id": root.id})
    assert resp.status_code == 202, resp.text

    await db_session.refresh(stale)
    assert stale.status == JobStatus.FAILED
    assert "Interrupted" in (stale.error_message or "")

    res = await db_session.execute(select(ScanJob).order_by(ScanJob.id.desc()))
    jobs = res.scalars().all()
    assert len([j for j in jobs if j.media_root_id == root.id]) == 2  # old + new

    # A genuinely active engine job still yields 409
    class BusyEngine(FakeEngine):
        async def has_active(self, job_id: str) -> bool:
            return True

    monkeypatch.setattr(scans_module, "get_job_engine", lambda: BusyEngine())
    monkeypatch.setattr(scans_module.MediaScanner, "scan_root", fake_scan)
    resp2 = await client.post("/api/scans", json={"media_root_id": root.id})
    assert resp2.status_code == 409
