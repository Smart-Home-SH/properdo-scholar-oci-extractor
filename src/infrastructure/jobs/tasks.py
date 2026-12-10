import asyncio
import logging
from typing import Coroutine, Any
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
_background_tasks: set[asyncio.Task[Any]] = set()


def _is_redis_configured() -> bool:
    host = (settings.redis_host or "").strip()
    return bool(host) and not (host.startswith("<") and host.endswith(">"))


def _schedule_background(coro: Coroutine[Any, Any, Any], label: str) -> None:
    task = asyncio.create_task(coro)
    _background_tasks.add(task)

    def _on_done(t: asyncio.Task[Any]) -> None:
        _background_tasks.discard(t)
        if t.cancelled():
            return
        exc = t.exception()
        if exc is not None:
            logger.exception("Background task %s failed", label, exc_info=exc)

    task.add_done_callback(_on_done)


def get_storage():
    if settings.storage_provider == "local":
        return LocalFileStorageService(settings.storage_local_dir)
    return S3FileStorageService()


def get_ai_provider():
    if settings.ai_provider == "litellm":
        return LiteLLMAiExtractionProvider()
    return StubAiExtractionProvider()


async def enqueue_extraction_job(dossier_id: UUID, session=None) -> None:
    if _is_redis_configured():
        try:
            redis_settings = RedisSettings(
                host=settings.redis_host.strip(),
                port=settings.redis_port,
                conn_timeout=1,
                conn_retries=0,
            )
            redis = await create_pool(redis_settings)
            try:
                await redis.enqueue_job("run_extraction_task", str(dossier_id))
            finally:
                await redis.aclose()
            return
        except Exception as ex:
            logger.warning(f"Could not enqueue extraction task to Redis arq: {ex}. Running in background.")

    _schedule_background(run_extraction_task(None, str(dossier_id)), f"extraction:{dossier_id}")


async def enqueue_crm_sync_job(dossier_id: UUID, session=None) -> None:
    if _is_redis_configured():
        try:
            redis_settings = RedisSettings(
                host=settings.redis_host.strip(),
                port=settings.redis_port,
                conn_timeout=1,
                conn_retries=0,
            )
            redis = await create_pool(redis_settings)
            try:
                await redis.enqueue_job("run_crm_sync_task", str(dossier_id))
            finally:
                await redis.aclose()
            return
        except Exception as ex:
            logger.warning(f"Could not enqueue CRM sync task to Redis arq: {ex}. Running in background.")

    _schedule_background(run_crm_sync_task(None, str(dossier_id)), f"crm_sync:{dossier_id}")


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
