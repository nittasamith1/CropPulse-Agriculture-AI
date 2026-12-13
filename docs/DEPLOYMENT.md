# CropPulse Deployment Guide

## Live Production URLs
- **Frontend (Vercel):** `https://crop-pulse-agriculture-ai.vercel.app`
- **Backend API (Render):** `https://croppulse-agriculture-ai.onrender.com` (Docs: `/api/docs`, Health: `/api/health`)

## 1. Database (Neon Lakebase Postgres + pgvector)
1. Provision a Neon project (`neon init` / `neon deploy`) to obtain both `DATABASE_URL` (pooled) and `DATABASE_URL_UNPOOLED` (direct).
2. Run schema migrations and knowledge ingestion against the direct connection:
   ```bash
   .\.venv\Scripts\python.exe -m alembic upgrade head
   .\.venv\Scripts\python.exe -m backend.ai.rag.ingest
   ```

## 2. Backend on Render (`render.yaml`)
- Build Command: `pip install -r requirements.txt`
- Start Command: `alembic upgrade head && uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
- Required Env Vars on Render Dashboard:
  - `DATABASE_URL` (Neon pooled `-pooler` connection string)
  - `DATABASE_URL_UNPOOLED` (Neon direct connection string for Alembic)
  - `SECRET_KEY` (64+ char random key)
  - `FRONTEND_URL=https://crop-pulse-agriculture-ai.vercel.app`
  - `ALLOWED_ORIGINS=https://crop-pulse-agriculture-ai.vercel.app,https://croppulse.vercel.app`
  - `GEMINI_API_KEY` (optional, for generative assistant answers)

## 3. Frontend on Vercel (`vercel.json`)
- Build Command: `npm --prefix frontend install && npm --prefix frontend run build`
- Output Directory: `frontend/dist`
- Production API URL (`frontend/.env.production`): `VITE_API_BASE_URL=https://croppulse-agriculture-ai.onrender.com` (direct browser -> Render calls with CORS enabled, avoiding Vercel proxy timeout on Render cold starts), plus SPA fallback `/(.*) -> /index.html`.

## 4. Local Containers (`docker-compose.yml`)
```bash
docker compose up --build
```
Starts `pgvector/pgvector:pg16`, the FastAPI backend (`:8000`), and the Nginx React SPA (`:3000`).
