# CropPulse — Master Phase-Wise Development Plan
**AI-Powered Crop Health & Farmer Intelligence Platform**

---

## 1. Strategic Direction & Four Core AI Pillars

CropPulse is being refocused into a clean, tightly scoped, end-to-end AI/ML application built around **four core AI pillars**:

1. **Machine Learning (Structured Data)** — Environmental crop disease risk prediction (`Low` / `Medium` / `High`) from `crop_type`, `temperature`, `humidity`, `rainfall`, `soil_ph`, and `crop_growth_stage` using Logistic Regression, Random Forest, and XGBoost on defensible labeled data.
2. **Deep Learning (Computer Vision)** — Crop leaf disease classification using transfer learning (EfficientNet-B0 baseline compared against MobileNetV3 and ResNet50), paired with **Grad-CAM** visual explanations and strict reliability/uncertainty gating.
3. **NLP (Text Classification)** — Lightweight farmer query intent classifier using text preprocessing, tokenization, TF-IDF vectorization, and Logistic Regression across 5 intent categories.
4. **LLM + RAG (Generative AI)** — Conversational AI Farmer Assistant powered by the **Gemini API** grounded with **Retrieval-Augmented Generation (RAG)** via **Sentence Transformers** and **PostgreSQL + pgvector**.

---

## 2. Target Architecture & Technology Stack

```text
React Frontend (React + TypeScript + Tailwind CSS)
    |
    v
FastAPI Backend (Python, SQLAlchemy, JWT Auth, Validation)
    |
    +-------------------------------+-------------------------------+
    |                               |                               |
    v                               v                               v
ML Risk Model               DL Disease Model              NLP Intent Classifier
(XGBoost / RF / LR)     (EfficientNet-B0 + Grad-CAM)    (TF-IDF + Logistic Regression)
                                    |                               |
                                    +---------------+---------------+
                                                    |
                                                    v
                                          AI Farmer Assistant
                                            (Gemini API)
                                                    |
                                                    v
                                              RAG Pipeline
                                   (Sentence Transformers + Chunker)
                                                    |
                                                    v
                                     Agricultural Knowledge Corpus
                                                    |
                                                    v
                                        PostgreSQL + pgvector
```

| Layer | Target Technology |
| :--- | :--- |
| **Language** | Python 3.12 |
| **Frontend** | React, TypeScript, Tailwind CSS |
| **Backend** | FastAPI, Uvicorn, Pydantic v2 |
| **Database & Vector Store** | PostgreSQL + `pgvector` + SQLAlchemy ORM |
| **Machine Learning** | Scikit-learn, XGBoost, Pandas |
| **Deep Learning** | PyTorch, Torchvision |
| **Explainable AI** | Grad-CAM |
| **NLP** | Scikit-learn, NLTK |
| **LLM & RAG** | Gemini API (`google-genai`), Sentence Transformers, LangChain (where useful) |
| **Testing & Deployment** | Pytest, Docker, Render (Backend), Vercel (Frontend), GitHub Actions |

---

## 3. Repository Audit & Scope Control Mapping

### 3.1 Components to Retain & Refactor
- **Deep Learning Core:** `ai_models/disease_model/` (`efficientnet_b0`, `disease_model.pth`, training/eval scripts) and `backend/ai/disease/` (`model.py`, `model_manager.py`, `predictor.py`, `preprocessing.py`, `explainability.py`).
- **FastAPI Skeleton & Auth Security:** `backend/main.py`, `backend/config.py`, `backend/middleware/`, `backend/routers/auth.py`, `backend/routers/disease.py`, `backend/services/auth_service.py`, `backend/utils/validators.py`.
- **Test & DevOps Foundation:** `tests/conftest.py`, `tests/test_auth*.py`, `tests/test_disease*.py`, `Dockerfile.backend`, `Dockerfile.frontend`, `docker-compose.yml`, `render.yaml`, `vercel.json`, `.github/workflows/ci-cd.yml`.

### 3.2 Components to Remove (Out of Initial Scope — Section 11)
- **Soil Moisture Prediction:** `ai_models/soil_model/`, `ai_models/saved_models/soil_*`, `datasets/soil/`, `backend/ai/soil/`, `backend/routers/soil.py`, `backend/services/soil_service.py`, `frontend/pages/soil-prediction.html`, `tests/test_soil_*.py`.
- **Precision Irrigation & Live Weather Intelligence:** `backend/routers/irrigation.py`, `backend/services/irrigation_service.py`, `backend/models/irrigation.py`, `backend/routers/weather.py`, `backend/services/weather_service.py`, `backend/models/weather.py`, `backend/repositories/weather_repository.py`, `frontend/pages/irrigation.html`, `frontend/pages/weather.html`, `tests/test_irrigation_service.py`, `tests/test_weather_service.py`.
- **GIS / Geospatial Outbreak Map & Farm Management:** `backend/routers/map_router.py`, `backend/models/farm.py`, `backend/repositories/farm_repository.py`, `frontend/pages/map.html`, `frontend/pages/admin/outbreaks.html`.
- **MongoDB / Motor / GridFS Persistence:** `backend/database.py` (Motor client), `backend/services/mongodb_service.py`, `backend/services/gridfs_service.py`, `backend/routers/files.py` (GridFS-coupled), `tmp/dev_database.json`, `tmp/gridfs_local/`.
- **Legacy Static HTML/CSS/JS Frontend:** Replaced cleanly by the React + TypeScript + Tailwind CSS application in `frontend/`.

---

## 4. Phase-Wise Roadmap Index

| Phase | Plan Document | Primary Focus | Key Deliverable |
| :---: | :--- | :--- | :--- |
| **Phase 1** | [`PHASE_01_Audit_and_Data_Collection.md`](PHASE_01_Audit_and_Data_Collection.md) | Repo cleanup, dependency alignment, dataset sourcing & validation | Clean repo structure, finalized datasets, reproducible env |
| **Phase 2** | [`PHASE_02_ML_Disease_Risk_Prediction.md`](PHASE_02_ML_Disease_Risk_Prediction.md) | EDA, preprocessing, LR vs. RF vs. XGBoost risk classifier | Evaluated crop disease risk model & metrics report |
| **Phase 3** | [`PHASE_03_DL_Disease_Detection.md`](PHASE_03_DL_Disease_Detection.md) | EfficientNet-B0 vs. MobileNetV3 vs. ResNet50 benchmarking | Fine-tuned crop disease detection model & per-class metrics |
| **Phase 4** | [`PHASE_04_Explainable_and_Reliable_AI.md`](PHASE_04_Explainable_and_Reliable_AI.md) | Grad-CAM integration, blur/crop/confidence reliability gating | Explainable & reliability-hardened disease pipeline |
| **Phase 5** | [`PHASE_05_NLP_Query_Understanding.md`](PHASE_05_NLP_Query_Understanding.md) | Farmer query dataset, NLTK preprocessing, TF-IDF + Logistic Regression | Evaluated 5-class farmer intent classifier |
| **Phase 6** | [`PHASE_06_LLM_and_RAG_Assistant.md`](PHASE_06_LLM_and_RAG_Assistant.md) | Trusted docs ingestion, chunking, Sentence Transformers, pgvector, Gemini | Grounded conversational AI farmer assistant with citations |
| **Phase 7** | [`PHASE_07_Backend_PostgreSQL_Integration.md`](PHASE_07_Backend_PostgreSQL_Integration.md) | PostgreSQL + SQLAlchemy + pgvector, FastAPI endpoints, JWT & history | Integrated FastAPI backend serving all 4 AI pillars |
| **Phase 8** | [`PHASE_08_React_Frontend_Development.md`](PHASE_08_React_Frontend_Development.md) | React + TypeScript + Tailwind CSS UI for all farmer workflows | Complete responsive React frontend application |
| **Phase 9** | [`PHASE_09_Testing_Docker_and_Deployment.md`](PHASE_09_Testing_Docker_and_Deployment.md) | Pytest suite (unit/integration/E2E), Docker, Vercel & Render deploy | Live tested & deployed end-to-end CropPulse app |

---

## 5. Execution Rule
> **No implementation changes begin until explicit user approval.** Each phase will be executed sequentially, verified with metrics/tests before advancing, and only experimentally validated results will be reported in documentation and final summaries.
