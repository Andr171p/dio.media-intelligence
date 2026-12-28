from typing import Annotated

from collections.abc import AsyncIterator

from ddf.application.events import EventStore
from ddf.application.outbox import OutboxStore
from ddf.infra.database.sqlalchemy import PostgresConfig
from ddf.infra.events.sqlalchemy import SqlAlchemyEventStore
from ddf.infra.outbox.sqlalchemy import SqlAlchemyOutboxStore
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.bootstrap.env import load_backend_env
from src.infra.database.connection import create_database
from src.infra.outbox import OUTBOX_CHANNEL

load_backend_env()
pg_config = PostgresConfig()
engine, sessionmaker = create_database(pg_config)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with sessionmaker() as session:
        yield session


DBSession = Annotated[AsyncSession, Depends(get_db)]


def get_outbox(session: DBSession) -> OutboxStore:
    return SqlAlchemyOutboxStore(session, notify_channel=OUTBOX_CHANNEL)


OutboxDep = Annotated[OutboxStore, Depends(get_outbox)]


def get_event_store(session: DBSession) -> EventStore:
    return SqlAlchemyEventStore(session)


EventStoreDep = Annotated[EventStore, Depends(get_event_store)]

__all__ = ["DBSession", "EventStoreDep", "OutboxDep", "engine", "sessionmaker"]
