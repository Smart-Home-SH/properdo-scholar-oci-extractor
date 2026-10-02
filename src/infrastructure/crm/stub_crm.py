import uuid
from src.application.dto.crm import CrmSyncResult
from src.application.interfaces.crm import ICrmAdapter
from src.domain.entities import AdmissionDossierEntity, ExtractedFieldEntity


class StubCrmAdapter(ICrmAdapter):
    async def sync_dossier_async(
        self, dossier: AdmissionDossierEntity, fields: list[ExtractedFieldEntity]
    ) -> CrmSyncResult:
        crm_id = f"CRM-STUB-{uuid.uuid4().hex[:8].upper()}"
        return CrmSyncResult(success=True, crm_record_id=crm_id)
