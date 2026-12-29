from typing import Any

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager

from ddf.infra.brokers.rabbit import RabbitConfig
from faststream import FastStream
from faststream.rabbit import RabbitBroker

from .lifespan import lifespan as default_lifespan
from .middlewares import MediaEventsMiddleware
from .routers import router
from .topology import rabbit_config as default_rabbit_config

type LifespanFunc = Callable[..., AbstractAsyncContextManager[Any]]


def create_rabbit_broker(config: RabbitConfig | None = None) -> RabbitBroker:
    resolved = config or default_rabbit_config
    rabbit_broker = RabbitBroker(resolved.uri, middlewares=(MediaEventsMiddleware,))
    rabbit_broker.include_router(router)
    return rabbit_broker


def create_faststream_app(
    rabbit_broker: RabbitBroker | None = None,
    *,
    lifespan: LifespanFunc | None = default_lifespan,
) -> FastStream:
    return FastStream(rabbit_broker or broker, lifespan=lifespan)


broker = create_rabbit_broker()
app = create_faststream_app(broker)

__all__ = ["app", "broker", "create_faststream_app", "create_rabbit_broker"]
