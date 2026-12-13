"""
test_auth.py – Authentication and authorization test suite (PostgreSQL/SQLAlchemy repository)
"""

import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

from backend.main import app


EXISTING_USER = {
    "uid": "existing-uid-001",
    "email": "existing@example.com",
    "name": "Existing Farmer",
    "hashed_password": "$2b$12$KIX/4SqdZeR5BFCNnPtOxeP6HYqD9M9cI1cMJIjTh1gV2gCnbcfBe",
    "role": "farmer",
    "is_active": True,
    "is_email_verified": True,
}


def test_register_success():
    """New user registration should return 201 and persist via user_repository."""
    with TestClient(app) as client:
        with patch("backend.routers.auth.user_repository.get_by_email", new_callable=AsyncMock, return_value=None), \
             patch("backend.routers.auth.user_repository.create_user", new_callable=AsyncMock, return_value={}):
            payload = {
                "email": "newfarmer@example.com",
                "password": "StrongPass123!",
                "name": "New Farmer",
                "role": "farmer",
                "phone": "+919876543210",
                "state": "Andhra Pradesh",
                "district": "Chittoor",
            }
            response = client.post("/api/v1/auth/register", json=payload)
            assert response.status_code == 201, response.text
            assert "message" in response.json()


def test_register_duplicate_email():
    """Registering with an already-used email should return 409 Conflict."""
    with TestClient(app) as client:
        with patch("backend.routers.auth.user_repository.get_by_email", new_callable=AsyncMock, return_value=EXISTING_USER):
            payload = {
                "email": "existing@example.com",
                "password": "StrongPass123!",
                "name": "Duplicate",
                "role": "farmer",
            }
            response = client.post("/api/v1/auth/register", json=payload)
            assert response.status_code == 409


def test_forgot_password_known_email():
    """forgot-password with a known email should return 200 with a message."""
    with TestClient(app) as client:
        with patch("backend.routers.auth.user_repository.get_by_email", new_callable=AsyncMock, return_value=EXISTING_USER), \
             patch("backend.routers.auth.user_repository.save_reset_token", new_callable=AsyncMock):
            response = client.post(
                "/api/v1/auth/forgot-password",
                json={"email": "existing@example.com"},
            )
            assert response.status_code == 200
            assert "message" in response.json()


def test_forgot_password_unknown_email():
    """forgot-password with unknown email should still return 200 (anti-enumeration)."""
    with TestClient(app) as client:
        with patch("backend.routers.auth.user_repository.get_by_email", new_callable=AsyncMock, return_value=None):
            response = client.post(
                "/api/v1/auth/forgot-password",
                json={"email": "ghost@example.com"},
            )
            assert response.status_code == 200
            assert "message" in response.json()


def test_get_profile_unauthorized():
    """Accessing /me without a token should return 401."""
    with TestClient(app) as client:
        response = client.get("/api/v1/auth/me")
        assert response.status_code == 401
