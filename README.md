# 🌿 CropPulse — AI-Powered Crop Health & Farmer Intelligence Platform

> End-to-end agricultural AI platform combining **Deep Learning**, **Machine Learning**, **NLP**, and **RAG + Gemini LLM** with **FastAPI**, **Neon Lakebase Postgres (`pgvector`)**, and a **React + TypeScript + Tailwind CSS** farmer-friendly interface.

---

## 🎯 Four Core AI Pillars

| Pillar | Model / Stack | Verified Output & Guardrails |
| :--- | :--- | :--- |
| **1. Deep Learning — Leaf Disease Detection** | PyTorch (`MobileNetV2` active weights + `EfficientNet-B0`, `MobileNetV3-Large`, `ResNet50` training/eval) + **Grad-CAM** | 38 PlantVillage classes, `< 64px`/blur/lighting/non-foliage checks, 14-crop mismatch check, `< 0.65` confidence & `< 0.15` top-2 margin gating (`UNCERTAIN`), Grad-CAM overlays only on confirmed detections |
| **2. Machine Learning — Environmental Risk** | Calibrated **Random Forest** (`scikit-learn`) + `XGBoost` / `LogisticRegression` benchmarked | Predicts `Low` / `Medium` / `High` disease risk from `temperature`, `humidity`, `rainfall`, and `month` with plain-language contributing factors |
| **3. NLP — Farmer Query Understanding** | **NLTK** tokenization + **TF-IDF (1–2 n-grams)** + **Logistic Regression** | Classifies English questions across 5 intents (`disease_identification`, `treatment_information`, `disease_prevention`, `irrigation_information`, `general_agricultural_information`) in ~3 ms |
| **4. LLM + RAG — AI Farmer Assistant** | **Sentence Transformers** (`all-MiniLM-L6-v2`, 384 dims) + **PostgreSQL `pgvector`** (HNSW) + **Gemini (`google-genai`, `gemini-3.5-flash-lite`)** | Retrieves verified extension chunks (`similarity >= 0.35`), separates verified sources from general precautions, and falls back transparently to grounded excerpts if `GEMINI_API_KEY` is unset |

---

## 📊 Verified Evaluation & Benchmark Results

*(Only directly observed benchmarks from repository artifacts are listed below.)*

- **ML Disease Risk (`ai_models/saved_models/risk_benchmark.json`):**
  - Dataset: `datasets/risk/agridatavalue_vine_disease_risk.csv` (**1,511** AgriDataValue Grapevine IoT records; temporal split: Train 2020–2022 `n=1032`, Test 2023–2024 `n=479`).
  - Selected **Random Forest**: Accuracy **0.8434**, Macro F1 **0.7622**, ROC-AUC **0.8903**, Brier Score **0.1054** (vs. Logistic Regression Accuracy `0.8058`, ROC-AUC `0.9083`).
- **NLP Intent Classifier (`ai_models/saved_models/intent_metrics.json`):**
  - Dataset: `datasets/nlp/farmer_queries.csv` (**500** unique balanced English queries, 100 per class; stratified 80/20 split: 400 train / 100 test).
  - Metrics: 5-fold CV Macro F1 **0.8723**, Test Accuracy **0.8300**, Macro F1 **0.8278**, Mean CPU latency **2.9966 ms**.
- **Deep Learning Inference Profile (`ai_models/saved_models/disease_architecture_profile.json`, CPU):**
  - `MobileNetV2` (active `.pth`): 2,272,550 params · 8.90 MB · **83.45 ms** avg CPU
  - `MobileNetV3-Large`: 3,483,478 params · 13.48 MB · **82.99 ms** avg CPU
  - `EfficientNet-B0`: 4,683,938 params · 18.16 MB · **184.09 ms** avg CPU
  - `ResNet50`: 24,577,638 params · 94.06 MB · **277.81 ms** avg CPU
- **RAG Knowledge Index (`knowledge_base/`):** **5** university agricultural extension documents → **27** chunks embedded via `all-MiniLM-L6-v2` into Neon `pgvector`.

### ⚠️ Documented Scope & Limitations
1. **ML Risk Scope:** Trained exclusively on Grapevine IoT field observations (`temperature`, `humidity`, `rainfall`, `month`); `soil_ph` and `crop_growth_stage` are not in the source dataset. Non-Grapevine crops display an explicit scope disclaimer.
2. **DL Classification Dataset:** Full multi-class PlantVillage accuracy benchmarking requires populating `datasets/disease/dataset/` and running `ai_models/disease_model/train.py --compare-all` and `evaluate.py`.
3. **NLP Language Scope:** Trained and evaluated on English farmer queries only.
4. **Medical/Chemical Safety:** CropPulse never fabricates pesticide dosages or confirmed diagnoses from text alone; always verify treatments with certified local extension services.

---

## 🏗️ Project Structure

```text
CropPulse/
├── .github/workflows/         # CI/CD (Pytest + Vite build + Docker builds)
├── alembic/                   # Alembic SQL + pgvector migrations (uses DATABASE_URL_UNPOOLED)
├── ai_models/
│   ├── disease_model/         # PyTorch architectures, training, evaluation, error_analysis
│   ├── risk_model/            # Risk EDA, preprocessing, RF/XGB/LR training & benchmark
│   ├── nlp_intent/            # NLTK/regex preprocessing, TF-IDF + LR training & evaluation
│   └── saved_models/          # Trained .pkl artifacts, JSON metrics, local cosine index
├── backend/
│   ├── ai/                    # Disease (+Grad-CAM), Risk, NLP, RAG (pgvector), Gemini Assistant
│   ├── db/                    # SQLAlchemy 2.0 Neon pooled/direct engine & ORM models
│   ├── models/                # Pydantic v2 request/response schemas
│   ├── repositories/          # PostgreSQL CRUD repositories (users, predictions, chat)
│   ├── routers/               # FastAPI v1 routes: auth, disease, risk, nlp, assistant, history, files
│   └── services/              # Auth JWT, managed local file storage, disease/risk business logic
├── datasets/                  # Curated risk CSV, NLP queries CSV, disease label index
├── docs/                      # Architecture, API, Deployment, Environment, Install guides & plans/
├── frontend/                  # Vite + React + TypeScript + Tailwind CSS farmer-friendly UI
├── infra/docker/              # Dockerfiles (backend + multi-stage frontend) & Nginx config
├── knowledge_base/            # Extension markdown docs + manifest.json for RAG ingestion
├── scripts/                   # Local dev launcher scripts (run_dev.ps1, run_dev.bat)
├── tests/                     # Pytest suite (unit, model safety, RAG, PostgreSQL end-to-end)
├── CONTRIBUTING.md
├── LICENSE
├── SECURITY.md
├── pyproject.toml             # PEP 621 metadata, pytest & ruff configuration
├── docker-compose.yml         # Local pgvector/pg16 + FastAPI backend + Nginx React SPA
├── render.yaml                # Render deployment spec
└── vercel.json                # Vercel SPA deployment spec
```

---

## 🚀 Quick Start

### 1. Backend Setup (Python 3.12 / 3.13 + Neon Postgres)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

cp .env.example .env
# Set DATABASE_URL, DATABASE_URL_UNPOOLED (Neon Postgres), SECRET_KEY, and optional GEMINI_API_KEY
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m backend.ai.rag.ingest
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --reload-dir backend --port 8000
```

### 2. Frontend Setup (React + TypeScript + Tailwind)
```bash
cd frontend
npm install
npm run dev
# Opens at http://localhost:5173 (proxies /api to http://127.0.0.1:8000)
```

Or run both on Windows using `.\scripts\run_dev.ps1` / `scripts\run_dev.bat`.

### 3. Docker Compose (PostgreSQL `pgvector:pg16` + Backend + Frontend)
```bash
docker compose up --build
```
- Frontend SPA: `http://localhost:3000`
- FastAPI Docs: `http://localhost:8000/api/docs`
- Health Check: `http://localhost:8000/api/health`

### 4. Automated Verification
```powershell
.\.venv\Scripts\python.exe -m pytest tests/ -v
npm --prefix frontend run build
```
