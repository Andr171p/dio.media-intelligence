from pydantic import AnyHttpUrl, Field, PositiveFloat, PositiveInt, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.application.llm import LlmTask


class OpenAiLlmConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LLM_")

    base_url: AnyHttpUrl | None = Field(
        default=None,
        description="Базовый URL OpenAI-совместимого шлюза (AiTunnel / OpenRouter / vLLM)",
    )
    api_key: SecretStr | None = Field(default=None, description="API-ключ LLM провайдера")
    timeout: PositiveFloat = Field(default=90.0, description="Таймаут одного LLM-запроса в секундах")
    max_retries: PositiveInt = Field(default=2, description="Число встроенных retries SDK на сетевых сбоях")

    default_model: str = Field(default="gpt-5.4-mini", description="Модель по умолчанию")
    chapters_model: str | None = Field(default=None, description="Модель генерации тематических глав")
    resolution_model: str | None = Field(default=None, description="Модель разрешения спикеров")
    translation_model: str | None = Field(default=None, description="Модель перевода субтитров")
    investigation_model: str | None = Field(default=None, description="Модель агентского исследования")
    synthesis_model: str | None = Field(default=None, description="Модель финального синтеза анализа")

    def model_for_task(self, task: LlmTask) -> str:
        task_models: dict[LlmTask, str | None] = {
            "chapters": self.chapters_model,
            "resolution": self.resolution_model,
            "translation": self.translation_model,
            "investigation": self.investigation_model,
            "synthesis": self.synthesis_model,
        }
        selected = task_models.get(task)
        return selected.strip() if selected and selected.strip() else self.default_model


__all__ = ["OpenAiLlmConfig"]
