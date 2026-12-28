from typing import Protocol

from collections.abc import Sequence
from uuid import UUID

from ddf.application.repositories import LockableRepository, Repository

from src.domain.subtitles import SubtitleCue, SubtitleTrack


class SubtitleTrackRepository(Repository[SubtitleTrack], LockableRepository[SubtitleTrack], Protocol):
    async def replace_cues(self, track_id: UUID, cues: Sequence[SubtitleCue]) -> None: ...

    async def list_cues(self, track_id: UUID) -> tuple[SubtitleCue, ...]: ...

    async def list_by_timeline_revision(self, timeline_revision_id: UUID) -> tuple[SubtitleTrack, ...]: ...


__all__ = ["SubtitleTrackRepository"]
