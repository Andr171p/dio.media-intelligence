from typing import Annotated

from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, NonNegativeInt, PositiveInt, StringConstraints
from pydantic.alias_generators import to_camel

from src.application.progress import ProgressSnapshot
from src.domain.recordings import CaptureMode, EffortTier, RecordingStatus, SourceOrigin

StrNonEmpty = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
SearchStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class RecordingFilterDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, frozen=True)

    status: RecordingStatus | None = Field(default=None, description="Фильтр по статусу записи")
    search: SearchStr | None = Field(default=None, description="Поисковый запрос по названию записи")


class AttachSourceInputDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    asset_id: UUID
    origin: SourceOrigin = SourceOrigin.UPLOAD
    capture: CaptureMode = CaptureMode.BATCH
    duration_ms: PositiveInt | None = None


class CreateRecordingDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    title: StrNonEmpty = Field(max_length=500, description="Название записи")
    context: str | None = Field(
        default=None,
        max_length=20_000,
        description="Дополнительный контекст (для полноты анализа)",
    )
    language: str | None = Field(
        default=None,
        max_length=32,
        description="Основной язык говорящих на записи",
        examples=["ru", "en"],
    )
    recorded_on: AwareDatetime | None = Field(default=None, description="Когда была сделана запись")
    effort: EffortTier = Field(default=EffortTier.BALANCED, description="Усилие анализа")
    sources: tuple[AttachSourceInputDTO, ...] = Field(default=(), description="Прикреплённые источники")


class UpdateRecordingDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    title: StrNonEmpty | None = Field(default=None, max_length=500)
    context: str | None = Field(default=None, max_length=20_000)
    language: str | None = Field(default=None, max_length=32)
    recorded_on: AwareDatetime | None = None
    effort: EffortTier | None = None


class RecordingSourceResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True, frozen=True)

    id: UUID
    asset_id: UUID

    origin: SourceOrigin
    capture: CaptureMode

    position: int
    offset_ms: int
    duration_ms: int | None

    meta: dict[str, object]

    created_at: AwareDatetime
    updated_at: AwareDatetime


class RecordingSummaryDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True, frozen=True)

    id: UUID
    organization_id: UUID
    created_by: UUID

    title: str
    language: str | None
    recorded_on: AwareDatetime | None

    effort: EffortTier
    status: RecordingStatus

    active_preparation_id: UUID | None
    current_timeline_revision_id: UUID | None
    current_speaker_revision_id: UUID | None
    sources_count: NonNegativeInt

    created_at: AwareDatetime
    updated_at: AwareDatetime


class RecordingDetailDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True, frozen=True)

    id: UUID
    organization_id: UUID
    created_by: UUID

    title: str
    context: str | None
    language: str | None
    recorded_on: AwareDatetime | None

    effort: EffortTier
    status: RecordingStatus

    active_preparation_id: UUID | None
    current_timeline_revision_id: UUID | None
    current_speaker_revision_id: UUID | None

    limitations: dict[str, object] | None
    sources: tuple[RecordingSourceResponse, ...]
    progress: ProgressSnapshot | None = None

    created_at: AwareDatetime
    updated_at: AwareDatetime


__all__ = [
    "AttachSourceInputDTO",
    "CreateRecordingDTO",
    "RecordingDetailDTO",
    "RecordingFilterDTO",
    "RecordingSourceResponse",
    "RecordingSummaryDTO",
    "SearchStr",
    "StrNonEmpty",
    "UpdateRecordingDTO",
]
