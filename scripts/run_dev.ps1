# CropPulse Development Launcher for Windows PowerShell
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $RepoRoot

Write-Host "========================================================" -ForegroundColor Green
Write-Host "  Starting CropPulse - AI Crop Health Platform" -ForegroundColor Green
Write-Host "========================================================" -ForegroundColor Green

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "[ERROR] Virtual environment .venv not found in $RepoRoot." -ForegroundColor Red
    exit 1
}

Write-Host "[1/2] Launching FastAPI Backend on http://localhost:8000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "& { Set-Location '$RepoRoot'; .\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --reload-dir backend --port 8000 }"

Write-Host "[2/2] Launching Vite React Frontend on http://localhost:5173 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "& { Set-Location '$RepoRoot'; npm --prefix frontend run dev }"

Write-Host ""
Write-Host "========================================================" -ForegroundColor Green
Write-Host "  Services are starting!" -ForegroundColor Green
Write-Host "  * Web Application:  http://localhost:5173" -ForegroundColor Yellow
Write-Host "  * Interactive Docs: http://localhost:8000/api/docs" -ForegroundColor Yellow
Write-Host "  * Health Check:     http://localhost:8000/api/health" -ForegroundColor Yellow
Write-Host "========================================================" -ForegroundColor Green
