"""Контракты окна Timeline для пользовательского чтения."""

from collections.abc import Mapping
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from src.domain.timeline import TimelineItemKind, TimelineRevisionStatus


class TimelineItemResponse(BaseModel):
    """Элемент шкалы в окне чтения: речь, кадр или пропуск."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)

    id: UUID
    source_id: UUID
    kind: TimelineItemKind
    start_ms: int
    end_ms: int | None = None
    speaker_key: str | None = None
    text: str | None = None
    payload: Mapping[str, object] = Field(default_factory=dict)


class TimelineWindowResponse(BaseModel):
    """Окно текущей опубликованной ревизии Timeline."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    recording_id: UUID
    timeline_revision_id: UUID
    status: TimelineRevisionStatus
    from_ms: int | None = None
    to_ms: int | None = None
    items: list[TimelineItemResponse] = Field(default_factory=list)
    created_at: AwareDatetime
    updated_at: AwareDatetime


__all__ = ["TimelineItemResponse", "TimelineWindowResponse"]
