from typing import Protocol

from ddf.application.repositories import LockableRepository, Repository

from src.domain.recordings import Recording, RecordingPreparation


class RecordingRepository(Repository[Recording], LockableRepository[Recording], Protocol):
    ...


class RecordingPreparationRepository(Repository[RecordingPreparation], LockableRepository[RecordingPreparation]):
    ...


__all__ = ["RecordingPreparationRepository", "RecordingRepository"]
