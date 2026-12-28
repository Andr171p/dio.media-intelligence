import asyncio
import logging
from contextlib import AsyncExitStack

from ddf.infra.brokers.rabbit import RabbitConfig
from ddf.infra.realtime.redis import create_redis_realtime_publisher
from faststream.redis import RedisBroker

from src.bootstrap.env import load_backend_env
from src.bootstrap.observability import process_observability

load_backend_env()

from src.application.preparation import bind_preparation_signaler  # noqa: E402
from src.application.progress import bind_progress_tracker  # noqa: E402
from src.consumers import create_consumers_app  # noqa: E402
from src.infra.database.session import engine  # noqa: E402
from src.infra.progress.redis import RedisProgressTracker  # noqa: E402
from src.infra.redis import RedisConfig, create_redis  # noqa: E402
from src.infra.services.media import SrvMediaConfig  # noqa: E402
from src.infra.temporal import TemporalConfig, TemporalPreparationSignaler, connect  # noqa: E402

logger = logging.getLogger(__name__)


async def run_events_consumer() -> None:
    redis_config = RedisConfig()
    rabbit_config = RabbitConfig()
    media_config = SrvMediaConfig()
    temporal_config = TemporalConfig()

    redis = create_redis(redis_config)
    redis_broker = RedisBroker(redis_config.uri)

    async with AsyncExitStack() as cleanup:
        cleanup.push_async_callback(engine.dispose)
        cleanup.push_async_callback(redis.aclose)
        await cleanup.enter_async_context(redis_broker)

        realtime_publisher = create_redis_realtime_publisher(
            redis_broker,
            channel=redis_config.realtime_channel,
        )
        bind_progress_tracker(RedisProgressTracker.from_redis(redis, realtime_publisher))

        temporal_client = await connect(temporal_config)
        bind_preparation_signaler(TemporalPreparationSignaler(temporal_client))

        app = create_consumers_app(rabbit_config.uri, media_namespace=media_config.namespace)
        logger.info("Media events consumer started (namespace=%s)", media_config.namespace)
        await app.run()


if __name__ == "__main__":
    with process_observability():
        asyncio.run(run_events_consumer())
