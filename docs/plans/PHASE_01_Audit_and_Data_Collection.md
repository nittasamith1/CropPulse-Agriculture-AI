# Phase 1 — Project Audit, Scope Cleanup & Data Collection

**Goal:** Align the repository with the focused 4-pillar CropPulse scope, remove out-of-scope modules, set up a reproducible Python + Node environment, and finalize verified datasets for ML, DL, NLP, and RAG.

---

## 1. Objectives
1. Audit existing repository files and separate reusable assets from out-of-scope modules.
2. Archive or remove out-of-scope components (soil moisture, irrigation, live weather, GIS map, MongoDB/Motor/GridFS, legacy HTML/JS frontend).
3. Update `requirements.txt` and environment configuration (`.env.example`) for PostgreSQL, `pgvector`, SQLAlchemy, NLTK, Sentence Transformers, and Gemini API.
4. Source, inspect, and document datasets for all 4 AI pillars with defensible, non-arbitrary labels.
5. Define formal evaluation metrics and folder structure before model training begins.

---

## 2. Detailed Tasks

### 2.1 Repository Cleanup (Scope Control)
- **Remove Backend Out-of-Scope Modules:**
  - `backend/ai/soil/`
  - `backend/routers/soil.py`, `irrigation.py`, `weather.py`, `map_router.py`
  - `backend/services/soil_service.py`, `irrigation_service.py`, `weather_service.py`, `mongodb_service.py`, `gridfs_service.py`
  - `backend/models/irrigation.py`, `weather.py`, `farm.py`
  - `backend/repositories/weather_repository.py`, `farm_repository.py`
- **Remove AI Out-of-Scope Assets:**
  - `ai_models/soil_model/`, `ai_models/saved_models/soil_*`, `datasets/soil/`
- **Remove Out-of-Scope Tests & Temp Artifacts:**
  - `tests/test_soil_api.py`, `tests/test_soil_pipeline.py`, `tests/test_irrigation_service.py`, `tests/test_weather_service.py`, `tests/test_gridfs_and_reports.py`
  - `tmp/dev_database.json`, `tmp/gridfs_local/`
- **Archive/Remove Legacy Static Frontend:**
  - Replace `frontend/` static HTML/CSS/JS pages in preparation for the React + TypeScript + Tailwind CSS project (Phase 8).

### 2.2 Target Repository Layout
```text
CropPulse/
├── ai_models/
│   ├── risk_model/          # ML disease risk training, EDA, evaluation
│   ├── disease_model/       # DL EfficientNet-B0 / MobileNetV3 / ResNet50 scripts
│   ├── nlp_intent/          # NLP TF-IDF + Logistic Regression scripts
│   └── saved_models/        # Exported .pth, .pkl, metrics JSONs & plots
├── knowledge_base/          # Curated agricultural PDFs & extension guides for RAG
├── datasets/
│   ├── disease/             # PlantVillage / leaf disease splits & label maps
│   ├── risk/                # Defensible crop disease environmental risk dataset
│   └── nlp/                 # Labeled farmer query intent dataset
├── backend/
│   ├── ai/                  # Inference wrappers (risk, disease, nlp, rag, llm)
│   ├── db/                  # SQLAlchemy models, session, pgvector setup
│   ├── middleware/          # Auth & rate limiting
│   ├── routers/             # FastAPI routers (auth, disease, risk, nlp, assistant, history)
│   ├── schemas/             # Pydantic v2 request/response contracts
│   └── services/            # Business logic services
├── frontend/                # React + TypeScript + Tailwind CSS app
├── plans/                   # Phase-wise development plans
└── tests/                   # Pytest unit, integration, inference & E2E suites
```

### 2.3 Environment & Dependencies Setup
- Update `requirements.txt` to remove `motor`, `pymongo`, `dnspython` and add:
  - `sqlalchemy>=2.0.0`, `psycopg[binary]>=3.2.0` (or `psycopg2-binary`), `pgvector>=0.3.0`, `alembic>=1.13.0`
  - `nltk>=3.9.0`
  - `sentence-transformers>=3.0.0`
  - `google-genai>=1.0.0`
  - `pypdf>=5.0.0` (for PDF extraction in RAG)
  - `langchain-text-splitters>=0.3.0` (optional clean chunking)
- Update `.env.example` with `DATABASE_URL` (PostgreSQL), `GEMINI_API_KEY`, `JWT_SECRET_KEY`, `MODEL_CONFIDENCE_THRESHOLD`.

### 2.4 Dataset Sourcing & Defensibility Verification
1. **Disease Images (`datasets/disease/`):** PlantVillage / curated leaf disease dataset with clear train/val/test split and class mapping (`disease_labels.csv`).
2. **Disease Risk (`datasets/risk/`):** Real, agronomy-grounded environmental disease risk dataset (e.g., documented field/crop pathology thresholds or published crop disease-weather datasets) with explicit provenance and defensible `Low` / `Medium` / `High` labels — strictly avoiding arbitrary synthetic label generation.
3. **NLP Queries (`datasets/nlp/`):** Balanced, curated dataset of realistic farmer queries mapped to the 5 required intent classes (`disease_identification`, `treatment_information`, `disease_prevention`, `irrigation_information`, `general_agricultural_information`).
4. **RAG Corpus (`knowledge_base/`):** Verified agricultural university extension PDFs and government crop health manuals (e.g., ICAR / TNAU / FAO crop disease guides).

---

## 3. Deliverable & Exit Criteria
- Clean repository free of out-of-scope modules (`soil`, `irrigation`, `weather`, `map`, `mongodb`).
- Updated `requirements.txt` and `.env.example` verified in `.venv`.
- Documented dataset inventory (`datasets/README.md`) confirming dataset sources, sizes, and label defensibility.
