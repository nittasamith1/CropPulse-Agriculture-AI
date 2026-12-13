# CropPulse System Architecture

## High-Level Flow

```text
React + TypeScript + Tailwind UI (frontend/)
        |
        v  (REST JSON / Multipart Image + JWT Bearer)
FastAPI Backend (backend/main.py)
  ├── /api/v1/auth       --> UserRepository --> Neon PostgreSQL (users, refresh_tokens, reset_tokens)
  ├── /api/v1/disease    --> Managed File Storage (storage/) + PyTorch CNN + Grad-CAM + Reliability Gates
  ├── /api/v1/risk       --> Calibrated Random Forest (temperature, humidity, rainfall, month)
  ├── /api/v1/nlp        --> TF-IDF + Logistic Regression (5 farmer intents)
  ├── /api/v1/assistant  --> NLP Intent + SentenceTransformer (all-MiniLM-L6-v2)
  │                          --> Neon pgvector HNSW Search (knowledge_chunks)
  │                          --> Google Gemini (google-genai) or Grounded Extractive Fallback
  └── /api/v1/history    --> Paginated Disease/Risk History, Dashboard Analytics & Printable Reports
```

## Database & Connection Pooling (Neon Lakebase Postgres)
- **Runtime Queries (`DATABASE_URL`):** Uses Neon's `-pooler` endpoint with `pool_pre_ping=True` and `pool_recycle=300` so compute scale-to-zero wakes seamlessly.
- **Migrations & DDL (`DATABASE_URL_UNPOOLED`):** Alembic (`alembic upgrade head`), `CREATE EXTENSION IF NOT EXISTS vector`, and `python -m backend.ai.rag.ingest` connect directly to Neon without PgBouncer transaction pooling conflicts.
