import asyncio
import logging
from contextlib import AsyncExitStack

from ddf.infra.brokers.rabbit import RabbitConfig
from ddf.infra.database.sqlalchemy import PostgresConfig
from ddf.infra.realtime.redis import create_redis_realtime_publisher
from faststream import FastStream
from faststream.rabbit import RabbitBroker
from faststream.redis import RedisBroker

from src.bootstrap.env import load_backend_env
from src.bootstrap.observability import process_observability

load_backend_env()

from src.application.progress import bind_progress_tracker  # noqa: E402
from src.infra.brokers import MediaEventsProcessor, register_media_events_subscribers  # noqa: E402
from src.infra.database.connection import create_database  # noqa: E402
from src.infra.progress import RedisProgressTracker  # noqa: E402
from src.infra.redis import RedisConfig, create_redis  # noqa: E402
from src.infra.services.media.config import SrvMediaConfig  # noqa: E402
from src.infra.temporal import TemporalConfig, connect  # noqa: E402

logger = logging.getLogger(__name__)


async def run_events_consumer() -> None:
    pg_config = PostgresConfig()
    redis_config = RedisConfig()
    rabbit_config = RabbitConfig()
    media_config = SrvMediaConfig()
    temporal_config = TemporalConfig()

    engine, sessionmaker = create_database(pg_config)
    redis = create_redis(redis_config)
    redis_broker = RedisBroker(redis_config.uri)
    rabbit_broker = RabbitBroker(rabbit_config.uri)

    async with AsyncExitStack() as cleanup:
        cleanup.push_async_callback(engine.dispose)
        cleanup.push_async_callback(redis.aclose)
        await cleanup.enter_async_context(redis_broker)

        realtime_publisher = create_redis_realtime_publisher(
            redis_broker,
            channel=redis_config.realtime_channel,
        )
        tracker = RedisProgressTracker.from_redis(redis, realtime_publisher)
        bind_progress_tracker(tracker)

        temporal_client = await connect(temporal_config)
        processor = MediaEventsProcessor(
            sessionmaker=sessionmaker,
            temporal_client=temporal_client,
            namespace=media_config.namespace,
        )
        register_media_events_subscribers(rabbit_broker, rabbit_config, processor)

        app = FastStream(rabbit_broker)
        logger.info("Media events consumer started (namespace=%s)", media_config.namespace)
        await app.run()


if __name__ == "__main__":
    with process_observability():
        asyncio.run(run_events_consumer())
