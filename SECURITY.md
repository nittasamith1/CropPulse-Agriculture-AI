# Security & AI Safety Policy

## 1. Secret & Credential Hygiene
- Never commit `.env`, `.neon`, API keys, database URLs, or JWT secrets.
- Generate a unique 64+ character `SECRET_KEY` per environment.
- Separate runtime pooled database connections (`DATABASE_URL`) from migration/DDL credentials (`DATABASE_URL_UNPOOLED`).

## 2. File Upload & Input Validation
- Leaf image uploads are strictly validated for MIME type, extension, maximum upload size (`MAX_UPLOAD_SIZE_MB`), minimum `64x64` dimensions, and file corruption before storage or inference.
- Managed storage (`backend/services/storage_service.py`) uses UUID filenames and strict path-traversal guards.

## 3. Agricultural AI Safety Guardrails
- Low-confidence, blurry, poor-lighting, non-foliage, unsupported-crop, or ambiguous scans are gated as `UNCERTAIN` and never presented as confirmed healthy diagnoses.
- The AI Farmer Assistant never fabricates pesticide dosages or confirmed diagnoses from text alone.

## 4. Reporting Vulnerabilities
If you discover a security or safety bug, please report it privately to the repository maintainers before public disclosure.
