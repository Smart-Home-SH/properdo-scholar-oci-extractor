from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from src.config import settings
from src.infrastructure.ai.litellm_provider import LiteLLMAiExtractionProvider
from src.infrastructure.ai.stub_provider import StubAiExtractionProvider
from src.infrastructure.audit.audit_service import AuditService
from src.infrastructure.crm.stub_crm import StubCrmAdapter
from src.infrastructure.database.db import get_db_session
from src.infrastructure.database.repositories.dossier_repository import DossierRepository
from src.infrastructure.storage.local_storage import LocalFileStorageService
from src.infrastructure.storage.s3_storage import S3FileStorageService


def get_repository(session: AsyncSession = Depends(get_db_session)) -> DossierRepository:
    return DossierRepository(session)


def get_audit_service(session: AsyncSession = Depends(get_db_session)) -> AuditService:
    return AuditService(session)


def get_storage_service():
    if settings.storage_provider == "local":
        return LocalFileStorageService(settings.storage_local_dir)
    return S3FileStorageService()


def get_ai_provider():
    if settings.ai_provider.lower() in ("litellm", "ollama", "gemini"):
        return LiteLLMAiExtractionProvider()
    return StubAiExtractionProvider()


def get_crm_adapter():
    return StubCrmAdapter()
