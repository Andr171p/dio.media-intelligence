from typing import Self

from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, NonNegativeInt, model_validator
from pydantic.alias_generators import to_camel

from src.domain.timeline import TimelineItemKind


class TimelineFilterDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, frozen=True)

    kind: TimelineItemKind | None = Field(default=None, description="Фильтр по виду события шкалы")
    from_ms: NonNegativeInt | None = Field(default=None, description="Начало временного окна (мс)")
    to_ms: NonNegativeInt | None = Field(default=None, description="Конец временного окна (мс)")

    @model_validator(mode="after")
    def validate_window(self) -> Self:
        if self.from_ms is not None and self.to_ms is not None and self.to_ms < self.from_ms:
            raise ValueError("toMs must be greater than or equal to fromMs")
        return self


class TimelineItemResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True, frozen=True)

    id: UUID
    timeline_revision_id: UUID
    recording_id: UUID
    source_id: UUID

    kind: TimelineItemKind
    start_ms: NonNegativeInt
    end_ms: NonNegativeInt | None

    speaker_key: str | None = None
    speaker_label: str | None = Field(
        default=None,
        description="Динамически разрешённое имя или метка спикера из актуальной SpeakerRevision",
    )
    participant_id: UUID | None = Field(
        default=None,
        description="Идентификатор подтверждённого участника из актуальной SpeakerRevision",
    )

    text: str | None = None
    payload: dict[str, object]
    created_at: AwareDatetime


class TimelineChapterResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True, frozen=True)

    id: UUID
    timeline_revision_id: UUID
    recording_id: UUID

    position: NonNegativeInt
    start_ms: NonNegativeInt
    end_ms: NonNegativeInt

    title: str
    summary: str | None = None
    preview_item_id: UUID | None = None
    created_at: AwareDatetime


__all__ = [
    "TimelineChapterResponse",
    "TimelineFilterDTO",
    "TimelineItemResponse",
]
