"""
CropPulse – Crop Disease Risk Schemas
Pydantic schemas for supervised ML environmental crop disease risk prediction.
"""

from typing import List, Optional, Dict
from datetime import datetime
from pydantic import BaseModel, Field


class RiskPredictionRequest(BaseModel):
    crop_type: str = Field(default="Grapevine", description="Target crop name (trained on Grapevine)")
    temperature: float = Field(..., ge=-20.0, le=60.0, description="Ambient temperature in Celsius")
    humidity: float = Field(..., ge=0.0, le=100.0, description="Relative humidity (%)")
    rainfall: float = Field(default=0.0, ge=0.0, le=500.0, description="Rainfall / precipitation reading (mm)")
    month: int = Field(default=6, ge=1, le=12, description="Calendar month (1-12)")


class RiskPredictionResponse(BaseModel):
    assessment_id: str
    user_id: Optional[str] = None
    crop_type: str
    is_supported_crop: bool
    crop_scope_warning: Optional[str] = None
    risk_level: str = Field(..., description="'Low' | 'Medium' | 'High'")
    risk_score: int = Field(..., ge=0, le=100, description="Risk probability scaled 0-100")
    disease_probability: float = Field(..., ge=0.0, le=1.0)
    probabilities: Dict[str, float]
    contributing_factors: List[str] = Field(default_factory=list)
    model_algorithm: str
    model_version: str
    disclaimer: str
    created_at: datetime


class LiveWeatherResponse(BaseModel):
    location_name: str
    latitude: float
    longitude: float
    temperature: float
    humidity: float
    rainfall: float
    month: int
    weather_code: int
    weather_label: str
    observed_at: str
    source: str = "Open-Meteo"
