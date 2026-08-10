# Nexo — Architecture & Subsystems

## 1. System Overview

Nexo is an AI-powered local media intelligence and library system. It turns unorganized local media directories into a Netflix-grade personal media library through progressive discovery, deterministic identification, multi-modal AI reasoning, human-in-the-loop review, and safe filesystem operations.

```
┌────────────────────────────────────────────────────────────────────────┐
│                               NEXO ARCHITECTURE                        │
└────────────────────────────────────────────────────────────────────────┘

 [Local Disk] ──▶ Scanner & Metadata Probe (Phase 2)
                         │
                         ▼
             Deterministic Parser & Scorer (Phase 3)
                         │
                         ▼
             External Metadata Provider & 2-Tier Cache (Phase 4)
                         │
                         ▼
             Progressive Multi-Modal AI Pipeline (Phase 5)
             [Subtitle OCR + Audio + Vision + Reasoner + Fusion]
                         │
                         ▼
             Human-in-the-Loop Review Subsystem (Phase 6)
             [Queue + State Machine + Optimistic Locking + Audit Log]
                         │
                         ▼
             Filesystem Organization & Rollback (Phase 7 - Next)
                         │
                         ▼
             Netflix-Style Media Library (Phase 8 - Future)
```

## 2. Implemented Subsystems

### Phase 1: Core Foundation & API
- FastAPI async application core, SQLite / PostgreSQL engine, Pydantic schemas.
- Local background job worker queue and SSE event streaming.
- Observability and system health telemetry.

### Phase 2: Media Discovery & Probe Subsystem
- Recursive and incremental directory scanner with SHA-256 chunked fingerprinting.
- Path traversal and security boundary protection (`is_safe_subpath`).
- FFprobe technical metadata extraction.

### Phase 3: Deterministic Identification & Confidence Engine
- Tokenized filename parser and movie vs. TV classification.
- Explainable confidence scoring heuristics.

### Phase 4: Metadata Provider & Resilient Caching Subsystem
- TMDB API provider and Mock Provider with exponential backoff & rate-limiting.
- Two-tier caching (In-Memory + Database `MediaMetadataCache`).

### Phase 5: Progressive AI Multi-Modal Intelligence
- Subtitle dialogue extraction, audio speech-to-text, keyframe sampling & OCR.
- Candidate-aware LLM reasoning with hallucination protection.
- Evidence fusion engine with explainable weights.

### Phase 6: Human-in-the-Loop Review & Decision Subsystem
- `ReviewStateMachine`: `NEEDS_REVIEW`, `APPROVED`, `REJECTED`, `DEFERRED`.
- Optimistic concurrency control via version checking (HTTP 409 Conflict).
- Multi-modal contradiction detection (runtime mismatch & competing candidates).
- Append-only immutable decision audit log (`ReviewDecision`).
- Full Next.js review queue dashboard and detailed inspection UI with keyboard shortcuts.
