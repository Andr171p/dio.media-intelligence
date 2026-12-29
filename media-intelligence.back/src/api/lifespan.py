from typing import Any

from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager

from ddf.api.ws import WsConfig, WsContainer
from ddf.application.realtime import ConnectionManager
from ddf.infra.cache import InMemoryCache
from ddf.infra.limits.concurrency.redis import RedisConcurrencyLimiter
from ddf.infra.logging import LoggingConfig, configure_logging
from ddf.infra.realtime.redis import create_redis_realtime_publisher, register_redis_realtime_consumer
from ddf.ratelimit.redis import RedisRateLimiter
from fastapi import FastAPI
from faststream.redis import RedisBroker

from src.api.dependencies import auth, db, media
from src.api.health import health_state
from src.application.auth import Auth
from src.application.media import bind_media_client
from src.application.progress import bind_progress_tracker
from src.infra.progress.redis import RedisProgressTracker
from src.infra.redis import RedisConfig, create_redis


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[dict[str, Any]]:
    async with AsyncExitStack() as cleanup:
        # noinspection PyUnresolvedReferences
        if (runtime := getattr(app.state, "observability", None)) is not None:
            cleanup.callback(runtime.shutdown)

        cleanup.push_async_callback(db.engine.dispose)
        cleanup.push_async_callback(auth.iam_client.close)

        cleanup.push_async_callback(media.media_client.close)
        bind_media_client(media.media_client)

        redis_config = RedisConfig()
        redis = create_redis(redis_config)
        cleanup.push_async_callback(redis.aclose)

        ws_config = WsConfig()
        connection_manager = ConnectionManager()
        redis_broker = RedisBroker(redis_config.uri)

        register_redis_realtime_consumer(
            redis_broker,
            connection_manager,
            channel=redis_config.realtime_channel,
        )
        await cleanup.enter_async_context(redis_broker)

        realtime_publisher = create_redis_realtime_publisher(
            redis_broker,
            channel=redis_config.realtime_channel,
        )
        progress_tracker = RedisProgressTracker.from_redis(redis, realtime_publisher)
        bind_progress_tracker(progress_tracker)

        ws_container = WsContainer(
            config=ws_config,
            connection_manager=connection_manager,
            rate_limiter=RedisRateLimiter(redis, prefix="mi:ratelimit"),
            concurrency_limiter=RedisConcurrencyLimiter(redis, prefix="mi:concurrency"),
        )

        configure_logging(LoggingConfig())

        # noinspection PyUnresolvedReferences
        app.state.auth_cache = InMemoryCache[Auth]()
        # noinspection PyUnresolvedReferences
        app.state.ws = ws_container

        health_state.draining = False
        health_state.mark_started()

        try:
            yield {"ws": ws_container}
        finally:
            health_state.begin_shutdown()
            connection_manager.shutdown()


__all__ = ["lifespan"]
