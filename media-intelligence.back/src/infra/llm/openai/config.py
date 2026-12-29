from typing import Self

from pydantic import AnyHttpUrl, Field, PositiveFloat, PositiveInt, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class OpenAiLlmConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="OPENAI_")

    base_url: AnyHttpUrl | None = Field(
        default=None,
        description="Базовый URL OpenAI-совместимого шлюза (AiTunnel / OpenRouter / локальный vLLM)",
    )
    api_key: SecretStr | None = Field(
        default=None,
        min_length=1,
        description="API-ключ провайдера; может быть None только для локального шлюза с явно заданным LLM_BASE_URL",
    )
    timeout: PositiveFloat = Field(default=90.0, description="Таймаут одного LLM-запроса в секундах")
    max_retries: PositiveInt = Field(default=2, description="Число встроенных retries SDK на сетевых сбоях")

    @model_validator(mode="after")
    def validate_credentials(self) -> Self:
        has_key = self.api_key is not None and bool(self.api_key.get_secret_value().strip())

        if not has_key and self.base_url is None:
            raise ValueError(
                "OPENAI_API_KEY must be configured (or set explicit LLM_BASE_URL for a keyless local endpoint).",
            )

        return self

    @property
    def effective_api_key(self) -> str:
        if self.api_key is not None and (raw := self.api_key.get_secret_value().strip()):
            return raw
        return "EMPTY"


__all__ = ["OpenAiLlmConfig"]
