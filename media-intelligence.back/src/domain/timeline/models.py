from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from ddf.domain.models import AggregateRoot, Entity

from .events import TimelineRevisionFailed, TimelineRevisionPublished
from .exceptions import InvalidTimelineStateError, TimelineInvariantError
from .types import TimelineItemKind, TimelineRevisionStatus


@dataclass(kw_only=True)
class TimelineRevision(AggregateRoot):
    """Неизменяемый после публикации снимок нормализованной временной шкалы записи."""

    recording_id: UUID
    organization_id: UUID
    status: TimelineRevisionStatus = TimelineRevisionStatus.BUILDING
    previous_revision_id: UUID | None = None
    version: int = 0

    def publish(self, *, now: datetime) -> None:
        if self.status not in {TimelineRevisionStatus.BUILDING, TimelineRevisionStatus.LIVE}:
            raise InvalidTimelineStateError(
                f"Cannot publish Timeline revision in status {self.status.value!r}.",
            )

        self.status = TimelineRevisionStatus.READY
        self.updated_at = now

        self.register_event(
            TimelineRevisionPublished(
                recording_id=self.recording_id,
                timeline_revision_id=self.id,
                occurred_on=now,
            ),
        )

    def fail(self, *, now: datetime) -> None:
        if self.status is not TimelineRevisionStatus.BUILDING:
            raise InvalidTimelineStateError(f"Cannot fail Timeline revision in status {self.status.value!r}.")

        self.status = TimelineRevisionStatus.FAILED
        self.updated_at = now

        self.register_event(
            TimelineRevisionFailed(
                recording_id=self.recording_id,
                timeline_revision_id=self.id,
                occurred_on=now,
            ),
        )

    def mark_live(self, *, now: datetime) -> None:
        if self.status is not TimelineRevisionStatus.BUILDING:
            raise InvalidTimelineStateError(
                f"Cannot mark Timeline revision live from status {self.status.value!r}.",
            )

        self.status = TimelineRevisionStatus.LIVE
        self.updated_at = now


@dataclass(kw_only=True)
class TimelineRevisionSource(Entity):
    """Снимок источника внутри ревизии ``Timeline``: смещение, артефакты Media и overlaps чанков."""

    timeline_revision_id: UUID
    source_id: UUID

    position: int
    offset_ms: int
    duration_ms: int | None = None

    processing_job_id: UUID | None = None
    transcript_asset_id: UUID | None = None
    timeline_asset_id: UUID | None = None

    speaker_overlaps: tuple[Mapping[str, object], ...] = ()

    def __post_init__(self) -> None:
        if self.offset_ms < 0:
            raise TimelineInvariantError("Source offset cannot be negative.")

        if self.duration_ms is not None and self.duration_ms <= 0:
            raise TimelineInvariantError("Source duration must be greater than zero.")


@dataclass(kw_only=True)
class TimelineItem(Entity):
    """Наблюдение на временной шкале.

    ``speaker_key`` хранит сырую техническую метку из артефакта Media;
    отображаемое имя участника разрешается динамически через ``SpeakerRevision``.
    """

    timeline_revision_id: UUID
    recording_id: UUID
    source_id: UUID

    kind: TimelineItemKind

    start_ms: int
    end_ms: int | None = None

    import_key: str
    speaker_key: str | None = None

    text: str | None = None
    payload: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.start_ms < 0:
            raise TimelineInvariantError("Timeline item start cannot be negative.")

        if self.end_ms is not None and self.end_ms < self.start_ms:
            raise TimelineInvariantError("Timeline item end cannot be earlier than start.")


@dataclass(kw_only=True)
class TimelineChapter(Entity):
    """Смысловая глава (раздел оглавления) внутри ревизии ``Timeline``."""

    timeline_revision_id: UUID
    recording_id: UUID

    position: int
    start_ms: int
    end_ms: int

    title: str
    summary: str | None = None
    preview_item_id: UUID | None = None

    def __post_init__(self) -> None:
        if self.position < 0:
            raise TimelineInvariantError("Chapter position cannot be negative.")

        if self.start_ms < 0:
            raise TimelineInvariantError("Chapter start cannot be negative.")

        if self.end_ms <= self.start_ms:
            raise TimelineInvariantError("Chapter end must be greater than start.")
