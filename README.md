<div align="center">

# 🎬 NEXO
### AI-Powered Local Media Intelligence & Streaming Library

Turn messy local video folders into an organized, searchable, Netflix-style streaming library with deterministic parsing, multimodal AI reasoning, explainable confidence scoring, and safe human-in-the-loop file organization.

[![Backend Tests](https://img.shields.io/badge/Backend%20Tests-192%20passing-emerald?style=flat-square)](https://github.com)
[![TypeScript](https://img.shields.io/badge/TypeScript-0%20errors-blue?style=flat-square)](https://github.com)
[![Next.js 15](https://img.shields.io/badge/Next.js-15.5.x-black?style=flat-square)](https://nextjs.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115.x-009688?style=flat-square)](https://fastapi.tiangolo.com)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776ab?style=flat-square)](https://python.org)

</div>

---

## 🌟 The Nexo Pipeline

```text
LOCAL FILES
    ↓
SMART SCANNER (Recursive discovery + SHA-256 fingerprinting)
    ↓
DETERMINISTIC IDENTIFICATION (Filename parser + resolution/codec probing)
    ↓
METADATA ENRICHMENT (TMDB integration + 7-day multi-tier caching)
    ↓
MULTIMODAL AI VERIFICATION (Speech-to-text + frame sampling for ambiguous media)
    ↓
HUMAN REVIEW QUEUE (Optimistic locking + explainable evidence signals)
    ↓
SAFE FILE ORGANIZATION (Atomic CAS plan locking + cross-filesystem verification + rollback)
    ↓
NETFLIX-STYLE STREAMING BROWSER (Hero banners, continue watching, watch history, search)
```

---

## 🛡️ Core Safety Invariants

Nexo is built with a **zero-data-loss architecture**. The filesystem organization subsystem strictly enforces four inviolable guarantees:

1. **`NO APPROVAL → NO ORGANIZATION`**: Files in `SCANNED` or `NEEDS_REVIEW` states are never touched. Only explicitly `APPROVED` media enters the organization planner.
2. **`NO VALID PLAN → NO EXECUTION`**: All actions are planned upfront in a dry-runnable, read-only plan. Users must explicitly confirm execution (`confirmed=True`).
3. **`NO VERIFIED DESTINATION → NO SOURCE DELETION`**: Cross-filesystem operations execute `copy` → `verify destination SHA-256 fingerprint` → only then `unlink` source.
4. **`CHANGED DESTINATION → NO AUTOMATIC ROLLBACK`**: If a destination file was modified after organization, rollback safely aborts to protect new user changes.

---

## ✨ Features

* **Cinematic Netflix-Style Library**: Responsive discovery dashboard with full-width backdrop heroes, horizontal snap carousels, and dark glassmorphic styling.
* **Smart Catalog & Filters**: Filter movies and TV shows by genre, year, resolution, and watch state with deterministic ordering.
* **Watch Progress Tracking**: Automatic in-progress tracking (`Continue Watching`) and completed playback milestones (`Recently Watched`).
* **Instant Search**: Debounced database search across titles, series, and episodes with `/` keyboard shortcut.
* **Multimodal AI Reasoning**: Analyzes ambiguous media using Whisper subtitle extraction, video keyframe sampling, and candidate corroboration.
* **Crash Recovery Service**: Detects interrupted operations after process crashes without ever performing destructive automatic moves.
* **Zero-Setup Offline Mode**: Defaults to SQLite and offline Mock metadata providers so you can run the entire platform locally in seconds.

---

## 🚀 Quick Start (Zero-Setup)

### 1. Backend Setup
```bash
# Create virtual environment
python -m venv .venv
source .venv/bin/activate   # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r apps/api/requirements.txt
```

### 2. Frontend Setup
```bash
cd apps/web
npm install
cd ../..
```

### 3. Seed Demo Environment
```bash
# Seed realistic demo media fixtures and database records
$env:PYTHONPATH="apps/api"; .venv\Scripts\python -m app.demo --seed
# On Linux/macOS:
PYTHONPATH=apps/api .venv/bin/python -m app.demo --seed
```

### 4. Start Development Servers
```bash
# Terminal 1: Backend API
cd apps/api
uvicorn app.main:app --reload --port 8000

# Terminal 2: Web Frontend
cd apps/web
npm run dev
```

Open **[http://localhost:3000](http://localhost:3000)** in your browser!

---

## 🧪 Testing

```bash
# Run complete backend test suite (192+ tests)
.venv/bin/pytest apps/api/tests -v
# On Windows:
.venv\Scripts\pytest apps/api/tests -v

# Run frontend TypeScript typecheck
cd apps/web && npx tsc --noEmit

# Run production build
cd apps/web && npm run build
```

---

## 📂 Repository Structure

```text
nexo/
├── apps/
│   ├── api/                     # FastAPI Backend
│   │   ├── app/
│   │   │   ├── api/v1/          # REST Endpoints (12 Subsystems)
│   │   │   ├── core/            # Configuration, Logging, Database
│   │   │   ├── models/          # SQLAlchemy 2.0 Async Models
│   │   │   ├── schemas/         # Pydantic v2 Request/Response Schemas
│   │   │   ├── organization/    # Planner, Executor, Rollback, Recovery
│   │   │   ├── services/        # Metadata & AI Pipeline Services
│   │   │   └── demo.py          # Demo Environment & Fixture Generator
│   │   └── tests/               # 192+ Automated Tests
│   │
│   └── web/                     # Next.js 15 Web Application
│       ├── app/                 # App Router (Home, Movies, Series, Search, Reviews, Org)
│       ├── components/          # Shared & Media Components (MediaCard, Carousel, Hero)
│       └── types/               # TypeScript Definitions
│
├── docs/                        # Complete Engineering Documentation
│   ├── api.md                   # REST API Specification
│   ├── database.md              # Database Models & ER Diagram
│   ├── file-organization.md     # Safety Invariants & Execution Engine
│   └── development.md           # Developer & Production Deployment Guide
│
└── demo-media/                  # Generated Local Media Fixtures
```

---

## 📊 Phase Implementation Status

| Phase | Subsystem | Status |
|---|---|:---:|
| **Phase 1** | Project Setup & System Foundation | ✅ **Complete** |
| **Phase 2** | Media Scanner, Probe & Deterministic Parsing | ✅ **Complete** |
| **Phase 3** | TMDB Integration & Multi-Tier Caching | ✅ **Complete** |
| **Phase 4** | Multimodal AI Verification Pipeline | ✅ **Complete** |
| **Phase 5** | Confidence Scoring & Safety Gates | ✅ **Complete** |
| **Phase 6** | Human-in-the-Loop Review System | ✅ **Complete** |
| **Phase 7** | Safe File Organization & Rollback Engine | ✅ **Complete** |
| **Phase 8** | Netflix-Style Media Library Experience | ✅ **Complete** |
| **Phase 9** | Production Hardening, Demo & Docs | ✅ **Complete** |

---

## 📄 License

MIT License. Designed and built with production-grade engineering principles.
