from abc import ABC, abstractmethod
from typing import BinaryIO
from pydantic import BaseModel
from src.domain.enums import DocumentType


class ExtractedFieldData(BaseModel):
    field_name: str
    value: str | None = None
    confidence_score: float = 0.0
    source_page: str | None = None


class ExtractionResult(BaseModel):
    success: bool
    fields: list[ExtractedFieldData] = []
    error_message: str | None = None


class IAiExtractionProvider(ABC):
    @abstractmethod
    async def classify_async(
        self, file_content: bytes | BinaryIO, content_type: str
    ) -> DocumentType:
        pass

    @abstractmethod
    async def extract_async(
        self,
        file_content: bytes | BinaryIO,
        document_type: DocumentType,
        content_type: str = "image/jpeg",
    ) -> ExtractionResult:
        pass
