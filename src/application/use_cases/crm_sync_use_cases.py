from datetime import datetime, timezone
from uuid import UUID
from src.application.interfaces.crm import ICrmAdapter
from src.application.interfaces.repository import CrmSyncRecordEntity, IDossierRepository
from src.domain.enums import CrmSyncStatus, ProcessingStatus


class SyncDossierUseCase:
    def __init__(self, repository: IDossierRepository, crm_adapter: ICrmAdapter):
        self.repository = repository
        self.crm_adapter = crm_adapter

    async def execute(self, dossier_id: UUID) -> None:
        dossier = await self.repository.get_by_id_with_documents_async(dossier_id)
        if dossier is None:
            raise KeyError(f"Dossier {dossier_id} not found")

        if dossier.status != ProcessingStatus.SUBMITTED:
            raise ValueError(f"Dossier {dossier_id} is not in Submitted status (current: {dossier.status.name})")

        existing_sync = await self.repository.get_latest_crm_sync_async(dossier_id)
        if existing_sync and existing_sync.status == CrmSyncStatus.SUCCESS:
            return  # Idempotent

        fields = await self.repository.get_fields_by_dossier_id_async(dossier_id)

        sync_record = CrmSyncRecordEntity(
            dossier_id=dossier.id,
            status=CrmSyncStatus.IN_PROGRESS,
            attempt_count=(existing_sync.attempt_count if existing_sync else 0) + 1,
        )
        await self.repository.add_crm_sync_record_async(sync_record)
        await self.repository.save_changes_async()

        result = await self.crm_adapter.sync_dossier_async(dossier, fields)

        sync_record.status = CrmSyncStatus.SUCCESS if result.success else CrmSyncStatus.FAILED
        sync_record.crm_record_id = result.crm_record_id
        sync_record.error_message = result.error_message
        sync_record.completed_at = datetime.now(timezone.utc)
        await self.repository.update_crm_sync_record_async(sync_record)
        await self.repository.save_changes_async()

        if not result.success:
            raise RuntimeError(f"CRM sync failed: {result.error_message}")
