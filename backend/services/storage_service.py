"""
CropPulse – Persistent File Storage Service (PostgreSQL + Local Disk Cache)
Stores validated leaf images on local disk for fast serving AND persists bytes
in PostgreSQL (`stored_files`) so files survive ephemeral container restarts
on Render/Docker without 404s.
"""

import json
import os
import re
import uuid
from typing import Dict, Optional, Tuple
from loguru import logger

from backend.config import settings
from backend.db.models import StoredFileORM
from backend.db.session import db_manager, run_db

_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,128}$")


def _save_to_db_sync(
    file_id: str,
    filename: str,
    content_type: str,
    content: bytes,
) -> None:
    try:
        db_manager.init_schema()
        with db_manager.session_scope() as sess:
            existing = sess.get(StoredFileORM, file_id)
            if existing is None:
                sess.add(
                    StoredFileORM(
                        file_id=file_id,
                        filename=filename,
                        content_type=content_type,
                        size_bytes=len(content),
                        content=content,
                    )
                )
    except Exception as exc:
        logger.debug(f"DB file backup skipped for {file_id}: {exc}")


def _read_from_db_sync(file_id: str) -> Optional[Tuple[bytes, str, str]]:
    try:
        with db_manager.session() as sess:
            row = sess.get(StoredFileORM, file_id)
            if row is None:
                return None
            return bytes(row.content), str(row.filename), str(row.content_type)
    except Exception as exc:
        logger.debug(f"DB file lookup skipped for {file_id}: {exc}")
        return None


def _delete_from_db_sync(file_id: str) -> bool:
    try:
        with db_manager.session_scope() as sess:
            row = sess.get(StoredFileORM, file_id)
            if row is None:
                return False
            sess.delete(row)
            return True
    except Exception:
        return False


class LocalFileStorageService:
    """Stores and streams uploaded files cleanly using STORAGE_DIR + PostgreSQL backup."""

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

    def _write_local_cache(
        self,
        file_id: str,
        content: bytes,
        filename: str,
        content_type: str,
        metadata: Optional[Dict] = None,
    ) -> None:
        os.makedirs(self.base_dir, exist_ok=True)
        data_path, meta_path = self._paths(file_id)
        with open(data_path, "wb") as f:
            f.write(content)
        meta = {
            "file_id": file_id,
            "filename": filename,
            "content_type": content_type,
            "size_bytes": len(content),
            **(metadata or {}),
        }
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f)

    async def save_file(
        self,
        content: bytes,
        filename: str,
        content_type: str,
        metadata: Optional[Dict] = None,
    ) -> str:
        file_id = uuid.uuid4().hex
        safe_name = os.path.basename(filename or "upload.bin").replace('"', "").replace("..", "")
        clean_name = safe_name or "upload.bin"
        clean_type = content_type or "application/octet-stream"

        self._write_local_cache(file_id, content, clean_name, clean_type, metadata)
        await run_db(_save_to_db_sync, file_id, clean_name, clean_type, content)
        return f"/api/v1/files/{file_id}"

    async def read_file(self, file_id: str) -> Tuple[bytes, str, str]:
        data_path, meta_path = self._paths(file_id)
        if os.path.exists(data_path):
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

        # Fallback to PostgreSQL persistent store (survives ephemeral container restarts)
        db_result = await run_db(_read_from_db_sync, file_id)
        if db_result is not None:
            content, filename, content_type = db_result
            try:
                self._write_local_cache(file_id, content, filename, content_type)
            except Exception:
                pass
            return content, filename, content_type

        raise FileNotFoundError(f"File '{file_id}' not found.")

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
        db_deleted = await run_db(_delete_from_db_sync, file_id)
        return deleted or db_deleted


local_storage_service = LocalFileStorageService()
