"""Участник, упоминание, дорожка речи, привязка авторства и снимок ревизии."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from ddf.domain.models import AggregateRoot, Entity

from .events import SpeakerRevisionPublished
from .exceptions import SpeakerInvariantError
from .types import BindingConfidence, MentionKind, ParticipantOrigin


@dataclass(kw_only=True)
class Participant(Entity):
    """Человек, найденный в записи или добавленный пользователем."""

    recording_id: UUID
    speaker_revision_id: UUID
    display_name: str
    origin: ParticipantOrigin = ParticipantOrigin.AUTOMATIC

    def rename(self, *, display_name: str, now: datetime) -> None:
        self.display_name = display_name
        self.origin = ParticipantOrigin.USER
        self.updated_at = now


@dataclass(kw_only=True)
class ParticipantMention(Entity):
    """Упоминание человека в речи, на кадре или в метаданных. Это ещё не авторство реплики."""

    recording_id: UUID
    speaker_revision_id: UUID
    kind: MentionKind
    text: str
    participant_id: UUID | None = None
    timeline_item_id: UUID | None = None
    payload: Mapping[str, object] = field(default_factory=dict)


@dataclass(kw_only=True)
class SpeakerCluster(Entity):
    """Техническая дорожка речи. Без диаризации дорожки может не быть."""

    recording_id: UUID
    speaker_revision_id: UUID
    timeline_revision_id: UUID
    speaker_key: str


@dataclass(kw_only=True)
class SpeakerBinding(Entity):
    """Связь дорожки или фрагмента речи с участником."""

    recording_id: UUID
    speaker_revision_id: UUID
    participant_id: UUID | None
    speaker_cluster_id: UUID | None = None
    timeline_item_id: UUID | None = None
    confidence: BindingConfidence
    accepted: bool = False
    evidence: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.speaker_cluster_id is None and self.timeline_item_id is None:
            raise SpeakerInvariantError("Speaker binding requires a cluster or a timeline item.")

        if self.accepted and self.participant_id is None:
            raise SpeakerInvariantError("Accepted binding requires a participant.")

    def accept(self, *, now: datetime) -> None:
        if self.participant_id is None:
            raise SpeakerInvariantError("Cannot accept a binding without a participant.")

        if self.confidence is BindingConfidence.LOW:
            raise SpeakerInvariantError("A low-confidence binding cannot be accepted automatically.")

        self.accepted = True
        self.updated_at = now

    def assign(self, *, participant_id: UUID, now: datetime) -> None:
        self.participant_id = participant_id
        self.confidence = BindingConfidence.HIGH
        self.accepted = True
        self.updated_at = now


@dataclass(kw_only=True)
class SpeakerRevision(AggregateRoot):
    """Снимок состава участников и привязок, который фиксирует анализ."""

    recording_id: UUID
    organization_id: UUID
    timeline_revision_id: UUID
    number: int
    version: int = 0

    def publish(self, *, now: datetime) -> None:
        self.updated_at = now
        self.version += 1
        self.register_event(
            SpeakerRevisionPublished(
                recording_id=self.recording_id,
                speaker_revision_id=self.id,
                occurred_on=now,
            ),
        )
