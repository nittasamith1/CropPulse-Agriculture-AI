# CropPulse Environment Variables

Copy `.env.example` to `.env` before running locally:

| Variable | Purpose |
| :--- | :--- |
| `APP_ENV` | `development`, `production`, or `testing` |
| `SECRET_KEY` | 64+ character random secret for JWT signing |
| `DATABASE_URL` | Neon pooled Postgres URL (`-pooler`) for runtime queries |
| `DATABASE_URL_UNPOOLED` | Neon direct Postgres URL for `alembic upgrade head` & RAG ingestion |
| `DISEASE_MODEL_PATH` | Path to `.pth` weights (`./ai_models/disease_model/disease_model.pth`) |
| `RISK_MODEL_PATH` | Path to `.pkl` risk model (`./ai_models/saved_models/risk_model.pkl`) |
| `NLP_MODEL_PATH` | Path to `.pkl` NLP classifier (`./ai_models/saved_models/intent_classifier.pkl`) |
| `MODEL_CONFIDENCE_THRESHOLD` | Minimum confidence (`0.65`) before gating as `UNCERTAIN` |
| `GEMINI_API_KEY` | Optional Google Gemini API key (`google-genai`); falls back to extractive RAG when unset |
| `GEMINI_MODEL` | Default `gemini-3.5-flash-lite` |
| `EMBEDDING_MODEL_NAME` | Default `all-MiniLM-L6-v2` (384 dims) |
| `RAG_TOP_K` / `RAG_SIMILARITY_THRESHOLD` | Top chunks (`4`) and cosine similarity cutoff (`0.35`) |
| `STORAGE_DIR` | Local managed storage path for uploaded leaf images (`./storage`) |
| `ALLOWED_ORIGINS` | Comma-separated frontend origins allowed by CORS |
