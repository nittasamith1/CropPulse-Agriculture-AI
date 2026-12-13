"""
CropPulse – NLP Intent Model Manager
Thread-safe singleton lifecycle manager loading the trained TF-IDF + Logistic Regression
farmer query intent classifier artifact.
"""

import os
import threading
from typing import Optional, Dict, Any, List
import joblib
from loguru import logger

from backend.config import settings
from ai_models.nlp_intent.preprocess import INTENT_LABELS


class IntentModelManager:
    """Singleton manager for loading and serving the trained farmer query intent pipeline."""

    _instance: Optional["IntentModelManager"] = None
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
        self.artifact: Optional[Dict[str, Any]] = None
        self.pipeline = None
        self.is_loaded = False
        self.model_path = settings.NLP_MODEL_PATH
        self.version = "1.0.0"
        self.algorithm = "TF-IDF + LogisticRegression"
        self.classes: List[str] = list(INTENT_LABELS)
        self.confidence_threshold: float = 0.38

    def load_model(self) -> bool:
        """Load trained intent classifier artifact (.pkl) from disk."""
        if self.is_loaded and self.pipeline is not None:
            return True

        with self._lock:
            if self.is_loaded and self.pipeline is not None:
                return True

            if not os.path.exists(self.model_path):
                logger.warning(
                    f"⚠️ NLP intent model artifact not found at '{self.model_path}'. "
                    "Status: MODEL_NOT_AVAILABLE."
                )
                self.is_loaded = False
                self.artifact = None
                self.pipeline = None
                return False

            try:
                artifact = joblib.load(self.model_path)
                self.artifact = artifact
                self.pipeline = artifact["pipeline"]
                self.classes = list(artifact.get("classes", INTENT_LABELS))
                self.algorithm = artifact.get("algorithm", "TF-IDF + LogisticRegression")
                self.version = artifact.get("version", "1.0.0")
                self.confidence_threshold = float(artifact.get("confidence_threshold", 0.38))
                self.is_loaded = True
                logger.success(
                    f"✅ NLP Intent Classifier loaded successfully ({self.algorithm}, v{self.version})"
                )
                return True
            except Exception as e:
                logger.error(f"❌ Failed to load NLP Intent Classifier: {e}")
                self.is_loaded = False
                self.artifact = None
                self.pipeline = None
                return False

    def get_pipeline(self):
        """Return loaded TF-IDF + Logistic Regression pipeline or None."""
        if not self.is_loaded:
            self.load_model()
        return self.pipeline

    def get_metadata(self) -> Dict[str, Any]:
        """Return model metadata and operational readiness."""
        meta: Dict[str, Any] = {
            "model": "farmer_query_intent_classifier",
            "algorithm": self.algorithm,
            "version": self.version,
            "is_loaded": self.is_loaded,
            "weights_path": self.model_path,
            "supported_intents": list(INTENT_LABELS),
            "confidence_threshold": self.confidence_threshold,
            "language_scope": "English",
        }
        if self.artifact:
            meta["test_accuracy"] = self.artifact.get("test_accuracy")
            meta["test_macro_f1"] = self.artifact.get("test_macro_f1")
        return meta


intent_model_manager = IntentModelManager()
