import logging
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager

from ddf.infra.realtime.redis import create_redis_realtime_publisher
from faststream.redis import RedisBroker

from src.application.preparation import bind_preparation_coordinator
from src.application.progress import bind_progress_tracker
from src.consumers.dependencies import db
from src.consumers.middlewares import media_config
from src.infra.progress.redis import RedisProgressTracker
from src.infra.redis import RedisConfig, create_redis
from src.infra.temporal import TemporalConfig, TemporalPreparationCoordinator, connect

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan() -> AsyncIterator[None]:
    redis_config = RedisConfig()
    temporal_config = TemporalConfig()

    redis = create_redis(redis_config)
    redis_broker = RedisBroker(redis_config.uri)

    async with AsyncExitStack() as cleanup:
        cleanup.push_async_callback(db.engine.dispose)
        cleanup.push_async_callback(redis.aclose)
        await cleanup.enter_async_context(redis_broker)

        realtime_publisher = create_redis_realtime_publisher(
            redis_broker,
            channel=redis_config.realtime_channel,
        )
        bind_progress_tracker(RedisProgressTracker.from_redis(redis, realtime_publisher))

        temporal_client = await connect(temporal_config)
        bind_preparation_coordinator(TemporalPreparationCoordinator(temporal_client))

        logger.info("FastStream broker consumer started (namespace=%s)", media_config.namespace)
        yield


__all__ = ["lifespan"]
