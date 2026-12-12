@echo off
REM =====================================================================
REM Nexo — one-command startup script (Windows first-class)
REM Starts the FastAPI backend (port 8000) and the Next.js frontend (port 3000).
REM Requires: Python venv (.venv), pip install -r apps/api/requirements.txt, npm install (apps/web)
REM FFmpeg/ffprobe must be on PATH for real media probing / frame & audio extraction
REM (winget install ffmpeg, or download static builds and add to PATH).
REM For local offline speech-to-text: pip install faster-whisper and run
REM   python apps/api/scripts/download_whisper_model.py
REM =====================================================================
setlocal
cd /d "%~dp0"

echo [1/3] Checking Python virtual environment...
if not exist ".venv\Scripts\python.exe" (
    echo .venv not found. Creating and installing: python -m venv .venv
    echo        .\.venv\Scripts\activate
    echo        pip install -r apps/api/requirements.txt
    exit /b 1
)

echo [2/3] Starting Nexo API on http://localhost:8000 ...
start "Nexo API" cmd /c ".venv\Scripts\python -m uvicorn app.main:app --app-dir apps/api --port 8000"
if errorlevel 1 (
    echo Failed to start API
    exit /b 1
)

echo [3/3] Starting Nexo Web UI on http://localhost:3000 ...
start "Nexo Web" cmd /c "npm run dev --prefix apps/web"

echo.
echo Nexo is starting. Open http://localhost:3000 in your browser.
echo The API is available at http://localhost:8000.
endlocal
