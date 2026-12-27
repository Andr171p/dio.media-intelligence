from dataclasses import dataclass
from uuid import UUID

from ddf.domain.models import AggregateRoot, Entity

from .types import ConfidenceLevel, ParticipantPresence, ParticipantOrigin


@dataclass(frozen=True, slots=True)
class UserLink:
    """Связь с пользователем экосистемы."""

    id: UUID
    origin: ParticipantOrigin | None = None
    confidence: ConfidenceLevel | None = None


@dataclass(kw_only=True)
class Participant(Entity):
    """Обнаруженный человек в контексте записи, может быть как прямым участником, так и упоминаться."""

    presence: ParticipantPresence
    display_name: str
    aliases: tuple[str, ...] = ()
    role_hint: str

    user: UserLink | None = None

    confidence: ConfidenceLevel
    origin: ParticipantOrigin


class SpeakerCluster(AggregateRoot):
    ...
