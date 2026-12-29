from collections.abc import AsyncIterator, Callable
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass

from ddf.application.events import EventStore
from ddf.application.outbox import OutboxStore
from ddf.infra.database.sqlalchemy import PostgresConfig
from ddf.infra.events.sqlalchemy import SqlAlchemyEventStore
from ddf.infra.outbox.sqlalchemy import SqlAlchemyOutboxStore
from ddf.infra.realtime.redis import create_redis_realtime_publisher
from faststream.redis import RedisBroker
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.application.evidence import EvidenceRepository
from src.application.llm import LlmRoutingConfig, bind_llm_client, bind_llm_routing
from src.application.llm.client import _llm_client_var
from src.application.llm.routing import _llm_routing_var
from src.application.media import bind_media_client
from src.application.media.client import _media_client_var
from src.application.participants import SpeakerRevisionRepository
from src.application.progress import bind_progress_tracker
from src.application.progress.tracker import _progress_tracker_var
from src.application.recordings import RecordingPreparationRepository, RecordingRepository
from src.application.subtitles import SubtitleTrackRepository
from src.application.timeline import TimelineRevisionRepository
from src.infra.database.connection import create_database
from src.infra.database.repositories import (
    SqlAlchemyEvidenceRepository,
    SqlAlchemyRecordingPreparationRepository,
    SqlAlchemyRecordingRepository,
    SqlAlchemySpeakerRevisionRepository,
    SqlAlchemySubtitleTrackRepository,
    SqlAlchemyTimelineRevisionRepository,
)
from src.infra.llm import OpenAiLlmClient, OpenAiLlmConfig
from src.infra.outbox import OUTBOX_CHANNEL
from src.infra.progress.redis import RedisProgressTracker
from src.infra.redis import RedisConfig, create_redis
from src.infra.services.media import SrvMediaClient, SrvMediaConfig

from .runtime import WorkerRuntime
from .session import make_session_factory


@dataclass(frozen=True, slots=True)
class PreparationDeps:
    sessionmaker: async_sessionmaker[AsyncSession]
    media_client: SrvMediaClient
    llm_client: OpenAiLlmClient
    progress_tracker: RedisProgressTracker
    _exit_stack: AsyncExitStack

    def recording_repository(self, session: AsyncSession) -> RecordingRepository:
        return SqlAlchemyRecordingRepository(session)

    def preparation_repository(self, session: AsyncSession) -> RecordingPreparationRepository:
        return SqlAlchemyRecordingPreparationRepository(session)

    def timeline_repository(self, session: AsyncSession) -> TimelineRevisionRepository:
        return SqlAlchemyTimelineRevisionRepository(session)

    def subtitle_repository(self, session: AsyncSession) -> SubtitleTrackRepository:
        return SqlAlchemySubtitleTrackRepository(session)

    def speaker_repository(self, session: AsyncSession) -> SpeakerRevisionRepository:
        return SqlAlchemySpeakerRevisionRepository(session)

    def evidence_repository(self, session: AsyncSession) -> EvidenceRepository:
        return SqlAlchemyEvidenceRepository(session)

    def event_store(self, session: AsyncSession) -> EventStore:
        return SqlAlchemyEventStore(session)

    def outbox(self, session: AsyncSession) -> OutboxStore:
        return SqlAlchemyOutboxStore(session, notify_channel=OUTBOX_CHANNEL)

    async def close(self) -> None:
        await self._exit_stack.aclose()


runtime = WorkerRuntime[PreparationDeps]("preparation_worker_deps")

get_preparation_deps: Callable[[], PreparationDeps] = runtime.get
session_factory = make_session_factory(get_preparation_deps)


async def build_preparation_deps() -> PreparationDeps:
    exit_stack = AsyncExitStack()

    try:
        pg_config = PostgresConfig()
        engine, sessionmaker = create_database(pg_config)
        exit_stack.push_async_callback(engine.dispose)

        media_srv_client = SrvMediaClient(SrvMediaConfig())
        exit_stack.push_async_callback(media_srv_client.close)

        openai_llm_client = OpenAiLlmClient(OpenAiLlmConfig())
        exit_stack.push_async_callback(openai_llm_client.close)
        llm_routing_config = LlmRoutingConfig()

        redis_config = RedisConfig()
        redis = create_redis(redis_config)
        exit_stack.push_async_callback(redis.aclose)

        redis_broker = RedisBroker(redis_config.uri)
        await exit_stack.enter_async_context(redis_broker)

        realtime_publisher = create_redis_realtime_publisher(
            redis_broker,
            channel=redis_config.realtime_channel,
        )
        tracker = RedisProgressTracker.from_redis(redis, realtime_publisher)

        media_token = bind_media_client(media_srv_client)
        exit_stack.callback(_media_client_var.reset, media_token)

        llm_token = bind_llm_client(openai_llm_client)
        exit_stack.callback(_llm_client_var.reset, llm_token)

        routing_token = bind_llm_routing(llm_routing_config)
        exit_stack.callback(_llm_routing_var.reset, routing_token)

        progress_token = bind_progress_tracker(tracker)
        exit_stack.callback(_progress_tracker_var.reset, progress_token)

        return PreparationDeps(
            sessionmaker=sessionmaker,
            media_client=media_srv_client,
            llm_client=openai_llm_client,
            progress_tracker=tracker,
            _exit_stack=exit_stack,
        )
    except BaseException:
        await exit_stack.aclose()
        raise


@asynccontextmanager
async def preparation_deps_scope() -> AsyncIterator[PreparationDeps]:
    async with runtime.scope(build_preparation_deps) as deps:
        yield deps


__all__ = [
    "PreparationDeps",
    "build_preparation_deps",
    "get_preparation_deps",
    "preparation_deps_scope",
    "session_factory",
]
