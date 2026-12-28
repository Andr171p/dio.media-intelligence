from typing import Protocol

from collections.abc import Sequence
from uuid import UUID

from ddf.application.repositories import LockableRepository, Repository

from src.domain.timeline import TimelineChapter, TimelineItem, TimelineRevision, TimelineRevisionSource


class TimelineRevisionRepository(Repository[TimelineRevision], LockableRepository[TimelineRevision], Protocol):
    async def add_sources(self, sources: Sequence[TimelineRevisionSource]) -> None: ...

    async def list_sources(self, timeline_revision_id: UUID) -> tuple[TimelineRevisionSource, ...]: ...

    async def add_items(self, items: Sequence[TimelineItem]) -> None: ...

    async def replace_chapters(
        self,
        timeline_revision_id: UUID,
        chapters: Sequence[TimelineChapter],
    ) -> None: ...

    async def list_chapters(self, timeline_revision_id: UUID) -> tuple[TimelineChapter, ...]: ...


__all__ = ["TimelineRevisionRepository"]
