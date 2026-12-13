"""
CropPulse – NLP Farmer Query Understanding Router
POST /api/v1/nlp/classify – Classify a farmer query into one of 5 agricultural intents
GET  /api/v1/nlp/intents  – List supported intents and classifier readiness metadata
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address

from ai_models.nlp_intent.preprocess import INTENT_DISPLAY_NAMES, INTENT_LABELS
from backend.dependencies import get_current_user
from backend.ai.nlp.classifier import IntentModelNotAvailableError, intent_classifier
from backend.ai.nlp.model_manager import intent_model_manager
from backend.models.nlp import IntentClassifyRequest, IntentClassifyResponse

router = APIRouter()
limiter = Limiter(key_func=get_remote_address)


@router.post("/classify", response_model=IntentClassifyResponse)
@limiter.limit("60/minute")
async def classify_farmer_query(
    request: Request,
    payload: IntentClassifyRequest,
    current_user: dict = Depends(get_current_user),
):
    """Classify a farmer query into one of 5 core agricultural intents."""
    try:
        result = intent_classifier.classify(payload.query)
        return {"success": True, **result}
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except IntentModelNotAvailableError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "MODEL_NOT_AVAILABLE",
                "message": str(e),
                "instructions": "Run 'python ai_models/nlp_intent/train_intent.py' to generate intent_classifier.pkl.",
            },
        )


@router.get("/intents")
async def list_supported_intents():
    """Return supported farmer query intent classes and NLP classifier metadata."""
    return {
        "success": True,
        "intents": [
            {"label": lbl, "display_name": INTENT_DISPLAY_NAMES[lbl]}
            for lbl in INTENT_LABELS
        ],
        "metadata": intent_model_manager.get_metadata(),
    }
