"""
CropPulse – Helper Utilities
Common utilities for ID generation, timestamp handling, dictionary sanitization, and pagination.
"""

import uuid
import string
from datetime import datetime, timezone
from typing import Any, Dict


def generate_id(prefix: str = "cp") -> str:
    """Generate a unique ID with a given prefix."""
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def utc_now() -> datetime:
    """Return current UTC datetime."""
    return datetime.now(timezone.utc)


def sanitize_dict(data: Dict[str, Any]) -> Dict[str, Any]:
    """Remove None values from a dict."""
    return {k: v for k, v in data.items() if v is not None}


def confidence_to_percentage(confidence: float) -> str:
    """Convert confidence (0-1) to percentage string."""
    return f"{confidence * 100:.1f}%"


def parse_pagination_params(page: int = 1, page_size: int = 20) -> tuple:
    """Validate and return (offset, limit) pagination parameters."""
    page = max(1, page)
    page_size = min(100, max(1, page_size))
    offset = (page - 1) * page_size
    return offset, page_size


def truncate_string(text: str, max_length: int = 500) -> str:
    """Truncate text to max length, respecting word boundaries."""
    if len(text) <= max_length:
        return text
    return text[:max_length].rsplit(" ", 1)[0] + "..."


def generate_slug(text: str) -> str:
    """Generate URL-safe slug from text."""
    valid_chars = f"-_.() {string.ascii_letters}{string.digits}"
    filename = "".join(c if c in valid_chars else "_" for c in text)
    return filename.strip().replace(" ", "_")
