from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, NonNegativeInt
from pydantic.alias_generators import to_camel

from src.application.progress import ProgressSnapshot
from src.domain.recordings import EffortTier, PreparationStage, PreparationStatus


class RequestPreparationDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    effort: EffortTier | None = Field(
        default=None,
        description="Режим качества подготовки; если не задан, берётся текущий effort записи",
    )
    force: bool = Field(
        default=False,
        description="Принудительно пересобрать даже при наличии готовой ревизии того же уровня",
    )


class RecordingPreparationResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True, frozen=True)

    id: UUID
    recording_id: UUID
    organization_id: UUID
    effort: EffortTier
    status: PreparationStatus
    stage: PreparationStage
    timeline_revision_id: UUID | None
    original_subtitle_track_id: UUID | None
    speaker_revision_id: UUID | None
    limitations: dict[str, object]
    failure_code: str | None
    started_at: AwareDatetime | None
    finished_at: AwareDatetime | None
    progress: ProgressSnapshot | None = None
    created_at: AwareDatetime
    updated_at: AwareDatetime


class MediaJobProgressedDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, frozen=True)

    job_id: UUID
    asset_id: UUID
    namespace: str
    operation: str
    phase: str
    completed: int | None = None
    total: int | None = None


class MediaJobLifecycleDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, frozen=True)

    job_id: UUID
    asset_id: UUID
    namespace: str
    operation: str
    failure_code: str | None = None


class DispatchedMediaJobDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, frozen=True)

    job_id: UUID
    asset_id: UUID
    source_id: UUID
    operation: str
    status: str
    failure_code: str | None = None

    @property
    def is_terminal(self) -> bool:
        return self.status in {"succeeded", "failed", "cancelled"}


class ImportTimelineResultDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, frozen=True)

    timeline_revision_id: UUID | None = None
    duration_ms: NonNegativeInt = 0
    language: str | None = None
    failure_code: str | None = None


__all__ = [
    "DispatchedMediaJobDTO",
    "ImportTimelineResultDTO",
    "MediaJobLifecycleDTO",
    "MediaJobProgressedDTO",
    "RecordingPreparationResponse",
    "RequestPreparationDTO",
]
