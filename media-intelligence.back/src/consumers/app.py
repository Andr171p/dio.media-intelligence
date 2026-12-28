from faststream import FastStream
from faststream.rabbit import RabbitBroker

from .middlewares import create_media_events_middleware
from .routers import router


def create_consumers_broker(
    amqp_uri: str | None = None,
    *,
    media_namespace: str,
) -> RabbitBroker:
    middleware = create_media_events_middleware(expected_namespace=media_namespace)
    broker = RabbitBroker(amqp_uri, middlewares=(middleware,)) if amqp_uri else RabbitBroker(middlewares=(middleware,))
    broker.include_router(router)
    return broker


def create_consumers_app(
    amqp_uri: str | None = None,
    *,
    media_namespace: str,
) -> FastStream:
    broker = create_consumers_broker(amqp_uri, media_namespace=media_namespace)
    return FastStream(broker)


__all__ = ["create_consumers_app", "create_consumers_broker"]
