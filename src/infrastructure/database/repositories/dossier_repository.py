from uuid import UUID
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from src.application.interfaces.repository import CrmSyncRecordEntity, IDossierRepository
from src.domain.entities import (
    AdmissionDossierEntity,
    DossierStatusTransitionEntity,
    ExtractedFieldEntity,
    SourceDocumentEntity,
)
from src.domain.enums import CrmSyncStatus, DocumentType, ExtractionStage, FieldLegibility, ProcessingStatus
from src.infrastructure.database.models import (
    CrmSyncRecordModel,
    DossierModel,
    ExtractedFieldModel,
    ReviewAuditEventModel,
    SourceDocumentModel,
    StatusTransitionModel,
)


class DossierRepository(IDossierRepository):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_all_async(self) -> list[AdmissionDossierEntity]:
        stmt = (
            select(DossierModel)
            .options(
                selectinload(DossierModel.documents),
                selectinload(DossierModel.transitions),
            )
            .order_by(DossierModel.created_at.desc())
        )
        res = await self.session.execute(stmt)
        models = res.scalars().all()
        return [self._to_entity(m) for m in models]

    async def get_by_id_async(self, dossier_id: UUID) -> AdmissionDossierEntity | None:
        stmt = (
            select(DossierModel)
            .options(
                selectinload(DossierModel.documents),
                selectinload(DossierModel.transitions),
            )
            .where(DossierModel.id == dossier_id)
        )
        res = await self.session.execute(stmt)
        model = res.scalar_one_or_none()
        if model is None:
            return None
        return self._to_entity(model)

    async def get_by_id_with_documents_async(
        self, dossier_id: UUID
    ) -> AdmissionDossierEntity | None:
        return await self.get_by_id_async(dossier_id)

    async def add_async(self, dossier: AdmissionDossierEntity) -> None:
        model = DossierModel(
            id=dossier.id,
            student_id=dossier.student_id,
            student_email=dossier.student_email,
            status=dossier.status.value,
            created_at=dossier.created_at,
            updated_at=dossier.updated_at,
        )
        for doc in dossier.documents:
            model.documents.append(
                SourceDocumentModel(
                    id=doc.id,
                    dossier_id=doc.dossier_id,
                    document_type=doc.document_type.value,
                    storage_key=doc.storage_key,
                    original_file_name=doc.original_file_name,
                    content_type=doc.content_type,
                    file_size_bytes=doc.file_size_bytes,
                    extraction_stage=doc.extraction_stage.value,
                    uploaded_at=doc.uploaded_at,
                )
            )
        for tr in dossier.transitions:
            model.transitions.append(
                StatusTransitionModel(
                    id=tr.id,
                    dossier_id=tr.dossier_id,
                    from_status=tr.from_status.value,
                    to_status=tr.to_status.value,
                    actor_id=tr.actor_id,
                    reason=tr.reason,
                    occurred_at=tr.occurred_at,
                )
            )
        self.session.add(model)

    async def update_async(self, dossier: AdmissionDossierEntity) -> None:
        stmt = (
            select(DossierModel)
            .options(
                selectinload(DossierModel.documents),
                selectinload(DossierModel.transitions),
            )
            .where(DossierModel.id == dossier.id)
        )
        res = await self.session.execute(stmt)
        model = res.scalar_one_or_none()
        if model is None:
            return

        model.status = dossier.status.value
        model.updated_at = dossier.updated_at

        # Sync documents
        existing_doc_ids = {d.id for d in model.documents}
        for doc in dossier.documents:
            if doc.id in existing_doc_ids:
                doc_model = next(d for d in model.documents if d.id == doc.id)
                doc_model.document_type = doc.document_type.value
                doc_model.extraction_stage = doc.extraction_stage.value
            else:
                model.documents.append(
                    SourceDocumentModel(
                        id=doc.id,
                        dossier_id=doc.dossier_id,
                        document_type=doc.document_type.value,
                        storage_key=doc.storage_key,
                        original_file_name=doc.original_file_name,
                        content_type=doc.content_type,
                        file_size_bytes=doc.file_size_bytes,
                        extraction_stage=doc.extraction_stage.value,
                        uploaded_at=doc.uploaded_at,
                    )
                )

        # Sync transitions
        existing_tr_ids = {t.id for t in model.transitions}
        for tr in dossier.transitions:
            if tr.id not in existing_tr_ids:
                model.transitions.append(
                    StatusTransitionModel(
                        id=tr.id,
                        dossier_id=tr.dossier_id,
                        from_status=tr.from_status.value,
                        to_status=tr.to_status.value,
                        actor_id=tr.actor_id,
                        reason=tr.reason,
                        occurred_at=tr.occurred_at,
                    )
                )

    async def add_extracted_field_async(self, field: ExtractedFieldEntity) -> None:
        model = ExtractedFieldModel(
            id=field.id,
            dossier_id=field.dossier_id,
            source_document_id=field.source_document_id,
            field_name=field.field_name,
            normalized_value=field.normalized_value,
            legibility=field.legibility.value,
            source_page=field.source_page,
            reviewer_override=field.reviewer_override,
            reviewed_by=field.reviewed_by,
            reviewed_at=field.reviewed_at,
            extracted_at=field.extracted_at,
        )
        self.session.add(model)

    async def get_fields_by_dossier_id_async(
        self, dossier_id: UUID
    ) -> list[ExtractedFieldEntity]:
        stmt = select(ExtractedFieldModel).where(ExtractedFieldModel.dossier_id == dossier_id)
        res = await self.session.execute(stmt)
        models = res.scalars().all()
        return [
            ExtractedFieldEntity(
                id=m.id,
                dossier_id=m.dossier_id,
                source_document_id=m.source_document_id,
                field_name=m.field_name,
                normalized_value=m.normalized_value,
                legibility=FieldLegibility(m.legibility),
                source_page=m.source_page,
                reviewer_override=m.reviewer_override,
                reviewed_by=m.reviewed_by,
                reviewed_at=m.reviewed_at,
                extracted_at=m.extracted_at,
            )
            for m in models
        ]

    async def update_extracted_field_async(self, field: ExtractedFieldEntity) -> None:
        stmt = (
            update(ExtractedFieldModel)
            .where(ExtractedFieldModel.id == field.id)
            .values(
                reviewer_override=field.reviewer_override,
                reviewed_by=field.reviewed_by,
                reviewed_at=field.reviewed_at,
            )
        )
        await self.session.execute(stmt)

    async def delete_fields_by_dossier_id_async(self, dossier_id: UUID) -> None:
        await self.session.execute(
            delete(ExtractedFieldModel).where(ExtractedFieldModel.dossier_id == dossier_id)
        )

    async def add_review_audit_event_async(
        self,
        dossier_id: UUID,
        actor_id: str,
        action: str,
        field_name: str,
        old_value: str | None,
        new_value: str | None,
    ) -> None:
        self.session.add(
            ReviewAuditEventModel(
                dossier_id=dossier_id,
                actor_id=actor_id,
                action=action,
                field_name=field_name,
                old_value=old_value,
                new_value=new_value,
            )
        )

    async def add_crm_sync_record_async(self, record: CrmSyncRecordEntity) -> None:
        model = CrmSyncRecordModel(
            id=record.id,
            dossier_id=record.dossier_id,
            status=record.status.value,
            crm_record_id=record.crm_record_id,
            error_message=record.error_message,
            attempt_count=record.attempt_count,
            created_at=record.created_at,
            completed_at=record.completed_at,
        )
        self.session.add(model)

    async def get_latest_crm_sync_async(
        self, dossier_id: UUID
    ) -> CrmSyncRecordEntity | None:
        stmt = (
            select(CrmSyncRecordModel)
            .where(CrmSyncRecordModel.dossier_id == dossier_id)
            .order_by(CrmSyncRecordModel.created_at.desc())
            .limit(1)
        )
        res = await self.session.execute(stmt)
        model = res.scalar_one_or_none()
        if model is None:
            return None

        return CrmSyncRecordEntity(
            id=model.id,
            dossier_id=model.dossier_id,
            status=CrmSyncStatus(model.status),
            crm_record_id=model.crm_record_id,
            error_message=model.error_message,
            attempt_count=model.attempt_count,
            created_at=model.created_at,
            completed_at=model.completed_at,
        )

    async def update_crm_sync_record_async(self, record: CrmSyncRecordEntity) -> None:
        stmt = (
            update(CrmSyncRecordModel)
            .where(CrmSyncRecordModel.id == record.id)
            .values(
                status=record.status.value,
                crm_record_id=record.crm_record_id,
                error_message=record.error_message,
                completed_at=record.completed_at,
            )
        )
        await self.session.execute(stmt)

    async def delete_fields_by_dossier_id_async(self, dossier_id: UUID) -> None:
        await self.session.execute(
            delete(ExtractedFieldModel).where(ExtractedFieldModel.dossier_id == dossier_id)
        )

    async def add_review_audit_event_async(
        self,
        dossier_id: UUID,
        actor_id: str,
        action: str,
        field_name: str,
        old_value: str | None,
        new_value: str | None,
    ) -> None:
        self.session.add(
            ReviewAuditEventModel(
                dossier_id=dossier_id,
                actor_id=actor_id,
                action=action,
                field_name=field_name,
                old_value=old_value,
                new_value=new_value,
            )
        )

    async def save_changes_async(self) -> None:
        await self.session.commit()

    def _to_entity(self, model: DossierModel) -> AdmissionDossierEntity:
        return AdmissionDossierEntity(
            id=model.id,
            student_id=model.student_id,
            student_email=model.student_email,
            status=ProcessingStatus(model.status),
            created_at=model.created_at,
            updated_at=model.updated_at,
            documents=[
                SourceDocumentEntity(
                    id=d.id,
                    dossier_id=d.dossier_id,
                    document_type=DocumentType(d.document_type),
                    storage_key=d.storage_key,
                    original_file_name=d.original_file_name,
                    content_type=d.content_type,
                    file_size_bytes=d.file_size_bytes,
                    extraction_stage=ExtractionStage(d.extraction_stage),
                    uploaded_at=d.uploaded_at,
                )
                for d in model.documents
            ],
            transitions=[
                DossierStatusTransitionEntity(
                    id=t.id,
                    dossier_id=t.dossier_id,
                    from_status=ProcessingStatus(t.from_status),
                    to_status=ProcessingStatus(t.to_status),
                    actor_id=t.actor_id,
                    reason=t.reason,
                    occurred_at=t.occurred_at,
                )
                for t in model.transitions
            ],
        )
