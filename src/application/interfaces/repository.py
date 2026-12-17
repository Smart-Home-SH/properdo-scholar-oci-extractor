from abc import ABC, abstractmethod
from datetime import datetime, timezone
from uuid import UUID, uuid4
from pydantic import BaseModel, Field
from src.domain.entities import AdmissionDossierEntity, ExtractedFieldEntity
from src.domain.enums import CrmSyncStatus


class CrmSyncRecordEntity(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    dossier_id: UUID
    status: CrmSyncStatus = CrmSyncStatus.PENDING
    crm_record_id: str | None = None
    error_message: str | None = None
    attempt_count: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: datetime | None = None


class IDossierRepository(ABC):
    @abstractmethod
    async def get_all_async(self) -> list[AdmissionDossierEntity]:
        pass

    @abstractmethod
    async def get_by_id_async(self, dossier_id: UUID) -> AdmissionDossierEntity | None:
        pass

    @abstractmethod
    async def get_by_id_with_documents_async(
        self, dossier_id: UUID
    ) -> AdmissionDossierEntity | None:
        pass

    @abstractmethod
    async def add_async(self, dossier: AdmissionDossierEntity) -> None:
        pass

    @abstractmethod
    async def update_async(self, dossier: AdmissionDossierEntity) -> None:
        pass

    @abstractmethod
    async def add_extracted_field_async(self, field: ExtractedFieldEntity) -> None:
        pass

    @abstractmethod
    async def get_fields_by_dossier_id_async(
        self, dossier_id: UUID
    ) -> list[ExtractedFieldEntity]:
        pass

    @abstractmethod
    async def update_extracted_field_async(self, field: ExtractedFieldEntity) -> None:
        pass

    @abstractmethod
    async def delete_fields_by_dossier_id_async(self, dossier_id: UUID) -> None:
        pass

    @abstractmethod
    async def add_crm_sync_record_async(self, record: CrmSyncRecordEntity) -> None:
        pass

    @abstractmethod
    async def get_latest_crm_sync_async(
        self, dossier_id: UUID
    ) -> CrmSyncRecordEntity | None:
        pass

    @abstractmethod
    async def update_crm_sync_record_async(self, record: CrmSyncRecordEntity) -> None:
        pass

    @abstractmethod
    async def add_review_audit_event_async(
        self,
        dossier_id: UUID,
        actor_id: str,
        action: str,
        field_name: str,
        old_value: str | None,
        new_value: str | None,
    ) -> None:
        pass

    @abstractmethod
    async def save_changes_async(self) -> None:
        pass
