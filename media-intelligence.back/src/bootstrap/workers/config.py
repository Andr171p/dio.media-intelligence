from datetime import timedelta

from pydantic import PositiveInt
from pydantic_settings import BaseSettings, SettingsConfigDict


class PreparationWorkerConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PREPARATION_WORKER_")

    max_concurrent_activities: PositiveInt = 16
    max_concurrent_workflow_tasks: PositiveInt = 16
    graceful_shutdown_timeout: timedelta = timedelta(seconds=30)


__all__ = ["PreparationWorkerConfig"]
