from typing import Annotated

from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, NonNegativeInt, StringConstraints
from pydantic.alias_generators import to_camel

from src.domain.timeline import TimelineItemKind

ChapterTitleStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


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


class DraftChapterLLMItem(BaseModel):
    start_ms: NonNegativeInt = Field(description="Время начала тематического блока в миллисекундах от 0")
    title: ChapterTitleStr = Field(description="Короткий ёмкий заголовок главы на языке записи (3–8 слов)")
    summary: str | None = Field(
        default=None,
        max_length=600,
        description="Краткое резюме обсуждаемой в главе темы (1–2 предложения)",
    )
    preview_anchor_index: NonNegativeInt | None = Field(
        default=None,
        description="Индекс визуального якоря [V#<index>] из дайджеста, лучше всего иллюстрирующего тему главы",
    )


class GeneratedChaptersLLMOutput(BaseModel):
    chapters: list[DraftChapterLLMItem] = Field(
        min_length=1,
        max_length=25,
        description="Упорядоченный по возрастанию времени список смысловых глав записи",
    )
