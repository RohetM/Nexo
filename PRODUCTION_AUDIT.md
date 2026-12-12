# NEXO Production Readiness Audit (Phase 1)

Audited commit `d52c22f` (main), 2026-12-12. No application code was modified.
Everything below was read in the source or measured by running it; items marked **(to confirm)** are inferred and need checking in Phase 2.

## 0. Measured baseline

| Check | Result |
|---|---|
| Backend tests (`pytest apps/api/tests`, SQLite) | **268 passed, 3 failed** |
| - `test_library_api::test_scan_api_flow` | Flaky: fails in the full run (status still `PENDING`), passes alone. Timing/ordering problem between tests. |
| - `test_local_whisper::test_local_whisper_transcribes_real_wav` | Needs to download a model from huggingface.co. Blocked by this sandbox's network, not necessarily a code bug. |
| - `test_scan_hardening::test_duplicate_detection_flags_later_copies` | Real failure on Linux/Python 3.13.18. Not investigated yet. DEVELOPMENT_STATUS.md reports it green on the author's Windows machine. |
| Frontend `tsc --noEmit` | Clean |
| Frontend `npm run build` | Clean, 16 routes |
| Frontend tests | **None exist** (no test runner in package.json, no test files) |
| CI | **None** (no `.github/`) |

Not yet run: Docker build/compose, PostgreSQL, Redis, Celery worker. Everything about PostgreSQL and Celery below is from reading code, not from running it.

## 1. Already production-grade (preserve, don't rewrite)

- **Organization engine**: planner, executor, rollback, recovery and a dedicated security module, with 8 test files including concurrency, rollback and security.
- **Streaming**: HTTP Range (200/206/416, suffix ranges), authorized against registered roots, subtitle delivery.
- **Scan hardening**: cooperative cancel, 10-file checkpoints, stale-scan supersession, content-fingerprint duplicate detection.
- **Metadata/AI provider layer**: TMDB client has timeout, retries and rate limiting. Gemini/OpenAI/local-Whisper providers raise honest errors, and provider failure degrades to warnings plus `NEEDS_REVIEW` rather than crashing. `mock` providers are rejected by `validate_configuration()`.
- **Review state machine** and confidence gating (0.88 auto-accept / 0.60 review).
- **Frontend Dockerfile**: multi-stage, standalone output, non-root user.
- **Config**: repo-anchored paths, secrets masked in `get_masked_settings()`.

## 2. Critical (cannot safely run in production)

| # | Finding | Evidence |
|---|---|---|
| C1 | **No authentication or authorization at all.** All 74 endpoints are public, including `DELETE /library/roots/{id}`, organization execute/rollback, AI jobs that spend API credits, and the secret scanner. No user model, no session, no roles. | Only `ai/providers/openai.py` matches an auth search; every router has no auth dependency (`router.py`). |
| C2 | **Anyone can expose arbitrary server filesystem.** `POST /library/roots` accepts any existing directory (`validate_media_root_path` only checks exists + is-dir). Once registered, the scanner indexes it and the streaming endpoint serves files from it, because streaming trusts "registered roots". Combined with C1 this is unauthenticated arbitrary-file read of anything the process can read. | `roots.py:14-37`, `media/security.py:16-23`, `library_browse.py:57-59`. |
| C3 | **Organization root is request-supplied and checked against a blocklist, not an allowlist.** `organization_root` comes from the plan request; `security.py` only rejects a short list of system prefixes (`/etc`, `/usr`, `/var`, `C:\Windows`...). `/home`, `/root`, `/mnt`, `/data` are not blocked. Whether it must sit inside a registered root **(to confirm)** in `planner.py`/`executor.py`. This is the file-moving surface, so it must be allowlist-only. | `organization.py:132`, `organization/security.py:23-45,180-195`. |
| C4 | **Celery job engine is non-functional.** `celery_app` declares no tasks and imports nothing. Job handlers are registered only `if isinstance(_engine, LocalJobEngine)`. In Celery mode `CeleryJobEngine.enqueue` sends `tasks.<job_type>`, which no worker defines. `docker-compose.yml` sets `JOB_ENGINE=celery`, so **every scan, identification and AI job would be queued and never run**. Also: job status, progress and events are not persisted in Celery mode (only `status`/`result`), and cancel is `revoke(terminate=True)` with no cooperative cancel. | `workers/celery_app.py`, `workers/engine.py:183-222`, `scans.py:54-56`, `docker-compose.yml:48,73`. |
| C5 | **Database schema is created by `create_all` at startup, and Alembic cannot build a fresh database.** The first migration (`a1c3d5e7f901`, `down_revision=None`) only adds a column, so there is no baseline. Running `alembic upgrade head` on empty PostgreSQL fails; running `create_all` on startup means migrations and models can silently drift. | `main.py:20-21`, `alembic/versions/*`. |
| C6 | **CORS allows all origins by default, in production too** (`CORS_ALLOW_ALL_ORIGINS: bool = True`; compose doesn't override it). | `config.py:42`, `main.py:104-110`. |
| C7 | **Compose is not deployable as-is**: hardcoded DB password `postgrespassword`; Postgres (5432), Redis (6379) and the API (8000) are published to the host; no TLS or reverse proxy; Redis has no password; API container runs as root with a bare single-process `uvicorn`; no healthchecks on backend/worker/frontend; Whisper model cache is not on a volume. | `docker-compose.yml`, `apps/api/Dockerfile`. |
| C8 | **Media storage architecture is undecided and the code assumes local disk.** A cloud server cannot read a user's PC/NAS. `DEFAULT_MEDIA_ROOT` still defaults to the author's `D:\Telegram Desktop`; compose mounts `./media`. This must be decided before infrastructure (see section 6). | `config.py:101`. |

## 3. High (important production functionality missing)

- **H1** `Settings.validate_configuration()` exists but is **never called at startup**. Bad config only surfaces at first use.
- **H2** Env var names don't match the PRD (`APP_SECRET_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, `FRONTEND_URL`, `BACKEND_URL`, `MEDIA_ROOTS`, SMTP_*, `STORAGE_ROOT`). Code uses a single `AI_API_KEY`. No secret-key setting exists. Needs a compatibility layer, not a rename.
- **H3** `/api/system/security/secrets` scans `.env` (with a hardcoded `d:/Nexo/.env` path) and returns findings to any caller. Should be admin-only or removed in production.
- **H4** Health: only a static `GET /api/health` returning "healthy". No `/health/live` and `/health/ready`; no DB/Redis/worker checks. (`/api/system/status` exists and was not audited yet.)
- **H5** No rate limiting, no request timeouts, no request-ID correlation, plain-text logging (not structured), no graceful job drain on shutdown.
- **H6** API is not versioned in the URL (`/api/...`; the code directory is `v1`). Changing it would break the frontend and the "preserve API contracts" rule, so I'd add `/api/v1` as an alias rather than move it.
- **H7** Frontend calls the API directly from the browser using `NEXT_PUBLIC_API_URL` with a `http://localhost:8000` fallback in **11 files** (the typed `lib/api.ts` client exists but pages bypass it). `NEXT_PUBLIC_*` is baked in at build time, so one image cannot serve different domains. The better design (same-origin `/api` through the proxy) is mostly supported by the existing rewrite.
- **H8** No user accounts, email, password reset, notifications, backups, restore scripts or alerting.
- **H9** No CI/CD, no frontend tests, no PostgreSQL test run. Every one of the 268 tests runs on SQLite, so PostgreSQL compatibility is unproven.
- **H10** Streaming large video through the Next.js rewrite proxy is a likely bottleneck **(to confirm)**; the reverse proxy should route `/api` directly to FastAPI.

## 4. Medium

- `requirements.txt` is unpinned (`>=`) and contains `pytest`/`pytest-asyncio` in the runtime image; `faster-whisper` + `av` + `build-essential` make the image heavy. No lockfile, so builds are not reproducible.
- No pagination review done yet on the 18 `library_browse` endpoints; N+1 and index coverage unaudited across 793 lines of models.
- `roots.py` list endpoint runs one aggregate query per root (N+1, small N in practice).
- Deprecated Starlette status constants (`422`, `416`) already warn.
- Single Uvicorn worker, no timeout/keep-alive tuning, no `--proxy-headers`/forwarded-allow-ips for running behind a proxy.
- Public APIs catalog service fetches a GitHub README at runtime; low value, adds an outbound dependency.
- Redis has persistence only via the default RDB; no `appendonly`.

## 5. Low

- Tracked junk in git: `apps/api/uvicorn.log`, `uvicorn.err`, `uv_err.txt`, `uv_out.txt`, `apps/web/next_err.txt`, `next_out.txt`, `tsconfig.tsbuildinfo`. I scanned these for common API-key patterns and found none, but they should be removed and ignored.
- `.env.example` defaults to `DEFAULT_MEDIA_ROOT=./demo-media` and `AI_PROVIDER=mock`, which `validate_configuration()` rejects as invalid.
- `docker-compose.yml` has the obsolete `version: '3.8'` key.
- `DEVELOPMENT_STATUS.md` contains local paths and machine details; fine for dev, not for a public repo.

## 6. Decisions I need from you before Phase 2

1. **Media access model** (the critical one). Options: (a) single-server with a mounted media directory or NAS share, which is the simplest and fits "personal/self-hosted"; (b) a NEXO Local Agent for multi-user cloud. My recommendation: **ship (a) first**, but design the scanner/organizer behind a storage interface and add an `agent` hook so (b) can follow without a rewrite. The agent is a separate product (its own auth, protocol, installer, updater) and shouldn't gate the first release.
2. **Database**: I recommend PostgreSQL for production (asyncpg is already a dependency, compose already uses it), SQLite kept for dev/tests. This needs a proper baseline Alembic migration (C5).
3. **Auth scope**: I recommend local accounts (argon2 hashing, short-lived access token + rotating refresh token in an httpOnly cookie, ADMIN/USER roles) with **public registration off by default** (admin creates users). That avoids needing SMTP to verify emails for a first release; SMTP then becomes optional for password reset and notifications.
4. **Deployment target**: Option A (single server, Docker Compose + Caddy for automatic HTTPS) is what I'd build and verify. Option B would be documented, not built.
5. **GitHub access**: this session can read the repo but **pushes are refused** (the Claude GitHub App isn't installed for the repo). I can do all the work locally and hand you a branch/patch, or you can install the app (https://github.com/apps/claude/installations/select_target) and I'll push a branch.
6. **"Deploy and verify"**: I have no server or domain, so I can verify the Docker Compose stack (build, start, restart, migrations, backup/restore) in this sandbox if Docker is permitted here, but **I cannot deploy to a public HTTPS domain**. I'll document that limit rather than claim it.

## 7. Proposed Phase 2 order (critical fixes first, smallest safe changes)

1. Fix baseline: the failing duplicate-detection test and the flaky scan test.
2. Auth + roles, applied as a router-level dependency so existing endpoint code isn't touched (C1).
3. Media roots: allowlist via `MEDIA_ROOTS` env; `POST /library/roots` restricted to ADMIN and to paths inside the allowlist; organization root must be inside a registered root (C2, C3).
4. Startup validation wired in; CORS restricted outside development (H1, C6).
5. Alembic baseline migration generated from current models, verified against empty PostgreSQL and the existing SQLite data; `create_all` removed from production startup (C5).
6. Real Celery tasks that wrap the existing handlers, persisted job state, cooperative cancel (C4).
7. Production Dockerfiles, Compose with Caddy, internal-only DB/Redis, secrets via env/files, healthchecks, `/health/live` + `/health/ready` (C7, H4).
8. Rate limiting, request IDs, structured logs; backups/restore scripts and a tested restore; CI; docs.
