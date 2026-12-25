from typing import Annotated

from pydantic import Field, StringConstraints
from pydantic_settings import SettingsConfigDict

from src.infra.services.base import SrvBaseConfig

StrNonEmpty = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


class SrvMediaConfig(SrvBaseConfig):
    model_config = SettingsConfigDict(env_prefix="SRV_MEDIA_")

    namespace: StrNonEmpty = Field(default="media-intelligence", description="Пространство имён")
