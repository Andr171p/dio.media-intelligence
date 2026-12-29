from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, NonNegativeInt
from pydantic.alias_generators import to_camel

from src.domain.subtitles import SubtitleTrackKind, SubtitleTrackStatus


class SubtitleTrackResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True, frozen=True)

    id: UUID
    recording_id: UUID
    timeline_revision_id: UUID

    kind: SubtitleTrackKind
    language: str
    source_track_id: UUID | None

    status: SubtitleTrackStatus
    cues_count: NonNegativeInt
    failure_code: str | None

    created_at: AwareDatetime
    updated_at: AwareDatetime


class SubtitleCueResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True, frozen=True)

    id: UUID
    source_id: UUID
    cue_index: NonNegativeInt
    start_ms: NonNegativeInt
    end_ms: NonNegativeInt

    speaker_key: str | None = None
    speaker_label: str | None = None
    participant_id: UUID | None = None
    text: str


class SubtitleTrackDetailResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True, frozen=True)

    track: SubtitleTrackResponse
    cues: tuple[SubtitleCueResponse, ...]


__all__ = [
    "SubtitleCueResponse",
    "SubtitleTrackDetailResponse",
    "SubtitleTrackResponse",
]
