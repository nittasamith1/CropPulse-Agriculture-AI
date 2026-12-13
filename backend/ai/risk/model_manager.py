"""
CropPulse – ML Disease Risk Model Manager
Thread-safe singleton lifecycle manager loading the trained Scikit-learn/XGBoost risk artifact.
"""

import os
import threading
from typing import Optional, Dict, Any
import joblib
from loguru import logger

from backend.config import settings


class RiskModelManager:
    """Singleton manager for loading and serving the trained environmental disease risk pipeline."""

    _instance: Optional["RiskModelManager"] = None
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
        self.model_path = settings.RISK_MODEL_PATH
        self.version = "1.0.0"
        self.model_name = "unloaded"

    def load_model(self) -> bool:
        """Load trained risk model artifact (.pkl) from disk."""
        if self.is_loaded and self.pipeline is not None:
            return True

        with self._lock:
            if self.is_loaded and self.pipeline is not None:
                return True

            if not os.path.exists(self.model_path):
                logger.warning(
                    f"⚠️ Risk model artifact not found at '{self.model_path}'. "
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
                self.model_name = artifact.get("best_model_name", "unknown")
                self.version = artifact.get("version", "1.0.0")
                self.is_loaded = True
                logger.success(
                    f"✅ ML Disease Risk Model loaded successfully ({self.model_name}, v{self.version})"
                )
                return True
            except Exception as e:
                logger.error(f"❌ Failed to load ML Disease Risk model: {e}")
                self.is_loaded = False
                self.artifact = None
                self.pipeline = None
                return False

    def get_pipeline(self):
        """Return loaded sklearn/xgboost prediction pipeline or None."""
        if not self.is_loaded:
            self.load_model()
        return self.pipeline

    def get_metadata(self) -> Dict[str, Any]:
        """Return model metadata and operational readiness."""
        meta: Dict[str, Any] = {
            "model": "crop_disease_environmental_risk",
            "algorithm": self.model_name,
            "version": self.version,
            "is_loaded": self.is_loaded,
            "weights_path": self.model_path,
            "supported_crops": ["Grapevine", "Grape"],
        }
        if self.artifact:
            meta["calibrated"] = self.artifact.get("calibrated", False)
            meta["feature_columns"] = self.artifact.get("feature_columns", [])
        return meta


risk_model_manager = RiskModelManager()
