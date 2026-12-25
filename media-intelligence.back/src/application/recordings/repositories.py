"""Хранение агрегата записи."""

from typing import Protocol

from ddf.application.repositories import LockableRepository, Repository

from src.domain.recordings import Recording


class RecordingRepository(Repository[Recording], LockableRepository[Recording], Protocol):
    ...


__all__ = ["RecordingRepository"]
