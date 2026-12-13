"""
CropPulse – Validators
Request/file validation utilities for API endpoints.
"""

from typing import List, Tuple, Optional
from fastapi import UploadFile, HTTPException, status
from PIL import Image
import io
from loguru import logger

from backend.config import settings


ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp", "bmp"}
MIME_TYPES = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/bmp": "bmp",
}


async def validate_image_upload(
    file: UploadFile,
    max_size_mb: Optional[int] = None,
) -> bytes:
    """
    Validate an uploaded image file.
    Returns the image bytes if valid, raises HTTPException otherwise.
    """
    if max_size_mb is None:
        max_size_mb = settings.MAX_UPLOAD_SIZE_MB

    # Check filename
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File must have a name.",
        )

    # Check file extension
    ext = file.filename.split(".")[-1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type. Allowed: {', '.join(ALLOWED_EXTENSIONS)}",
        )

    # Check MIME type
    if file.content_type not in MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported MIME type: {file.content_type}",
        )

    # Read file content
    try:
        content = await file.read()
    except Exception as e:
        logger.error(f"Failed to read file: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not read file.",
        )

    # Check file size
    max_bytes = max_size_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File too large. Maximum size: {max_size_mb}MB.",
        )

    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File is empty.",
        )

    # Validate image structure and minimum dimensions
    try:
        img = Image.open(io.BytesIO(content))
        img.verify()
        with Image.open(io.BytesIO(content)) as reopened:
            width, height = reopened.size
            if width < 64 or height < 64:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Image resolution ({width}x{height}) is too small. Minimum required is 64x64 pixels.",
                )
        logger.info(f"Image validated: {file.filename} ({width}x{height})")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Invalid image file: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or corrupted image file.",
        )

    return content


def validate_pagination(page: int, page_size: int) -> Tuple[int, int]:
    """Validate pagination parameters."""
    page = max(1, page)
    page_size = min(100, max(1, page_size))  # Cap at 100
    return page, page_size
