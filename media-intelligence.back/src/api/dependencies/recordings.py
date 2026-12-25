from typing import Annotated

from fastapi import Depends

from src.api.dependencies.db import DBSession
from src.application.recordings import RecordingRepository
from src.infra.database.repositories import SqlAlchemyRecordingRepository


def get_recording_repository(session: DBSession) -> RecordingRepository:
    return SqlAlchemyRecordingRepository(session)


RecordingRepositoryDep = Annotated[RecordingRepository, Depends(get_recording_repository)]

__all__ = ["RecordingRepositoryDep"]
