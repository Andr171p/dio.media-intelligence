from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from ddf.domain.models import AggregateRoot, Entity

from .events import SpeakerRevisionPublished
from .exceptions import ParticipantInvariantError
from .types import ConfidenceLevel, ParticipantOrigin, ParticipantPresence


@dataclass(frozen=True, slots=True)
class UserLink:
    """Привязка участника записи к реальному пользователю организации в DIOS IAM / Desk."""

    id: UUID
    origin: ParticipantOrigin = ParticipantOrigin.AUTOMATIC
    confidence: ConfidenceLevel = ConfidenceLevel.HIGH


@dataclass(kw_only=True)
class ParticipantEvidence(Entity):
    speaker_revision_id: UUID
    participant_id: UUID
    evidence_id: UUID
    reason: str


@dataclass(kw_only=True)
class SpeakerClusterEvidence(Entity):
    speaker_revision_id: UUID
    speaker_cluster_id: UUID
    evidence_id: UUID
    reason: str


@dataclass(kw_only=True)
class Participant(Entity):
    """Человек в контексте записи: участник встречи или упомянутое лицо."""

    recording_id: UUID
    speaker_revision_id: UUID

    presence: ParticipantPresence
    display_name: str
    aliases: tuple[str, ...] = ()
    role_hint: str | None = None

    user: UserLink | None = None

    confidence: ConfidenceLevel
    origin: ParticipantOrigin = ParticipantOrigin.AUTOMATIC
    talk_stats: Mapping[str, object] | None = None

    def __post_init__(self) -> None:
        if self.presence is ParticipantPresence.MENTIONED_ONLY and self.talk_stats is not None:
            raise ParticipantInvariantError("Mentioned-only participant cannot carry talk_stats.")


@dataclass(kw_only=True)
class SpeakerCluster(Entity):
    """Глобальная голосовая дорожка записи, объединяющая один или несколько ``speaker_key`` чанков."""

    recording_id: UUID
    speaker_revision_id: UUID
    timeline_revision_id: UUID

    cluster_key: str
    display_label: str
    raw_speaker_keys: tuple[str, ...]

    participant_id: UUID | None = None
    binding_confidence: ConfidenceLevel = ConfidenceLevel.LOW
    accepted: bool = False
    is_mixed: bool = False

    talk_stats: Mapping[str, object] | None = None

    def __post_init__(self) -> None:
        if not self.raw_speaker_keys:
            raise ParticipantInvariantError("Speaker cluster must map at least one raw speaker key.")

        if len(set(self.raw_speaker_keys)) != len(self.raw_speaker_keys):
            raise ParticipantInvariantError("Speaker cluster cannot contain duplicate raw speaker keys.")

        if self.accepted and self.participant_id is None:
            raise ParticipantInvariantError("Accepted speaker cluster requires a participant.")

        if self.accepted and self.binding_confidence is ConfidenceLevel.LOW:
            raise ParticipantInvariantError("Low-confidence speaker binding cannot be marked accepted.")


@dataclass(kw_only=True)
class SpeakerRevision(AggregateRoot):
    """Неизменяемый по номеру снимок участников, голосовых кластеров и статистики речи записи."""

    recording_id: UUID
    organization_id: UUID
    timeline_revision_id: UUID
    number: int

    talk_summary: Mapping[str, object] | None = None
    resolution_meta: Mapping[str, object] = field(default_factory=dict)

    participants: list[Participant] = field(default_factory=list)
    clusters: list[SpeakerCluster] = field(default_factory=list)

    version: int = 0

    def __post_init__(self) -> None:
        self.validate_consistency()

    def validate_consistency(self) -> None:
        self._validate_clusters()
        self._validate_participant_bindings()

    def _validate_clusters(self) -> None:
        seen_cluster_keys: set[str] = set()
        seen_raw_keys: set[str] = set()

        for cluster in self.clusters:
            if cluster.recording_id != self.recording_id or cluster.timeline_revision_id != self.timeline_revision_id:
                raise ParticipantInvariantError("Speaker cluster does not match revision recording or timeline.")

            if cluster.cluster_key in seen_cluster_keys:
                raise ParticipantInvariantError(f"Duplicate cluster_key {cluster.cluster_key!r} in speaker revision.")
            seen_cluster_keys.add(cluster.cluster_key)

            for raw_key in cluster.raw_speaker_keys:
                if raw_key in seen_raw_keys:
                    raise ParticipantInvariantError(
                        f"Raw speaker key {raw_key!r} cannot belong to multiple clusters in one revision.",
                    )
                seen_raw_keys.add(raw_key)

    def _validate_participant_bindings(self) -> None:
        if not self.participants:
            return

        participants_by_id: dict[UUID, Participant] = {}
        for participant in self.participants:
            if participant.recording_id != self.recording_id:
                raise ParticipantInvariantError("Participant does not belong to revision recording.")
            participants_by_id[participant.id] = participant

        for cluster in self.clusters:
            if cluster.participant_id is None:
                continue

            bound = participants_by_id.get(cluster.participant_id)
            if bound is None:
                raise ParticipantInvariantError(
                    f"Cluster {cluster.cluster_key!r} references unknown participant {cluster.participant_id}.",
                )

            if bound.presence is not ParticipantPresence.ATTENDEE:
                raise ParticipantInvariantError(
                    "Voice cluster can only be bound to an attendee participant, not mentioned_only.",
                )

    def resolve_raw_speaker(self, raw_speaker_key: str) -> tuple[SpeakerCluster | None, Participant | None]:
        """Возвращает кластер и принятого участника по-сырому ``speaker_key`` элемента шкалы."""

        cluster = next((c for c in self.clusters if raw_speaker_key in c.raw_speaker_keys), None)
        if cluster is None or not cluster.accepted or cluster.participant_id is None:
            return cluster, None

        participant = next((p for p in self.participants if p.id == cluster.participant_id), None)
        return cluster, participant

    def publish(self, *, now: datetime) -> None:
        self.validate_consistency()
        self.updated_at = now
        self.register_event(
            SpeakerRevisionPublished(
                recording_id=self.recording_id,
                speaker_revision_id=self.id,
                timeline_revision_id=self.timeline_revision_id,
                number=self.number,
                occurred_on=now,
            ),
        )
