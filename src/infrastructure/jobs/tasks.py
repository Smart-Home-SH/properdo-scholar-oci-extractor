import asyncio
from contextlib import asynccontextmanager
import logging
from typing import Any, Callable, Coroutine
from uuid import UUID
from arq import create_pool
from arq.connections import RedisSettings
from src.api.dependencies import get_ai_provider, get_crm_adapter, get_storage_service
from src.config import settings
from src.infrastructure.database.db import async_session_factory
from src.infrastructure.database.repositories.dossier_repository import DossierRepository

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


@asynccontextmanager
async def _task_session(ctx: dict | None):
    if ctx and ctx.get("db_session") is not None:
        yield ctx["db_session"]
        return
    async with async_session_factory() as session:
        yield session


async def _enqueue_job(
    job_name: str,
    dossier_id: UUID,
    fallback_fn: Callable[[dict | None, str], Coroutine[Any, Any, None]],
) -> None:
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
                await redis.enqueue_job(job_name, str(dossier_id))
            finally:
                await redis.aclose()
            return
        except Exception as ex:
            logger.warning(f"Could not enqueue {job_name} to Redis arq: {ex}. Running in background.")

    _schedule_background(fallback_fn(None, str(dossier_id)), f"{job_name}:{dossier_id}")


async def enqueue_extraction_job(dossier_id: UUID, session=None) -> None:
    await _enqueue_job("run_extraction_task", dossier_id, run_extraction_task)


async def enqueue_crm_sync_job(dossier_id: UUID, session=None) -> None:
    await _enqueue_job("run_crm_sync_task", dossier_id, run_crm_sync_task)


async def run_extraction_task(ctx: dict | None, dossier_id_str: str) -> None:
    from src.application.use_cases.extraction_use_cases import TriggerExtractionUseCase

    dossier_id = UUID(dossier_id_str)
    async with _task_session(ctx) as session:
        use_case = TriggerExtractionUseCase(
            DossierRepository(session), get_ai_provider(), get_storage_service()
        )
        await use_case.execute(dossier_id)


async def run_crm_sync_task(ctx: dict | None, dossier_id_str: str) -> None:
    from src.application.use_cases.crm_sync_use_cases import SyncDossierUseCase

    dossier_id = UUID(dossier_id_str)
    async with _task_session(ctx) as session:
        use_case = SyncDossierUseCase(DossierRepository(session), get_crm_adapter())
        await use_case.execute(dossier_id)
