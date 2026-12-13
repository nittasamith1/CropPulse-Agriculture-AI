"""
CropPulse – Local Managed File Storage Service (Replacing MongoDB GridFS)
Stores validated leaf images and downloadable reports safely on disk with UUID IDs,
metadata JSON sidecars, and path-traversal guards.
"""

import json
import os
import re
import uuid
from typing import Dict, Optional, Tuple
from loguru import logger

from backend.config import settings

_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,128}$")


class LocalFileStorageService:
    """Stores and streams uploaded files cleanly using STORAGE_DIR."""

    def __init__(self, base_dir: Optional[str] = None):
        self.base_dir = os.path.abspath(base_dir or settings.STORAGE_DIR)
        os.makedirs(self.base_dir, exist_ok=True)

    def _validate_file_id(self, file_id: str) -> str:
        clean = (file_id or "").strip()
        if not _SAFE_ID_RE.match(clean):
            raise ValueError(f"Invalid file identifier: {file_id}")
        return clean

    def _paths(self, file_id: str) -> Tuple[str, str]:
        safe_id = self._validate_file_id(file_id)
        data_path = os.path.abspath(os.path.join(self.base_dir, f"{safe_id}.bin"))
        meta_path = os.path.abspath(os.path.join(self.base_dir, f"{safe_id}.meta.json"))
        if not data_path.startswith(self.base_dir) or not meta_path.startswith(self.base_dir):
            raise ValueError("Resolved path escapes storage directory.")
        return data_path, meta_path

    async def save_file(
        self,
        content: bytes,
        filename: str,
        content_type: str,
        metadata: Optional[Dict] = None,
    ) -> str:
        os.makedirs(self.base_dir, exist_ok=True)
        file_id = uuid.uuid4().hex
        data_path, meta_path = self._paths(file_id)

        with open(data_path, "wb") as f:
            f.write(content)

        safe_name = os.path.basename(filename or "upload.bin").replace('"', "").replace("..", "")
        meta = {
            "file_id": file_id,
            "filename": safe_name or "upload.bin",
            "content_type": content_type or "application/octet-stream",
            "size_bytes": len(content),
            **(metadata or {}),
        }
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f)

        return f"/api/v1/files/{file_id}"

    async def read_file(self, file_id: str) -> Tuple[bytes, str, str]:
        data_path, meta_path = self._paths(file_id)
        if not os.path.exists(data_path):
            raise FileNotFoundError(f"File '{file_id}' not found.")

        with open(data_path, "rb") as f:
            content = f.read()

        filename = f"{file_id}.bin"
        content_type = "application/octet-stream"
        if os.path.exists(meta_path):
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
                filename = meta.get("filename", filename)
                content_type = meta.get("content_type", content_type)
        return content, filename, content_type

    async def delete_file(self, file_id: str) -> bool:
        try:
            data_path, meta_path = self._paths(file_id)
        except ValueError:
            return False
        deleted = False
        for path in (data_path, meta_path):
            if os.path.exists(path):
                os.remove(path)
                deleted = True
        return deleted


local_storage_service = LocalFileStorageService()
