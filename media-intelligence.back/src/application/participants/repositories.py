from typing import Protocol

from collections.abc import Sequence
from uuid import UUID

from ddf.application.repositories import LockableRepository, Repository

from src.domain.participants import ParticipantEvidence, SpeakerClusterEvidence, SpeakerRevision


class SpeakerRevisionRepository(Repository[SpeakerRevision], LockableRepository[SpeakerRevision], Protocol):
    async def add_evidences(
        self,
        *,
        participant_evidences: Sequence[ParticipantEvidence] = (),
        cluster_evidences: Sequence[SpeakerClusterEvidence] = (),
    ) -> None: ...

    async def list_evidences(
        self,
        speaker_revision_id: UUID,
    ) -> tuple[tuple[ParticipantEvidence, ...], tuple[SpeakerClusterEvidence, ...]]: ...


__all__ = ["SpeakerRevisionRepository"]
