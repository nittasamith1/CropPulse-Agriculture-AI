# CropPulse Local Installation Guide

## Prerequisites
- Python 3.11+ (tested on Python 3.13.1)
- Node.js 20+ (tested on Node v24.17.0 / npm 11.13.0)
- PostgreSQL 16+ with `pgvector` (or a Neon Lakebase Postgres branch)

## Setup Steps
1. **Python Environment**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. **Environment & Database Schema**
   ```powershell
   cp .env.example .env
   alembic upgrade head
   python -m backend.ai.rag.ingest
   ```
3. **Frontend Dependencies**
   ```bash
   npm --prefix frontend install
   ```
4. **Run Development Stack**
   - Backend: `.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --reload-dir backend --port 8000`
   - Frontend: `npm --prefix frontend run dev` (`http://localhost:5173`)
