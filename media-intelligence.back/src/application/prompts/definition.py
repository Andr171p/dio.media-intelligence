from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, StringConstraints

from src.application.llm import LlmTask, llm_client, resolve_llm_model
from src.domain import EffortTier

PromptKeyStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
PromptText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=32_000)]


class StructuredPrompt[OutT: BaseModel](BaseModel):
    """Декларативная спецификация версионированного промпта со строгой выходной схемой."""

    model_config = ConfigDict(frozen=True)

    key: PromptKeyStr = Field(description="Стабильный идентификатор промпта для логов, трейсов и кэш-ключей")
    version: PositiveInt = Field(default=1, description="Монотонная версия промпта")
    task: LlmTask = Field(description="Прикладная категория задачи для выбора модели в LlmRoutingConfig")
    system_prompt: PromptText = Field(description="Системная инструкция модели")
    response_schema: type[OutT] = Field(description="Pydantic-схема Structured Outputs")
    temperature: float = Field(default=0.1, ge=0.0, le=2.0, description="Температура генерации")
    max_output_tokens: PositiveInt | None = Field(default=None, description="Лимит выходных токенов")

    @property
    def fingerprint(self) -> str:
        return f"{self.key}@v{self.version}"


async def execute_structured_prompt[OutT: BaseModel](
    prompt: StructuredPrompt[OutT],
    *,
    user_prompt: str,
    effort: EffortTier | None = None,
) -> OutT:
    model = resolve_llm_model(prompt.task, effort=effort)
    return await llm_client.generate_structured(
        model=model,
        system_prompt=prompt.system_prompt,
        user_prompt=user_prompt,
        response_schema=prompt.response_schema,
        temperature=prompt.temperature,
        max_output_tokens=prompt.max_output_tokens,
    )


__all__ = ["PromptKeyStr", "PromptText", "StructuredPrompt", "execute_structured_prompt"]
