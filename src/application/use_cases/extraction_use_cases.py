from uuid import UUID
from src.application.interfaces.ai import IAiExtractionProvider
from src.application.interfaces.repository import IDossierRepository
from src.application.interfaces.storage import IFileStorageService
from src.domain.entities import ExtractedFieldEntity
from src.domain.enums import ExtractionStage, ProcessingStatus


class TriggerExtractionUseCase:
    def __init__(
        self,
        repository: IDossierRepository,
        ai_provider: IAiExtractionProvider,
        storage: IFileStorageService,
    ):
        self.repository = repository
        self.ai_provider = ai_provider
        self.storage = storage

    async def execute(self, dossier_id: UUID) -> None:
        dossier = await self.repository.get_by_id_with_documents_async(dossier_id)
        if dossier is None:
            raise KeyError(f"Dossier {dossier_id} not found")

        await self.repository.delete_fields_by_dossier_id_async(dossier.id)

        for doc in dossier.documents:
            doc.extraction_stage = ExtractionStage.CLASSIFYING
            await self.repository.update_async(dossier)
            await self.repository.save_changes_async()

            file_bytes = await self.storage.download_async(doc.storage_key)
            document_type = await self.ai_provider.classify_async(
                file_bytes, doc.content_type
            )
            doc.document_type = document_type

            doc.extraction_stage = ExtractionStage.EXTRACTING
            await self.repository.update_async(dossier)
            await self.repository.save_changes_async()

            result = await self.ai_provider.extract_async(
                file_bytes, document_type, doc.content_type
            )

            if not result.success:
                doc.extraction_stage = ExtractionStage.FAILED
                await self.repository.update_async(dossier)
                await self.repository.save_changes_async()
                continue

            doc.extraction_stage = ExtractionStage.NORMALIZING

            for field in result.fields:
                extracted_field = ExtractedFieldEntity(
                    dossier_id=dossier.id,
                    source_document_id=doc.id,
                    field_name=field.field_name,
                    normalized_value=field.value,
                    legibility=field.legibility,
                    source_page=field.source_page,
                )
                await self.repository.add_extracted_field_async(extracted_field)

            doc.extraction_stage = ExtractionStage.COMPLETE
            await self.repository.update_async(dossier)
            await self.repository.save_changes_async()

        any_succeeded = any(d.extraction_stage == ExtractionStage.COMPLETE for d in dossier.documents)
        if any_succeeded:
            if dossier.status in (ProcessingStatus.UPLOADED, ProcessingStatus.EXTRACTION_FAILED):
                dossier.mark_ai_processed()
        elif dossier.documents and dossier.status == ProcessingStatus.UPLOADED:
            dossier.mark_extraction_failed()
        await self.repository.update_async(dossier)
        await self.repository.save_changes_async()
