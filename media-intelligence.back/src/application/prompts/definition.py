from typing import Annotated

from pydantic import BaseModel, Field, PositiveInt, StringConstraints

TextNonEmpty = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class PromptDefinition(BaseModel):
    version: PositiveInt = Field(default=1, description="Монотонная версия промпта")
    system_prompt: TextNonEmpty = Field(description="Системный промпт")
    temperature: float = Field(default=0.8, ge=0, le=2, description="Креативность и детерминированность модели")


__all__ = ["PromptDefinition"]
