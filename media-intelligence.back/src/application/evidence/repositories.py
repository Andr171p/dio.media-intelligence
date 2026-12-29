from typing import Protocol

from uuid import UUID

from ddf.application.repositories import Repository

from src.domain.evidence import Evidence


class EvidenceRepository(Repository[Evidence], Protocol):
    async def read_by_content_hash(self, timeline_revision_id: UUID, content_hash: str) -> Evidence | None: ...


__all__ = ["EvidenceRepository"]
