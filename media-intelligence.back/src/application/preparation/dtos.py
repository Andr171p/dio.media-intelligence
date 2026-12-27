"""Контракты запуска подготовки и снимка её прогресса."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class StartPreparationDTO(BaseModel):
    """Запрос на асинхронную подготовку записи."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")

    analysis_profile_version_id: UUID | None = Field(
        default=None,
        description="Версия профиля анализа. На этом этапе только сохраняется в снимке подготовки.",
    )


class PreparationSourcePlan(BaseModel):
    """План обработки одного источника записи."""

    model_config = ConfigDict(frozen=True)

    source_id: UUID
    asset_id: UUID
    operation: str
    params: dict[str, object]


class PreparationJobSnapshot(BaseModel):
    """Состояние processing job, сохранённое в снимке подготовки записи."""

    source_id: UUID
    asset_id: UUID
    job_id: UUID
    operation: str
    status: str


class PreparationPollResult(BaseModel):
    """Результат одного опроса Media job. Workflow сам решает, ждать ли ещё."""

    source_id: UUID
    job_id: UUID
    status: str
    terminal: bool
    succeeded: bool


class PreparationPlan(BaseModel):
    """Список источников, которые нужно обработать в текущей подготовке."""

    recording_id: UUID
    language: str | None = None
    sources: list[PreparationSourcePlan]


__all__ = [
    "PreparationJobSnapshot",
    "PreparationPlan",
    "PreparationPollResult",
    "PreparationSourcePlan",
    "StartPreparationDTO",
]
