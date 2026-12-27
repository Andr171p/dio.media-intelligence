from typing import ClassVar

from dataclasses import dataclass
from uuid import UUID

from ddf.domain.events import Event, PublicEvent


@dataclass(frozen=True, kw_only=True)
class RecordingCreated(Event):
    event_type: ClassVar[str] = "mi.recording.created"

    recording_id: UUID


@dataclass(frozen=True, kw_only=True)
class RecordingSourceAttached(Event):
    event_type: ClassVar[str] = "mi.recording.source_attached"

    recording_id: UUID
    source_id: UUID
    asset_id: UUID


@dataclass(frozen=True, kw_only=True)
class RecordingPreparationStarted(Event):
    event_type: ClassVar[str] = "mi.recording.preparation_started"

    recording_id: UUID
    preparation_id: UUID
    effort: str


@dataclass(frozen=True, kw_only=True)
class RecordingReady(PublicEvent):
    event_type: ClassVar[str] = "mi.recording.ready"

    recording_id: UUID
    organization_id: UUID
    timeline_revision_id: UUID
    speaker_revision_id: UUID | None
    partial: bool


@dataclass(frozen=True, kw_only=True)
class RecordingFailed(PublicEvent):
    event_type: ClassVar[str] = "mi.recording.failed"

    recording_id: UUID
    organization_id: UUID
    failure_code: str | None = None
