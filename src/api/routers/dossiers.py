from uuid import UUID
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import RedirectResponse, StreamingResponse
import io

from src.api.dependencies import get_repository, get_storage_service
from src.api.security import UserTokenPayload, require_staff_only, require_student_or_staff
from src.application.dto.intake import DossierUploadResponse, FileUploadInput
from src.application.dto.review import ConfirmDossierRequest, DossierSummaryResponse, PrefillResponse
from src.application.use_cases.intake_use_cases import UploadDossierUseCase
from src.application.use_cases.review_use_cases import ConfirmDossierUseCase, GetPrefillUseCase, ListDossiersUseCase
from src.infrastructure.database.repositories.dossier_repository import DossierRepository
from src.infrastructure.jobs.tasks import enqueue_crm_sync_job, enqueue_extraction_job
from src.infrastructure.audit.audit_service import AuditService
from src.api.dependencies import get_audit_service, get_storage_service

router = APIRouter(prefix="/api/v1/admissions/dossiers", tags=["Dossiers"])


@router.post("/uploads", response_model=DossierUploadResponse)
async def upload_dossier(
    files: list[UploadFile] = File(...),
    user: UserTokenPayload = Depends(require_student_or_staff),
    repository: DossierRepository = Depends(get_repository),
    storage=Depends(get_storage_service),
):
    upload_inputs: list[FileUploadInput] = []
    for f in files:
        content = await f.read()
        upload_inputs.append(
            FileUploadInput(
                file_name=f.filename or "file",
                content_type=f.content_type or "application/octet-stream",
                content=content,
            )
        )

    use_case = UploadDossierUseCase(repository, storage)
    result = await use_case.execute(user.user_id, user.email, upload_inputs)

    await enqueue_extraction_job(result.dossier_id, session=repository.session)

    return result


@router.post("/{dossier_id}/extract", status_code=status.HTTP_202_ACCEPTED)
async def trigger_extraction(
    dossier_id: UUID,
    user: UserTokenPayload = Depends(require_staff_only),
    repository: DossierRepository = Depends(get_repository),
):
    await enqueue_extraction_job(dossier_id, session=repository.session)
    return {"status": "accepted", "dossier_id": str(dossier_id)}


@router.get("/{dossier_id}/prefill", response_model=PrefillResponse)
async def get_prefill(
    dossier_id: UUID,
    user: UserTokenPayload = Depends(require_student_or_staff),
    repository: DossierRepository = Depends(get_repository),
):
    use_case = GetPrefillUseCase(repository)
    try:
        return await use_case.execute(dossier_id)
    except KeyError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.post("/{dossier_id}/confirm", status_code=status.HTTP_200_OK)
async def confirm_dossier(
    dossier_id: UUID,
    request: ConfirmDossierRequest,
    user: UserTokenPayload = Depends(require_student_or_staff),
    repository: DossierRepository = Depends(get_repository),
    audit_service: AuditService = Depends(get_audit_service),
):
    use_case = ConfirmDossierUseCase(repository, audit_service)
    try:
        await use_case.execute(dossier_id, user.user_id, request)
        await enqueue_crm_sync_job(dossier_id, session=repository.session)
        return {"status": "confirmed"}
    except KeyError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))
    except Exception as ex:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ex))


@router.get("", response_model=list[DossierSummaryResponse])
async def list_dossiers(
    user: UserTokenPayload = Depends(require_staff_only),
    repository: DossierRepository = Depends(get_repository),
):
    use_case = ListDossiersUseCase(repository)
    return await use_case.execute()


@router.get("/{dossier_id}/documents/{document_id}")
async def serve_document(
    dossier_id: UUID,
    document_id: UUID,
    user: UserTokenPayload = Depends(require_staff_only),
    repository: DossierRepository = Depends(get_repository),
    storage=Depends(get_storage_service),
):
    dossier = await repository.get_by_id_with_documents_async(dossier_id)
    if dossier is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dossier not found")

    doc = next((d for d in dossier.documents if d.id == document_id), None)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    public_url = storage.get_public_url(doc.storage_key)
    if public_url:
        return RedirectResponse(url=public_url)

    file_bytes = await storage.download_async(doc.storage_key)
    return StreamingResponse(io.BytesIO(file_bytes), media_type=doc.content_type)
