# Nexo Developer & Setup Guide

This guide covers getting started with Nexo for local development, testing, and production deployment.

---

## 🚀 Quick Start (Zero-Setup Mode)

Nexo is configured to run out-of-the-box in zero-setup offline mode using **SQLite**, **in-process async jobs**, and **Mock Metadata/AI Providers** — no external accounts, Redis, or API keys required.

### 1. Clone Repository & Setup Backend
```bash
# Clone
git clone https://github.com/your-username/nexo.git
cd nexo

# Create virtual environment
python -m venv .venv
source .venv/bin/activate   # On Windows: .venv\Scripts\activate

# Install backend dependencies
pip install -r apps/api/requirements.txt
```

### 2. Setup Frontend
```bash
cd apps/web
npm install
cd ../..
```

### 3. Run Development Servers
```bash
# Terminal 1: Backend API (FastAPI)
cd apps/api
uvicorn app.main:app --reload --port 8000

# Terminal 2: Web Interface (Next.js)
cd apps/web
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser!

---

## 🧪 Testing & Validation

### Backend Test Suite
```bash
# Run all 190+ unit and integration tests
.venv/bin/pytest apps/api/tests -v
# On Windows:
.venv\Scripts\pytest apps/api/tests -v
```

### Frontend Typecheck & Production Build
```bash
cd apps/web

# TypeScript validation
npx tsc --noEmit

# Production Next.js build
npm run build
```

---



---

## ⚙️ Production Configuration

To deploy Nexo in production with PostgreSQL, Redis, and real TMDB/AI APIs:

1. Copy `.env.example` to `.env`.
2. Configure:
   ```env
   ENVIRONMENT=production
   DATABASE_URL=postgresql+asyncpg://user:password@postgres:5432/nexo
   REDIS_URL=redis://redis:6379/0
   JOB_ENGINE=celery
   METADATA_PROVIDER=tmdb
   TMDB_API_KEY=your_tmdb_api_key
   AI_PROVIDER=openai
   AI_API_KEY=your_openai_api_key
   ```
