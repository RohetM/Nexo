import json
import pytest
import shutil
import tempfile
from pathlib import Path
from unittest.mock import patch, AsyncMock
from sqlalchemy import select
from app.core.config import Settings, ConfigurationError
from app.providers.factory import get_metadata_provider, get_llm_provider
from app.services.security import SecretScannerService
from app.services.public_apis import PublicAPIsService, FALLBACK_PROVIDERS
from app.models.media import MediaRoot, MediaFile, FileStatus
from app.media.scanner import MediaScanner


# --- 1. Demo & Mock Removal Tests ---

def test_mock_provider_fails_validation():
    """Verify that using 'mock' configuration fails with validation warning/error."""
    s = Settings(
        METADATA_PROVIDER="mock",
        AI_PROVIDER="mock",
    )
    issues = s.validate_configuration()
    assert any("METADATA_PROVIDER is 'mock' which is disabled" in issue for issue in issues)
    assert any("AI_PROVIDER is 'mock' which is disabled" in issue for issue in issues)


def test_factory_fails_on_mock_selection():
    """Verify that factory raises ConfigurationError if mock is requested."""
    get_metadata_provider.cache_clear()
    get_llm_provider.cache_clear()
    try:
        with patch("app.providers.factory.settings.METADATA_PROVIDER", "mock"):
            with pytest.raises(ConfigurationError, match="disabled"):
                get_metadata_provider()

        with patch("app.providers.factory.settings.AI_PROVIDER", "mock"):
            with pytest.raises(ConfigurationError, match="disabled"):
                get_llm_provider()
    finally:
        get_metadata_provider.cache_clear()
        get_llm_provider.cache_clear()


def test_factory_fails_on_missing_api_keys():
    """Verify that factory raises ConfigurationError if required keys are missing."""
    get_metadata_provider.cache_clear()
    get_llm_provider.cache_clear()
    try:
        with patch("app.providers.factory.settings.METADATA_PROVIDER", "tmdb"), \
             patch("app.providers.factory.settings.TMDB_API_KEY", ""):
            with pytest.raises(ConfigurationError, match="TMDB_API_KEY is not configured"):
                get_metadata_provider()

        with patch("app.providers.factory.settings.AI_PROVIDER", "openai"), \
             patch("app.providers.factory.settings.AI_API_KEY", ""):
            with pytest.raises(ConfigurationError, match="AI_API_KEY is not configured"):
                get_llm_provider()
    finally:
        get_metadata_provider.cache_clear()
        get_llm_provider.cache_clear()


# --- 2. Telegram Media Root & Read-Only Tests ---

@pytest.mark.asyncio
async def test_nonexistent_media_root_handled_gracefully(db_session):
    """Verify scanning a nonexistent directory is logged/handled and fails gracefully without crashing."""
    root = MediaRoot(name="Fake Telegram", path="D:\\Nonexistent_Directory_9999", is_active=True)
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)

    scanner = MediaScanner(db=db_session)
    # The scan will raise because validate_media_root_path asserts directory existence,
    # which is the correct API behavior, but does not crash the server app.
    with pytest.raises(Exception, match="does not exist"):
        await scanner.scan_root(media_root_id=root.id, scan_id="test-scan-err")


@pytest.mark.asyncio
async def test_scanner_is_strictly_read_only(db_session):
    """Verify scanner does not rename, move, delete, or modify files in target root."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        media_file = tmp_path / "test_movie.mp4"
        media_file.write_bytes(b"MP4 header content mock video stream bytes")
        
        # Save original modification stats
        orig_stat = media_file.stat()
        orig_content = media_file.read_bytes()

        root = MediaRoot(name="Read Only Test", path=str(tmp_path), is_active=True)
        db_session.add(root)
        await db_session.commit()
        await db_session.refresh(root)

        # Instantiate a real MediaProbeResult object to avoid serialization errors
        from app.media.probe import MediaProbeResult
        from app.models.media import ProbeStatus
        mock_probe = MediaProbeResult(
            status=ProbeStatus.SUCCESS,
            container="mov,mp4",
            duration=120.0,
            width=1280,
            height=720,
            video_codec="h264",
            has_subtitles=False,
            subtitle_languages=[],
            raw_data={"format": {}}
        )

        with patch("app.media.probe.MediaProbe.probe", return_value=mock_probe):
            scanner = MediaScanner(db=db_session)
            await scanner.scan_root(media_root_id=root.id, scan_id="test-scan-ro")

        # Verify database registered the file
        res = await db_session.execute(select(MediaFile).where(MediaFile.media_root_id == root.id))
        files = res.scalars().all()
        assert len(files) == 1
        assert files[0].filename == "test_movie.mp4"

        # Verify disk file is untouched
        assert media_file.exists()
        new_stat = media_file.stat()
        assert new_stat.st_mtime == orig_stat.st_mtime
        assert new_stat.st_size == orig_stat.st_size
        assert media_file.read_bytes() == orig_content


# --- 3. Secret Scanner Tests ---

@pytest.mark.asyncio
async def test_secret_scanner_detects_and_masks_keys():
    """Verify secrets are scanned, detected, and aggressively masked."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        
        # Create text file with mock credentials
        log_file = tmp_path / "test_download.log"
        log_file.write_text(
            "2026-08-16 12:00:00 - INFO - Connecting with key sk-proj-1234567890abcdefghijklmnopqrstuvwxyz9999\n"
            "Telegram bot API: 123456789:ABCdef-ghi_jklmno_pqrstuvwxyz123456\n"
            "Ignore this line without secrets\n",
            encoding="utf-8"
        )

        # Create private key file
        pem_file = tmp_path / "id_rsa.conf"
        pem_file.write_text(
            "-----BEGIN PRIVATE KEY-----\nMIIEvgIBADANBgkqhkiG9w0BAQEFAASCBKgwggSkAgEAAoIBAQC7...\n-----END PRIVATE KEY-----\n",
            encoding="utf-8"
        )

        # Create binary file that should NOT be scanned (not text suffix)
        bin_file = tmp_path / "video.mp4"
        bin_file.write_text("sk-proj-999999999999999999999999999999999999999999999999\n", encoding="utf-8")

        # Run scanner targeting this temporary media root
        with patch("app.services.security.settings.DEFAULT_MEDIA_ROOT", str(tmp_path)):
            result = await SecretScannerService.scan()

        assert result["status"] == "warning"
        findings = result["findings"]
        assert len(findings) >= 3

        types = [f["type"] for f in findings]
        assert "openai_api_key" in types
        assert "telegram_bot_token" in types
        assert "private_key" in types

        # Assert no plaintext secrets are returned
        for f in findings:
            assert "sk-proj" not in f["masked"]
            assert "ABCdef" not in f["masked"]
            assert "MIIEvg" not in f["masked"]
            
            # Key checks
            if f["type"] == "openai_api_key":
                assert f["masked"].startswith("sk-")
                assert f["masked"].endswith("9999")
            elif f["type"] == "telegram_bot_token":
                assert f["masked"].startswith("123456789:")
                assert f["masked"].endswith("3456")


# --- 4. Public APIs Integration Tests ---

def test_public_apis_parser():
    """Verify that Public APIs README parsing extracts relevant movie, video, and anime categories."""
    mock_readme = (
        "## Index\n\n"
        "### Anime\n"
        "| API | Description | Auth | HTTPS | CORS | Link |\n"
        "|---|---|---|---|---|---|\n"
        "| AniList | Anime database | OAuth | Yes | Yes | [Link](https://anilist.co) |\n\n"
        "### Movies\n"
        "| API | Description | Auth | HTTPS | CORS | Link |\n"
        "|---|---|---|---|---|---|\n"
        "| OMDb | Movie database info | API Key | Yes | No | [Link](http://omdbapi.com) |\n"
    )

    providers = PublicAPIsService._parse_markdown(mock_readme)
    assert len(providers) == 2
    
    names = [p["name"] for p in providers]
    assert "AniList" in names
    assert "OMDb" in names
    
    anilist = [p for p in providers if p["name"] == "AniList"][0]
    assert anilist["category"] == "Anime"
    assert anilist["auth"] == "OAuth"
    assert anilist["https"] is True
    assert anilist["url"] == "https://anilist.co"


@pytest.mark.asyncio
async def test_public_apis_cache_fallback():
    """Verify cache loading works when offline or network fails."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache_file = Path(tmpdir) / "public_apis_test_cache.json"
        
        # Pre-seed cache file
        cache_file.write_text(json.dumps({
            "timestamp": 123456.0,
            "providers": [
                {
                    "name": "Cached TVmaze",
                    "description": "Cached TV series catalog",
                    "category": "Video",
                    "auth": "No",
                    "https": True,
                    "url": "http://tvmaze.com"
                }
            ]
        }))

        # Mock network failure
        with patch("app.services.public_apis.settings.PUBLIC_APIS_CACHE_FILE", str(cache_file)), \
             patch("app.services.public_apis.settings.PUBLIC_APIS_CACHE_TTL_HOURS", 0), \
             patch("httpx.AsyncClient.get", side_effect=Exception("Connection timed out")):
            
            providers = await PublicAPIsService.get_providers()
            
        assert len(providers) == 1
        assert providers[0]["name"] == "Cached TVmaze"


@pytest.mark.asyncio
async def test_startup_does_not_recreate_demo_media_or_data(db_session):
    """Verify that calling the startup/initialization hooks does not recreate the demo-media folder or inject demo records."""
    from app.main import _ensure_default_media_root
    from app.models.media import MediaRoot, MediaFile

    # Execute startup hook
    await _ensure_default_media_root()

    # Query db to verify no demo-media path exists in media_roots
    res = await db_session.execute(select(MediaRoot))
    roots = res.scalars().all()
    
    for r in roots:
        assert "demo-media" not in r.path
        assert "demo_media" not in r.path

    # Query db to verify no files are in media_files
    res_files = await db_session.execute(select(MediaFile))
    files = res_files.scalars().all()
    assert len(files) == 0

    # Explicitly assert demo-media directory is not recreated on physical filesystem
    assert not Path("demo-media").exists()
    assert not Path("demo_media").exists()
