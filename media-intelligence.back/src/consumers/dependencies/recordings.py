from typing import Annotated

from faststream import Depends

from src.application.recordings import RecordingPreparationRepository, RecordingRepository
from src.infra.database.repositories import (
    SqlAlchemyRecordingPreparationRepository,
    SqlAlchemyRecordingRepository,
)

from .db import DBSession


async def get_recording_repository(session: DBSession) -> RecordingRepository:
    return SqlAlchemyRecordingRepository(session)


async def get_preparation_repository(session: DBSession) -> RecordingPreparationRepository:
    return SqlAlchemyRecordingPreparationRepository(session)


RecordingRepositoryDep = Annotated[RecordingRepository, Depends(get_recording_repository, cast=False)]
PreparationRepositoryDep = Annotated[
    RecordingPreparationRepository,
    Depends(get_preparation_repository, cast=False),
]

__all__ = [
    "PreparationRepositoryDep",
    "RecordingRepositoryDep",
    "get_preparation_repository",
    "get_recording_repository",
]
