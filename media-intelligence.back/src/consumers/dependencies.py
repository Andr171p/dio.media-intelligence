from typing import Annotated

from collections.abc import AsyncIterator

from ddf.infra.database.sqlalchemy import PostgresConfig
from faststream import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.recordings import RecordingPreparationRepository, RecordingRepository
from src.infra.database.connection import create_database
from src.infra.database.repositories import (
    SqlAlchemyRecordingPreparationRepository,
    SqlAlchemyRecordingRepository,
)

pg_config = PostgresConfig()
engine, sessionmaker = create_database(pg_config)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with sessionmaker() as session:
        yield session


DBSession = Annotated[AsyncSession, Depends(get_db, cast=False)]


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
    "DBSession",
    "PreparationRepositoryDep",
    "RecordingRepositoryDep",
    "get_preparation_repository",
    "get_recording_repository",
]
