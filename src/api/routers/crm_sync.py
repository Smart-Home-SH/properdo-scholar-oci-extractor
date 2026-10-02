from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from src.api.dependencies import get_crm_adapter, get_repository
from src.api.security import UserTokenPayload, require_internal_only
from src.application.use_cases.crm_sync_use_cases import SyncDossierUseCase
from src.infrastructure.database.repositories.dossier_repository import DossierRepository

router = APIRouter(prefix="/api/v1/crm/admissions", tags=["CRM Sync"])


@router.post("/sync", status_code=status.HTTP_200_OK)
async def sync_dossier(
    dossier_id: UUID = Query(...),
    user: UserTokenPayload = Depends(require_internal_only),
    repository: DossierRepository = Depends(get_repository),
    crm_adapter=Depends(get_crm_adapter),
):
    use_case = SyncDossierUseCase(repository, crm_adapter)
    try:
        await use_case.execute(dossier_id)
        return {"status": "synced", "dossier_id": str(dossier_id)}
    except KeyError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))
    except (ValueError, RuntimeError) as ex:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ex))
