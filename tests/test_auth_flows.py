"""
CropPulse – Authentication & Authorization Flows Tests
Validates JWT lifecycle, password hashing, login, refresh tokens, role-based access
control (farmer vs admin), and unauthorized endpoint protection.
"""

from datetime import timedelta
import pytest
from unittest.mock import AsyncMock, patch, MagicMock, PropertyMock
from backend.services.auth_service import AuthService
from backend.dependencies import require_admin


def test_password_hashing_and_verification():
    """Verify bcrypt password hashing and verification."""
    password = "SuperSecretPassword123!"
    hashed = AuthService.hash_password(password)

    assert hashed != password
    assert hashed.startswith("$2b$")
    assert AuthService.verify_password(password, hashed) is True
    assert AuthService.verify_password("WrongPassword", hashed) is False


def test_jwt_access_and_refresh_token_lifecycle():
    """Verify access and refresh token creation, type distinction, and decoding."""
    payload = {"uid": "user-123", "role": "farmer", "email": "test@crop.ai"}

    # Access token
    access_token = AuthService.create_access_token(payload)
    decoded_access = AuthService.verify_token(access_token, expected_type="access")
    assert decoded_access is not None
    assert decoded_access["uid"] == "user-123"
    assert decoded_access["type"] == "access"

    # Refresh token
    refresh_token = AuthService.create_refresh_token(payload)
    decoded_refresh = AuthService.verify_token(refresh_token, expected_type="refresh")
    assert decoded_refresh is not None
    assert decoded_refresh["type"] == "refresh"

    # Mismatched expected type must fail
    assert AuthService.verify_token(access_token, expected_type="refresh") is None
    assert AuthService.verify_token(refresh_token, expected_type="access") is None


def test_expired_token_rejected():
    """Expired tokens must be rejected."""
    payload = {"uid": "user-expired"}
    expired_token = AuthService.create_access_token(payload, expires_delta=timedelta(seconds=-10))
    assert AuthService.verify_token(expired_token, expected_type="access") is None


def test_require_admin_guard_logic(test_user, admin_user):
    """require_admin dependency should reject regular farmers and permit admins."""
    import asyncio
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(require_admin(current_user=test_user))
    assert exc_info.value.status_code == 403

    allowed = asyncio.run(require_admin(current_user=admin_user))
    assert allowed["role"] == "admin"


def test_login_flow_invalid_credentials(unauthenticated_client):
    """Login with wrong password must return 401 Unauthorized."""
    user_record = {
        "uid": "u1",
        "email": "user@test.com",
        "hashed_password": AuthService.hash_password("correct_pass"),
        "is_active": True,
    }
    with patch(
        "backend.routers.auth.user_repository.get_by_email",
        new_callable=AsyncMock,
        return_value=user_record,
    ):
        res = unauthenticated_client.post(
            "/api/v1/auth/login",
            json={"email": "user@test.com", "password": "wrong_password"},
        )
        assert res.status_code == 401
