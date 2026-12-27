from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from ddf.domain.models import AggregateRoot, Entity

from .events import SubtitleTrackFailed, SubtitleTrackReady
from .exceptions import InvalidSubtitleStateError, SubtitleInvariantError
from .types import SubtitleTrackKind, SubtitleTrackStatus


@dataclass(kw_only=True)
class SubtitleCue(Entity):
    """Экранный титр (1.5–6 сек), нарезанный по тайм-кодам слов.

    Хранит сырой ``speaker_key`` шкалы, чтобы актуальные имена из ``SpeakerRevision``
    подставлялись динамически без повторной генерации или перевода дорожки.
    """

    track_id: UUID
    source_id: UUID

    cue_index: int
    start_ms: int
    end_ms: int

    speaker_key: str | None = None
    text: str

    def __post_init__(self) -> None:
        if self.cue_index < 0:
            raise SubtitleInvariantError("Subtitle cue index cannot be negative.")

        if self.start_ms < 0 or self.end_ms < self.start_ms:
            raise SubtitleInvariantError("Invalid subtitle cue time interval.")


@dataclass(kw_only=True)
class SubtitleTrack(AggregateRoot):
    """Дорожка субтитров записи (оригинальная или переведённая на целевой язык)."""

    recording_id: UUID
    organization_id: UUID
    timeline_revision_id: UUID

    kind: SubtitleTrackKind
    language: str
    source_track_id: UUID | None = None

    status: SubtitleTrackStatus = SubtitleTrackStatus.PENDING
    cues_count: int = 0
    failure_code: str | None = None
    version: int = 0

    def __post_init__(self) -> None:
        if self.kind is SubtitleTrackKind.TRANSLATED and self.source_track_id is None:
            raise SubtitleInvariantError("Translated subtitle track requires source_track_id.")

        if self.kind is SubtitleTrackKind.ORIGINAL and self.source_track_id is not None:
            raise SubtitleInvariantError("Original subtitle track cannot reference source_track_id.")

        if self.source_track_id == self.id:
            raise SubtitleInvariantError("Subtitle track cannot reference itself as source_track_id.")

        if self.cues_count < 0:
            raise SubtitleInvariantError("Subtitle cues count cannot be negative.")

    def start_processing(self, *, now: datetime) -> bool:
        if self.status is SubtitleTrackStatus.PROCESSING:
            return False

        if self.status not in {SubtitleTrackStatus.PENDING, SubtitleTrackStatus.FAILED}:
            raise InvalidSubtitleStateError(f"Cannot start subtitle processing in status {self.status.value!r}.")

        self.status = SubtitleTrackStatus.PROCESSING
        self.failure_code = None
        self.updated_at = now
        return True

    def mark_ready(self, *, cues_count: int, now: datetime) -> None:
        if cues_count < 0:
            raise SubtitleInvariantError("Subtitle cues count cannot be negative.")

        if self.status not in {SubtitleTrackStatus.PENDING, SubtitleTrackStatus.PROCESSING}:
            raise InvalidSubtitleStateError(f"Cannot publish subtitle track from status {self.status.value!r}.")

        self.cues_count = cues_count
        self.failure_code = None
        self.status = SubtitleTrackStatus.READY
        self.updated_at = now

        self.register_event(
            SubtitleTrackReady(
                recording_id=self.recording_id,
                organization_id=self.organization_id,
                track_id=self.id,
                timeline_revision_id=self.timeline_revision_id,
                kind=self.kind.value,
                language=self.language,
                occurred_on=now,
            ),
        )

    def mark_failed(self, *, failure_code: str, now: datetime) -> bool:
        if self.status is SubtitleTrackStatus.FAILED:
            return False

        if self.status is SubtitleTrackStatus.READY:
            raise InvalidSubtitleStateError("Cannot fail an already ready subtitle track.")

        self.status = SubtitleTrackStatus.FAILED
        self.failure_code = failure_code
        self.updated_at = now

        self.register_event(
            SubtitleTrackFailed(
                recording_id=self.recording_id,
                track_id=self.id,
                language=self.language,
                failure_code=failure_code,
                occurred_on=now,
            ),
        )
        return True
