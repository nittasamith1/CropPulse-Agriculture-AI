"""
CropPulse – Pydantic Models: Prediction & Intelligence
Defines schemas for disease detection, soil moisture prediction,
history records, and report requests.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


# ── Disease Detection ─────────────────────────────────────────────────────────

class TopClassPrediction(BaseModel):
    class_key: str
    display_name: str
    confidence: float


class DiseaseDetectionResponse(BaseModel):
    """Result returned after processing a leaf image."""
    prediction_id: str
    user_id: str
    farm_id: Optional[str] = None
    image_url: str
    disease_name: str
    disease_class_key: Optional[str] = None
    confidence: float = Field(..., ge=0.0, le=1.0)
    confidence_margin: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    normalized_entropy: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    severity: str  # "healthy" | "mild" | "moderate" | "severe" | "unknown"
    is_healthy: bool = False
    prediction_status: str = "CONFIDENT"  # "CONFIDENT" | "UNCERTAIN"
    is_supported_crop: bool = True
    crop_mismatch: bool = False
    crop_warning: Optional[str] = None
    quality_warning: Optional[str] = None
    image_quality: Optional[Dict[str, Any]] = None
    uncertainty_reason: Optional[str] = None
    affected_area_percent: Optional[float] = 0.0
    crop_type: Optional[str] = None
    treatments: List[str] = []
    prevention_tips: List[str] = []
    recommended_pesticides: List[str] = []
    organic_remedies: List[str] = []
    top_3: List[TopClassPrediction] = []
    explanation_available: bool = False
    explanation_data_uri: Optional[str] = None
    created_at: datetime
    model_architecture: Optional[str] = None
    model_version: str = "EfficientNet-B0"


class DiseasePredictionHistory(BaseModel):
    """Compact record for history list view."""
    prediction_id: str
    disease_name: str
    confidence: float
    severity: str
    crop_type: Optional[str] = None
    image_url: str
    created_at: datetime
    farm_id: Optional[str] = None


class PredictionHistoryResponse(BaseModel):
    """Paginated disease prediction history."""
    total: int
    page: int
    page_size: int
    total_pages: int
    disease_predictions: List[DiseasePredictionHistory] = []
