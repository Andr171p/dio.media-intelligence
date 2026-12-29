from typing import ClassVar

from dataclasses import dataclass
from uuid import UUID

from ddf.domain.events import Event


@dataclass(frozen=True, kw_only=True)
class TimelineRevisionPublished(Event):
    event_type: ClassVar[str] = "mi.timeline.revision_published"

    recording_id: UUID
    timeline_revision_id: UUID


@dataclass(frozen=True, kw_only=True)
class TimelineRevisionFailed(Event):
    event_type: ClassVar[str] = "mi.timeline.revision_failed"

    recording_id: UUID
    timeline_revision_id: UUID


@dataclass(frozen=True, kw_only=True)
class TimelineChaptersPublished(Event):
    event_type: ClassVar[str] = "mi.timeline.chapters_published"

    recording_id: UUID
    timeline_revision_id: UUID
    chapters_count: int
