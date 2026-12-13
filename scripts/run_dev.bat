@echo off
TITLE CropPulse Development Launcher
PUSHD "%~dp0.."

IF NOT EXIST ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment .venv not found.
    pause
    POPD
    exit /b 1
)

echo [1/2] Launching FastAPI Backend on http://localhost:8000 ...
start "CropPulse - Backend API (Port 8000)" cmd /k ".venv\Scripts\python.exe -m uvicorn backend.main:app --reload --reload-dir backend --port 8000"

echo [2/2] Launching Vite React Frontend on http://localhost:5173 ...
start "CropPulse - React Frontend (Port 5173)" cmd /k "npm --prefix frontend run dev"

echo.
echo ========================================================
echo   Services are running!
echo   * Web Application:  http://localhost:5173
echo   * Interactive Docs: http://localhost:8000/api/docs
echo   * Health Endpoint:  http://localhost:8000/api/health
echo ========================================================
POPD
pause >nul
