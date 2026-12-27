from typing import ClassVar

from dataclasses import dataclass
from uuid import UUID

from ddf.domain.events import Event


@dataclass(frozen=True, kw_only=True)
class SpeakerRevisionPublished(Event):
    event_type: ClassVar[str] = "mi.participants.revision_published"

    recording_id: UUID
    speaker_revision_id: UUID
    timeline_revision_id: UUID
    number: int
