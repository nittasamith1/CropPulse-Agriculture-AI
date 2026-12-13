"""
CropPulse – PostgreSQL User & Token Repository
SQLAlchemy 2.0 data access for users, refresh tokens, and password reset / verification tokens.
All blocking DB operations execute via run_db worker threads to keep FastAPI responsive.
"""

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy import delete, select

from backend.db.models import RefreshTokenORM, ResetTokenORM, UserORM
from backend.db.session import db_manager, run_db


def _user_to_dict(user: Optional[UserORM]) -> Optional[Dict[str, Any]]:
    if user is None:
        return None
    return {
        "uid": user.uid,
        "email": user.email,
        "hashed_password": user.hashed_password,
        "name": user.name,
        "role": user.role,
        "phone": user.phone,
        "state": user.state,
        "district": user.district,
        "profile_picture_url": user.profile_picture_url,
        "farm_ids": list(user.farm_ids or []),
        "is_email_verified": user.is_email_verified,
        "is_active": user.is_active,
        "total_predictions": user.total_predictions,
        "created_at": user.created_at,
        "updated_at": user.updated_at,
    }


def _get_by_uid_sync(uid: str) -> Optional[Dict[str, Any]]:
    with db_manager.session() as sess:
        return _user_to_dict(sess.get(UserORM, uid))


def _get_by_email_sync(email: str) -> Optional[Dict[str, Any]]:
    with db_manager.session() as sess:
        stmt = select(UserORM).where(UserORM.email == email)
        return _user_to_dict(sess.execute(stmt).scalar_one_or_none())


def _create_user_sync(data: Dict[str, Any]) -> Dict[str, Any]:
    with db_manager.session_scope() as sess:
        user = UserORM(
            uid=data["uid"],
            email=data["email"],
            hashed_password=data["hashed_password"],
            name=data["name"],
            role=data.get("role", "farmer"),
            phone=data.get("phone"),
            state=data.get("state"),
            district=data.get("district"),
            profile_picture_url=data.get("profile_picture_url"),
            farm_ids=list(data.get("farm_ids", [])),
            is_email_verified=bool(data.get("is_email_verified", False)),
            is_active=bool(data.get("is_active", True)),
            total_predictions=int(data.get("total_predictions", 0)),
            created_at=data.get("created_at") or datetime.now(timezone.utc),
            updated_at=data.get("updated_at") or datetime.now(timezone.utc),
        )
        sess.add(user)
        sess.flush()
        return _user_to_dict(user)


def _update_user_sync(uid: str, updates: Dict[str, Any]) -> bool:
    with db_manager.session_scope() as sess:
        user = sess.get(UserORM, uid)
        if user is None:
            return False
        for key, val in updates.items():
            if key != "uid" and hasattr(user, key):
                setattr(user, key, val)
        return True


def _save_refresh_sync(token: str, user_id: str, expires_at: datetime, created_at: datetime) -> None:
    with db_manager.session_scope() as sess:
        existing = sess.get(RefreshTokenORM, token)
        if existing:
            existing.user_id = user_id
            existing.expires_at = expires_at
            existing.created_at = created_at
        else:
            sess.add(
                RefreshTokenORM(
                    token=token,
                    user_id=user_id,
                    expires_at=expires_at,
                    created_at=created_at,
                )
            )


def _get_refresh_sync(token: str) -> Optional[Dict[str, Any]]:
    with db_manager.session() as sess:
        row = sess.get(RefreshTokenORM, token)
        if not row:
            return None
        return {
            "token": row.token,
            "user_id": row.user_id,
            "expires_at": row.expires_at,
            "created_at": row.created_at,
        }


def _delete_refresh_sync(token: str) -> bool:
    with db_manager.session_scope() as sess:
        res = sess.execute(delete(RefreshTokenORM).where(RefreshTokenORM.token == token))
        return res.rowcount > 0


def _save_reset_sync(token: str, email: str, token_type: str, expires_at: datetime) -> None:
    with db_manager.session_scope() as sess:
        sess.merge(
            ResetTokenORM(
                token=token,
                email=email,
                type=token_type,
                expires_at=expires_at,
                created_at=datetime.now(timezone.utc),
            )
        )


def _get_reset_sync(token: str) -> Optional[Dict[str, Any]]:
    with db_manager.session() as sess:
        row = sess.get(ResetTokenORM, token)
        if not row:
            return None
        return {
            "token": row.token,
            "email": row.email,
            "type": row.type,
            "expires_at": row.expires_at,
            "created_at": row.created_at,
        }


def _delete_reset_sync(token: str) -> bool:
    with db_manager.session_scope() as sess:
        res = sess.execute(delete(ResetTokenORM).where(ResetTokenORM.token == token))
        return res.rowcount > 0


class UserRepository:
    """Non-blocking SQLAlchemy repository for users and auth tokens."""

    async def get_by_uid(self, uid: str) -> Optional[Dict[str, Any]]:
        return await run_db(_get_by_uid_sync, uid)

    async def get_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        return await run_db(_get_by_email_sync, email)

    async def create_user(self, data: Dict[str, Any]) -> Dict[str, Any]:
        return await run_db(_create_user_sync, data)

    async def update_user(self, uid: str, updates: Dict[str, Any]) -> bool:
        return await run_db(_update_user_sync, uid, updates)

    async def save_refresh_token(
        self, token: str, user_id: str, expires_at: datetime, created_at: datetime
    ) -> None:
        await run_db(_save_refresh_sync, token, user_id, expires_at, created_at)

    async def get_refresh_token(self, token: str) -> Optional[Dict[str, Any]]:
        return await run_db(_get_refresh_sync, token)

    async def delete_refresh_token(self, token: str) -> bool:
        return await run_db(_delete_refresh_sync, token)

    async def save_reset_token(
        self, token: str, email: str, token_type: str, expires_at: datetime
    ) -> None:
        await run_db(_save_reset_sync, token, email, token_type, expires_at)

    async def get_reset_token(self, token: str) -> Optional[Dict[str, Any]]:
        return await run_db(_get_reset_sync, token)

    async def delete_reset_token(self, token: str) -> bool:
        return await run_db(_delete_reset_sync, token)


user_repository = UserRepository()
