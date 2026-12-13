"""
CropPulse – PostgreSQL Chat Session & Message Repository
Persists conversational AI Farmer Assistant sessions and messages off the event loop.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select

from backend.db.models import ChatMessageORM, ChatSessionORM, UserORM
from backend.db.session import db_manager, run_db


def _session_to_dict(sess_obj: ChatSessionORM, include_messages: bool = False) -> Dict[str, Any]:
    out = {
        "session_id": sess_obj.session_id,
        "user_id": sess_obj.user_id,
        "title": sess_obj.title,
        "linked_prediction_id": sess_obj.linked_prediction_id,
        "created_at": sess_obj.created_at,
        "updated_at": sess_obj.updated_at,
    }
    if include_messages:
        out["messages"] = [
            {
                "id": m.id,
                "sender": m.sender,
                "message_text": m.message_text,
                "detected_intent": m.detected_intent,
                "citations": list(m.citations or []),
                "llm_used": m.llm_used,
                "created_at": m.created_at,
            }
            for m in sess_obj.messages
        ]
    return out


def _get_or_create_sync(
    session_id: str,
    user_id: str,
    title: str,
    linked_prediction_id: Optional[str],
) -> Optional[Dict[str, Any]]:
    with db_manager.session_scope() as sess:
        if sess.get(UserORM, user_id) is None:
            return None
        existing = sess.get(ChatSessionORM, session_id)
        if existing is not None:
            return _session_to_dict(existing)
        now = datetime.now(timezone.utc)
        obj = ChatSessionORM(
            session_id=session_id,
            user_id=user_id,
            title=title[:250],
            linked_prediction_id=linked_prediction_id,
            created_at=now,
            updated_at=now,
        )
        sess.add(obj)
        sess.flush()
        return _session_to_dict(obj)


def _add_message_sync(
    session_id: str,
    sender: str,
    message_text: str,
    detected_intent: Optional[str],
    citations: Optional[List[Dict[str, Any]]],
    llm_used: bool,
) -> None:
    with db_manager.session_scope() as sess:
        chat_sess = sess.get(ChatSessionORM, session_id)
        if chat_sess is None:
            return
        now = datetime.now(timezone.utc)
        msg = ChatMessageORM(
            session_id=session_id,
            sender=sender,
            message_text=message_text,
            detected_intent=detected_intent,
            citations=list(citations or []),
            llm_used=bool(llm_used),
            created_at=now,
        )
        chat_sess.updated_at = now
        sess.add(msg)


def _list_sessions_sync(user_id: str, limit: int) -> List[Dict[str, Any]]:
    with db_manager.session() as sess:
        stmt = (
            select(ChatSessionORM)
            .where(ChatSessionORM.user_id == user_id)
            .order_by(ChatSessionORM.updated_at.desc())
            .limit(limit)
        )
        rows = sess.execute(stmt).scalars().all()
        return [_session_to_dict(r) for r in rows]


def _get_session_with_messages_sync(session_id: str, user_id: str) -> Optional[Dict[str, Any]]:
    with db_manager.session() as sess:
        obj = sess.get(ChatSessionORM, session_id)
        if obj is None or obj.user_id != user_id:
            return None
        _ = obj.messages
        return _session_to_dict(obj, include_messages=True)


class ChatRepository:
    """Non-blocking SQLAlchemy repository for AI Farmer Assistant sessions and messages."""

    async def get_or_create_session(
        self,
        session_id: str,
        user_id: str,
        title: str = "Crop Health Consultation",
        linked_prediction_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        return await run_db(_get_or_create_sync, session_id, user_id, title, linked_prediction_id)

    async def add_message(
        self,
        session_id: str,
        sender: str,
        message_text: str,
        detected_intent: Optional[str] = None,
        citations: Optional[List[Dict[str, Any]]] = None,
        llm_used: bool = False,
    ) -> None:
        await run_db(
            _add_message_sync, session_id, sender, message_text, detected_intent, citations, llm_used
        )

    async def list_sessions(self, user_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        return await run_db(_list_sessions_sync, user_id, limit)

    async def get_session_with_messages(
        self, session_id: str, user_id: str
    ) -> Optional[Dict[str, Any]]:
        return await run_db(_get_session_with_messages_sync, session_id, user_id)


chat_repository = ChatRepository()
