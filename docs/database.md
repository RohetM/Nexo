# Nexo Database Architecture & Schema

Nexo uses **SQLAlchemy 2.0 Async** with full compatibility for:
* **SQLite (`sqlite+aiosqlite`)**: Default zero-setup local development and offline mode.
* **PostgreSQL (`postgresql+asyncpg`)**: Production high-throughput multi-worker deployment.

---

## Entity Relationship Overview

```mermaid
erDiagram
    MediaRoot ||--o{ MediaFile : discovers
    MediaFile ||--o| Movie : represents
    MediaFile ||--o| Episode : represents
    MediaFile ||--o{ IdentificationResult : identifies
    MediaFile ||--o| ReviewItem : reviews
    MediaFile ||--o{ OrganizationPlanItem : plans

    Series ||--o{ Season : contains
    Season ||--o{ Episode : contains

    Movie }o--o{ Genre : categorizes
    Series }o--o{ Genre : categorizes

    ReviewItem ||--o{ ReviewDecision : records

    OrganizationPlan ||--o{ OrganizationPlanItem : contains
    OrganizationPlanItem ||--o{ OrgOperation : audits

    Movie ||--o{ WatchHistory : tracks
    Episode ||--o{ WatchHistory : tracks
```

---

## Core Schema Definitions

### 1. Media Storage & File System
* **`media_roots`**: Registered local filesystem directory boundaries.
* **`media_files`**: Discovered media files with technical probe data (video/audio codecs, container, resolution, bitrate, frame rate, duration, subtitle languages, file size, SHA-256 fingerprint, scan status).

### 2. Presentation & Library Entities
* **`movies`**: Identified movie records with TMDB references, release date, runtime, poster/backdrop artwork, and watch progress.
* **`series`**: TV Series parent records.
* **`seasons`**: Season hierarchies.
* **`episodes`**: Episode records linked to media files and seasons.
* **`genres`**: Canonical genre dictionary mapped via `movie_genres` and `series_genres`.

### 3. Intelligence & Review Pipeline
* **`identification_results`**: Identification attempts with method (`deterministic`, `ai_multimodal`), confidence score (0.00–1.00), and explainable evidence signals.
* **`review_items`**: Ambiguous or conflicting files pending human verification with candidate snapshots and optimistic locking version counters.
* **`review_decisions`**: Immutable audit logs of human approval, overrides, or rejections.

### 4. Organization & Execution
* **`organization_plans`**: Read-only plans with user-configured templates, collision policies, and execution statuses.
* **`organization_plan_items`**: Individual source-to-destination move/rename operations.
* **`organization_operations`**: Audit trails recording pre-move fingerprints, post-move verified fingerprints, rollback viability, and crash recovery flags.

### 5. Watch State & Discovery
* **`watch_history`**: Append-only audit table recording watched timestamps and playback milestones for the "Recently Watched" feed.

---

## Indexing & Performance Strategy
* `media_files(fingerprint)`: Fast deduplication and content validation.
* `media_files(scan_status)`: Fast queue filtering.
* `movies(vote_average, id)`: Fast top-rated browse ordering.
* `series(vote_average, id)`: Fast series browse ordering.
* `episodes(season_id, episode_number)`: Deterministic episode sorting.
* `watch_history(entity_type, entity_id, watched_at)`: Rapid history aggregation.
