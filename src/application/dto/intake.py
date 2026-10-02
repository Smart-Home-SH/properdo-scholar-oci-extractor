from typing import BinaryIO
from uuid import UUID
from pydantic import BaseModel, ConfigDict


class FileUploadInput(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    file_name: str
    content_type: str
    content: bytes | BinaryIO


class DocumentValidationResult(BaseModel):
    file_name: str
    is_valid: bool
    error_message: str | None = None


class DossierUploadResponse(BaseModel):
    dossier_id: UUID
    validations: list[DocumentValidationResult]
