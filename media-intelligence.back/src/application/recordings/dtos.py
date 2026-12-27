"""Входные и выходные контракты HTTP для записей."""

from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from src.domain.recordings import CaptureMode, RecordingStatus, SourceOrigin


class CreateRecordingDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")

    title: str = Field(min_length=1, max_length=255, description="Название записи")
    description: str | None = Field(default=None, max_length=4000)
    recorded_on: AwareDatetime | None = None
    language: str | None = Field(default=None, min_length=1, max_length=32)


class AttachSourceDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")

    asset_id: UUID
    origin: SourceOrigin = SourceOrigin.UPLOAD
    capture: CaptureMode = CaptureMode.BATCH


class RecordingSourceMetaResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="ignore")

    filename: str | None = None
    content_type: str | None = None
    size_bytes: int | None = None


class RecordingSourceResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)

    id: UUID
    asset_id: UUID
    origin: SourceOrigin
    capture: CaptureMode
    position: int
    offset_ms: int
    duration_ms: int | None = None
    meta: RecordingSourceMetaResponse = Field(default_factory=RecordingSourceMetaResponse)


class RecordingResponse(BaseModel):
    """Карточка записи и уже прикреплённые источники."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)

    id: UUID
    organization_id: UUID
    created_by: UUID
    title: str
    description: str | None = None
    recorded_on: AwareDatetime | None = None
    language: str | None = None
    status: RecordingStatus
    current_timeline_revision_id: UUID | None = None
    current_speaker_revision_id: UUID | None = None
    transcript_revision: int = 0
    preparation: dict[str, object] | None = None
    limitations: dict[str, object] | None = None
    sources: list[RecordingSourceResponse] = Field(default_factory=list)
    created_at: AwareDatetime
    updated_at: AwareDatetime
