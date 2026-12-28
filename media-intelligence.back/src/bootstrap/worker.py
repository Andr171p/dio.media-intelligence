import asyncio
import logging
from contextlib import AsyncExitStack

from ddf.infra.database.sqlalchemy import PostgresConfig
from ddf.infra.realtime.redis import create_redis_realtime_publisher
from faststream.redis import RedisBroker
from temporalio.worker import Worker

from src.bootstrap.env import load_backend_env
from src.bootstrap.observability import process_observability

load_backend_env()

from src.application.media.client import _media_client_var  # noqa: E402
from src.application.progress import bind_progress_tracker  # noqa: E402
from src.infra.database.connection import create_database  # noqa: E402
from src.infra.progress import RedisProgressTracker  # noqa: E402
from src.infra.redis import RedisConfig, create_redis  # noqa: E402
from src.infra.services.media import SrvMediaClient, SrvMediaConfig  # noqa: E402
from src.infra.temporal import PREPARATION_TASK_QUEUE, TemporalConfig, connect  # noqa: E402
from src.infra.temporal.workflows import RecordingPreparationWorkflow  # noqa: E402

logger = logging.getLogger(__name__)


async def run_worker() -> None:
    pg_config = PostgresConfig()
    redis_config = RedisConfig()
    media_config = SrvMediaConfig()
    temporal_config = TemporalConfig()

    engine, _sessionmaker = create_database(pg_config)
    redis = create_redis(redis_config)
    redis_broker = RedisBroker(redis_config.uri)
    media_srv_client = SrvMediaClient(media_config)

    async with AsyncExitStack() as cleanup:
        cleanup.push_async_callback(engine.dispose)
        cleanup.push_async_callback(redis.aclose)
        cleanup.push_async_callback(media_srv_client.close)
        await cleanup.enter_async_context(redis_broker)

        realtime_publisher = create_redis_realtime_publisher(
            redis_broker,
            channel=redis_config.realtime_channel,
        )
        bind_progress_tracker(RedisProgressTracker.from_redis(redis, realtime_publisher))
        _media_client_var.set(media_srv_client)

        temporal_client = await connect(temporal_config)
        worker = Worker(
            temporal_client,
            task_queue=PREPARATION_TASK_QUEUE,
            workflows=[RecordingPreparationWorkflow],
            activities=[],
            max_concurrent_activities=temporal_config.max_concurrent_activities,
            graceful_shutdown_timeout=temporal_config.graceful_shutdown_timeout,
        )
        logger.info("Temporal worker started on queue=%s", PREPARATION_TASK_QUEUE)
        await worker.run()


if __name__ == "__main__":
    with process_observability():
        asyncio.run(run_worker())
