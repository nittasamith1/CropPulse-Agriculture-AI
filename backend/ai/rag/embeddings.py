"""
CropPulse – Sentence Transformers Embedding Service
Generates 384-dimensional L2-normalized semantic embeddings using all-MiniLM-L6-v2.
"""

import os
import threading
from typing import List, Optional
import numpy as np
from loguru import logger

from backend.config import settings

EMBEDDING_DIM = 384


class EmbeddingModelNotAvailableError(Exception):
    """Raised when SentenceTransformer cannot be loaded (e.g., offline without cached weights)."""
    pass


class EmbeddingService:
    """Thread-safe singleton wrapper for SentenceTransformer embeddings."""

    _instance: Optional["EmbeddingService"] = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if getattr(self, "_initialized", False):
            return
        self._initialized = True
        self.model_name = settings.EMBEDDING_MODEL_NAME
        self.dim = EMBEDDING_DIM
        self.model = None
        self.is_loaded = False

    def is_tfidf_only_mode(self) -> bool:
        """Return True on low-memory Render runtimes where SentenceTransformer is skipped."""
        return (
            os.environ.get("RENDER", "").lower() == "true"
            and os.environ.get("FORCE_TRANSFORMER_EMBEDDINGS", "").lower() != "true"
        )

    def load_model(self) -> bool:
        """Load SentenceTransformer model into memory."""
        if self.is_loaded and self.model is not None:
            return True

        with self._lock:
            if self.is_loaded and self.model is not None:
                return True

            if self.is_tfidf_only_mode():
                logger.info(
                    "ℹ️ Render low-memory runtime detected; deferring to lightweight TF-IDF RAG retrieval."
                )
                self.model = None
                self.is_loaded = False
                return False

            try:
                from sentence_transformers import SentenceTransformer

                # Prefer local cache if offline; allow hub resolution when online
                try:
                    self.model = SentenceTransformer(
                        self.model_name, device="cpu", local_files_only=True
                    )
                except Exception:
                    self.model = SentenceTransformer(self.model_name, device="cpu")

                self.is_loaded = True
                logger.success(f"✅ SentenceTransformer loaded ({self.model_name}, dim={self.dim})")
                return True
            except Exception as e:
                logger.warning(f"⚠️ Failed to load SentenceTransformer '{self.model_name}': {e}")
                self.model = None
                self.is_loaded = False
                return False

    def embed_texts(self, texts: List[str]) -> np.ndarray:
        """Embed a batch of texts into L2-normalized float32 vectors (N, 384)."""
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)

        if not self.is_loaded or self.model is None:
            if not self.load_model():
                raise EmbeddingModelNotAvailableError(
                    f"Embedding model '{self.model_name}' could not be loaded."
                )

        vectors = self.model.encode(
            texts,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return np.asarray(vectors, dtype=np.float32)

    def embed_query(self, query: str) -> List[float]:
        """Embed a single query string into a 384-element normalized float list."""
        vec = self.embed_texts([query])[0]
        return vec.tolist()


embedding_service = EmbeddingService()
