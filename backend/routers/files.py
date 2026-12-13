"""
CropPulse – Files Router
Streams stored assets (uploaded leaf images, reports) safely via file_service.
"""

import io
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from loguru import logger

from backend.services.file_service import file_service

router = APIRouter()


@router.get("/{file_id}")
async def get_file(file_id: str):
    """Download or stream a stored asset by ID."""
    try:
        content, filename, content_type = await file_service.download_file(file_id)
        return StreamingResponse(
            io.BytesIO(content),
            media_type=content_type,
            headers={
                "Content-Disposition": f'inline; filename="{filename}"',
                "Cache-Control": "public, max-age=31536000",
            },
        )
    except Exception as e:
        logger.warning(f"File not found or failed to stream: {file_id}. Error: {e}")
        raise HTTPException(
            status_code=404,
            detail="Requested file not found in storage.",
        )
