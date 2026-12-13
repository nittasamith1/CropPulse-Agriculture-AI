# Contributing to CropPulse

## Development Standards
1. **Python & FastAPI (`backend/`, `ai_models/`):**
   - Use type hints, Pydantic v2 validation, and keep business logic in `backend/services/` / `backend/ai/`.
   - Never commit secrets or fabricate evaluation metrics.
2. **Database Schema & Migrations (`alembic/`):**
   - Always run schema migrations against `DATABASE_URL_UNPOOLED` (`.\.venv\Scripts\python.exe -m alembic upgrade head`).
   - Test migrations on a Neon development branch (`neon checkout dev --create`) before applying to `production`.
3. **Frontend (`frontend/`):**
   - Keep text plain, icon-supported, accessible, and responsive across mobile and desktop.
   - Verify TypeScript and production bundle with `npm --prefix frontend run build`.
4. **Verification Checklist Before Merging:**
   - `.\.venv\Scripts\python.exe -m pytest tests/ -v` passes with zero failures.
   - `npm --prefix frontend run build` succeeds with zero TypeScript errors.
