from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from ddf.domain.models import AggregateRoot, Entity

from .events import (
    RecordingFailed,
    RecordingPreparationStarted,
    RecordingReady,
    RecordingSourceAttached,
)
from .exceptions import InvalidRecordingStateError, RecordingInvariantError
from .types import (
    CaptureMode,
    EffortTier,
    PreparationStage,
    PreparationStatus,
    RecordingStatus,
    SourceOrigin,
)


@dataclass(kw_only=True)
class RecordingSource(Entity):
    """Исходный материал записи: ссылка на ``Asset`` в Media и положение на единой шкале."""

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
class RecordingPreparation(AggregateRoot):
    """Операционное состояние прогона подготовки.

    Вынесено из ``Recording``, чтобы воркеры и обработчики событий Media обновляли
    промежуточные этапы (через ``apply_changes``) без блокировки карточки записи.
    """

    recording_id: UUID
    organization_id: UUID
    effort: EffortTier

    status: PreparationStatus = PreparationStatus.PENDING
    stage: PreparationStage = PreparationStage.QUEUED
    version: int = 0

    timeline_revision_id: UUID | None = None
    original_subtitle_track_id: UUID | None = None
    speaker_revision_id: UUID | None = None

    media_jobs: tuple[Mapping[str, object], ...] = ()
    limitations: Mapping[str, object] = field(default_factory=dict)

    started_at: datetime | None = None
    finished_at: datetime | None = None
    failure_code: str | None = None

    def start(self, *, now: datetime) -> bool:
        if self.status is PreparationStatus.RUNNING:
            return False

        if self.status is not PreparationStatus.PENDING:
            raise InvalidRecordingStateError(f"Cannot start preparation in status {self.status.value!r}.")

        self.status = PreparationStatus.RUNNING
        self.stage = PreparationStage.PLANNING

        self.started_at = now
        self.updated_at = now

        return True

    def complete(self, *, now: datetime) -> None:
        if self.status is not PreparationStatus.RUNNING:
            raise InvalidRecordingStateError(f"Expected running preparation, got {self.status.value!r}.")

        if self.timeline_revision_id is None:
            raise RecordingInvariantError("Cannot complete preparation without timeline_revision_id.")

        self.status = PreparationStatus.SUCCEEDED
        self.stage = PreparationStage.COMPLETED

        self.finished_at = now
        self.updated_at = now

    def fail(self, *, failure_code: str, now: datetime) -> bool:
        if self.status is PreparationStatus.FAILED:
            return False

        if self.status.is_terminal:
            raise InvalidRecordingStateError(f"Cannot fail preparation in terminal status {self.status.value!r}.")

        self.status = PreparationStatus.FAILED
        self.stage = PreparationStage.FAILED

        self.failure_code = failure_code

        self.finished_at = now
        self.updated_at = now

        return True

    def cancel(self, *, now: datetime) -> bool:
        if self.status is PreparationStatus.CANCELLED:
            return False

        if self.status.is_terminal:
            raise InvalidRecordingStateError(f"Cannot cancel preparation in terminal status {self.status.value!r}.")

        self.status = PreparationStatus.CANCELLED

        self.finished_at = now
        self.updated_at = now

        return True


@dataclass(kw_only=True)
class Recording(AggregateRoot):
    """Логическая запись пользователя. Живёт независимо от запусков анализа."""

    organization_id: UUID
    created_by: UUID

    title: str
    context: str | None = None
    language: str | None = None
    recorded_on: datetime | None = None
    effort: EffortTier = EffortTier.BALANCED

    status: RecordingStatus = RecordingStatus.DRAFT
    version: int = 0

    active_preparation_id: UUID | None = None
    current_timeline_revision_id: UUID | None = None
    current_speaker_revision_id: UUID | None = None

    limitations: Mapping[str, object] | None = None
    sources: list[RecordingSource] = field(default_factory=list)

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
            raise InvalidRecordingStateError(f"Cannot attach a source while recording is {self.status.value!r}.")

        if any(source.asset_id == asset_id for source in self.sources):
            raise RecordingInvariantError("The same asset is already attached to this recording.")

        if duration_ms is not None and duration_ms <= 0:
            raise RecordingInvariantError("Source duration must be greater than zero.")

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
        self.updated_at = now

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

        source = next((s for s in self.sources if s.id == source_id), None)
        if source is None:
            raise RecordingInvariantError("Cannot apply duration to a source that is not attached to this recording.")

        source.duration_ms = duration_ms
        source.updated_at = now

        self._recompute_source_offsets()
        self.updated_at = now

    def start_preparation(
        self,
        *,
        preparation_id: UUID,
        effort: EffortTier | None = None,
        now: datetime,
    ) -> None:
        """Запускает первичную подготовку или фоновую доготовку без простоя опубликованной ревизии."""

        if not self.sources:
            raise RecordingInvariantError("Cannot prepare a recording without sources.")

        if self.active_preparation_id is not None:
            raise InvalidRecordingStateError("Another preparation is already active for this recording.")

        if self.status is RecordingStatus.PROCESSING:
            raise InvalidRecordingStateError("Recording is already processing.")

        if effort is not None:
            self.effort = effort

        self.active_preparation_id = preparation_id

        if self.current_timeline_revision_id is None:
            self.status = RecordingStatus.PROCESSING
            self.limitations = None

        self.updated_at = now
        self.register_event(
            RecordingPreparationStarted(
                recording_id=self.id,
                preparation_id=preparation_id,
                effort=self.effort.value,
                occurred_on=now,
            ),
        )

    def complete_preparation(
        self,
        *,
        preparation_id: UUID,
        timeline_revision_id: UUID,
        speaker_revision_id: UUID | None,
        limitations: Mapping[str, object] | None,
        now: datetime,
    ) -> None:
        self._require_active_preparation(preparation_id)

        partial = bool(limitations)

        self.active_preparation_id = None
        self.current_timeline_revision_id = timeline_revision_id
        self.current_speaker_revision_id = speaker_revision_id
        self.limitations = dict(limitations) if limitations else None
        self.status = RecordingStatus.PARTIAL if partial else RecordingStatus.READY
        self.updated_at = now

        self.register_event(
            RecordingReady(
                recording_id=self.id,
                organization_id=self.organization_id,
                timeline_revision_id=timeline_revision_id,
                speaker_revision_id=speaker_revision_id,
                partial=partial,
                occurred_on=now,
            ),
        )

    def fail_preparation(
        self,
        *,
        preparation_id: UUID,
        failure_code: str | None = None,
        now: datetime,
    ) -> None:
        self._require_active_preparation(preparation_id)

        self.active_preparation_id = None
        if self.current_timeline_revision_id is None:
            self.status = RecordingStatus.FAILED

        self.updated_at = now
        self.register_event(
            RecordingFailed(
                recording_id=self.id,
                organization_id=self.organization_id,
                failure_code=failure_code,
                occurred_on=now,
            ),
        )

    def publish_speaker_revision(self, *, speaker_revision_id: UUID, now: datetime) -> None:
        if self.current_timeline_revision_id is None:
            raise InvalidRecordingStateError("Cannot publish speakers before Timeline is published.")

        self.current_speaker_revision_id = speaker_revision_id
        self.updated_at = now

    def _require_active_preparation(self, preparation_id: UUID) -> None:
        if self.active_preparation_id != preparation_id:
            raise InvalidRecordingStateError(f"Preparation {preparation_id} is not active for recording {self.id}.")

    def _next_offset_ms(self) -> int:
        if not self.sources:
            return 0

        previous = self.sources[-1]
        if previous.duration_ms is None:
            return previous.offset_ms

        return previous.offset_ms + previous.duration_ms

    def _recompute_source_offsets(self) -> None:
        ordered = sorted(self.sources, key=lambda s: s.position)
        offset_ms = 0

        for source in ordered:
            source.offset_ms = offset_ms
            offset_ms = source.offset_ms + source.duration_ms if source.duration_ms is not None else source.offset_ms
