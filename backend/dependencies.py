"""
CropPulse – Shared FastAPI Dependencies
Provides reusable dependency-injected services:
  - JWT token verification and decoding
  - Current user retrieval (PostgreSQL)
  - Admin role guard
  - Pooled SQLAlchemy session generator (get_db)
"""

import re
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyHeader

from backend.db.session import get_db  # noqa: F401 - re-exported for routers
from backend.repositories.user_repository import user_repository
from backend.services.auth_service import AuthService

api_key_scheme = APIKeyHeader(name="Authorization", auto_error=False)


async def verify_jwt_token(
    auth_header: Optional[str] = Depends(api_key_scheme),
) -> dict:
    """Verify and decode a JWT Access Token from the Authorization header."""
    if not auth_header:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header missing. Please include 'Bearer <token>'.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = auth_header.strip()
    if token.lower().startswith("bearer "):
        token = token[7:].strip()
    if token.lower().startswith("bearer "):
        token = token[7:].strip()
    token = token.strip('"').strip("'")

    if "access_token" in token:
        match = re.search(r'"access_token"\s*:\s*"([^"]+)"', token)
        if match:
            token = match.group(1)

    payload = AuthService.verify_token(token, expected_type="access")
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload


async def get_current_user(
    token_data: dict = Depends(verify_jwt_token),
) -> dict:
    """Return the verified token payload enriched with the PostgreSQL user profile."""
    uid = token_data.get("uid")
    if not uid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="UID not found in authentication token.",
        )

    user_data = await user_repository.get_by_uid(uid)
    if not user_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User account not found.",
        )

    if not user_data.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account has been deactivated.",
        )

    return user_data


async def require_admin(
    current_user: dict = Depends(get_current_user),
) -> dict:
    """Guard admin-only routes."""
    if current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required to access this resource.",
        )
    return current_user
