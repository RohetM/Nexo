# Nexo — Metadata Subsystem & Caching Architecture

## 1. Overview

The Nexo metadata layer is designed as a decoupled, resilient subsystem that abstracts external movie/TV metadata providers (TMDB, Mock provider, and future providers) behind a uniform `MetadataService` and two-tier caching engine.

```text
                         ┌─────────────────────┐
                         │ IdentificationEngine│
                         └──────────┬──────────┘
                                    │
                                    ▼
                         ┌─────────────────────┐
                         │ MetadataService     │
                         └──────────┬──────────┘
                                    │
                       ┌────────────┴────────────┐
                       ▼                         ▼
              ┌────────────────┐        ┌────────────────┐
              │ Local Cache     │        │ Provider       │
              │ (SQLite / PgSQL)│        │ Selection      │
              └────────────────┘        └───────┬────────┘
                                                │
                                  ┌─────────────┼─────────────┐
                                  ▼             ▼             ▼
                               TMDB          Mock          Future...
```

---

## 2. Modes of Operation

### Zero-Setup Mode (Default)
- **Configuration**: `METADATA_PROVIDER=mock`
- **Behavior**: No API key or internet access required. Returns high-quality curated metadata for popular movies and TV series (`Breaking Bad`, `The Dark Knight`, `Inception`, `Stranger Things`, `Interstellar`, `Pulp Fiction`) with poster paths, backdrops, cast, genres, seasons, and episodes.

### Production TMDB Mode
- **Configuration**:
  ```env
  METADATA_PROVIDER=tmdb
  TMDB_API_KEY=your_tmdb_api_key_here
  TMDB_LANGUAGE=en-US
  TMDB_TIMEOUT_SECONDS=8.0
  TMDB_MAX_RETRIES=3
  ```
- **Behavior**: Connects to the official TheMovieDatabase (TMDB) API v3. Normalizes external entities into Nexo internal domain models (`MovieMetadata`, `SeriesMetadata`, `SeasonMetadata`, `EpisodeMetadata`).

---

## 3. Caching & TTL Strategy

To prevent redundant network requests and avoid API rate limits, all searches and entity lookups are cached in the `media_metadata_cache` table.

| Entity Type | Cache Key Format | Default TTL |
| :--- | :--- | :--- |
| Search Results | `search_movies:{query}:{year}` | 24 Hours (1 Day) |
| Movie Details | `movie:{tmdb_id}` | 7 Days |
| TV Series Details | `series:{tmdb_id}` | 7 Days |
| Season Catalog | `season:{series_id}:{season_num}` | 7 Days |
| Episode Details | `episode:{series_id}:{season_num}:{ep_num}` | 7 Days |

### Cache-First & Stale-While-Revalidate
1. **Cache Lookup**: The service checks for valid cached metadata before initiating an external request.
2. **Offline / Resilience Fallback**: If an external provider experiences transient downtime, timeouts, or rate limits, the system safely falls back to expired cached data without interrupting the user experience.

---

## 4. Rate Limiting & Transient Retries

The TMDB client (`TMDBProvider`) implements:
- **Concurrency Limiting**: Semaphore-bounded concurrent requests (maximum 5 parallel requests).
- **Exponential Backoff**: Transient errors (`HTTP 429 Too Many Requests`, `HTTP 500/502/503/504`, network timeouts) are automatically retried with exponential backoff (0.5s → 1.0s → 2.0s).
- **Deterministic Failure**: Permanent errors (`HTTP 401 Unauthorized`, `HTTP 403 Forbidden`, `HTTP 404 Not Found`) fail fast without unnecessary retries.

---

## 5. Normalized Error Handling

All provider exceptions are normalized into domain-specific exceptions:
- `MetadataProviderTimeout`
- `MetadataProviderRateLimited`
- `MetadataProviderAuthenticationError`
- `MetadataProviderUnavailable`
- `MetadataNotFound`

The API layer translates these into sanitized HTTP status codes (`404`, `502`) without leaking external credentials.
