from typing import Annotated

from pydantic import Field, StringConstraints, PositiveInt
from pydantic_settings import SettingsConfigDict

from src.infra.services.base import SrvBaseConfig

S3_CONNECTOR_LIMIT = 100
S3_CONNECTOR_LIMIT_PER_HOST = 50
S3_DNS_CACHE_TTL_SEC = 300

StrNonEmpty = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


class SrvMediaConfig(SrvBaseConfig):
    model_config = SettingsConfigDict(env_prefix="SRV_MEDIA_")

    namespace: StrNonEmpty = Field(default="dios.media-intelligence", description="Пространство имён")

    download_chunk_size: PositiveInt = Field(
        default=64 * 1024,
        description="Размер чанка при потоковом скачивании объекта из S3",
    )
    download_connect_timeout: PositiveInt = Field(default=30, description="Таймаут на установку соединения с S3")
    download_sock_read_timeout: PositiveInt = Field(default=60, description="Таймаут на чтение байтов из сокета")
