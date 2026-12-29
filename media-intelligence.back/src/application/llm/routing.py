from typing import Annotated, Literal, cast

from contextvars import ContextVar, Token

from pydantic import Field, StringConstraints
from pydantic_settings import BaseSettings, SettingsConfigDict
from werkzeug.local import LocalProxy

from src.domain import EffortTier

type LlmTask = Literal["chapters", "resolution", "translation", "investigation", "synthesis"]

ModelIdStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]


class LlmRoutingConfig(BaseSettings):
    """Таблица маршрутизации прикладных задач LLM на конкретные идентификаторы моделей."""

    model_config = SettingsConfigDict(
        env_prefix="LLM_ROUTING__",
        env_nested_delimiter="__",
    )

    default_model: ModelIdStr = Field(default="gpt-5.4-mini", description="Модель по умолчанию")
    tasks: dict[LlmTask, ModelIdStr] = Field(
        default_factory=dict,
        description="Переопределение моделей по прикладным задачам",
    )
    by_effort: dict[EffortTier, dict[LlmTask, ModelIdStr]] = Field(
        default_factory=dict,
        description="Переопределение моделей по паре (effort, task)",
    )

    def resolve(self, task: LlmTask, *, effort: EffortTier | None = None) -> str:
        if (
            effort is not None
            and (tier_overrides := self.by_effort.get(effort))
            and (tier_model := tier_overrides.get(task)) is not None
        ):
            return tier_model

        return self.tasks.get(task, self.default_model)


_llm_routing_var: ContextVar[LlmRoutingConfig] = ContextVar("llm_routing")

llm_routing: LlmRoutingConfig = cast(
    LlmRoutingConfig,
    LocalProxy(_llm_routing_var, unbound_message="LlmRoutingConfig is not initialized."),
)


def bind_llm_routing(config: LlmRoutingConfig) -> Token[LlmRoutingConfig]:
    return _llm_routing_var.set(config)


def resolve_llm_model(task: LlmTask, *, effort: EffortTier | None = None) -> str:
    return llm_routing.resolve(task, effort=effort)


__all__ = [
    "LlmRoutingConfig",
    "LlmTask",
    "ModelIdStr",
    "bind_llm_routing",
    "llm_routing",
    "resolve_llm_model",
]
