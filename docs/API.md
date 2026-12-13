# CropPulse REST API Reference

Base prefix: `/api/v1` (Swagger UI available at `/api/docs`).

## Authentication (`/api/v1/auth`)
- `POST /register` — Create farmer account (`201`).
- `POST /login` — Authenticate and return `access_token` + `refresh_token`.
- `POST /refresh` — Exchange refresh token for fresh token pair.
- `POST /logout` — Revoke refresh token.
- `GET /me`, `PUT /me`, `POST /change-password` — Profile & password management.

## Leaf Disease Detection (`/api/v1/disease`)
- `POST /detect` (alias `/predict`) — Multipart image upload (`file`, optional `crop_type`, `notes`). Applies `< 64px` resolution check, blur/lighting/foliage quality checks, crop-support/mismatch checks, `< 0.65` confidence & `< 0.15` top-2 margin gates, and generates Grad-CAM heatmaps on confirmed `DISEASE_DETECTED` results.
- `GET /history`, `GET /{prediction_id}` — Fetch user scan records.

## ML Environmental Risk (`/api/v1/risk`)
- `POST /predict` (alias `/evaluate`) — JSON `{ crop_type, temperature, humidity, rainfall, month }` → `Low` / `Medium` / `High`, probability breakdown, contributing factors, and scope disclaimer.

## NLP Query Understanding (`/api/v1/nlp`)
- `POST /classify` — JSON `{ query }` → predicted intent among 5 categories, per-class scores, and latency.
- `GET /intents` — List supported intents and classifier readiness.

## AI Farmer Assistant (`/api/v1/assistant`)
- `POST /chat` — JSON `{ query, session_id?, crop_type?, diagnosis_id?, disease_context?, risk_context?, conversation_history?, strict_llm? }` → intent, RAG citations, Gemini or grounded extractive answer, and persisted session ID.
- `GET /sessions`, `GET /sessions/{session_id}` — List and fetch saved consultations.
- `GET /knowledge-status` — Reports active vector backend (`pgvector` / `local_cosine_index`), chunk count, and Gemini status.

## History, Files & Health
- `GET /api/v1/history`, `GET /api/v1/history/risk`, `GET /api/v1/history/dashboard`, `GET /api/v1/history/report/{prediction_id}`
- `GET /api/v1/files/{file_id}` — Streams stored leaf images from managed storage (`STORAGE_DIR`).
- `GET /api/health` — Database ping and readiness across all 4 AI subsystems.
