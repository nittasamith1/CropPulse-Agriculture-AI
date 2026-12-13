"""
CropPulse – Pydantic Models: Grounded AI Farmer Assistant
"""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=2000)


class AssistantChatRequest(BaseModel):
    query: str = Field(
        ...,
        min_length=2,
        max_length=1500,
        description="Farmer question in plain English",
        json_schema_extra={"example": "My tomato leaves have brown concentric spots. What should I do?"},
    )
    session_id: Optional[str] = Field(
        default=None,
        description="Optional chat session ID to persist multi-turn farmer consultations",
    )
    crop_type: Optional[str] = Field(default=None, max_length=60)
    diagnosis_id: Optional[str] = Field(
        default=None,
        description="Optional saved diagnosis ID to ground explanation in a recent leaf scan",
    )
    disease_context: Optional[Dict[str, Any]] = None
    risk_context: Optional[Dict[str, Any]] = None
    conversation_history: List[ChatTurn] = Field(default_factory=list)
    strict_llm: bool = Field(
        default=False,
        description="If true, return HTTP 503 instead of extractive fallback when GEMINI_API_KEY is unset",
    )


class AssistantCitation(BaseModel):
    source_title: str
    institution: str
    urls: List[str] = []
    top_similarity: float


class AssistantIntentSummary(BaseModel):
    intent: str
    intent_display: str
    confidence: float
    is_low_confidence: bool


class AssistantChatResponse(BaseModel):
    success: bool = True
    session_id: Optional[str] = None
    query: str
    answer: str
    intent: AssistantIntentSummary
    evidence_available: bool
    storage_backend: str
    citations: List[AssistantCitation] = []
    retrieved_chunks_count: int
    llm_used: bool
    generation_mode: str
    model_name: str
    notice: Optional[str] = None
    disclaimer: str
