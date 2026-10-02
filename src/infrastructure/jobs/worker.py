from arq.connections import RedisSettings
from src.config import settings
from src.infrastructure.jobs.tasks import run_crm_sync_task, run_extraction_task


class WorkerSettings:
    functions = [run_extraction_task, run_crm_sync_task]
    redis_settings = RedisSettings(host=settings.redis_host, port=settings.redis_port)
