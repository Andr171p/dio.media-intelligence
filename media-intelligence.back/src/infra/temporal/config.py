"""Настройки подключения к Temporal и worker подготовки."""

from datetime import timedelta

from pydantic import Field, PositiveInt
from pydantic_settings import BaseSettings, SettingsConfigDict


class TemporalConfig(BaseSettings):
    """Адрес Temporal и лимиты worker, читаются из переменных ``TEMPORAL_``."""

    model_config = SettingsConfigDict(env_prefix="TEMPORAL_")

    address: str = Field(default="localhost:7234", description="Адрес Temporal frontend")
    namespace: str = Field(default="default")
    max_concurrent_activities: PositiveInt = Field(
        default=16,
        description="Максимальное число параллельно запускаемых activities",
    )
    graceful_shutdown_timeout: timedelta = Field(default=timedelta(seconds=30))


__all__ = ["TemporalConfig"]
