"""
CropPulse – Pydantic Models: NLP Farmer Query Understanding
"""

from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class IntentClassifyRequest(BaseModel):
    query: str = Field(
        ...,
        min_length=2,
        max_length=1000,
        description="Farmer question in plain English",
        json_schema_extra={"example": "Why are my tomato leaves turning yellow?"},
    )


class IntentClassifyResponse(BaseModel):
    success: bool = True
    query: str
    normalized_tokens: List[str]
    intent: str
    raw_top_intent: str
    intent_display: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    confidence_margin: float = Field(..., ge=0.0, le=1.0)
    secondary_intent: str
    is_low_confidence: bool
    fallback_applied: bool
    all_scores: Dict[str, float]
    inference_ms: float
    model_version: str
