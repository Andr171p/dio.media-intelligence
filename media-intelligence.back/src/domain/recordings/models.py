"""Агрегат записи и сущность исходного материала."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from ddf.domain.models import AggregateRoot, Entity

from .events import (
    RecordingPreparationCompleted,
    RecordingPreparationFailed,
    RecordingPreparationStarted,
    RecordingSourceAttached,
)
from .exceptions import InvalidRecordingStateError, RecordingInvariantError
from .types import CaptureMode, RecordingStatus, SourceOrigin


@dataclass(kw_only=True)
class RecordingSource(Entity):
    """Конкретный исходный материал записи. Байты остаются в Media, здесь только ссылка и место в шкале."""

    recording_id: UUID
    organization_id: UUID
    asset_id: UUID
    origin: SourceOrigin
    capture: CaptureMode = CaptureMode.BATCH
    position: int
    offset_ms: int = 0
    duration_ms: int | None = None
    meta: Mapping[str, object] = field(default_factory=dict)


@dataclass(kw_only=True)
class Recording(AggregateRoot):
    """Логическая запись пользователя. Живёт отдельно от анализа и имеет свой цикл подготовки."""

    organization_id: UUID
    created_by: UUID
    title: str
    description: str | None = None
    recorded_on: datetime | None = None
    language: str | None = None
    status: RecordingStatus = RecordingStatus.DRAFT
    current_timeline_revision_id: UUID | None = None
    transcript_revision: int = 0
    current_speaker_revision_id: UUID | None = None
    preparation: Mapping[str, object] | None = None
    limitations: Mapping[str, object] | None = None
    sources: list[RecordingSource] = field(default_factory=list)
    version: int = 0

    def attach_source(
        self,
        *,
        asset_id: UUID,
        origin: SourceOrigin,
        capture: CaptureMode = CaptureMode.BATCH,
        duration_ms: int | None = None,
        meta: Mapping[str, object] | None = None,
        now: datetime,
    ) -> RecordingSource:
        if self.status not in {RecordingStatus.DRAFT, RecordingStatus.UPLOADING}:
            raise InvalidRecordingStateError(
                f"Cannot attach a source while recording is {self.status.value!r}.",
            )

        if any(source.asset_id == asset_id for source in self.sources):
            raise RecordingInvariantError("The same asset is already attached to this recording.")

        source = RecordingSource(
            recording_id=self.id,
            organization_id=self.organization_id,
            asset_id=asset_id,
            origin=origin,
            capture=capture,
            position=len(self.sources),
            offset_ms=self._next_offset_ms(),
            duration_ms=duration_ms,
            meta=dict(meta or {}),
            created_at=now,
            updated_at=now,
        )
        self.sources.append(source)
        self.status = RecordingStatus.UPLOADING
        self._touch(now)
        self.register_event(
            RecordingSourceAttached(
                recording_id=self.id,
                source_id=source.id,
                asset_id=asset_id,
                occurred_on=now,
            ),
        )
        return source

    def apply_source_duration(self, *, source_id: UUID, duration_ms: int, now: datetime) -> None:
        if duration_ms <= 0:
            raise RecordingInvariantError("Source duration must be greater than zero.")

        source = next((item for item in self.sources if item.id == source_id), None)
        if source is None:
            raise RecordingInvariantError("Cannot apply duration to a source that is not attached to this recording.")

        source.duration_ms = duration_ms
        source.updated_at = now
        self._recompute_source_offsets()
        self._touch(now)

    def start_preparation(self, *, preparation: Mapping[str, object], now: datetime) -> None:
        if not self.sources:
            raise RecordingInvariantError("Cannot prepare a recording without sources.")

        if self.status not in {
            RecordingStatus.DRAFT,
            RecordingStatus.UPLOADING,
            RecordingStatus.READY,
            RecordingStatus.PARTIAL,
            RecordingStatus.FAILED,
        }:
            raise InvalidRecordingStateError(
                f"Cannot start preparation while recording is {self.status.value!r}.",
            )

        self.preparation = dict(preparation)
        self.status = RecordingStatus.PROCESSING
        self.limitations = None
        self._touch(now)
        self.register_event(RecordingPreparationStarted(recording_id=self.id, occurred_on=now))

    def mark_preparation_stage(
        self,
        *,
        stage: str,
        now: datetime,
        extra: Mapping[str, object] | None = None,
    ) -> None:
        """Обновляет прикладной этап подготовки, пока запись обрабатывается."""

        self._require_status(RecordingStatus.PROCESSING)

        preparation = dict(self.preparation or {})
        preparation["stage"] = stage
        if extra:
            preparation.update(dict(extra))
        self.preparation = preparation
        self._touch(now)

    def complete_preparation(
        self,
        *,
        timeline_revision_id: UUID,
        speaker_revision_id: UUID | None,
        limitations: Mapping[str, object] | None,
        now: datetime,
    ) -> None:
        self._require_status(RecordingStatus.PROCESSING)

        partial = bool(limitations)
        self.current_timeline_revision_id = timeline_revision_id
        self.current_speaker_revision_id = speaker_revision_id
        self.limitations = dict(limitations) if limitations else None
        self.status = RecordingStatus.PARTIAL if partial else RecordingStatus.READY
        self._touch(now)
        self.register_event(
            RecordingPreparationCompleted(
                recording_id=self.id,
                timeline_revision_id=timeline_revision_id,
                partial=partial,
                occurred_on=now,
            ),
        )

    def fail_preparation(self, *, now: datetime) -> None:
        self._require_status(RecordingStatus.PROCESSING)

        self.status = RecordingStatus.FAILED
        self._touch(now)
        self.register_event(RecordingPreparationFailed(recording_id=self.id, occurred_on=now))

    def register_transcript_edit(self, *, now: datetime) -> int:
        if self.current_timeline_revision_id is None:
            raise InvalidRecordingStateError("Cannot edit transcript before Timeline is published.")

        self.transcript_revision += 1
        self._touch(now)
        return self.transcript_revision

    def publish_speaker_revision(self, *, speaker_revision_id: UUID, now: datetime) -> None:
        if self.current_timeline_revision_id is None:
            raise InvalidRecordingStateError("Cannot publish speakers before Timeline is published.")

        self.current_speaker_revision_id = speaker_revision_id
        self._touch(now)

    def _next_offset_ms(self) -> int:
        if not self.sources:
            return 0

        previous = self.sources[-1]
        if previous.duration_ms is None:
            return previous.offset_ms

        return previous.offset_ms + previous.duration_ms

    def _recompute_source_offsets(self) -> None:
        ordered = sorted(self.sources, key=lambda source: source.position)
        offset_ms = 0
        for source in ordered:
            source.offset_ms = offset_ms
            offset_ms = (
                source.offset_ms + source.duration_ms if source.duration_ms is not None else source.offset_ms
            )

    def _require_status(self, expected: RecordingStatus) -> None:
        if self.status is not expected:
            raise InvalidRecordingStateError(
                f"Invalid recording status: expected {expected.value!r}, got {self.status.value!r}.",
            )

    def _touch(self, now: datetime) -> None:
        self.updated_at = now
        self.version += 1
