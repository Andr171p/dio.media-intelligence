from typing import ClassVar

from dataclasses import dataclass
from uuid import UUID

from ddf.domain.events import Event, PublicEvent


@dataclass(frozen=True, kw_only=True)
class SubtitleTranslationRequested(Event):
    event_type: ClassVar[str] = "mi.subtitles.translation_requested"

    recording_id: UUID
    track_id: UUID
    source_track_id: UUID
    language: str


@dataclass(frozen=True, kw_only=True)
class SubtitleTrackReady(PublicEvent):
    event_type: ClassVar[str] = "mi.subtitles.ready"

    recording_id: UUID
    organization_id: UUID
    track_id: UUID
    timeline_revision_id: UUID
    kind: str
    language: str


@dataclass(frozen=True, kw_only=True)
class SubtitleTrackFailed(Event):
    event_type: ClassVar[str] = "mi.subtitles.failed"

    recording_id: UUID
    track_id: UUID
    language: str
    failure_code: str
