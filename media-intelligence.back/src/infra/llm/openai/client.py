from openai import APIError, AsyncOpenAI, OpenAIError
from pydantic import BaseModel

from src.application.llm import LlmStructuredOutputError, LlmTask, LlmUnavailableError

from .config import OpenAiLlmConfig


class OpenAiLlmClient:
    def __init__(self, config: OpenAiLlmConfig) -> None:
        self._config = config
        self._client = AsyncOpenAI(
            api_key=self._config.api_key.get_secret_value(),
            base_url=str(self._config.base_url) if self._config.base_url is not None else None,
            timeout=self._config.timeout,
            max_retries=self._config.max_retries,
        )

    def select_model_for_task(self, task: LlmTask) -> str:
        task_models: dict[LlmTask, str | None] = {
            "chapters": self._config.chapters_model,
            "resolution": self._config.resolution_model,
            "translation": self._config.translation_model,
            "investigation": self._config.investigation_model,
            "synthesis": self._config.synthesis_model,
        }
        selected = task_models.get(task)
        return selected.strip() if selected and selected.strip() else self._config.default_model

    async def generate_structured[SchemaT: BaseModel](
        self,
        *,
        task: LlmTask,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[SchemaT],
        temperature: float = 0.1,
        max_output_tokens: int | None = None,
    ) -> SchemaT:
        model = self.select_model_for_task(task)

        try:
            completion = await self._client.chat.completions.parse(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                response_format=response_schema,
                temperature=temperature,
                max_completion_tokens=max_output_tokens,
            )
        except (APIError, OpenAIError) as exc:
            raise LlmUnavailableError(f"LLM request failed for task {task!r}: {exc}") from exc

        if not completion.choices:
            raise LlmStructuredOutputError("LLM returned no completion choices.")

        message = completion.choices[0].message
        if message.refusal:
            raise LlmStructuredOutputError(f"LLM refused structured generation: {message.refusal}")

        if (parsed := message.parsed) is None:
            raise LlmStructuredOutputError("LLM failed to produce a valid structured payload.")

        return parsed

    async def close(self) -> None:
        if self._client is not None:
            await self._client.close()
            self._client = None


__all__ = ["OpenAiLlmClient"]
