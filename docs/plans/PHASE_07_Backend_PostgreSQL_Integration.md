# Phase 7 — Backend Development & PostgreSQL Integration

**Goal:** Unify all four AI pillars inside a clean, well-validated **FastAPI + SQLAlchemy + PostgreSQL + pgvector** backend with JWT authentication, image/file validation, and persistent diagnosis/chat history.

---

## 1. Objectives
1. Replace MongoDB/Motor/GridFS with **PostgreSQL + SQLAlchemy 2.0 + pgvector** (including Alembic or schema initialization).
2. Implement clean ORM models and Pydantic v2 schemas for users, disease predictions, risk assessments, chat sessions, and RAG knowledge chunks.
3. Build and standardize FastAPI REST API routers for every core feature.
4. Ensure robust request validation, structured error handling, rate limiting, and clean image storage for uploaded leaves and Grad-CAM overlays.

---

## 2. Database Schema (PostgreSQL + pgvector)

| Table | Purpose & Key Columns |
| :--- | :--- |
| `users` | `id`, `full_name`, `email` (unique), `hashed_password`, `role`, `created_at` |
| `disease_predictions` | `id`, `user_id` (FK), `crop_selected`, `predicted_class`, `display_name`, `confidence`, `status` (`DISEASE_DETECTED`/`HEALTHY`/`UNCERTAIN`), `top_3_json`, `image_path`, `gradcam_path`, `created_at` |
| `risk_assessments` | `id`, `user_id` (FK), `crop_type`, `temperature`, `humidity`, `rainfall`, `soil_ph`, `crop_growth_stage`, `risk_level` (`Low`/`Medium`/`High`), `probabilities_json`, `factors_json`, `created_at` |
| `chat_sessions` | `id`, `user_id` (FK), `title`, `linked_prediction_id` (nullable FK), `created_at` |
| `chat_messages` | `id`, `session_id` (FK), `sender` (`farmer`/`assistant`), `message_text`, `detected_intent`, `citations_json`, `created_at` |
| `knowledge_chunks` | `id`, `source_title`, `institution`, `crop`, `page_number`, `chunk_text`, `embedding` (`VECTOR(384)`), `content_hash` |

---

## 3. FastAPI API Endpoints

| Router | Endpoints | Description |
| :--- | :--- | :--- |
| `/api/auth` | `POST /register`, `POST /login`, `GET /me` | JWT authentication & user profile |
| `/api/disease` | `POST /predict`, `GET /{id}` | Image validation, DL inference, Grad-CAM generation, DB save |
| `/api/risk` | `POST /predict` | ML disease risk prediction (`Low`/`Medium`/`High`) + factors |
| `/api/nlp` | `POST /intent` | Farmer query intent classification (5 intents + confidence) |
| `/api/assistant` | `POST /chat`, `GET /sessions`, `GET /sessions/{id}` | RAG retrieval + Gemini grounded response + context follow-up |
| `/api/history` | `GET /predictions`, `GET /risk`, `GET /report/{id}` | Diagnosis & risk history + simple printable/PDF diagnosis report |
| `/api/health` | `GET /health` | DB connectivity, model readiness, and service health check |

---

## 4. Detailed Tasks
1. **Database Layer (`backend/db/`):**
   - Configure SQLAlchemy engine & session dependency (`get_db`), enable `CREATE EXTENSION IF NOT EXISTS vector`, and define all ORM models.
2. **File/Image Storage (`backend/services/storage_service.py`):**
   - Store validated uploaded leaf images and Grad-CAM PNGs safely on managed disk/object storage with UUID filenames and clean `/api/files/...` retrieval (replacing GridFS).
3. **Service & Router Integration (`backend/services/`, `backend/routers/`):**
   - Wire ML Risk, DL Disease + Grad-CAM, NLP Intent, and RAG + Gemini Assistant services cleanly into FastAPI routers.
   - Ensure `lifespan` loads ML/DL/NLP/Embedding models once cleanly on startup with graceful fallback reporting in `/api/health`.
4. **Validation & Security:**
   - Maintain JWT auth middleware, bcrypt password hashing, CORS configuration, and rate limiting (`slowapi`), especially on `/api/assistant/chat` and `/api/disease/predict`.

---

## 5. Deliverable & Exit Criteria
- Complete FastAPI backend running cleanly against PostgreSQL + `pgvector` with zero MongoDB dependencies remaining.
- OpenAPI documentation (`/api/docs`) accurately describing all endpoints and schemas.
- All endpoints verified via FastAPI `TestClient` / `httpx.AsyncClient`.
