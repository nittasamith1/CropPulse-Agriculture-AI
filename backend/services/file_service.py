"""
CropPulse – File Storage Service Abstraction
Provides pluggable object storage defaulting to managed local storage
(`backend/services/storage_service.py`).
"""

from abc import ABC, abstractmethod
from typing import Tuple
from backend.services.storage_service import local_storage_service


class BaseStorageService(ABC):
    """Abstract interface for file storage backends."""

    @abstractmethod
    async def upload_file(self, content: bytes, filename: str, content_type: str, metadata: dict) -> str:
        """Upload file and return accessible URL / path."""
        pass

    @abstractmethod
    async def download_file(self, file_id: str) -> Tuple[bytes, str, str]:
        """Download file content, filename, and content_type."""
        pass

    @abstractmethod
    async def delete_file(self, file_id: str) -> bool:
        """Delete file by ID."""
        pass


class ManagedLocalStorageProvider(BaseStorageService):
    """Managed local filesystem storage replacing legacy GridFS."""

    async def upload_file(self, content: bytes, filename: str, content_type: str, metadata: dict) -> str:
        return await local_storage_service.save_file(
            content=content,
            filename=filename,
            content_type=content_type,
            metadata=metadata,
        )

    async def download_file(self, file_id: str) -> Tuple[bytes, str, str]:
        return await local_storage_service.read_file(file_id)

    async def delete_file(self, file_id: str) -> bool:
        return await local_storage_service.delete_file(file_id)


file_service: BaseStorageService = ManagedLocalStorageProvider()
