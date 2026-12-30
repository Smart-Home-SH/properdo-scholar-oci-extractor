from typing import Sequence
from uuid import UUID
from src.application.dto.intake import (
    DocumentValidationResult,
    DossierUploadResponse,
    FileUploadInput,
)
from src.application.interfaces.repository import IDossierRepository
from src.application.interfaces.storage import IFileStorageService
from src.domain.entities import AdmissionDossierEntity, SourceDocumentEntity
from src.domain.enums import DocumentType
from src.domain.exceptions import DomainException

ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/tiff",
}
MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024  # 20 MB


class UploadDossierUseCase:
    def __init__(
        self, repository: IDossierRepository, storage: IFileStorageService
    ):
        self.repository = repository
        self.storage = storage

    async def execute(
        self,
        student_id: str,
        student_email: str,
        files: Sequence[FileUploadInput],
    ) -> DossierUploadResponse:
        dossier = AdmissionDossierEntity(
            student_id=student_id,
            student_email=student_email,
        )

        validation_results: list[DocumentValidationResult] = []

        for file_input in files:
            content_bytes = (
                file_input.content
                if isinstance(file_input.content, bytes)
                else file_input.content.read()
            )

            validation = self._validate(
                file_input.file_name, file_input.content_type, len(content_bytes)
            )
            validation_results.append(validation)

            if not validation.is_valid:
                continue

            storage_key = await self.storage.upload_async(
                content_bytes, file_input.file_name, file_input.content_type
            )

            doc = SourceDocumentEntity(
                dossier_id=dossier.id,
                document_type=DocumentType.UNKNOWN,
                storage_key=storage_key,
                original_file_name=file_input.file_name,
                content_type=file_input.content_type,
                file_size_bytes=len(content_bytes),
            )
            dossier.add_document(doc)

        if not dossier.documents:
            errors = "; ".join(v.error_message for v in validation_results if v.error_message)
            raise DomainException(errors or "No valid files uploaded")

        await self.repository.add_async(dossier)
        await self.repository.save_changes_async()

        return DossierUploadResponse(
            dossier_id=dossier.id, validations=validation_results
        )

    def _validate(
        self, file_name: str, content_type: str, file_size_bytes: int
    ) -> DocumentValidationResult:
        if content_type not in ALLOWED_CONTENT_TYPES:
            return DocumentValidationResult(
                file_name=file_name,
                is_valid=False,
                error_message=f"File type '{content_type}' is unsupported. Allowed: pdf, jpeg, png, tiff",
            )

        if file_size_bytes > MAX_FILE_SIZE_BYTES:
            size_mb = file_size_bytes // (1024 * 1024)
            return DocumentValidationResult(
                file_name=file_name,
                is_valid=False,
                error_message=f"File size {size_mb} MB exceeds the 20 MB limit",
            )

        return DocumentValidationResult(file_name=file_name, is_valid=True)
