from typing import Protocol

from uuid import UUID

from ddf.application.repositories import LockableRepository, Repository

from src.domain.recordings import Recording, RecordingPreparation


class RecordingRepository(Repository[Recording], LockableRepository[Recording], Protocol):
    ...


class RecordingPreparationRepository(
    Repository[RecordingPreparation],
    LockableRepository[RecordingPreparation],
    Protocol,
):
    async def find_by_media_job_id(
        self,
        job_id: UUID,
        *,
        for_update: bool = False,
    ) -> RecordingPreparation | None: ...


__all__ = ["RecordingPreparationRepository", "RecordingRepository"]
