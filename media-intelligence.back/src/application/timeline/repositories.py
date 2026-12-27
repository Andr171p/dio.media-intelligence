"""Хранение ревизии Timeline, снимка источников и элементов шкалы."""

from typing import Protocol

from collections.abc import Sequence
from uuid import UUID

from ddf.application.repositories import LockableRepository, Repository

from src.domain.timeline import TimelineItem, TimelineRevision, TimelineRevisionSource


class TimelineRevisionRepository(Repository[TimelineRevision], LockableRepository[TimelineRevision], Protocol):
    async def add_items(self, revision_id: UUID, items: Sequence[TimelineItem]) -> None: ...

    async def add_revision_sources(
        self,
        revision_id: UUID,
        sources: Sequence[TimelineRevisionSource],
    ) -> None: ...

    async def list_items(
        self,
        revision_id: UUID,
        *,
        start_ms: int | None,
        end_ms: int | None,
        limit: int,
    ) -> list[TimelineItem]: ...

    async def list_all_items(self, revision_id: UUID) -> list[TimelineItem]: ...


__all__ = ["TimelineRevisionRepository"]
