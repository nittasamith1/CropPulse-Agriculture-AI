"""
CropPulse – AI Farmer Assistant Router (PostgreSQL + pgvector RAG + Gemini)
POST /api/v1/assistant/chat                  – Ask grounded agricultural assistant
GET  /api/v1/assistant/sessions              – List farmer chat sessions
GET  /api/v1/assistant/sessions/{session_id} – Get persisted session & messages
GET  /api/v1/assistant/knowledge-status      – Check RAG vector store & Gemini readiness
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address

from backend.config import settings
from backend.db.session import run_db
from backend.dependencies import get_current_user
from backend.repositories.chat_repository import chat_repository
from backend.repositories.prediction_repository import prediction_repository
from backend.ai.llm.assistant import LLMNotAvailableError, farmer_assistant
from backend.ai.rag.embeddings import EmbeddingModelNotAvailableError
from backend.ai.rag.vector_store import select_active_vector_store
from backend.models.assistant import AssistantChatRequest, AssistantChatResponse
from backend.utils.helpers import generate_id

router = APIRouter()
limiter = Limiter(key_func=get_remote_address)


@router.post("/chat", response_model=AssistantChatResponse)
@limiter.limit("30/minute")
async def chat_with_assistant(
    request: Request,
    payload: AssistantChatRequest,
    current_user: dict = Depends(get_current_user),
):
    """Answer farmer questions using NLP intent routing, RAG retrieval, and Gemini API."""
    uid = current_user["uid"]
    disease_ctx = payload.disease_context
    if payload.diagnosis_id and not disease_ctx:
        try:
            saved = await prediction_repository.get_prediction_by_id(
                payload.diagnosis_id, user_id=uid
            )
            if saved:
                disease_ctx = {
                    "prediction_status": saved.get("prediction_status"),
                    "disease_name": saved.get("disease_name"),
                    "crop_type": saved.get("crop_type"),
                    "confidence": saved.get("confidence"),
                    "explanation_available": saved.get("explanation_available", False),
                    "uncertainty_reason": saved.get("uncertainty_reason"),
                }
        except Exception:
            pass

    history_dicts = [t.model_dump() for t in payload.conversation_history]

    try:
        result = await run_db(
            farmer_assistant.ask,
            query=payload.query,
            crop_type=payload.crop_type,
            disease_context=disease_ctx,
            risk_context=payload.risk_context,
            conversation_history=history_dicts,
            strict_llm=payload.strict_llm,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except (LLMNotAvailableError, EmbeddingModelNotAvailableError) as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "ASSISTANT_DEPENDENCY_UNAVAILABLE", "message": str(e)},
        )

    session_id = payload.session_id or generate_id("chat")
    try:
        sess = await chat_repository.get_or_create_session(
            session_id=session_id,
            user_id=uid,
            title=payload.query[:80],
            linked_prediction_id=payload.diagnosis_id,
        )
        if sess is not None:
            await chat_repository.add_message(
                session_id=session_id,
                sender="user",
                message_text=payload.query.strip(),
                detected_intent=result["intent"]["intent"],
            )
            await chat_repository.add_message(
                session_id=session_id,
                sender="assistant",
                message_text=result["answer"],
                detected_intent=result["intent"]["intent"],
                citations=result["citations"],
                llm_used=result["llm_used"],
            )
    except Exception:
        pass

    return {"success": True, "session_id": session_id, **result}


@router.get("/sessions")
async def list_chat_sessions(current_user: dict = Depends(get_current_user)):
    """List saved consultation sessions for the authenticated user."""
    sessions = await chat_repository.list_sessions(user_id=current_user["uid"])
    return {"success": True, "sessions": sessions}


@router.get("/sessions/{session_id}")
async def get_chat_session(
    session_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Fetch a consultation session and its persisted messages."""
    sess = await chat_repository.get_session_with_messages(
        session_id=session_id, user_id=current_user["uid"]
    )
    if not sess:
        raise HTTPException(status_code=404, detail="Chat session not found.")
    return {"success": True, **sess}


@router.get("/knowledge-status")
async def get_knowledge_status():
    """Return RAG knowledge index chunk count, vector backend, and LLM configuration state."""
    store = await run_db(select_active_vector_store, True)
    chunks_count = await run_db(store.count)
    return {
        "success": True,
        "vector_backend": getattr(store, "backend_name", "unknown"),
        "indexed_chunks": chunks_count,
        "embedding_model": settings.EMBEDDING_MODEL_NAME,
        "gemini_configured": bool(settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.strip()),
        "gemini_model": settings.GEMINI_MODEL,
        "similarity_threshold": settings.RAG_SIMILARITY_THRESHOLD,
    }
