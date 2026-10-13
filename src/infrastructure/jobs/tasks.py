import logging
from uuid import UUID
from arq import create_pool
from arq.connections import RedisSettings
from src.config import settings
from src.infrastructure.ai.litellm_provider import LiteLLMAiExtractionProvider
from src.infrastructure.ai.stub_provider import StubAiExtractionProvider
from src.infrastructure.crm.stub_crm import StubCrmAdapter
from src.infrastructure.database.db import async_session_factory
from src.infrastructure.database.repositories.dossier_repository import DossierRepository
from src.infrastructure.storage.local_storage import LocalFileStorageService
from src.infrastructure.storage.s3_storage import S3FileStorageService

logger = logging.getLogger(__name__)


def get_storage():
    if settings.storage_provider == "local":
        return LocalFileStorageService(settings.storage_local_dir)
    return S3FileStorageService()


def get_ai_provider():
    if settings.ai_provider.lower() in ("litellm", "ollama", "gemini"):
        return LiteLLMAiExtractionProvider()
    return StubAiExtractionProvider()


async def enqueue_extraction_job(dossier_id: UUID, session=None) -> None:
    try:
        redis_settings = RedisSettings(host=settings.redis_host, port=settings.redis_port)
        redis = await create_pool(redis_settings)
        await redis.enqueue_job("run_extraction_task", str(dossier_id))
    except Exception as ex:
        logger.warning(f"Could not enqueue extraction task to Redis arq: {ex}. Executing inline/fallback.")
        ctx = {"db_session": session} if session else None
        await run_extraction_task(ctx, str(dossier_id))


async def enqueue_crm_sync_job(dossier_id: UUID, session=None) -> None:
    try:
        redis_settings = RedisSettings(host=settings.redis_host, port=settings.redis_port)
        redis = await create_pool(redis_settings)
        await redis.enqueue_job("run_crm_sync_task", str(dossier_id))
    except Exception as ex:
        logger.warning(f"Could not enqueue CRM sync task to Redis arq: {ex}. Executing inline/fallback.")
        ctx = {"db_session": session} if session else None
        await run_crm_sync_task(ctx, str(dossier_id))


async def run_extraction_task(ctx: dict | None, dossier_id_str: str) -> None:
    from src.application.use_cases.extraction_use_cases import TriggerExtractionUseCase

    dossier_id = UUID(dossier_id_str)
    if ctx and "db_session" in ctx and ctx["db_session"] is not None:
        session = ctx["db_session"]
        repo = DossierRepository(session)
        storage = get_storage()
        ai_provider = get_ai_provider()
        use_case = TriggerExtractionUseCase(repo, ai_provider, storage)
        await use_case.execute(dossier_id)
    else:
        async with async_session_factory() as session:
            repo = DossierRepository(session)
            storage = get_storage()
            ai_provider = get_ai_provider()
            use_case = TriggerExtractionUseCase(repo, ai_provider, storage)
            await use_case.execute(dossier_id)


async def run_crm_sync_task(ctx: dict | None, dossier_id_str: str) -> None:
    from src.application.use_cases.crm_sync_use_cases import SyncDossierUseCase

    dossier_id = UUID(dossier_id_str)
    if ctx and "db_session" in ctx and ctx["db_session"] is not None:
        session = ctx["db_session"]
        repo = DossierRepository(session)
        crm_adapter = StubCrmAdapter()
        use_case = SyncDossierUseCase(repo, crm_adapter)
        await use_case.execute(dossier_id)
    else:
        async with async_session_factory() as session:
            repo = DossierRepository(session)
            crm_adapter = StubCrmAdapter()
            use_case = SyncDossierUseCase(repo, crm_adapter)
            await use_case.execute(dossier_id)
