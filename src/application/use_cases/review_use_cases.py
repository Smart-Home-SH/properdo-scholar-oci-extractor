from datetime import datetime, timezone
from uuid import UUID
from src.application.dto.review import (
    ConfirmDossierRequest,
    DocumentSummaryResponse,
    DossierSummaryResponse,
    ExtractedFieldResponse,
    PrefillResponse,
)
from src.application.interfaces.repository import IDossierRepository
from src.domain.enums import DocumentType
from src.domain.validation import validate_dossier_fields

REQUIRED_TYPES = {
    DocumentType.BIRTH_CERTIFICATE,
    DocumentType.NATIONAL_ID,
}

REQUIRED_FIELDS = {
    "given_name",
    "date_of_birth",
    "id_number",
}


class GetPrefillUseCase:
    def __init__(self, repository: IDossierRepository):
        self.repository = repository

    async def execute(self, dossier_id: UUID) -> PrefillResponse:
        dossier = await self.repository.get_by_id_with_documents_async(dossier_id)
        if dossier is None:
            raise KeyError(f"Dossier {dossier_id} not found")

        fields = await self.repository.get_fields_by_dossier_id_async(dossier_id)
        present_doc_types = {d.document_type for d in dossier.documents}
        missing_types = [
            t.name for t in REQUIRED_TYPES if t not in present_doc_types
        ]

        present_field_names = {f.field_name for f in fields}
        missing_required_fields = [
            f for f in REQUIRED_FIELDS if f not in present_field_names
        ]

        validation_results = validate_dossier_fields(fields)

        field_responses: list[ExtractedFieldResponse] = []
        for f in fields:
            validation = validation_results[f.id]
            value = f.reviewer_override if f.reviewer_override is not None else f.normalized_value
            field_responses.append(
                ExtractedFieldResponse(
                    field_name=f.field_name,
                    value=value,
                    legibility=f.legibility.value,
                    status=validation.status.value,
                    needs_review=validation.needs_review,
                    review_reasons=validation.review_reasons,
                    source_document_id=str(f.source_document_id),
                    reviewer_override=f.reviewer_override,
                )
            )

        doc_responses = [
            DocumentSummaryResponse(
                id=doc.id,
                file_name=doc.original_file_name,
                content_type=doc.content_type,
                file_size_bytes=doc.file_size_bytes,
                document_type=doc.document_type.name,
                extraction_stage=doc.extraction_stage.name,
                uploaded_at=doc.uploaded_at,
            )
            for doc in dossier.documents
        ]

        return PrefillResponse(
            dossier_id=dossier.id,
            status=dossier.status.name,
            documents=doc_responses,
            fields=field_responses,
            missing_document_types=missing_types,
            missing_required_fields=missing_required_fields,
        )


class ConfirmDossierUseCase:
    def __init__(self, repository: IDossierRepository):
        self.repository = repository

    async def execute(
        self, dossier_id: UUID, actor_id: str, request: ConfirmDossierRequest
    ) -> None:
        dossier = await self.repository.get_by_id_with_documents_async(dossier_id)
        if dossier is None:
            raise KeyError(f"Dossier {dossier_id} not found")

        fields = await self.repository.get_fields_by_dossier_id_async(dossier_id)
        fields_by_name: dict[str, list] = {}
        for f in fields:
            fields_by_name.setdefault(f.field_name, []).append(f)

        for override in request.overrides:
            for field in fields_by_name.get(override.field_name, []):
                old_val = (
                    field.reviewer_override
                    if field.reviewer_override is not None
                    else field.normalized_value
                )
                field.reviewer_override = override.new_value
                field.reviewed_by = actor_id
                field.reviewed_at = datetime.now(timezone.utc)
                await self.repository.update_extracted_field_async(field)

                await self.repository.add_review_audit_event_async(
                    dossier_id=dossier.id,
                    actor_id=actor_id,
                    action="FieldOverride",
                    field_name=override.field_name,
                    old_value=old_val,
                    new_value=override.new_value,
                )

        dossier.confirm(actor_id)
        await self.repository.update_async(dossier)
        await self.repository.save_changes_async()


class ListDossiersUseCase:
    def __init__(self, repository: IDossierRepository):
        self.repository = repository

    async def execute(self) -> list[DossierSummaryResponse]:
        dossiers = await self.repository.get_all_async()
        return [
            DossierSummaryResponse(
                id=d.id,
                student_id=d.student_id,
                student_email=d.student_email,
                status=d.status.name,
                created_at=d.created_at,
                updated_at=d.updated_at,
                document_count=len(d.documents),
            )
            for d in dossiers
        ]
