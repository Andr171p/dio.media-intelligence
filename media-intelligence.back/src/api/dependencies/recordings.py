from typing import Annotated

from fastapi import Depends

from src.application.recordings import RecordingPreparationRepository, RecordingRepository
from src.infra.database.repositories import (
    SqlAlchemyRecordingPreparationRepository,
    SqlAlchemyRecordingRepository,
)

from .db import DBSession


def get_recording_repository(session: DBSession) -> RecordingRepository:
    return SqlAlchemyRecordingRepository(session)


def get_preparation_repository(session: DBSession) -> RecordingPreparationRepository:
    return SqlAlchemyRecordingPreparationRepository(session)


RecordingRepositoryDep = Annotated[RecordingRepository, Depends(get_recording_repository)]
PreparationRepositoryDep = Annotated[RecordingPreparationRepository, Depends(get_preparation_repository)]

__all__ = [
    "PreparationRepositoryDep",
    "RecordingRepositoryDep",
    "get_preparation_repository",
    "get_recording_repository",
]
