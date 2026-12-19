<div align="center">

# CropPulse — AI-Powered Crop Health & Farmer Intelligence Platform

**Reliable, Explainable & Evidence-Grounded Agricultural Decision Support**

[![CI/CD Pipeline](https://github.com/nittasamith1/CropPulse-Agriculture-AI/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/nittasamith1/CropPulse-Agriculture-AI/actions/workflows/ci-cd.yml)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-MobileNetV2%20%2B%20Grad--CAM-EE4C2C?logo=pytorch&logoColor=white)
![React](https://img.shields.io/badge/React-18%20%2B%20TypeScript-61DAFB?logo=react&logoColor=111111)
![PostgreSQL](https://img.shields.io/badge/Neon%20Postgres-pgvector%20HNSW-4169E1?logo=postgresql&logoColor=white)
![Tests](https://img.shields.io/badge/Pytest-95%20Passing-22C55E)

[Live Web App (Vercel)](https://crop-pulse-agriculture-ai.vercel.app/) · [Live API Docs (Render)](https://croppulse-agriculture-ai.onrender.com/api/docs) · [Architecture](docs/ARCHITECTURE.md) · [API Reference](docs/API.md) · [Deployment Guide](docs/DEPLOYMENT.md)

</div>

---

## Executive Summary

**CropPulse** is an end-to-end, production-deployed AI/ML and full-stack platform designed to help farmers identify crop leaf diseases, assess weather-driven outbreak risk, and receive plain-language, source-grounded agricultural guidance.

Rather than optimizing for vanity benchmark scores on clean lab datasets, CropPulse is engineered around **real-world prediction reliability, uncertainty calibration, low-memory cloud resilience, and hallucination prevention**:
- **Never presents uncertain AI outputs as confirmed diagnoses:** Multi-layer quality gates (resolution, Laplacian blur, HSV foliage ratio, crop-scoped logit masking, top-2 probability margin, entropy, and calibrated confidence thresholds) safely route ambiguous inputs to `UNCERTAIN` with actionable re-capture guidance.
- **Dual-backend Hybrid RAG + LLM Guardrails:** Grounds Gemini responses in **39** indexed chunks across **8** university & ICAR agricultural extension publications (`pgvector` HNSW in PostgreSQL with an automatic ~1 MB TF-IDF cosine fallback under memory-constrained cloud runtimes), bounded timeouts, and deterministic extractive fallback.
- **Cloud-Native Persistence & Cold-Start Resilience:** Separates pooled runtime vs. direct DDL Neon Postgres engines (`SQLAlchemy 2.0` + `Alembic`), mirrors uploaded images into `StoredFileORM` blobs so media survives ephemeral container restarts, and auto-recovers from free-tier Render cold boots via app-level pre-warming and progressive retries.

---

## System Architecture

```mermaid
flowchart LR
    U["Farmer Browser / Mobile<br/>(React 18 + TypeScript + Tailwind)"] -->|HTTPS + JWT + Pre-Warm| API["FastAPI Modular Monolith<br/>(SlowAPI + CORS + Timing Middleware)"]

    API -->|"Image + Crop Hint"| DL["PyTorch Vision Service<br/>Restoration + 4-View TTA + Grad-CAM"]
    API -->|"Location / Weather"| WX["Open-Meteo + IP Geolocation<br/>Automated Weather Adapter"]
    WX --> ML["Tabular Risk Engine<br/>Calibrated Random Forest (sklearn)"]
    API -->|"Farmer Query"| NLP["Intent Router (~3 ms)<br/>TF-IDF (1-2 n-gram) + Logistic Regression"]
    NLP --> RAG["Hybrid RAG Retriever<br/>pgvector HNSW / Local TF-IDF Fallback"]
    RAG --> LLM["Gemini LLM Service<br/>google-genai (10s Timeout + Extractive Fallback)"]

    API <-->|"Pooled Runtime (SQLAlchemy 2.0)"| DB[("Neon Lakebase PostgreSQL<br/>Users, Predictions, Risk, Chat, StoredFileORM, pgvector")]
    AL["Alembic & Ingestion CLI"] -->|"Direct Unpooled DDL"| DB
```

---

## Core Engineering Highlights

### 1. Deep Learning Vision Pipeline & Reliability Guardrails (`backend/ai/disease/`, `ai_models/disease_model/`)
- **4-View Test-Time Augmentation (TTA) & Field Photo Restoration:** Automatically detects and enhances dim, shadowed, color-cast, or softly focused mobile leaf images via Lanczos upscaling (`MIN_TARGET_SIDE = 224`), 50%-blended gray-world white balance, LAB CLAHE lighting normalization, and bilateral edge sharpening (`backend/ai/disease/preprocessing.py`).
- **6-Stage Uncertainty & OOD Gating (`backend/ai/disease/predictor.py`):**
  1. Rejects corrupted/non-image files, oversized uploads, and tiny images (`< 64px`).
  2. Flags extreme motion smear (`BLUR_LAPLACIAN_THRESHOLD = 22.0`) and non-foliage uploads (`MIN_FOLIAGE_RATIO = 0.05` across green/yellow/brown lesion HSV ranges).
  3. Performs **crop-scoped logit masking** when a target crop is selected to eliminate cross-crop interference.
  4. Checks crop mismatch (`CROP_MISMATCH_RAW_PROB_THRESHOLD = 0.70`) when user selection conflicts with model evidence.
  5. Enforces top-2 margin (`MIN_TOP2_MARGIN = 0.10`), normalized Shannon entropy (`MAX_NORMALIZED_ENTROPY = 0.72`), and calibrated confidence (`MODEL_CONFIDENCE_THRESHOLD = 0.65`).
  6. Generates **Grad-CAM** overlays cleanly (with guaranteed PyTorch hook cleanup) **only** on confirmed predictions, converting technical class keys into farmer-readable action steps.
- **Training & Calibration Suite (`ai_models/disease_model/`):** Supports **MobileNetV2** (active lightweight production checkpoint), **EfficientNet-B0**, **MobileNetV3-Large**, and **ResNet50** (`model.py`), exact SHA-256 + perceptual dHash near-duplicate removal with leakage-free grouped splits (`dataset_quality.py`), post-hoc temperature scaling ECE calibration (`calibration.py`), and external field-manifest validation (`field_validation.py`).

### 2. Machine Learning Environmental Risk & Live Weather (`backend/ai/risk/`, `ai_models/risk_model/`)
- Evaluates `Low`, `Medium`, and `High` fungal outbreak risk using temporal meteorological features (`temperature`, `humidity`, `rainfall`, cyclical `month_sin` / `month_cos`) trained with strict **temporal train/test splitting** (`2020–2022` vs. `2023–2024`) to prevent lookahead data leakage.
- Automatically fetches real-time conditions from **Open-Meteo** using GPS coordinates, city/district geocoding, or server-assisted IP fallback (`GET /api/v1/risk/weather?auto=true`) and translates predictions into human-readable contributing risk factors.

### 3. Lightweight NLP Intent Router (`backend/ai/nlp/`, `ai_models/nlp_intent/`)
- Executes NLTK + custom token normalization (preserving interrogatives like `why`, `how`, `when`, and negation/action cues), 1–2 n-gram TF-IDF vectorization, and calibrated Logistic Regression (`C=5.0`) across **5 farmer query intents** in **~3 ms** (`mean = 2.9966 ms`, `p95 = 5.4613 ms`) with low-confidence fallback (`threshold = 0.38`) instead of burning LLM tokens for intent routing.

### 4. Dual-Backend Hybrid RAG + Grounded Gemini Assistant (`backend/ai/rag/`, `backend/ai/llm/`)
- **Vector Store Architecture:** Stores `all-MiniLM-L6-v2` (384-dim) embeddings in **Neon PostgreSQL `pgvector`** with an HNSW cosine index (`ix_knowledge_chunks_embedding_hnsw`) and mirrors a local NumPy cosine index (`knowledge_index.npz`).
- **Low-Memory Cloud Adaptation:** Under 512 MB Render deployments (`RENDER=true`), skips loading `SentenceTransformer` + PyTorch embedding weights (~350+ MB saved) and switches `select_active_vector_store()` directly to a ~1 MB in-memory **TF-IDF cosine retriever** (`LocalKnowledgeVectorStore.search_lexical`), eliminating unnecessary `pgvector` network probes and OOM crashes.
- **Fault-Tolerant Synthesis:** Enforces a strict `10s` per-call HTTP timeout (`16s` total budget across `gemini-3.5-flash-lite` → `gemini-2.5-flash-lite`), falling back deterministically to verified extension excerpts when Gemini is unavailable or unconfigured—never fabricating chemical names, dosages, or confirmed diagnoses.

### 5. Database Reliability, Persistent Blob Cache & Frontend Resiliency
- **Neon Pooled vs. Direct Separation (`backend/db/session.py`):** Routes application traffic over pooled `DATABASE_URL` (`pool_pre_ping=True`, `pool_recycle=300`, TCP keepalives) and DDL/Alembic migrations over `DATABASE_URL_UNPOOLED`, with isolated in-memory SQLite under `APP_ENV=testing`.
- **Ephemeral-Safe Media Storage (`backend/services/storage_service.py`):** Writes validated leaf photos to local disk cache while persisting binary bytes in PostgreSQL (`StoredFileORM`), guaranteeing zero `404` broken images across Render container restarts.
- **History Management & DB Maintenance (`backend/repositories/prediction_repository.py`, `backend/routers/history.py`):** Supports scoped (`all`, `disease`, `risk`, `chat`) and single-item deletion, purges orphaned `StoredFileORM` blobs and expired `RefreshTokenORM`/`ResetTokenORM` rows, resets `total_predictions`, maintains composite `(user_id, created_at/updated_at)` indexes, and triggers PostgreSQL `ANALYZE`.
- **Cold-Start Resiliency (`frontend/src/api/client.ts`, `AssistantPage.tsx`):** Pre-warms `/api/health` on app load, enforces `35s` `AbortController` timeouts, auto-retries transient wake errors (`408`/`502`/`503`/`504`/network) with progressive backoff (`2s`, `3.5s`, `5s`, `6.5s`), and renders inline retry recovery.

---

## Verified Benchmarks & Datasets

*All metrics below are directly measured and stored in versioned repository artifacts.*

### Machine Learning — Disease Risk (`ai_models/saved_models/risk_benchmark.json`)
- **Dataset:** `datasets/risk/agridatavalue_vine_disease_risk.csv` (**1,511** AgriDataValue Grapevine IoT observations; temporal split: Train 2020–2022 `n=1,032`, Test 2023–2024 `n=479`).

| Model | Test Accuracy | Pos Precision | Pos Recall | Macro F1 | ROC-AUC | Brier Score |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Random Forest (Selected)** | **0.8434** | 0.5000 | 0.8267 | **0.7622** | 0.8903 | **0.1054** |
| XGBoost | 0.8455 | 0.5043 | 0.7733 | 0.7571 | 0.8870 | 0.1101 |
| Logistic Regression | 0.8058 | 0.4400 | 0.8800 | 0.7299 | 0.9083 | 0.1197 |

### NLP — Farmer Query Intent (`ai_models/saved_models/intent_metrics.json`)
- **Dataset:** `datasets/nlp/farmer_queries.csv` (**500** balanced English queries across 5 classes, stratified 400 train / 100 test).
- **Results:** 5-fold CV Macro F1 **0.8723** · Test Accuracy **0.8300** · Test Macro F1 **0.8278** · Mean CPU latency **2.9966 ms** (P95 **5.4613 ms**).

### Deep Learning — CPU Latency & Model Footprint (`ai_models/saved_models/disease_architecture_profile.json`)
| Architecture | Parameters | Checkpoint Size | Avg CPU Latency | Min CPU Latency |
| :--- | :---: | :---: | :---: | :---: |
| **MobileNetV2 (Active `.pth`)** | **2,272,550** | **8.90 MB** | **83.45 ms** | **71.35 ms** |
| MobileNetV3-Large | 3,483,478 | 13.48 MB | 82.99 ms | 69.83 ms |
| EfficientNet-B0 | 4,683,938 | 18.16 MB | 184.09 ms | 90.69 ms |
| ResNet50 | 24,577,638 | 94.06 MB | 277.81 ms | 244.78 ms |

### RAG Knowledge Base (`knowledge_base/manifest.json`)
- **8** curated agricultural extension guides (**39** embedded chunks) covering Tomato, Potato, Pepper, Maize/Corn, Paddy/Rice, Chilli, Grape, Apple, Squash, and Soil/Irrigation from **UMN Extension**, **UC IPM**, **UF/IFAS**, **Penn State**, **University of Missouri**, **ICAR-NRRI**, **ICAR-IIRR**, **ICAR-IIMR**, **ICAR-IIHR**, **ICAR-IIVR**, and **NIPHM**.

### Documented Scope & Scientific Limitations
1. **Environmental Risk Scope:** Trained exclusively on observed Grapevine IoT records (`2020–2024`); `soil_ph` and `crop_growth_stage` are absent in the source dataset, and non-Grapevine predictions display an explicit scope disclaimer rather than fabricating labels.
2. **Vision Dataset Coverage:** The shipped checkpoint supports 38 PlantVillage class mappings; Indian regional targets beyond trained classes are safely gated until field-annotated images (e.g., ICAR Rice/Maize, PlantDoc, Digital Green) are placed in `datasets/disease/dataset/` and evaluated via `train.py --compare-all` and `evaluate.py`.
3. **NLP Scope:** Trained and benchmarked strictly on English farmer queries.

---

## API Surface (`/api/v1`)

| Domain | Endpoints | Highlights |
| :--- | :--- | :--- |
| **Auth** | `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me`, `PUT /auth/me`, `POST /auth/change-password`, `POST /auth/forgot-password`, `POST /auth/reset-password`, `GET /auth/verify-email` | JWT access + refresh rotation, `bcrypt`, `slowapi` rate limits |
| **Disease AI** | `POST /disease/detect`, `POST /disease/predict`, `GET /disease/history`, `GET /disease/{prediction_id}` | 4-view TTA, restoration, uncertainty gates, Grad-CAM |
| **Risk & Weather** | `GET /risk/weather`, `POST /risk/predict`, `POST /risk/evaluate` | Open-Meteo geocoding + IP fallback, calibrated RF risk tiers |
| **NLP** | `POST /nlp/classify`, `GET /nlp/intents` | Sub-5 ms TF-IDF + LR intent scoring |
| **RAG Assistant** | `POST /assistant/chat`, `GET /assistant/sessions`, `GET /assistant/sessions/{session_id}`, `GET /assistant/knowledge-status` | Hybrid `pgvector` / TF-IDF retrieval + Gemini + SQL chat history |
| **History & Files** | `GET /history`, `GET /history/risk`, `GET /history/dashboard`, `GET /history/report/{prediction_id}`, `DELETE /history`, `DELETE /history/disease/{id}`, `DELETE /history/risk/{id}`, `GET /files/{file_id}` | Scoped clear, orphan blob & expired token purge, PostgreSQL blob serving |
| **System** | `GET /`, `GET /api/health` | Live DB ping + subsystem readiness telemetry |

---

## Project Structure

```text
CropPulse/
├── .github/workflows/ci-cd.yml   # Automated CI: py_compile, model train, 95 Pytests, Vite build, Docker builds
├── alembic/                      # Database migrations (PostgreSQL + pgvector)
├── ai_models/
│   ├── disease_model/            # Architectures, TTA/restoration, quality audit, calibration, field validation
│   ├── risk_model/               # Temporal EDA, preprocessing, RF/XGB/LR training & benchmarking
│   ├── nlp_intent/               # Token normalization, TF-IDF + LR training & latency evaluation
│   └── saved_models/             # Versioned .pkl/.pth artifacts, JSON benchmarks, local cosine index
├── backend/
│   ├── ai/                       # Runtime inference managers (disease, risk, nlp, rag, llm, weather)
│   ├── db/                       # SQLAlchemy 2.0 Neon pooled/direct engine, ORM models & composite indexes
│   ├── models/                   # Pydantic v2 schemas
│   ├── repositories/             # Users, predictions, risk, chat & DB cleanup repositories
│   ├── routers/                  # FastAPI v1 REST routers
│   └── services/                 # JWT auth, persistent DB-backed local storage, disease & risk services
├── datasets/                     # AgriDataValue risk CSV, 500-query NLP CSV, disease label map
├── docs/                         # Architecture, API, Deployment, Environment & Installation docs
├── frontend/                     # React 18 + TypeScript + Vite + Tailwind farmer-friendly UI
├── infra/docker/                 # Backend & multi-stage Nginx frontend Dockerfiles
├── knowledge_base/               # 8 curated extension markdown guides + manifest.json
├── scripts/                      # Local dev scripts (run_dev.ps1, run_dev.bat)
├── tests/                        # 95 unit, reliability, RAG, security & PostgreSQL E2E tests
├── docker-compose.yml            # Local pgvector/pg16 + FastAPI + Nginx SPA stack
├── render.yaml                   # Render backend deployment spec
└── vercel.json                   # Vercel frontend SPA rewrite & build spec
```

---

## Quick Start

### Option 1: Local Development (Python 3.12+ & Node.js 20+)

```powershell
# 1. Backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

cp .env.example .env
# Configure DATABASE_URL, DATABASE_URL_UNPOOLED (Neon Postgres), SECRET_KEY, and optional GEMINI_API_KEY

.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m backend.ai.rag.ingest
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --reload-dir backend --port 8000
```

```bash
# 2. Frontend (http://localhost:5173, proxies /api -> http://127.0.0.1:8000)
cd frontend
npm install
npm run dev
```

*(Windows convenience scripts: `.\scripts\run_dev.ps1` or `scripts\run_dev.bat`.)*

### Option 2: Docker Compose (`pgvector:pg16` + FastAPI + Nginx)

```bash
docker compose up --build
```
- **Frontend SPA:** `http://localhost:3000`
- **FastAPI OpenAPI Docs:** `http://localhost:8000/api/docs`
- **System Health Telemetry:** `http://localhost:8000/api/health`

---

## Testing & CI/CD

Every push and pull request to `main` runs `.github/workflows/ci-cd.yml` (`py_compile`, model training artifact verification, full `pytest tests/ -v`, React `tsc -b && vite build`, and Docker image builds for both backend and frontend).

```powershell
# Backend suite (95 unit, reliability, RAG, security, and DB persistence tests)
.\.venv\Scripts\python.exe -m pytest tests/ -v

# Frontend TypeScript check & production bundle
npm --prefix frontend run build
```

---

## License

Licensed under the [MIT License](LICENSE). See [SECURITY.md](SECURITY.md) and [CONTRIBUTING.md](CONTRIBUTING.md) for security reporting and contribution guidelines.
