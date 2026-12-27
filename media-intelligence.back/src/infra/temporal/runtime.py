"""Процессные зависимости worker: БД, Media-клиент и открытие сессии на activity."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from ddf.application.outbox import OutboxStore
from ddf.infra.database.sqlalchemy import PostgresConfig
from ddf.infra.outbox.sqlalchemy import SqlAlchemyOutboxStore
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from src.infra.database.connection import create_database
from src.infra.database.repositories import (
    SqlAlchemyParticipantMentionRepository,
    SqlAlchemyParticipantRepository,
    SqlAlchemyRecordingRepository,
    SqlAlchemySpeakerBindingRepository,
    SqlAlchemySpeakerClusterRepository,
    SqlAlchemySpeakerRevisionRepository,
    SqlAlchemyTimelineRevisionRepository,
)
from src.infra.outbox import OUTBOX_CHANNEL
from src.infra.services.media import SrvMediaClient, SrvMediaConfig


@dataclass
class PreparationRuntime:
    """Живые клиенты worker подготовки. Activities не держат HTTP-сессию API."""

    engine: AsyncEngine
    sessionmaker: async_sessionmaker[AsyncSession]
    media_client: SrvMediaClient


class _RuntimeState:
    current: PreparationRuntime | None = None


_state = _RuntimeState()


def init_runtime() -> PreparationRuntime:
    if _state.current is None:
        engine, sessionmaker = create_database(PostgresConfig())
        _state.current = PreparationRuntime(
            engine=engine,
            sessionmaker=sessionmaker,
            media_client=SrvMediaClient(SrvMediaConfig()),
        )
    return _state.current


def get_runtime() -> PreparationRuntime:
    if _state.current is None:
        return init_runtime()
    return _state.current


async def close_runtime() -> None:
    runtime = _state.current
    if runtime is None:
        return
    await runtime.media_client.close()
    await runtime.engine.dispose()
    _state.current = None


@asynccontextmanager
async def session_scope() -> AsyncIterator[AsyncSession]:
    runtime = get_runtime()
    async with runtime.sessionmaker() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


def recording_repository(session: AsyncSession) -> SqlAlchemyRecordingRepository:
    return SqlAlchemyRecordingRepository(session)


def timeline_repository(session: AsyncSession) -> SqlAlchemyTimelineRevisionRepository:
    return SqlAlchemyTimelineRevisionRepository(session)


def speaker_revision_repository(session: AsyncSession) -> SqlAlchemySpeakerRevisionRepository:
    return SqlAlchemySpeakerRevisionRepository(session)


def participant_repository(session: AsyncSession) -> SqlAlchemyParticipantRepository:
    return SqlAlchemyParticipantRepository(session)


def mention_repository(session: AsyncSession) -> SqlAlchemyParticipantMentionRepository:
    return SqlAlchemyParticipantMentionRepository(session)


def cluster_repository(session: AsyncSession) -> SqlAlchemySpeakerClusterRepository:
    return SqlAlchemySpeakerClusterRepository(session)


def binding_repository(session: AsyncSession) -> SqlAlchemySpeakerBindingRepository:
    return SqlAlchemySpeakerBindingRepository(session)


def outbox_store(session: AsyncSession) -> OutboxStore:
    return SqlAlchemyOutboxStore(session, notify_channel=OUTBOX_CHANNEL)


__all__ = [
    "PreparationRuntime",
    "binding_repository",
    "close_runtime",
    "cluster_repository",
    "get_runtime",
    "init_runtime",
    "mention_repository",
    "outbox_store",
    "participant_repository",
    "recording_repository",
    "session_scope",
    "speaker_revision_repository",
    "timeline_repository",
]
