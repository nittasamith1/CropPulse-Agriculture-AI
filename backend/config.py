"""
CropPulse – AI-Powered Crop Intelligence Platform
Application Configuration.
Loads all settings from environment variables (.env file).
Uses pydantic-settings for type-safe config management.
MongoDB Atlas + PyTorch + Open-Meteo + JWT.
"""

import os
import sys
from functools import lru_cache
from typing import List

# Bootstrap sys.path so 'backend.*' imports succeed regardless of cwd
_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
_PARENT_DIR = os.path.dirname(_CURRENT_DIR)
for _path in (_PARENT_DIR, _CURRENT_DIR):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from pydantic import model_validator
from pydantic_settings import BaseSettings


def resolve_repo_path(path_val: str) -> str:
    """Resolve relative paths against repo root if cwd is a subdirectory like backend/."""
    if not path_val or os.path.isabs(path_val) or os.path.exists(path_val):
        return path_val
    cleaned = path_val[2:] if path_val.startswith(("./", ".\\")) else path_val
    candidate = os.path.join(_PARENT_DIR, cleaned)
    return candidate if os.path.exists(candidate) else path_val


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.
    All fields map directly to .env / .env.example keys.
    """

    # ── Application ──────────────────────────────────────────
    APP_NAME: str = "CropPulse"
    APP_ENV: str = "development"
    APP_PORT: int = 8000
    FRONTEND_URL: str = "https://crop-pulse-agriculture-ai.vercel.app"

    # ── Security ─────────────────────────────────────────────
    SECRET_KEY: str = "change-this-secret-key-in-production-use-64-chars"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # ── PostgreSQL + pgvector (Neon Lakebase Postgres) ───────
    DATABASE_URL: str = "postgresql+psycopg://croppulse:croppulse@localhost:5432/croppulse"
    DATABASE_URL_UNPOOLED: str = ""
    NEON_BRANCH: str = ""

    @staticmethod
    def _normalize_postgres_url(url: str) -> str:
        raw = (url or "").strip()
        if raw.startswith("postgres://"):
            return "postgresql+psycopg://" + raw[len("postgres://"):]
        if raw.startswith("postgresql://"):
            return "postgresql+psycopg://" + raw[len("postgresql://"):]
        return raw

    @property
    def postgres_url(self) -> str:
        """Normalized pooled connection string for runtime SQLAlchemy traffic."""
        return self._normalize_postgres_url(self.DATABASE_URL)

    @property
    def postgres_unpooled_url(self) -> str:
        """Normalized direct connection string for Alembic/DDL/pgvector ingestion."""
        target = self.DATABASE_URL_UNPOOLED.strip() or self.DATABASE_URL
        return self._normalize_postgres_url(target)

    # ── SMTP Email ────────────────────────────────────────────
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    FROM_EMAIL: str = "noreply@croppulse.app"
    FROM_NAME: str = "CropPulse"
    EMAIL_ENABLED: bool = False

    # ── AI Model Configurations ───────────────────────────────
    DISEASE_MODEL_PATH: str = "./ai_models/disease_model/disease_model.pth"
    DISEASE_CLASSES_PATH: str = "./datasets/disease/disease_labels.csv"
    RISK_MODEL_PATH: str = "./ai_models/saved_models/risk_model.pkl"
    NLP_MODEL_PATH: str = "./ai_models/saved_models/intent_classifier.pkl"
    MODEL_CONFIDENCE_THRESHOLD: float = 0.65

    # ── Gemini LLM & RAG ──────────────────────────────────────
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    EMBEDDING_MODEL_NAME: str = "all-MiniLM-L6-v2"
    RAG_TOP_K: int = 4
    RAG_SIMILARITY_THRESHOLD: float = 0.35

    # ── Storage ───────────────────────────────────────────────
    STORAGE_DIR: str = "./storage"

    # ── CORS ──────────────────────────────────────────────────
    ALLOWED_ORIGINS: str = (
        "http://localhost:3000,http://localhost:8000,http://localhost:8080,"
        "http://127.0.0.1:3000,http://127.0.0.1:8000,http://127.0.0.1:8080,"
        "https://crop-pulse-agriculture-ai.vercel.app,https://croppulse.vercel.app"
    )

    @property
    def cors_origins(self) -> List[str]:
        raw = self.ALLOWED_ORIGINS.strip()
        if raw == "*":
            return [
                "http://localhost:3000", "http://localhost:8000", "http://localhost:8080",
                "http://127.0.0.1:8080",
                "https://crop-pulse-agriculture-ai.vercel.app",
                "https://croppulse.vercel.app",
            ]
        origins = [o.strip() for o in raw.split(",") if o.strip() and o.strip() != "*"]
        return origins if origins else ["http://localhost:8080"]

    # ── Rate Limiting ─────────────────────────────────────────
    RATE_LIMIT_REQUESTS: int = 100
    RATE_LIMIT_WINDOW_SECONDS: int = 60

    # ── File Upload ───────────────────────────────────────────
    MAX_UPLOAD_SIZE_MB: int = 10
    ALLOWED_IMAGE_EXTENSIONS: str = "jpg,jpeg,png,webp"
    UPLOAD_TEMP_DIR: str = "./tmp/croppulse_uploads"

    @property
    def allowed_extensions(self) -> List[str]:
        return [e.strip().lower() for e in self.ALLOWED_IMAGE_EXTENSIONS.split(",")]

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    # ── Logging ───────────────────────────────────────────────
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "./logs/croppulse.log"

    @model_validator(mode="after")
    def _resolve_relative_asset_paths(self) -> "Settings":
        for field in (
            "DISEASE_MODEL_PATH",
            "DISEASE_CLASSES_PATH",
            "RISK_MODEL_PATH",
            "NLP_MODEL_PATH",
        ):
            setattr(self, field, resolve_repo_path(getattr(self, field)))
        return self

    model_config = {
        "env_file": (
            ".env",
            os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"),
        ),
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
        "extra": "ignore",
    }


@lru_cache()
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()


# Module-level singleton for direct imports
settings = get_settings()
