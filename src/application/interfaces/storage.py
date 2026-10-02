from abc import ABC, abstractmethod
from typing import BinaryIO


class IFileStorageService(ABC):
    @abstractmethod
    async def upload_async(
        self, content: bytes | BinaryIO, file_name: str, content_type: str
    ) -> str:
        """Uploads file and returns unique storage_key."""
        pass

    @abstractmethod
    async def download_async(self, storage_key: str) -> bytes:
        """Downloads file content bytes by storage_key."""
        pass

    @abstractmethod
    def get_public_url(self, storage_key: str) -> str | None:
        """Returns public URL if available (e.g. S3 presigned), or None."""
        pass
