from typing import Protocol

from collections.abc import Sequence
from uuid import UUID

from ddf.application.dtos import Page, Pagination
from ddf.application.repositories import LockableRepository, Repository

from src.domain.timeline import (
    TimelineChapter,
    TimelineItem,
    TimelineItemKind,
    TimelineRevision,
    TimelineRevisionSource,
)

from .dtos import TimelineFilterDTO


class TimelineRevisionRepository(Repository[TimelineRevision], LockableRepository[TimelineRevision], Protocol):
    async def clear_revision_contents(self, timeline_revision_id: UUID) -> None: ...

    async def add_sources(self, sources: Sequence[TimelineRevisionSource]) -> None: ...

    async def list_sources(self, timeline_revision_id: UUID) -> tuple[TimelineRevisionSource, ...]: ...

    async def add_items(self, items: Sequence[TimelineItem]) -> None: ...

    async def list_items(
        self,
        timeline_revision_id: UUID,
        *,
        kind: TimelineItemKind | None = None,
        from_ms: int | None = None,
        to_ms: int | None = None,
        include_payload: bool = True,
    ) -> tuple[TimelineItem, ...]: ...

    async def find_items(
        self,
        timeline_revision_id: UUID,
        pagination: Pagination,
        *,
        filters: TimelineFilterDTO | None = None,
    ) -> Page[TimelineItem]: ...

    async def replace_chapters(
        self,
        timeline_revision_id: UUID,
        chapters: Sequence[TimelineChapter],
    ) -> None: ...

    async def list_chapters(self, timeline_revision_id: UUID) -> tuple[TimelineChapter, ...]: ...


__all__ = ["TimelineRevisionRepository"]
