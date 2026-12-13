# Phase 9 — Testing, Dockerization, Deployment & Final Documentation

**Goal:** Rigorously test the complete CropPulse system, containerize backend/frontend/PostgreSQL+pgvector with Docker, deploy to Render & Vercel, and finalize verified documentation.

---

## 1. Objectives
1. Implement comprehensive automated tests using **Pytest** (unit, API integration, model inference, RAG retrieval, and end-to-end flows).
2. Configure **Docker** & `docker-compose.yml` (Backend + React Frontend + `pgvector/pgvector:pg16` database).
3. Update deployment configs for **Render** (Backend + Managed Postgres/pgvector) and **Vercel** (React Frontend), plus CI/CD in `.github/workflows/ci-cd.yml`.
4. Update `README.md` and `docs/` (`API.md`, `ARCHITECTURE.md`, `DEPLOYMENT.md`, `INSTALL.md`) using **only experimentally observed metrics and verified test results**.

---

## 2. Testing Strategy (`tests/`)

| Test Suite | Coverage |
| :--- | :--- |
| `tests/test_auth.py` | Registration, login, JWT verification, protected routes |
| `tests/test_risk_model.py` | ML risk pipeline loading, schema checks, `Low`/`Medium`/`High` outputs |
| `tests/test_disease_pipeline.py` | EfficientNet-B0 inference, Grad-CAM generation, confidence gating (`< 0.65` -> `UNCERTAIN`), blur/corrupt image rejection |
| `tests/test_nlp_intent.py` | TF-IDF + Logistic Regression 5-intent classification & edge cases |
| `tests/test_rag_assistant.py` | Chunk retrieval from pgvector, Gemini mocking/integration, citation & guardrail checks |
| `tests/test_api_integration.py` | End-to-end FastAPI + PostgreSQL flows: Auth -> Leaf Upload -> History -> Assistant Follow-up |

---

## 3. Detailed Tasks
1. **Pytest Verification:**
   - Run full `pytest` suite and verify 100% pass rate with zero skipped/relaxed assertions on critical AI safety paths.
2. **Docker Configuration:**
   - Update `Dockerfile.backend` (Python 3.12 + PyTorch CPU + system deps).
   - Update `Dockerfile.frontend` (multi-stage Node build -> Nginx serving React SPA).
   - Update `docker-compose.yml` to run `postgres` (`pgvector/pgvector:pg16`), `backend`, and `frontend` with healthchecks and persistent volumes.
3. **Cloud Deployment Setup:**
   - Configure `render.yaml` and `vercel.json` (with SPA rewrites and API base URL env vars).
   - Update `.github/workflows/ci-cd.yml` to run Pytest, TypeScript/Vite build check, and deployment hooks.
4. **Documentation & Truthfulness Audit:**
   - Rewrite `README.md` and `docs/` to match the 4-pillar architecture.
   - Include only actually measured accuracy, precision/recall/F1, latency, and pytest pass counts.

---

## 4. Deliverable & Exit Criteria
- Passing automated test suite (`pytest`) and frontend production build (`npm run build`).
- Working `docker-compose up --build` local stack with PostgreSQL + pgvector.
- Updated `README.md`, `docs/`, `render.yaml`, and `vercel.json` ready for live production deployment.
