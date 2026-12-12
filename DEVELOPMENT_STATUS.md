# Nexo — Development Status

**Last updated:** 2026-11-09 (implementation session)  
**Repo:** `D:\Nexo` (v0.1.0, git: `c705866 modified`)  
**Scope:** Repository audit against the "real, end-to-end, not a demo" requirements; continued implementation session.

## Environment (this machine)
- **OS:** Windows (`win32`), workspace `D:\Nexo`
- **Python venv:** `.venv` (Python 3.13.14)
- **Node:** present (`apps/web` deps installed)
- **FFmpeg / FFprobe:** INSTALLED via winget (Gyan.FFmpeg 9.0.2) — verified working (`ffmpeg version 9.0.2-full_build-...`). New shells pick it up via PATH update.
- **Local AI stack:** `faster-whisper` 1.2.1 + `av` 15.1.0 installed in venv (av pinned `<16` because faster-whisper 1.2.1 requires the pre-v16 PyAV API; device `cpu` default with CUDA fallback).
- **External keys:** no TMDB/OpenAI keys verified/used. `.env` uses `METADATA_PROVIDER=mock`, `AI_PROVIDER=mock`.
- **Database:** SQLite (`nexo.db` in repo root + `apps/api/nexo.db`) — migrated via alembic revisions `a1c3d5e7f901` (duplicate_of_id/is_duplicate) and `b2d4f6a8c102` (content_fingerprint + backfill).

## Audit baseline
- **Backend tests:** `.\.venv\Scripts\python -m pytest apps/api/tests --tb=no -q` → **197 passed, 2 warnings** (25.29s).
- **Frontend typecheck:** `cd apps/web; npx tsc --noEmit` → passed (exit 0).

## Implemented / verified during this session (2026-11-09)
- Real video streaming: `GET /api/library/stream/media/{id}`, `/stream/movie/{id}`, `/stream/episode/{id}` with HTTP Range (206/416/suffix ranges/Accept-Ranges/Content-Range), registered-root authorization, subtitle delivery + SRT→VTT. Frontend real player + resume + throttled progress persistence + subtitle track. Live-verified with uvicorn :8003 + curl; 14 new tests (`test_streaming.py`) all pass.
- Scan hardening: cooperative cancel (`cancel_check` + engine status + `scan.cancelled` event), per-10-file checkpoints, stale-scan supersession, engine job correlation via `scan_id` (`job_id=scan_id`). Duplicate detection via mtime-independent content fingerprint (`content_fingerprint` column, backfill, cross-root grouping, flag recompute, missing-file exclusion). 7 new tests (`test_scan_hardening.py`) pass.
- Local transcription: `TRANSCRIPTION_BACKEND=local|openai`, `TRANSCRIPTION_DEVICE=cpu|cuda|auto`; `LocalWhisperProvider` (faster-whisper w/ CPU fallback, honest `AIProviderError`). Real local Whisper run verified on real WAV; 3 new tests (`test_local_whisper.py`) pass; model download script at `apps/api/scripts/download_whisper_model.py`.
- Honest offline AI pipeline: LLM/vision optional (unconfigured → None + warnings), provider failures → warnings + NEEDS_REVIEW, generic dialogue-driven candidate recovery (real TMDB searches, no hardcoded titles).

## Remaining gaps (for "real, complete" product)
- Real-time filesystem monitoring (watchdog) — not started.
- FFmpeg-based transcoding fallback for browser-unsupported codecs — FFmpeg now installed, ready for implementation.
- Local vision (frame) model integration for offline AI evidence.
- Classification taxonomy expansion (anime/docs/short/other as first-class).
- Full settings persistence (beyond `.env`).

## External dependencies / configuration required
- FFmpeg/ffprobe: now installed & verified (Gyan.FFmpeg 9.0.2).
- Local transcription: faster-whisper installed; model weights via `python apps/api/scripts/download_whisper_model.py`.
- TMDB: key required for real metadata (`METADATA_PROVIDER=tmdb`).
- Cloud AI: key required for LLM/vision/Whisper cloud (`AI_PROVIDER=openai`).

## Known bugs found during audit (RESOLVED this session)
- `logger` NameError — fixed.
- Scan SSE/job-id correlation — fixed.
- PyAV/faster-whisper mismatch — fixed via av<16 + CPU fallback.
- Duplicate grouping by mtime-based fingerprint — fixed via content fingerprint.

## Next implementation priorities (updated)
1. FS monitoring via watchdog (multi-root, stability-wait, new/renamed/moved/deleted).
2. FFmpeg transcoding fallback for browser-unsupported codecs in playback.
3. Local vision frames integration for offline AI evidence.
4. Classification taxonomy expansion.
5. Settings persistence.
6. Final docs/README/startup scripts update, end-to-end acceptance re-run.

## Tests executed (this session — final run)
| Suite | Command | Result |
|---|---|---|
| Backend (full suite) | `.\.venv\Scripts\python -m pytest apps/api/tests --tb=short -q` | **221 passed**, 3 warnings |
| Backend streaming only | `pytest apps/api/tests/test_streaming.py` | **14 passed** |
| Backend scan hardening only | `pytest apps/api/tests/test_scan_hardening.py` | **7 passed** |
| Backend local whisper only | `pytest apps/api/tests/test_local_whisper.py` | **3 passed** |
| Frontend typecheck | `cd apps/web; npx tsc --noEmit` | **passed** (exit 0) |
| Frontend production build | `cd apps/web; npm run build` | **passed** (15 routes, incl. the new `/organize/settings`) |
| Live HTTP verification | uvicorn :8003 + curl against real file | 200 full / 206 Range (exact window) / 404 missing / 403 outside-roots — all correct |

## Patch integration (2026-12-10) — nexo-fixes.patch

Applied the 14-file fix patch, adapting hunks that no longer matched the tree. Verified after integration: **232 backend tests passed**, tsc clean, production build clean.

### Applied as-is
- `.gitignore`: anchored `build/`, `downloads/`, `lib/`, `lib64/` to the repo root. This un-ignores `apps/web/lib/` — previously the typed API client (`lib/api.ts`, `lib/utils.ts`) was silently excluded from git, so fresh clones could not build.
- `identification.py`: moved `POST /batch` **before** `POST /{media_file_id}` — batch requests were being captured by the int path param and rejected with 422.
- `requirements.txt`: `sqlalchemy[asyncio]` + explicit `greenlet` (async SQLAlchemy runtime dependency).
- `apps/web/Dockerfile` + `docker-compose.yml`: build-time `NEXT_PUBLIC_API_URL` (baked into the browser bundle) and `INTERNAL_API_URL=http://backend:8000` for the server-side rewrite; `NEXT_OUTPUT=standalone`.
- `apps/web/app/organize/page.tsx`: fixed `/api/roots` → `/api/library/roots` (plan modal could not list roots).
- `apps/web/public/.gitkeep`: keeps the public dir in git.

### Adapted manually
- `config.py`: added `REPO_ROOT` discovery, anchored `.env` lookup, relative SQLite path and relative `DEFAULT_MEDIA_ROOT` to the repo root. **Data safety:** the real 644-file library lived in `apps/api/nexo.db` while `nexo.db` at the repo root was empty — before enabling anchoring the populated DB was backed up and copied to the root (`apps/api/nexo.db.bak` kept).
- `filename_parser.py` + `test_parser.py`: phone/camera/messenger/screen-recorder filenames (`VID_*`, `WhatsApp Video ...`, `Telegram Video (3)`, timestamp-only names) now parse as `UNKNOWN` with confidence 0.10 instead of becoming bogus movies; real titles (incl. `Video.Killed.The.Radio.Star`) still parse as movies. 10 regression tests added.
- `next.config.js`: added `outputFileTracingRoot` (silences multiple-lockfile warning); kept unconditional `output: 'standalone'` because the Dockerfile and existing builds rely on it.
- `test_library_api.py`: replaced fixed `sleep(0.3)` with terminal-status polling (was flaky under CPU load); added batch-identification route regression test.

### Skipped
- `apps/api/app/demo.py` hunk: that file is intentionally deleted in this tree (demo mode removed).
- `apps/web/lib/api.ts` / `lib/utils.ts` hunks: files already exist here with a richer, in-use implementation; the patch versions would have overwritten them.
## Gemini provider + live keys (2026-12-10)

- Added `apps/api/app/ai/providers/gemini.py`: real Google Gemini integration for LLM reasoning, frame vision and embeddings (REST API, structured JSON output, code-fence stripping, model fallback on 503/429/404).
- Factory now supports `AI_PROVIDER=gemini` for LLM/vision/embedding provider selection.
- `.env` corrected: `METADATA_PROVIDER=tmdb` (TMDB key verified live), `AI_PROVIDER=gemini` (was the invalid literal `Gemini API Key`, which crashed settings loading), `AI_MODEL=gemini-3.5-flash`.
- Live verification: `/api/metadata/status` -> provider `tmdb`/`Healthy`; `/api/metadata/search` -> real TMDB results (13 for "Inception"); Gemini `analyze` -> candidate 155 @ 0.99 confidence.
- Tests: 6 new Gemini provider tests (mocked transport + fallback); fixed cache-sensitive factory tests that broke once real keys were present. Full suite: **241 passed**.
## Anime / fansub bare-number episodes (2026-12-10) - nexo-anime-parser.patch

Files: `01.[@AnimeDubbed_1] Isekai Cheat Magician (720p).mkv`, `[SubsPlease] Frieren - 05.mkv`,
`Isekai Cheat Magician - 01.mkv` previously parsed as UNKNOWN @ 0.20.

### Changed
- `apps/api/app/media/parser/episode.py`: new `EpisodeParser.parse_bare_number_episode` handles
  leading bare numbers (`01 - Title`, `01.[Group] Series`), trailing bare numbers
  (`Series - 05`, `[Group] Series 05`) and strips `[Group]` / `(720p)` tags. Titles containing a
  4-digit year are never treated as anime episodes.
- `apps/api/app/media/parser/filename_parser.py`: `folder_context(folder_parts)` derives series and
  season from parent folders (nearest first, skipping generic folders like `Telegram Desktop`,
  `Downloads`); `parse()` gained `folder_parts=`. New anime branch returns EPISODE @ 0.80 (0.75 when
  the episode number is known but the series is only found in folders), flags `season_assumed` when
  season 1 is a guess, and returns UNKNOWN instead of guessing a movie when no series exists.
- `is_generic_filename` fix: digit-only titles (`300 (2006)`, `1917 (2019)`, `2012 (2009)`) are real
  movie titles again; only long digit runs / full dates count as timestamp junk.
- `apps/api/app/media/identification/engine.py`: passes folder parts from `relative_path` to the
  parser and caps automatically accepted scores at 0.86 when `season_assumed` (still above the bulk
  approve threshold, but requires the user to confirm season 1).
- `apps/api/tests/test_parser.py`: 14 new regression tests (anime names, episode title without a
  series, folder-derived series/season, numeric movie titles, years never treated as episodes).

### Verification
- Parser tests: 38 passed. Full backend suite: **255 passed**, 3 warnings.
- Rescan + batch identification run against the live library afterwards (see below).

### Extended anime-style patterns (same session)
After the first re-identification pass exposed more variants in the real library, the episode parser was
extended again (`episode.py` + `filename_parser.py`):
- Leading tags: `[S01-E01] Baki-Dou`, `[S01-E11] [Dual] Vermeil in Gold`, `[S1 E-01] New Saga`.
- Episode tag before the title: `S1E01 - Arcane`, `S02E01 - Wistoria: Wand and Sword`.
- Leading episode-only tag: `[E02] [480p] Second Prettiest Girl` -> EPISODE, season 1 assumed
  (`season_assumed` flag, score capped at 0.86).
- `S-1 ... Ep - 01` (Moriarty The Patriot), `S1 - 01` (Durarara!!) and `- Episode 07` forms.
- Bare-number release suffixes: `[SA] Busou Shoujo - 01 - 720p ...`, `AnimePahe_Hyakuemu_..._-_01_720p_Netflix`
  (underscores normalised before matching).
- The bracket forms are only treated as episodes when a season/episode marker is present; movie titles with
  a year (`300 (2006)`, `1917`, `2012`) are still MOVIE.

### Ingestion bug fixed
`LibraryIngestionService._ingest_movie` assigned `existing.genres = ...` on an already-persisted Movie,
which lazy-loaded the old collection outside async context and raised
`MissingGreenlet` (caught as a non-fatal auto-ingest error). The existing-movie query now eager-loads
`Movie.genres` with `selectinload`. Regression test: `apps/api/tests/test_ingestion_service.py`.

### Final rescan + batch identification (live library, root 1 = D:\Telegram Desktop)
- Scan: 594 files on disk (753 DB rows incl. 159 previously-missing rows).
- Identification re-run with the final parser; parser-vs-result parse fields now match on 594/594 files.
- `identification_results.media_type` over the 594 on-disk files:
  **EPISODE 510 | MOVIE 52 | UNKNOWN 32**.
- Auto-ingest after the final batch: 0 errors, 49 movies updated, 72 episodes created, 411 updated.
- Library tables: 49 movies, 47 series, 64 seasons, 479 episodes, 18 genres.
- Remaining 32 UNKNOWN are honest "no series anywhere in the path" cases: 12 Kabaneri episode-title-only
  files (`01 - Frightened Corpse` ...), 17 `[SO] [NN - <episode title>]` files, and 3 movies whose names
  carry no usable year/title (`Weathering with you`, `The garden of words`, `The.Best.of.Me.2014@RockersM`).
  They need a parent folder or manual match, not a guessed title.
- Tests: parser 53 passed; full backend suite **271 passed**, 3 warnings.
