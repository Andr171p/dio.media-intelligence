from openai import APIError, AsyncOpenAI, OpenAIError
from pydantic import BaseModel

from src.application.llm import LlmStructuredOutputError, LlmUnavailableError

from .config import OpenAiLlmConfig


class OpenAiLlmClient:
    def __init__(self, config: OpenAiLlmConfig) -> None:
        self._config = config
        self._client = AsyncOpenAI(
            api_key=config.effective_api_key,
            base_url=str(config.base_url) if config.base_url is not None else None,
            timeout=config.timeout,
            max_retries=config.max_retries,
        )

    async def generate_structured[SchemaT: BaseModel](
        self,
        *,
        model: str,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[SchemaT],
        temperature: float = 0.1,
        max_output_tokens: int | None = None,
    ) -> SchemaT:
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
            raise LlmUnavailableError(f"LLM request failed for model {model!r}: {exc}") from exc

        if not completion.choices:
            raise LlmStructuredOutputError("LLM returned no completion choices.")

        message = completion.choices[0].message
        if message.refusal:
            raise LlmStructuredOutputError(f"LLM refused structured generation: {message.refusal}")

        if (parsed := message.parsed) is None:
            raise LlmStructuredOutputError("LLM failed to produce a valid structured payload.")

        return parsed

    async def close(self) -> None:
        await self._client.close()


__all__ = ["OpenAiLlmClient"]
