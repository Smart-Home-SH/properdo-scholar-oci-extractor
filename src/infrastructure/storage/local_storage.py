import os
import uuid
from typing import BinaryIO
import aiofiles
from src.application.interfaces.storage import IFileStorageService


class LocalFileStorageService(IFileStorageService):
    def __init__(self, base_dir: str = "./storage_uploads"):
        self.base_dir = os.path.abspath(base_dir)
        os.makedirs(self.base_dir, exist_ok=True)

    def _resolve_path(self, key: str) -> str:
        path = os.path.abspath(os.path.join(self.base_dir, key))
        if os.path.commonpath([self.base_dir, path]) != self.base_dir:
            raise ValueError("Invalid storage key")
        return path

    async def upload_async(
        self, content: bytes | BinaryIO, file_name: str, content_type: str
    ) -> str:
        safe_name = os.path.basename(file_name) or "file"
        key = f"{uuid.uuid4()}_{safe_name}"
        file_path = self._resolve_path(key)

        content_bytes = content if isinstance(content, bytes) else content.read()

        async with aiofiles.open(file_path, "wb") as f:
            await f.write(content_bytes)

        return key

    async def download_async(self, storage_key: str) -> bytes:
        file_path = self._resolve_path(storage_key)
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Storage key '{storage_key}' not found locally")

        async with aiofiles.open(file_path, "rb") as f:
            return await f.read()

    def get_public_url(self, storage_key: str) -> str | None:
        return None
