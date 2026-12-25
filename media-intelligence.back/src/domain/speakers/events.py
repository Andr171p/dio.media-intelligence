"""Доменные события публикации ревизии спикеров."""

from typing import ClassVar

from dataclasses import dataclass
from uuid import UUID

from ddf.domain.events import Event


@dataclass(frozen=True, kw_only=True)
class SpeakerRevisionPublished(Event):
    event_type: ClassVar[str] = "mi.speakers.revision_published"

    recording_id: UUID
    speaker_revision_id: UUID
