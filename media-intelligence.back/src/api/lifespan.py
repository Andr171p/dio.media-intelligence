from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager

from ddf.infra.cache import InMemoryCache
from ddf.infra.logging import LoggingConfig, configure_logging
from fastapi import FastAPI

from src.api.dependencies import db
from src.api.dependencies.auth import iam_client
from src.api.dependencies.media import media_client
from src.api.dependencies.temporal import close_temporal, connect_temporal
from src.api.health import health_state
from src.application.auth import Auth


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    async with AsyncExitStack() as cleanup:
        runtime = app.state.observability
        if runtime is not None:
            cleanup.callback(runtime.shutdown)

        cleanup.push_async_callback(db.engine.dispose)
        cleanup.push_async_callback(iam_client.close)
        cleanup.push_async_callback(media_client.close)
        cleanup.push_async_callback(close_temporal)

        logging_config = LoggingConfig()
        configure_logging(logging_config)

        await connect_temporal()

        app.state.auth_cache = InMemoryCache[Auth]()
        health_state.draining = False
        health_state.mark_started()
        try:
            yield
        finally:
            health_state.begin_shutdown()
