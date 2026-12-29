from typing import Annotated

from collections.abc import AsyncIterator

from ddf.infra.database.sqlalchemy import PostgresConfig
from faststream import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.infra.database.connection import create_database

pg_config = PostgresConfig()
engine, sessionmaker = create_database(pg_config)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with sessionmaker() as session:
        yield session


DBSession = Annotated[AsyncSession, Depends(get_db, cast=False)]

__all__ = ["DBSession", "engine", "get_db", "sessionmaker"]
