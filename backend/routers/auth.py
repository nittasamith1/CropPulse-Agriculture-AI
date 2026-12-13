"""
CropPulse – Auth Router (PostgreSQL + SQLAlchemy)
Handles JWT user registration, login, token refresh, logout, password reset,
email verification, and profile updates.
"""

from datetime import timedelta, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from loguru import logger
from slowapi import Limiter
from slowapi.util import get_remote_address

from backend.config import settings
from backend.dependencies import get_current_user
from backend.models.user import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RefreshTokenRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserProfileResponse,
    UserRegisterRequest,
    UserUpdateRequest,
)
from backend.repositories.user_repository import user_repository
from backend.services.auth_service import AuthService
from backend.utils.helpers import generate_id, sanitize_dict, utc_now

router = APIRouter()
limiter = Limiter(key_func=get_remote_address)


@router.post("/register", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
async def register(request: Request, payload: UserRegisterRequest):
    """Register a new user account in PostgreSQL."""
    try:
        existing_user = await user_repository.get_by_email(payload.email)
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )

        uid = generate_id("user")
        hashed_password = AuthService.hash_password(payload.password)
        now = utc_now()

        user_doc = sanitize_dict(
            {
                "uid": uid,
                "email": payload.email,
                "hashed_password": hashed_password,
                "name": payload.name,
                "role": payload.role,
                "phone": payload.phone,
                "state": payload.state,
                "district": payload.district,
                "profile_picture_url": None,
                "farm_ids": [],
                "is_email_verified": False,
                "is_active": True,
                "total_predictions": 0,
                "created_at": now,
                "updated_at": now,
            }
        )

        await user_repository.create_user(user_doc)
        logger.info(f"New user registered: {payload.email} (uid={uid})")
        return MessageResponse(message="Account created successfully. You can now log in.")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Registration failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed due to a server error.",
        )


@router.post("/login", response_model=TokenResponse)
@limiter.limit("20/minute")
async def login(request: Request, payload: LoginRequest):
    """Authenticate credentials and return JWT Access + Refresh tokens."""
    user = await user_repository.get_by_email(payload.email)
    if not user or not AuthService.verify_password(payload.password, user.get("hashed_password", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
        )

    if not user.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Contact admin.",
        )

    uid = user["uid"]
    role = user.get("role", "farmer")
    name = user.get("name", "")

    access_token = AuthService.create_access_token({"uid": uid, "email": user["email"], "role": role})
    refresh_token = AuthService.create_refresh_token({"uid": uid})

    now = utc_now()
    expires_at = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    await user_repository.save_refresh_token(
        token=refresh_token,
        user_id=uid,
        expires_at=expires_at,
        created_at=now,
    )

    logger.info(f"User logged in: {user['email']} (uid={uid})")
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        role=role,
        name=name,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(payload: RefreshTokenRequest):
    """Generate a new Access Token using a valid Refresh Token."""
    stored_token = await user_repository.get_refresh_token(payload.refresh_token)
    if not stored_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token.",
        )

    exp = stored_token.get("expires_at")
    if exp and (exp.replace(tzinfo=timezone.utc) if exp.tzinfo is None else exp) < utc_now():
        await user_repository.delete_refresh_token(payload.refresh_token)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Expired refresh token.",
        )

    decoded = AuthService.verify_token(payload.refresh_token, expected_type="refresh")
    if not decoded:
        await user_repository.delete_refresh_token(payload.refresh_token)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token signature.",
        )

    uid = decoded.get("uid")
    user = await user_repository.get_by_uid(uid)
    if not user or not user.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or deactivated.",
        )

    access_token = AuthService.create_access_token(
        {"uid": uid, "email": user["email"], "role": user.get("role", "farmer")}
    )
    new_refresh_token = AuthService.create_refresh_token({"uid": uid})

    await user_repository.delete_refresh_token(payload.refresh_token)
    now = utc_now()
    expires_at = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    await user_repository.save_refresh_token(
        token=new_refresh_token,
        user_id=uid,
        expires_at=expires_at,
        created_at=now,
    )

    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        role=user.get("role", "farmer"),
        name=user.get("name", ""),
    )


@router.post("/logout", response_model=MessageResponse)
async def logout(payload: RefreshTokenRequest):
    """Remove the refresh token from PostgreSQL."""
    await user_repository.delete_refresh_token(payload.refresh_token)
    return MessageResponse(message="Logged out successfully.")


@router.post("/forgot-password", response_model=MessageResponse)
@limiter.limit("5/minute")
async def forgot_password(request: Request, payload: ForgotPasswordRequest):
    """Create reset password token cleanly without email enumeration."""
    user = await user_repository.get_by_email(payload.email)
    if not user:
        return MessageResponse(message="If this email is registered, a password reset link has been sent.")

    reset_tok = str(uuid.uuid4())
    expires_at = utc_now() + timedelta(hours=1)
    await user_repository.save_reset_token(
        token=reset_tok,
        email=payload.email,
        token_type="reset_password",
        expires_at=expires_at,
    )
    return MessageResponse(message="Password reset token generated.")


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(payload: ResetPasswordRequest):
    """Verify reset token and update password."""
    stored = await user_repository.get_reset_token(payload.token)
    if not stored or stored.get("type") != "reset_password":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset token.",
        )

    exp = stored.get("expires_at")
    if exp and (exp.replace(tzinfo=timezone.utc) if exp.tzinfo is None else exp) < utc_now():
        await user_repository.delete_reset_token(payload.token)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reset token has expired.",
        )

    email = stored["email"]
    user = await user_repository.get_by_email(email)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    hashed_password = AuthService.hash_password(payload.new_password)
    await user_repository.update_user(
        user["uid"], {"hashed_password": hashed_password, "updated_at": utc_now()}
    )
    await user_repository.delete_reset_token(payload.token)
    logger.info(f"Password reset completed for: {email}")
    return MessageResponse(message="Password reset successfully.")


@router.get("/verify-email", response_model=MessageResponse)
async def verify_email(token: str):
    """Mark user email as verified in database."""
    stored = await user_repository.get_reset_token(token)
    if not stored or stored.get("type") != "verify_email":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification token.",
        )

    email = stored["email"]
    user = await user_repository.get_by_email(email)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    await user_repository.update_user(
        user["uid"], {"is_email_verified": True, "updated_at": utc_now()}
    )
    await user_repository.delete_reset_token(token)
    logger.info(f"Email verified: {email}")
    return MessageResponse(message="Email verified successfully. You can now log in.")


@router.get("/me", response_model=UserProfileResponse)
async def get_profile(current_user: dict = Depends(get_current_user)):
    """Return profile of authenticated user."""
    return UserProfileResponse(**current_user)


@router.put("/me", response_model=MessageResponse)
async def update_profile(
    payload: UserUpdateRequest,
    current_user: dict = Depends(get_current_user),
):
    """Update profile fields."""
    uid = current_user["uid"]
    update_data = sanitize_dict(
        {**payload.model_dump(exclude_none=True), "updated_at": utc_now()}
    )
    if not update_data:
        raise HTTPException(status_code=400, detail="No fields to update.")

    await user_repository.update_user(uid, update_data)
    logger.info(f"Profile updated for uid={uid}")
    return MessageResponse(message="Profile updated successfully.")


@router.post("/change-password", response_model=MessageResponse)
async def change_password(
    payload: ChangePasswordRequest,
    current_user: dict = Depends(get_current_user),
):
    """Change password for an authenticated user by verifying the current password first."""
    uid = current_user["uid"]
    stored_hash = current_user.get("hashed_password", "")

    if not AuthService.verify_password(payload.current_password, stored_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    new_hash = AuthService.hash_password(payload.new_password)
    await user_repository.update_user(uid, {"hashed_password": new_hash, "updated_at": utc_now()})
    logger.info(f"Password changed for uid={uid}")
    return MessageResponse(message="Password changed successfully.")
