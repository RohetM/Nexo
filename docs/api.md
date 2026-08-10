# Nexo REST API Specification

This document provides complete documentation for the Nexo REST API (`/api/v1`).

---

## 1. Health & System Observability

### `GET /api/health`
Returns basic service liveness and current timestamp.
* **Response (200 OK):**
  ```json
  {
    "status": "healthy",
    "timestamp": "2026-08-10T12:00:00Z",
    "version": "0.1.0"
  }
  ```

### `GET /api/system/status`
Returns full subsystem diagnostic status (Database, Redis, Job Engine, Metadata Provider, AI Provider, Media Storage, Recovery).
* **Response (200 OK):**
  ```json
  {
    "status": "online",
    "database": { "status": "connected", "type": "sqlite" },
    "job_engine": { "engine": "local", "active_jobs": 0 },
    "metadata_provider": { "provider": "mock", "tmdb_configured": false },
    "ai_provider": { "provider": "mock", "model": "gpt-4o-mini" },
    "recovery": { "interrupted_count": 0, "status": "CLEAN" }
  }
  ```

---

## 2. Media Library Roots

### `GET /api/roots`
List all registered local directory roots.

### `POST /api/roots`
Register a new local media directory path.
* **Body:** `{ "path": "/path/to/media", "name": "Main Movies" }`
* **Validation:** Rejects null bytes, non-existent directories, and file paths.

### `DELETE /api/roots/{id}`
Deregister a media root.

---

## 3. Media Scanner & Jobs

### `POST /api/scans/start`
Trigger recursive discovery job on a media root.
* **Body:** `{ "root_id": 1, "force_full_scan": false }`
* **Response (202 Accepted):** `{ "job_id": "scan_job_uuid", "status": "PENDING" }`

### `GET /api/scans/status/{job_id}`
Check progress of an active scan job.

---

## 4. Media Files & Probing

### `GET /api/media/files`
List discovered media files with pagination and status filters (`SCANNED`, `IDENTIFIED`, `APPROVED`, `ORGANIZED`).

### `GET /api/media/files/{id}`
Retrieve technical probe metadata (FFmpeg/FFprobe: video codec, audio codec, resolution, bitrate, frame rate, subtitle streams).

---

## 5. Metadata & TMDB Integration

### `GET /api/metadata/search?q={query}&type={movie|series}`
Query metadata provider (TMDB or Mock).

### `GET /api/metadata/movies/{tmdb_id}`
Fetch detailed movie metadata, cast, director, posters, backdrops with 7-day database cache.

### `GET /api/metadata/series/{tmdb_id}`
Fetch series metadata with season and episode hierarchies.

---

## 6. Multimodal AI Pipeline

### `GET /api/intelligence/status`
Check AI provider connection, model configuration, and pipeline status.

### `POST /api/intelligence/analyze/{media_file_id}`
Run multimodal reasoning (filename parsing, audio transcription snippets, video frame sampling, corroboration) on ambiguous media.

---

## 7. Human-in-the-Loop Review Queue

### `GET /api/reviews`
List items requiring review (`status=NEEDS_REVIEW`), sorted by priority.

### `GET /api/reviews/{id}`
Get review item snapshot, candidate matches, and AI explainable evidence signals.

### `POST /api/reviews/{id}/decision`
Submit user review decision with optimistic concurrency version control.
* **Body:**
  ```json
  {
    "decision": "ACCEPT" | "OVERRIDE" | "REJECT" | "DEFER",
    "selected_candidate_id": 155,
    "version": 1
  }
  ```

---

## 8. Safe File Organization Subsystem

### `POST /api/organization/plans`
Generate a read-only organization plan from approved media files.
* **Body:**
  ```json
  {
    "media_root_id": 1,
    "organization_root": "/organized/media",
    "movie_template": "Movies/{title} ({year})/{title} ({year}){ext}",
    "tv_template": "TV/{show}/Season {season:02d}/{show} - S{season:02d}E{episode:02d}{ext}",
    "collision_policy": "FAIL" | "OVERWRITE" | "AUTONAME" | "SKIP"
  }
  ```

### `POST /api/organization/plans/{id}/execute`
Execute plan with dry-run or atomic database locking.
* **Body:** `{ "confirmed": true, "dry_run": false }`
* **Invariant:** Requires `confirmed=true` for filesystem modifications.

### `POST /api/organization/plans/{id}/rollback`
Safely revert organized files to original locations with fingerprint verification.

---

## 9. Crash Recovery & Audit

### `GET /api/organization/recovery`
Inspect interrupted operations left in `RUNNING` status due to process termination.

### `POST /api/organization/recovery/resolve`
Safely transition interrupted operations to `FAILED` without altering filesystem contents.

---

## 10. Netflix-Style Library Browse & Discovery

### `GET /api/library/home`
Aggregated discovery payload: Featured Hero, Continue Watching, Recently Watched, Recently Added Movies, Recently Added TV, Top Rated.

### `GET /api/library/movies`
Browse movies with pagination (`page`, `limit`), filtering (`genre_id`, `year`, `watched`), and sorting (`recently_added`, `title`, `rating`, `year`, `runtime`).

### `GET /api/library/movies/{id}`
Full movie presentation with backdrop, cast, directors, technical probe specs, and Nexo AI confidence evidence.

### `GET /api/library/series`
Browse TV series catalog with season and episode counts.

### `GET /api/library/series/{id}`
Full series presentation with season selector and episode catalog.

### `GET /api/library/series/{id}/seasons/{season_number}/episodes`
Ordered list of season episodes (`episode_number ASC`) with runtime and watch states.

---

## 11. Watch State & History

### `GET /api/library/watch-state/{entity_type}/{entity_id}`
Retrieve watch state (`MOVIE` or `EPISODE`).

### `POST /api/library/watch-state/{entity_type}/{entity_id}`
Update playback position or mark completed.
* **Body:** `{ "position_seconds": 1200.0, "is_watched": false, "completed": false }`

### `GET /api/library/continue-watching`
In-progress media sorted by most recently watched.

### `GET /api/library/recently-watched`
Append-only history of completed and watched media.

---

## 12. Cross-Entity Search

### `GET /api/library/search?q={query}`
Fast database search across movie titles, TV shows, and episode names. Returns grouped results.
