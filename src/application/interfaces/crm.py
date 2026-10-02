from abc import ABC, abstractmethod
from src.application.dto.crm import CrmSyncResult
from src.domain.entities import AdmissionDossierEntity, ExtractedFieldEntity


class ICrmAdapter(ABC):
    @abstractmethod
    async def sync_dossier_async(
        self, dossier: AdmissionDossierEntity, fields: list[ExtractedFieldEntity]
    ) -> CrmSyncResult:
        pass
