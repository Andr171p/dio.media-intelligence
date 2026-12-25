"""Доменные события жизненного цикла записи."""

from typing import ClassVar

from dataclasses import dataclass
from uuid import UUID

from ddf.domain.events import Event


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


@dataclass(frozen=True, kw_only=True)
class RecordingPreparationCompleted(Event):
    event_type: ClassVar[str] = "mi.recording.preparation_completed"

    recording_id: UUID
    timeline_revision_id: UUID
    partial: bool


@dataclass(frozen=True, kw_only=True)
class RecordingPreparationFailed(Event):
    event_type: ClassVar[str] = "mi.recording.preparation_failed"

    recording_id: UUID
